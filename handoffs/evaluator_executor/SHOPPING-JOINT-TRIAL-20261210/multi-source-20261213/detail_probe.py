from list_tools import rpc, URLS
from search_probe import decode, shape
import json, re, datetime
url=URLS["yuantoutao"]
_,s,meta=rpc(url,{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"shopping-readonly-probe","version":"1"}}})
rpc(url,{"jsonrpc":"2.0","method":"notifications/initialized"},s)
obj,_,m=rpc(url,{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}},s)
tools={x["name"]:x for x in obj.get("result",{}).get("tools",[])}
def call(name,args,i):
    o,_,meta=rpc(url,{"jsonrpc":"2.0","id":i,"method":"tools/call","params":{"name":name,"arguments":args}},s)
    return decode(o),meta
data,m=call("cps_smart_search",{"q":"\u5954\u56fe P2206W \u6fc0\u5149\u6253\u5370\u673a","live":0,"page_size":10},3)
def rows(x):
    if isinstance(x,dict):
        for key in ("items","goods","results","products"):
            if isinstance(x.get(key),list):return x[key]
        for v in x.values():
            r=rows(v)
            if r:return r
    return []
items=rows(data)
accessory=re.compile("\u7852\u9f13|\u58a8\u7c89|\u7c89\u76d2|\u9f13\u67b6|\u78b3\u7c89|\u82af\u7247|\u914d\u4ef6|\u7eb8\u76d2|\u5b9a\u5f71|\u7ef4\u4fee|\u9002\u7528",re.I)
def kind(x):
    t=str(x.get("title",""))
    if accessory.search(t):return "accessory_or_compatible"
    if "P2206W" in t.upper() and "\u6253\u5370\u673a" in t:return "possible_whole_machine"
    return "unknown"
summary=[{"kind":kind(x),"platform":x.get("platform"),"has_item_id":bool(x.get("item_id")),"has_sale_sku":bool(x.get("sku_id")),"price_field_present":x.get("price_final") is not None} for x in items if isinstance(x,dict)]
out={"time":datetime.datetime.now(datetime.timezone.utc).isoformat(),"search":{"meta":m,"shape":shape(data),"sample_classification":summary},"detail_schema":tools.get("shelf_item",{}).get("inputSchema")}
candidate=next((x for x in items if isinstance(x,dict) and kind(x)=="possible_whole_machine" and x.get("item_id") and x.get("platform")),None)
if candidate and "shelf_item" in tools:
    schema=tools["shelf_item"].get("inputSchema",{})
    args={"platform":candidate["platform"],"item_id":str(candidate["item_id"])}
    if set(schema.get("required",[]))<=set(args) and set(args)<=set(schema.get("properties",{})):
        detail,dm=call("shelf_item",args,4)
        out["detail"]={"meta":dm,"shape":shape(detail)}
else:out["detail"]={"blocked":"no possible whole-machine item with platform item ID"}
print(json.dumps(out,ensure_ascii=True,indent=2))
