"""Packet-local source-layer diagnostics in the existing ordinary shopping window.
A provider redirect is not a native marketplace product, SKU or price.
Historical diagnostic replay is explicitly labelled and never queries.
"""
import argparse, json, sys
from pathlib import Path
import match_diagnosis as d
import source_followup_20261205 as follow

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(d.OLD.parent))
import haina_live_gui as ui
BASE_DECISION=ui.build_professional_decision

def source_tiers(result):
    counts={"returned":0,"inspected":0,"native_candidate":0,"intermediary_model_lead":0,
            "wrong_model":0,"other_rejected":0}
    for row in result.get("results",[]):
        diag=row.get("diagnosis") or {}
        s=diag.get("full") or {}
        returned=s.get("returned_count",0); inspected=s.get("inspected_count",0)
        native=s.get("accepted_count",0)
        classes=diag.get("source_domain_classes",{})
        intermediary=sum(n for k,n in classes.items() if k in (
            "source_host_missing_or_untrusted|smzdm_intermediary",
            "source_host_missing_or_untrusted|zhidemai_intermediary"))
        wrong=s.get("reason_counts",{}).get("title_model_not_exact",0)
        assert 0 <= native+intermediary+wrong <= inspected <= returned
        counts["returned"]+=returned; counts["inspected"]+=inspected
        counts["native_candidate"]+=native
        counts["intermediary_model_lead"]+=intermediary
        counts["wrong_model"]+=wrong
        counts["other_rejected"]+=inspected-native-intermediary-wrong
    return counts

def build_decision(view,result,gate):
    decision=BASE_DECISION(view,result,gate)
    if not result.get("results"): return decision
    tiers=source_tiers(result)
    decision["source_tiers"]=tiers
    if tiers["intermediary_model_lead"] and not decision["candidates"]:
        replay=result.get("source_mode")=="diagnostic_replay"
        label="12月5日真实诊断摘要回放（非当前查询）" if replay else "本次真实检索内部诊断"
        decision["next_actions"]=[
            f"{label}：检查{tiers['inspected']}条，{tiers['intermediary_model_lead']}条精确型号整机线索来自海纳中转域，{tiers['wrong_model']}条型号不匹配。",
            "中转线索不等于原平台商品；需要依法获准的原平台商品身份核验，再判断配置和地区到手价。",
            "当前没有可展示的已核验商品，不能据此下单；保留厂家专业研究。",
        ]
        decision["status"]="research_only"
    if result.get("source_mode")=="diagnostic_replay":
        decision["source_mode"]="diagnostic_replay"
        decision["candidates"]=[]
        decision["real_candidate_count"]=0
        decision["verified_quotes"]=0
    return decision

def replay_result():
    path=follow.RUN/"evidence/executor/diagnostic.json"
    record=json.loads(path.read_text(encoding="utf-8"))
    return {"status":"INTERNAL_ONLY","source_mode":"diagnostic_replay","business_calls":0,
            "transport_requests":0,"call_summaries":[],
            "results":[{"model_id":r["model_id"],"diagnosis":r["diagnosis"],"items":[]}
                       for r in record["diagnostics"]]}

def launch(replay_dir=None):
    ui.build_professional_decision=build_decision
    if replay_dir:
        # Fixed diagnostic summary, no provider item fields, no real user data or network.
        replay_gate={"status":"INTERNAL_ONLY","allow_display":False}
        ui.evaluate_access_gate=lambda receipt:replay_gate
        ui.run_live_queries=lambda receipt,**kw:replay_result()
        # Same ordinary Tk widgets and callbacks, but this is a diagnostic replay test.
        return ui.gui(owner_receipt={"mode":"diagnostic_replay"},owner_run_dir=replay_dir)
    ui.load_manual_receipt=lambda:d.full.load_manual_receipt(HERE/"account_access_receipt.json")
    ui.evaluate_access_gate=d.access_gate
    d.full.normalize_sku_payload=follow.compare
    ui.run_live_queries=d.run_authorized
    return ui.gui()

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--diagnostic-replay-dir",type=Path)
    args=parser.parse_args()
    raise SystemExit(launch(args.diagnostic_replay_dir))
