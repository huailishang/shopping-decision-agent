from list_tools import rpc, URLS
import json, concurrent.futures, datetime
def shape(x,depth=0):
    if depth>4: return type(x).__name__
    if isinstance(x,dict):
        return {k:shape(v,depth+1) for k,v in list(x.items())[:40] if not any(t in k.lower() for t in ("token","secret","url","link","key","image","pic"))}
    if isinstance(x,list):
        return {"count":len(x),"first_shape":shape(x[0],depth+1) if x else None}
    if isinstance(x,(bool,int,float)) or x is None:return x
    return "string"
def decode(obj):
    result=obj.get("result",{})
    data=result.get("structuredContent")
    if data is not None:return data
    for c in result.get("content",[]):
        if c.get("type")=="text":
            try:return json.loads(c["text"])
            except (ValueError,KeyError):return {"text_status":c.get("text","")[:140]}
    return result
def probe(item):
    name,url=item
    _,s,meta=rpc(url,{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"shopping-readonly-probe","version":"1"}}})
    rpc(url,{"jsonrpc":"2.0","method":"notifications/initialized"},s)
    tool,args=("shelf_search",{"query":"\u5954\u56fe P2206W","page_size":5}) if name=="yuantoutao" else ("search_products",{"text":"\u5954\u56fe P2206W","match_target":"same_model","limit":3})
    obj,_,m=rpc(url,{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":tool,"arguments":args}},s)
    data=decode(obj)
    flags={k:v for k,v in data.items() if k in ("status","code","message","error","demo","total","count","source","text_status") and isinstance(v,(str,int,bool))} if isinstance(data,dict) else {}
    return name,{"tool":tool,"meta":m,"isError":obj.get("result",{}).get("isError"),"flags":flags,"shape":shape(data)}
if __name__=="__main__":
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as p: print(json.dumps({"time":datetime.datetime.now(datetime.timezone.utc).isoformat(),"results":dict(p.map(probe,URLS.items()))},ensure_ascii=True,indent=2))
