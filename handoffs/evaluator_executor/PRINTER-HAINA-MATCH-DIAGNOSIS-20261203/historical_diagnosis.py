"""Read already-retained historical audit summaries, never reconstruct a live payload."""
from pathlib import Path
from collections import Counter
import hashlib
import json
from match_diagnosis import legacy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
out = {"mode":"historical_summary_only","new_api_calls":0,"live_candidates":0,
       "current_recommendation":None,"rows":[]}
for model, name in [("HL-L1238W","brother"),("M232dw","hp")]:
    path = ROOT / "reports" / ("haina_mcp_probe_20261114_"+name+"_sku_detail.json")
    raw = path.read_bytes()
    d = json.loads(raw.decode("utf-8-sig"))
    fields = {s["path"].rsplit(".",1)[-1] for s in d["structure"]
              if ".sku_products[]." in s["path"]}
    audit = []
    reported = 0
    for entity in d["sku_entities"]:
        for sku in entity["skus"]:
            reported += sku.get("sku_products_count_reported") or 0
            for product in sku.get("products",[]):
                title = product.get("title_excerpt") or ""
                prop = product.get("sku_prop_excerpt") or ""
                match, reason = legacy._model_match(model, title, prop)
                host = product.get("url_host")
                flags = {"exact_under_excerpt":match,"model_reason":reason,
                         "accessory_hint":any(x in title for x in legacy.ACCESSORY_HINTS),
                         "used_hint":any(x in title for x in legacy.USED_HINTS),
                         "bundle_hint":any(x in title for x in legacy.BUNDLE_HINTS),
                         "printer_word_in_title":"打印机" in title or "printer" in title.lower(),
                         "host_class":"trusted" if legacy._trusted_retail_host(host) else "untrusted" if host else "missing"}
                audit.append({"ordinal":len(audit)+1,**flags})
    out["rows"].append({"model":model,"source":str(path.relative_to(ROOT)).replace("\\","/"),
                        "sha256":hashlib.sha256(raw).hexdigest(),"observed_at":d["observed_at"],
                        "reported_count":reported,"excerpt_count":len(audit),
                        "category_fields_observed":sorted(fields & {"category","cate3_name"}),
                        "field_paths_observed":sorted(fields),"rows":audit})
out["limitations"]=["summary excerpts are truncated and lack full URL/spec/axes values",
                    "not the December response; cannot prove its reject causes",
                    "historical records not eligible for current display or quote"]
print(json.dumps(out,ensure_ascii=False,indent=2))
