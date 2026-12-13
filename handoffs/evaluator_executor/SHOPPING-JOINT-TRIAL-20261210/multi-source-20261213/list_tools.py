import json, subprocess, tempfile, pathlib, concurrent.futures
URLS={"yuantoutao":"https://mcp.yuantoutao.com/mcp","shopme":"https://mcp-test.shopmeagent.com/mcp"}
def rpc(url,body,session=None):
    with tempfile.TemporaryDirectory() as t:
        header=pathlib.Path(t)/"headers"
        args=["curl.exe","-sS","--connect-timeout","5","--max-time","12","-D",str(header),"-H","Content-Type: application/json","-H","Accept: application/json, text/event-stream","-H","MCP-Protocol-Version: 2025-03-26"]
        if session: args+=["-H","Mcp-Session-Id: "+session]
        r=subprocess.run(args+["--data-binary","@-",url],input=json.dumps(body),capture_output=True,encoding="utf-8",errors="replace",timeout=16)
        h=header.read_text(errors="replace") if header.exists() else ""
        s=next((x.split(":",1)[1].strip() for x in h.splitlines() if x.lower().startswith("mcp-session-id:")),None)
        obj={}
        for line in r.stdout.splitlines():
            try:
                x=json.loads(line.removeprefix("data:").strip())
                if isinstance(x,dict):obj=x
            except ValueError:pass
        status=next((x for x in reversed(h.splitlines()) if x.startswith("HTTP/")),"")
        return obj,s,{"status":status,"exit":r.returncode,"error":r.stderr[:150],"rpc_error":obj.get("error")}
def list_tools(item):
    name,url=item
    _,s,meta=rpc(url,{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"shopping-readonly-probe","version":"1"}}})
    rpc(url,{"jsonrpc":"2.0","method":"notifications/initialized"},s)
    obj,_,m=rpc(url,{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}},s)
    tools=obj.get("result",{}).get("tools",[])
    return name,{"init":meta,"list":m,"tool_names":[x["name"] for x in tools],"search_tools":[{"name":x["name"],"description":x.get("description","")[:450],"inputSchema":x.get("inputSchema")} for x in tools if any(k in x["name"].lower() for k in ("search","detail","guest","capabilit"))]}
if __name__=="__main__":
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as p: print(json.dumps(dict(p.map(list_tools,URLS.items())),ensure_ascii=True,indent=2))
