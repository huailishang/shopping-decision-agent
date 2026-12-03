"""Incremental retail evidence adapter. No network, accounts or transactions.
Synthetic labeled fixtures exercise the field contract; no calibrated live parser yet.
"""
from pathlib import Path
from datetime import datetime, timezone
from dataclasses import dataclass
import hashlib
import json
import sys
import re

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OLD = HERE.parent / "PRINTER-END-TO-END-DECISION-20261129"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(OLD))
from shopping_decision.retail import assess_quote, allowed_product_url, VisibleText, inspect_public_page
from e2e_session import Session, decide_with_evidence, MODELS

@dataclass(frozen=True)
class Capture:
    url: str
    body: bytes
    retrieved_at: str
    mode: str
    access_status: str
    http_status: int = 200

# Explicit fixture schema; never infer values from search snippets or other SKUs.
# Real adapters must be separately calibrated on actual original platform pages.
FIELDS = (
    "model_id", "selected_model_id", "package_kind", "kind", "sku_id",
    "seller", "selected_configuration", "condition", "price_minor", "currency",
    "shipping_minor", "required_extras_minor", "delivery_region", "stock",
    "promotion_eligibility", "included_consumables", "after_sales", "valid_until",
)
AMOUNTS = {"price_minor", "shipping_minor", "required_extras_minor"}

def parse_fixture(capture, model_id, confirmed, now=None):
    """Return evidence row and field provenance. Synthetic ONLY; no live fallback."""
    row = {"model_id": model_id, "identity_verified": False, "quote": None,
           "source_kind": "model_research", "reasons": [], "evidence_ids": []}
    if allowed_product_url(capture.url):
        row["source_url"] = capture.url
    if capture.mode != "synthetic":
        row["reasons"].append("真实页面字段适配器尚未校准；不产生实时报价")
        return row
    if (capture.http_status != 200 or capture.access_status != "ok"
            or not allowed_product_url(capture.url)
            or len(capture.body) > 1_500_000
            or inspect_public_page(capture.body, model_id)["access_status"] == "restricted_or_login_page"):
        row["reasons"].append("来源受限或非允许详情页")
        return row
    parser = VisibleText()
    try:
        parser.feed(capture.body.decode("utf-8", "strict"))
    except (UnicodeError, ValueError):
        row["reasons"].append("无法严格解码的页面证据")
        return row
    values = {}
    proof = {}
    for part in parser.parts:
        match = re.fullmatch(r"([a-z_]+)\s*[:：]\s*(.+)", part)
        if not match or match[1] not in FIELDS:
            continue
        key, value = match.groups()
        if key in values:
            row["reasons"].append("重复/冲突字段：" + key)
            return row
        if key in AMOUNTS:
            if not re.fullmatch(r"[0-9]{1,10}", value):
                row["reasons"].append("金额格式非法：" + key)
                return row
            values[key] = int(value)
        else:
            values[key] = value
        proof[key] = {"visible_text": part, "url": capture.url,
                      "retrieved_at": capture.retrieved_at}
    missing = set(FIELDS) - set(values)
    if missing:
        row["reasons"].append("缺失字段：" + ",".join(sorted(missing)))
        return row
    digest = hashlib.sha256(capture.body).hexdigest()
    q = {**values, "source_kind": "direct_platform_page", "source_url": capture.url,
         "retrieved_at": capture.retrieved_at,
         "field_sources": {k: capture.url for k in FIELDS}}
    gate = assess_quote(q, model_id=model_id,
        delivery_region=confirmed.get("delivery_region"),
        budget_scope=confirmed.get("budget_scope"),
        budget_max_cny=confirmed.get("budget_max_cny"), now=now)
    if gate["reasons"]:
        row["reasons"].extend(gate["reasons"])
        return row
    row.update(identity_verified=True, quote=q, source_kind="direct_platform_page",
               evidence_ids=["synthetic:" + digest], field_proof=proof,
               reasons=["仅合成字段契约验证；不代表真实在售商品"])
    return row

def synthetic_decision(confirmed, captures, hard_rows, now=None):
    """Exercise original decision engine. Never route simulated quotes into live Session."""
    rows = []
    for mid, cap in captures:
        hard = hard_rows.get(mid, {})
        rows.append({**hard, **parse_fixture(cap, mid, confirmed, now)})
    return decide_with_evidence(confirmed, {"mode": "synthetic", "version": 1,
                                "listings": rows}, now=now)

def audit_prior():
    """Read only prior executor captures; verify exact bytes, never make fresh claims."""
    folder = OLD / "evidence/live/executor"
    attempts = []
    for line in (folder / "attempts.jsonl").read_text(encoding="utf8").splitlines():
        event = json.loads(line)
        if event["event"] != "finish":
            continue
        a = event["attempt"]
        verified = False
        if a.get("artifact"):
            file = (OLD / a["artifact"]).resolve()
            if file.is_relative_to(folder.resolve()) and file.is_file():
                verified = hashlib.sha256(file.read_bytes()).hexdigest() == a.get("sha256")
        attempts.append({"id": a["id"], "model_id": a["model_id"],
                         "url": a["url"], "status": a["status"],
                         "retrieved_at": a["retrieved_at"],
                         "historical_artifact_hash_matches": verified,
                         "current_quote_verified": False})
    return attempts

class HistoricalProvider:
    """Safe offline provider for real session: prior links are leads, not live offers."""
    def __init__(self):
        self.observations = audit_prior()
        self.targets = {}
    def add_target(self, model_id, url):
        if model_id not in MODELS or not allowed_product_url(url):
            return False
        self.targets[model_id] = url
        return True
    def __call__(self, confirmed):
        rows = []
        for mid in MODELS:
            observations = [a for a in self.observations if a["model_id"] == mid]
            direct = next((a["url"] for a in observations if allowed_product_url(a["url"])), None)
            url = self.targets.get(mid, direct)
            reasons = ["当前无经校准的真实地区报价接入；历史访问不能证明当前库存或价格"]
            if url:
                reasons.append("请自行打开公开详情页，核实型号、销售配置、地区、到手价与库存")
            rows.append({"model_id": mid, "source_kind": "model_research",
                         "identity_verified": False, "quote": None,
                         "source_url": url, "reasons": reasons})
        return rows

def offline_journey():
    s = Session(HistoricalProvider())
    for t in ("想买家用打印机，黑白，每月0到50页，实际在河南使用，预算1000元到手，收货地河南周口鹿邑县，不需要扫描，不需要自动双面，微信打印非必须",
              "确认这些需求", "接受未知，先研究"):
        s.send(t)
    return s.view()

if __name__ == "__main__":
    v = offline_journey()
    print(json.dumps({"mode":"historical_only", "observations": audit_prior(),
                     "confirmed": v["confirmed"], "decision": v["decision"]},
                     ensure_ascii=False, indent=2))
