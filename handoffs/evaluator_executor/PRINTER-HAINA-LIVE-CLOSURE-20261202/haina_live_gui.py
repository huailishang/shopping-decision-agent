"""Ordinary user-facing shopping window for the Haina live-closure packet.

Normal mode never records user input. It is offline by default and exposes
real Haina candidates only after a fresh account/use receipt authorizes display
and audit retention. --smoke-dir uses synthetic inputs only for local UI checks.
"""
from __future__ import annotations

from pathlib import Path
from threading import Event, Thread
from datetime import datetime, timezone
import argparse
import json
import sys
import uuid
import tkinter as tk
from tkinter import ttk, messagebox

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PREVIOUS = HERE.parent / "PRINTER-LIVE-CANDIDATE-20261201"
E2E = HERE.parent / "PRINTER-END-TO-END-DECISION-20261129"
for p in (ROOT, PREVIOUS, E2E):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from live_candidate import Session, FIXED, MODELS
from haina_live import (
    evaluate_access_gate, load_manual_receipt, run_live_queries,
    build_professional_decision, write_audit_receipt, result_is_current,
)


def capture_client(root, path):
    """Capture only this HWND client area using Win32 GDI; no Pillow dependency."""
    import ctypes as c
    import struct
    from ctypes import wintypes as w

    u = c.windll.user32
    g = c.windll.gdi32
    signatures = [
        (u.GetDC, [w.HWND], w.HDC),
        (u.ReleaseDC, [w.HWND, w.HDC], c.c_int),
        (u.PrintWindow, [w.HWND, w.HDC, w.UINT], w.BOOL),
        (g.CreateCompatibleDC, [w.HDC], w.HDC),
        (g.CreateCompatibleBitmap, [w.HDC, c.c_int, c.c_int], w.HBITMAP),
        (g.SelectObject, [w.HDC, w.HGDIOBJ], w.HGDIOBJ),
        (g.DeleteObject, [w.HGDIOBJ], w.BOOL),
        (g.DeleteDC, [w.HDC], w.BOOL),
        (g.GetDIBits, [w.HDC, w.HBITMAP, w.UINT, w.UINT, c.c_void_p, c.c_void_p, w.UINT], c.c_int),
    ]
    for fn, argtypes, restype in signatures:
        fn.argtypes = argtypes
        fn.restype = restype

    root.update_idletasks()
    root.update()
    u.GetAncestor.argtypes = [w.HWND, w.UINT]
    u.GetAncestor.restype = w.HWND
    hwnd = u.GetAncestor(root.winfo_id(), 2)
    width, height = root.winfo_width(), root.winfo_height()
    if not hwnd or width < 100 or height < 100:
        raise RuntimeError("invalid_window_handle_or_size")

    dc = u.GetDC(hwnd)
    if not dc:
        raise RuntimeError("GetDC_failed")
    mem = g.CreateCompatibleDC(dc)
    bmp = g.CreateCompatibleBitmap(dc, width, height)
    old = g.SelectObject(mem, bmp)
    try:
        if not u.PrintWindow(hwnd, mem, 1):
            raise RuntimeError("client_only_PrintWindow_failed")
        g.SelectObject(mem, old)

        class Info(c.Structure):
            _fields_ = [
                ("size", w.DWORD), ("width", w.LONG), ("height", w.LONG),
                ("planes", w.WORD), ("bits", w.WORD), ("compression", w.DWORD),
                ("image_size", w.DWORD), ("x", w.LONG), ("y", w.LONG),
                ("used", w.DWORD), ("important", w.DWORD),
            ]

        image_size = width * height * 4
        info = Info(c.sizeof(Info), width, -height, 1, 32, 0, image_size, 0, 0, 0, 0)
        buf = c.create_string_buffer(image_size)
        if g.GetDIBits(mem, bmp, 0, height, buf, c.byref(info), 0) != height:
            raise RuntimeError("incomplete_client_image")
        raw = buf.raw
        sample = raw[::max(1, len(raw) // 4096)]
        if len(set(sample)) <= 1:
            raise RuntimeError("blank_image_no_desktop_fallback")

        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        file_header = struct.pack("<2sIHHI", b"BM", 54 + image_size, 0, 0, 54)
        info_header = struct.pack("<IiiHHIIiiII", 40, width, -height, 1, 32,
                                  0, image_size, 0, 0, 0, 0)
        path.write_bytes(file_header + info_header + raw)
    finally:
        g.SelectObject(mem, old)
        g.DeleteObject(bmp)
        g.DeleteDC(mem)
        u.ReleaseDC(hwnd, dc)


def _research_lines(view):
    decision = view.get("decision", {})
    lines = []
    for row in decision.get("research", []):
        model = MODELS.get(row.get("model_id"), row.get("model_id", "未知型号"))
        status = row.get("status", "needs_verification")
        status_text = {
            "excluded": "排除：不满足已确认硬条件",
            "needs_verification": "待核实：部分条件缺证",
            "research_only": "型号研究：不是购买推荐",
        }.get(status, "型号研究")
        lines.append(model + "｜" + status_text)
        lines.append(row.get("reason", "厂家资料研究，仍需核对"))
        hard = row.get("hard", {})
        if hard:
            lines.append("硬条件：" + "；".join(k + "=" + str(v) for k, v in hard.items()))
        if row.get("fact_ids"):
            lines.append("厂家证据编号：" + "、".join(row["fact_ids"]))
        lines.append("")
    return lines or ["请先描述需求并完成确认。"]


def gui(smoke_dir=None, *, owner_receipt=None, owner_run_dir=None):
    session = Session(test_mode=False)
    receipt = owner_receipt if owner_receipt is not None else load_manual_receipt()
    gate = evaluate_access_gate(receipt)
    pending_token = None
    cancel_event = None
    live_result = None
    live_decision = None
    popup = None
    popup_version = None
    controls = []

    root = tk.Tk()
    root.title("购物决策助手｜真实商品来源受控")
    root.geometry("860x690")
    root.minsize(580, 500)
    style = ttk.Style(root)
    style.configure("Main.TButton", font=("Microsoft YaHei UI", 11, "bold"), padding=7)

    frame = ttk.Frame(root, padding=8)
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text="购物决策助手", font=("Microsoft YaHei UI", 17, "bold")).pack(anchor="w")
    subtitle = ttk.Label(frame, text="先确认需求，再结合专业研究和获准的真实商品来源给出建议；不下单、不支付。")
    subtitle.pack(anchor="w")

    stage = ttk.LabelFrame(frame, text="当前需求", padding=6)
    stage.pack(fill="x", pady=(5, 3))
    summary = ttk.Label(stage, justify="left", wraplength=780)
    summary.pack(fill="x")

    resultbox = ttk.LabelFrame(frame, text="研究与商品候选", padding=5)
    resultbox.pack(fill="both", expand=True)
    status = ttk.Label(resultbox, font=("Microsoft YaHei UI", 13, "bold"))
    status.pack(anchor="w")
    next_step = ttk.Label(resultbox, wraplength=780, justify="left")
    next_step.pack(fill="x", pady=(4, 6))
    body = tk.Text(resultbox, wrap="word", font=("Microsoft YaHei UI", 10),
                   height=6, state="disabled", relief="flat", padx=4, pady=3)
    scroll = ttk.Scrollbar(resultbox, command=body.yview)
    scroll.pack(side="right", fill="y")
    body.pack(side="left", fill="both", expand=True)
    body.configure(yscrollcommand=scroll.set)

    bottom = ttk.Frame(frame)
    bottom.pack(side="bottom", fill="x", pady=(4, 0))
    question = ttk.Label(bottom, font=("Microsoft YaHei UI", 10, "bold"), wraplength=780, justify="left")
    question.pack(fill="x", pady=(0, 2))
    entry_var = tk.StringVar()
    bar = ttk.Frame(bottom)
    bar.pack(fill="x")
    entry = ttk.Entry(bar, textvariable=entry_var, font=("Microsoft YaHei UI", 10))
    entry.pack(side="left", fill="x", expand=True, ipady=3)
    send_button = ttk.Button(bar, style="Main.TButton", text="发送")
    send_button.pack(side="right", padx=(6, 0))
    actions = ttk.Frame(bottom)
    actions.pack(fill="x", pady=(3, 0))
    query_button = ttk.Button(actions, text="查询真实商品")
    cancel_button = ttk.Button(actions, text="取消查询", state="disabled")
    details_button = ttk.Button(actions, text="查看研究与来源")
    end_button = ttk.Button(actions, text="结束")
    query_button.pack(side="left")
    cancel_button.pack(side="left", padx=(6, 0))
    details_button.pack(side="left", padx=(6, 0))
    end_button.pack(side="right")

    def set_body(lines):
        body.configure(state="normal")
        body.delete("1.0", "end")
        body.insert("1.0", "\n".join(lines))
        body.configure(state="disabled")

    def close_popup():
        nonlocal popup, popup_version
        if popup is not None:
            try:
                popup.destroy()
            except tk.TclError:
                pass
        popup = None
        popup_version = None

    def show_details():
        nonlocal popup, popup_version
        close_popup()
        v = session.view()
        popup_version = v.get("version")
        popup = tk.Toplevel(root)
        popup.title("研究与来源详情")
        popup.geometry("700x500")
        text = tk.Text(popup, wrap="word", font=("Microsoft YaHei UI", 10))
        text.pack(fill="both", expand=True)
        if live_decision and live_decision.get("candidates"):
            detail = []
            for item in live_decision["candidates"]:
                detail.extend([
                    item.get("title", ""),
                    "来源：" + str(item.get("source", "")),
                    "来源编号：" + str(item.get("source_id", "")),
                    "采集时间：" + str(item.get("captured_at", "")),
                    "商城/店铺：" + str(item.get("mall_hint") or "未知") + " / " + str(item.get("seller_hint") or "未知"),
                    "来源域名：" + str(item.get("source_host") or "未知"),
                    "供应商价格线索：" + str(item.get("supplier_price_hint") or "未提供") + "（不是平台到手价）",
                    "身份状态：原生平台SKU未核",
                    "下一步：" + str(item.get("next_action", "")),
                    "",
                ])
                if item.get("source_url"):
                    detail.append("获准来源链接：" + item["source_url"])
            content = "\n".join(detail)
        else:
            content = "\n".join(_research_lines(v))
            content += "\n\n海纳门禁：" + gate.get("status", "BLOCKED")
            content += "\n本轮真实调用：" + str((live_result or {}).get("business_calls", 0))
            content += "\n当前没有可展示的真实商品候选。"
        text.insert("1.0", content)
        text.configure(state="disabled")
        popup.protocol("WM_DELETE_WINDOW", close_popup)

    def render():
        nonlocal receipt, gate
        v = session.view()
        if popup is not None and (popup_version != v.get("version") or not v.get("active")):
            close_popup()
        summary.configure(text=session.summary())
        question.configure(text=v.get("question") or "可以继续补充需求，或修改已经确认的条件。")
        send_button.configure(text=v.get("primary_action", "发送"))
        eligible = bool(session.eligible()) if hasattr(session, "eligible") else False
        can_query = eligible and gate.get("status") in ("DISPLAY", "INTERNAL_ONLY") and pending_token is None
        query_button.configure(state="normal" if can_query else "disabled")
        query_button.configure(text="内部查询（不展示）" if gate.get("status") == "INTERNAL_ONLY" else "查询真实商品")
        cancel_button.configure(state="normal" if pending_token is not None else "disabled")
        if live_decision:
            d = live_decision
            title = {
                "conditional_candidates": "找到真实商品线索（尚非购买推荐）",
                "research_only": "尚未形成商品候选",
            }.get(d.get("status"), "研究结果")
            lines = []
            for item in d.get("candidates", []):
                lines.extend([
                    item.get("title", ""),
                    "状态：" + str(item.get("status", "待核实")),
                    "来源：" + str(item.get("source_host", "未知")) + "｜采集：" + str(item.get("captured_at", "")),
                    "风险：新机、配置、原生SKU、地区库存和到手价尚未核实。",
                    "",
                ])
            if not lines:
                lines = _research_lines(v)
            actions_text = "；".join(d.get("next_actions", []))
        else:
            d = v.get("decision", {})
            if gate.get("status") == "BLOCKED":
                title = "真实商品渠道暂不可用"
                actions_text = "账户当期余量、计量及具体用途许可未核实；本轮未查询。"
            elif gate.get("status") == "INTERNAL_ONLY":
                title = "渠道仅允许内部解析"
                actions_text = "真实商品明细不会展示给用户。"
            else:
                title = "已具备查询条件，等待明确操作"
                actions_text = "确认需求后，点击“查询真实商品”发起本次只读查询。"
            lines = _research_lines(v)
        status.configure(text=title)
        next_step.configure(text="下一步：" + actions_text)
        set_body(lines)

    def invalidate_pending():
        nonlocal pending_token, cancel_event, live_result, live_decision
        if cancel_event is not None:
            cancel_event.set()
        pending_token = None
        cancel_event = None
        live_result = None
        live_decision = None

    def act(raw):
        before = session.version
        session.send(raw)
        if session.version != before:
            invalidate_pending()
        entry_var.set("")
        render()
        entry.focus_set()

    def submit():
        controls.append("send")
        raw = entry_var.get().strip()
        v = session.view()
        if raw:
            act(raw)
        elif v.get("phase") == "confirm":
            act("确认这些需求")
        elif v.get("phase") == "research":
            act("开始研究")
        else:
            entry.focus_set()

    def complete(token, result, used_gate):
        nonlocal pending_token, cancel_event, live_result, live_decision
        if not result_is_current(token, pending_token, session.version, session.view().get("active")):
            if token == pending_token:
                pending_token = None
                cancel_event = None
            return
        pending_token = None
        cancel_event = None
        live_result = result
        live_decision = build_professional_decision(session.view(), result, used_gate)
        if used_gate.get("status") == "DISPLAY" and result.get("status") == "DISPLAY_READY" and used_gate.get("authorization_basis") != "owner_directed_assumption_not_verified_account":
            try:
                write_audit_receipt(result, used_gate)
            except (OSError, PermissionError):
                live_decision["status"] = "research_only"
                live_decision["candidates"] = []
                live_decision["next_actions"] = ["证据留存未通过授权或写入检查，已停止展示候选。"]
        render()

    def start_query():
        nonlocal receipt, gate, pending_token, cancel_event, live_result, live_decision
        controls.append("query_click")
        receipt = owner_receipt if owner_receipt is not None else load_manual_receipt()
        gate = evaluate_access_gate(receipt)
        if gate.get("status") == "BLOCKED":
            messagebox.showwarning("真实渠道未放行", "账户余量、计量或用途许可尚未核实，本次没有发起真实调用。")
            render()
            return
        if not session.eligible():
            messagebox.showwarning("需求尚未确认", "请先完成需求确认，再查询真实商品。")
            return
        token = (session.version, uuid.uuid4().hex)
        pending_token = token
        cancel_event = Event()
        live_result = None
        live_decision = None
        used_gate = gate
        query_button.configure(state="disabled")
        cancel_button.configure(state="normal")
        status.configure(text="正在查询真实商品（只读）")
        next_step.configure(text="查询中可取消；修改需求后旧版本结果会自动丢弃。")
        used_receipt, used_cancel = receipt, cancel_event
        def worker():
            result = run_live_queries(used_receipt, cancel_event=used_cancel)
            try:
                root.after(0, lambda: complete(token, result, used_gate))
            except tk.TclError:
                pass
        Thread(target=worker, name="haina-readonly-query", daemon=True).start()

    def cancel_query():
        nonlocal pending_token, cancel_event, live_result, live_decision
        controls.append("cancel_click")
        if cancel_event is not None:
            cancel_event.set()
        pending_token = None
        cancel_event = None
        live_result = None
        live_decision = None
        render()

    def end_session():
        controls.append("exit_click")
        invalidate_pending()
        session.send("退出")
        root.destroy()

    def resize(event):
        width = max(360, root.winfo_width() - 35)
        compact = root.winfo_width() <= 620 or root.winfo_height() <= 540
        for widget in (summary, question, next_step):
            widget.configure(wraplength=width)
        if compact:
            if subtitle.winfo_manager():
                subtitle.pack_forget()
            body.configure(height=4)
            style.configure("Main.TButton", font=("Microsoft YaHei UI", 10, "bold"), padding=3)
        else:
            if not subtitle.winfo_manager():
                subtitle.pack(anchor="w", before=stage)
            body.configure(height=8)
            style.configure("Main.TButton", font=("Microsoft YaHei UI", 11, "bold"), padding=6)

    send_button.configure(command=submit)
    query_button.configure(command=start_query)
    cancel_button.configure(command=cancel_query)
    details_button.configure(command=show_details)
    end_button.configure(command=end_session)
    entry.bind("<Return>", lambda event: (submit(), "break")[1])
    root.bind("<Configure>", resize)
    root.protocol("WM_DELETE_WINDOW", end_session)
    render()
    entry.focus_set()

    if owner_run_dir:
        # Real transport, fixed experimental input, ordinary widget callbacks.
        # Persist only counts/status/transport hashes, never product fields or screenshots.
        import time
        folder = Path(owner_run_dir)
        folder.mkdir(parents=True, exist_ok=True)
        try:
            root.update()
            for raw in (FIXED, "确认这些需求", "接受未知，先研究"):
                entry_var.set(raw)
                submit()
                root.update()
            assert session.view().get("phase") == "result" and session.eligible()
            baseline = len(session.view().get("decision", {}).get("candidates", []))
            version = session.version
            assert str(query_button.cget("state")) == "normal"
            query_button.invoke()
            deadline = time.monotonic() + 125
            def poll_completion():
                if pending_token is None or time.monotonic() >= deadline:
                    root.quit()
                else:
                    root.after(100, poll_completion)
            root.after(100, poll_completion)
            root.mainloop()
            if pending_token is not None:
                cancel_query()
                raise RuntimeError("owner_live_window_timeout")
            result = live_result or {}
            decision = live_decision or {}
            assert session.version == version
            actual = len([x for x in decision.get("candidates", []) if x.get("status") == "conditional_candidate"])
            rendered = body.get("1.0", "end")
            rendered_count = sum(bool(x.get("title")) and x["title"] in rendered for x in decision.get("candidates", []))
            report = {"authorization_basis": "owner_directed_assumption_not_verified_account", "account_verified": False, "zero_charge_verified": False,
                      "status": result.get("status"), "business_calls": result.get("business_calls", 0), "transport_requests": result.get("transport_requests", 0),
                      "call_summaries": result.get("call_summaries", []), "baseline_candidates": baseline, "eligible_candidates": actual,
                      "rendered_candidates": rendered_count, "decision_status": decision.get("status"), "next_actions_count": len(decision.get("next_actions", [])),
                      "same_version": True, "product_details_persisted": False, "real_user_input_saved": False, "controls": []}
            for size in ("860x690", "580x500"):
                root.geometry(size); root.update()
                report["controls"].append({"size": size, "entry_visible": bool(entry.winfo_viewable()), "body_visible": bool(body.winfo_viewable()), "next_step_visible": bool(next_step.winfo_viewable())})
            if rendered_count:
                details_button.invoke(); root.update()
                report["source_popup_visible"] = bool(popup and popup.winfo_viewable())
                close_popup()
            entry_var.set("预算改成800元"); submit(); root.update()
            report["demand_change_clears_candidates"] = live_result is None and live_decision is None
            with (folder / "result.json").open("x", encoding="utf-8") as f:
                json.dump(report, f, ensure_ascii=False, indent=2)
            print(json.dumps(report, ensure_ascii=False))
        finally:
            root.destroy()
        return 0

    if smoke_dir:
        folder = Path(smoke_dir)
        folder.mkdir(parents=True, exist_ok=True)
        try:
            root.update()
            for text in (FIXED, "确认这些需求", "接受未知，先研究"):
                entry_var.set(text)
                submit()
                root.update()
            assert session.view().get("phase") == "result"
            assert not session.view().get("decision", {}).get("candidates")
            assert gate.get("status") == "BLOCKED"
            assert str(query_button.cget("state")) == "disabled"
            details_button.invoke()
            root.update()
            assert popup is not None and popup.winfo_viewable()
            assert "海纳门禁" in popup.winfo_children()[0].get("1.0", "end")
            close_popup()
            for label, size in (("wide", "860x690"), ("compact", "580x500")):
                root.geometry(size)
                root.update()
                metrics = {
                    "root": (root.winfo_width(), root.winfo_height()),
                    "body": (body.winfo_viewable(), body.winfo_width(), body.winfo_height()),
                    "entry": (entry.winfo_viewable(), entry.winfo_width(), entry.winfo_height()),
                    "next_step": (next_step.winfo_viewable(), next_step.winfo_width(), next_step.winfo_height()),
                    "query_button": (query_button.winfo_viewable(), query_button.winfo_width(), query_button.winfo_height()),
                }
                assert metrics["body"][0] and metrics["entry"][0], "body_or_entry_not_viewable"
                assert metrics["next_step"][0] and metrics["query_button"][0], "next_step_or_query_button_not_viewable"
                capture_client(root, folder / (label + ".bmp"))
                controls.append({"size": size, "metrics": metrics, "body_visible": True,
                                 "entry_visible": True, "query_disabled": True})
            entry_var.set("预算改成800元")
            submit()
            root.update()
            assert not session.view().get("decision", {}).get("candidates")
            controls.append({"demand_change_invalidates": True, "live_calls": 0})
            (folder / "controls.json").write_text(
                json.dumps({"synthetic_ui_smoke": True, "controls": controls,
                            "network_calls": 0, "real_user_input_saved": False},
                           ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
        finally:
            root.destroy()
        return 0

    root.mainloop()
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke-dir")
    args = parser.parse_args()
    raise SystemExit(gui(args.smoke_dir))
