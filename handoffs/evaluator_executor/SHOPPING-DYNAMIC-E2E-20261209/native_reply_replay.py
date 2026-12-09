"""Read only the known synthetic DSH replay archive, verify request/reply hashes,
and pass the pair through the Windows-native shopping Session.
WSL libzstd used only to decode the previous archive; no external calls.
"""
import ctypes as c,ctypes.util,json,pathlib,subprocess,hashlib,sys
HERE=pathlib.Path(__file__).resolve().parent
ARCHIVE='shopping-native-repair-__g67g55'
def read_archive():
    files=list((HERE/ARCHIVE).rglob('session.v4.jsonl.zstd'))
    if len(files)!=1:raise ValueError('archive_not_unique')
    raw=files[0].read_bytes()
    z=c.CDLL(ctypes.util.find_library('zstd'))
    class In(c.Structure):_fields_=[('src',c.c_void_p),('size',c.c_size_t),('pos',c.c_size_t)]
    class Out(c.Structure):_fields_=[('dst',c.c_void_p),('size',c.c_size_t),('pos',c.c_size_t)]
    z.ZSTD_createDStream.restype=c.c_void_p;z.ZSTD_initDStream.argtypes=[c.c_void_p];z.ZSTD_initDStream.restype=c.c_size_t
    z.ZSTD_decompressStream.argtypes=[c.c_void_p,c.POINTER(Out),c.POINTER(In)];z.ZSTD_decompressStream.restype=c.c_size_t
    z.ZSTD_isError.argtypes=[c.c_size_t];z.ZSTD_isError.restype=c.c_uint;z.ZSTD_freeDStream.argtypes=[c.c_void_p]
    d=z.ZSTD_createDStream();z.ZSTD_initDStream(d);src=c.create_string_buffer(raw)
    inp=In(c.cast(src,c.c_void_p),len(raw),0);parts=[]
    try:
        while inp.pos<inp.size:
            buf=c.create_string_buffer(131072);out=Out(c.cast(buf,c.c_void_p),len(buf),0);prev=inp.pos
            rc=z.ZSTD_decompressStream(d,c.byref(out),c.byref(inp))
            if z.ZSTD_isError(rc) or not (out.pos or inp.pos>prev):raise ValueError('archive_decode')
            parts.append(buf.raw[:out.pos])
            if sum(map(len,parts))>2000000:raise ValueError('archive_oversize')
    finally:z.ZSTD_freeDStream(d)
    rows=[]
    for line in b''.join(parts).splitlines():
        try:rows.append(json.loads(line))
        except ValueError:pass
    return rows,hashlib.sha256(raw).hexdigest()
def extract():
    rows,sha=read_archive()
    receipt=json.loads((HERE/'native-repair02-result.jsonl').read_text(encoding='utf8').splitlines()[-1])
    assert receipt['synthetic_only'] and receipt['outcome']=='success' and receipt['hook_count']==1
    requests=[];replies=[]
    for row in rows:
        kind=row.get('type');data=row.get('data',{})
        if kind=='user/message':
            for b in data.get('content',[]):
                t=b.get('text','')
                if b.get('type')=='text' and t.startswith('你是购物需求理解助手'):
                    requests.append(json.loads(t.splitlines()[-1]))
        if kind=='assistant/message':
            for b in data.get('message',{}).get('content',[]):
                t=b.get('text','')
                if b.get('type')=='text' and hashlib.sha256(t.encode('utf8')).hexdigest()==receipt['response_sha256']:replies.append(t)
    assert len(requests)==len(replies)==1,(len(requests),len(replies))
    req=requests[0]
    assert req['text']=='想买打印机，预算一千块以内。'
    digest=hashlib.sha256(json.dumps(req,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode('utf8')).hexdigest()
    assert digest==receipt['request_digest']
    return {'request':req,'reply':replies[0],'archive_sha256':sha,'request_digest':digest,'response_sha256':receipt['response_sha256']}
if __name__=='__main__':
    data=extract()
    windows=r'D:\SoftWare\VScode\install\Project\shopping-decision-agent\handoffs\evaluator_executor\SHOPPING-DYNAMIC-E2E-20261209\test_model_session.py'
    exe='/mnt/d/SoftWare/Anaconda/workspace/.conda/envs/agent/python.exe'
    if sys.argv[1:]==['--window']:
        windows=windows.replace('test_model_session.py','window.py');mode='--native-replay-smoke'
    else:mode='--native-replay'
    result=subprocess.run([exe,'-B','-X','utf8',windows,mode],input=json.dumps(data,ensure_ascii=False).encode('utf8'),capture_output=True,timeout=30)
    print(result.stdout.decode('utf8',errors='replace'))
    print(result.stderr.decode('utf8',errors='replace'),file=sys.stderr)
    sys.exit(result.returncode)
