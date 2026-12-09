"""Read-only ModelScope balance probe with user's existing local DSH reference.
One fixed HTTPS GET; no inference, no paid endpoint, no credential or raw body persisted.
Unknown response, scope or non-numeric balance is a stop condition."""
from pathlib import Path
from datetime import datetime,timezone
import http.client,ssl,json,yaml
from decimal import Decimal,InvalidOperation
HOST='modelscope.cn'
PATH='/openapi/v1/magicubes/balance'
MODEL='Qwen/Qwen3.8-Flash-Next'
def credential():
    data=yaml.safe_load((Path.home()/'.dsh/.credentials.yaml').read_text(encoding='utf8'))
    value=data.get('refs',{}).get('MODELSCOPE_API_KEY')
    # Only the selected provider reference, no other account credentials.
    if isinstance(value,dict):
        # Accept only an explicit direct value, not arbitrary nested secrets.
        value=value.get('value')
    if not isinstance(value,str) or not value.startswith('ms-') or not 10<=len(value)<=4096 or any(ord(c)<=32 or ord(c)>=127 for c in value):
        raise PermissionError('managed_reference_not_directly_available')
    return value
def probe():
    out={'at':datetime.now(timezone.utc).isoformat(),'provider':'modelscope','model':MODEL,
         'source':'https://'+HOST+PATH,'scope':'balance_read_only','model_calls':0,'quota_reads':0,
         'http_status':None,'balance_verified':False,'raw_saved':False,'credential_saved':False}
    conn=None
    try:
        key=credential()
        ctx=ssl.create_default_context();ctx.minimum_version=ssl.TLSVersion.TLSv1_2
        conn=http.client.HTTPSConnection(HOST,443,timeout=10,context=ctx)
        out['quota_reads']=1
        conn.request('GET',PATH,headers={'Authorization':'Bearer '+key,'Accept':'application/json','Connection':'close'})
        del key
        res=conn.getresponse();out['http_status']=res.status
        if res.status!=200:return out
        raw=res.read(32769)
        if len(raw)>32768:return out
        v=json.loads(raw)
        data=v.get('data') if isinstance(v,dict) else None
        if v.get('success') is not True or not isinstance(data,dict):return out
        amount=data.get('available_balance')
        if isinstance(amount,bool) or not isinstance(amount,(int,float,str)):return out
        n=Decimal(str(amount))
        if not n.is_finite() or not 0<=n<=10000000:return out
        out.update(balance_verified=True,available_magicubes=str(n),
                   cost_magicubes_per_call=1,model_cost_source='https://modelscope.cn/models/Qwen/Qwen3.8-Flash-Next/summary',
                   estimated_calls=int(n),evaluator_reserve=12)
    except (OSError,ValueError,TypeError,KeyError,PermissionError,http.client.HTTPException,InvalidOperation,yaml.YAMLError) as e:
        out['error_type']=type(e).__name__
    finally:
        if conn:conn.close()
    return out
if __name__=='__main__':print(json.dumps(probe(),ensure_ascii=True))
