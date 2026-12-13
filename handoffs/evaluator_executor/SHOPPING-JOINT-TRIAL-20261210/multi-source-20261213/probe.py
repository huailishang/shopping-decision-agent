import concurrent.futures, subprocess, json, datetime
targets = {"yuantoutao": "https://mcp.yuantoutao.com/mcp", "shopme": "https://mcp-test.shopmeagent.com/mcp", "tky_docs": "https://www.tky.com/openapi/docs", "haojingke_docs": "https://www.haojingke.com/open-api/jd"}
def probe(item):
    name, url = item
    args = ["curl.exe", "-sS", "--connect-timeout", "5", "--max-time", "8", "-w", "\\nSTATUS:%{http_code}"]
    data = None
    if name in ("yuantoutao", "shopme"):
        args += ["-H", "Content-Type: application/json", "-H", "Accept: application/json, text/event-stream", "--data-binary", "@-"]
        data = json.dumps({"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"shopping-readonly-probe","version":"1"}}})
    r = subprocess.run(args+[url],input=data,capture_output=True,encoding="utf-8",errors="replace",timeout=12)
    raw, _, status = r.stdout.rpartition("\nSTATUS:")
    result = {"http":status.strip(),"exit":r.returncode,"bytes":len(raw.encode()),"error":r.stderr[:240]}
    if data and r.returncode == 0:
        for line in raw.splitlines():
            try:
                obj=json.loads(line.removeprefix("data:").strip())
                if "result" in obj:
                    val=obj["result"]
                    result["serverInfo"]=val.get("serverInfo")
                    result["protocolVersion"]=val.get("protocolVersion")
                if "error" in obj:
                    result["rpc_error"]=str(obj["error"])[:160]
            except (ValueError, AttributeError, TypeError): pass
    return name,result
if __name__ == "__main__":
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        print(json.dumps({"time":datetime.datetime.now(datetime.timezone.utc).isoformat(),"results":dict(pool.map(probe,targets.items()))},indent=2))
