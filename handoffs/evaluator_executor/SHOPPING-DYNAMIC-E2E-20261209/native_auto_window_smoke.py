"""Windows native DSH -> local SSE -> normal Tk window, two synthetic turns.
No actual external inference, API key, product search or real-user input.
"""
import json
from native_transport_probe import probe
from model_proposal import prompt
from window import gui
from turn_dispatch import LocalModelReply

CASE='想买打印机，预算一千块以内。'
ANSWER='黑白即可，彩色可外包'
receipts=[]

def provider(req):
    raw=req['text']
    reply={k:req[k] for k in ('task_id','revision','turn')}
    if raw==CASE and not req['confirmed'] and not receipts:
        reply['units']=[
            {'quote':'想买打印机','status':'understood','candidates':[{'field':'category','value':'printer','strength':'hard'}]},
            {'quote':'预算一千块以内','status':'understood','candidates':[{'field':'budget_max_cny','value':1000,'strength':'hard'}]}]
        reply['next']={'dimension':'needs_color','basis_id':'C-COLOR','question':'家里是否必须打印彩色？',
            'why':'判断技术路线','options':[{'label':'必须彩印','value':True},{'label':ANSWER,'value':False}]}
    elif raw==ANSWER and len(receipts)==1 and req.get('question_binding',{}).get('dimension')=='needs_color':
        reply['units']=[{'quote':raw,'status':'understood','candidates':[{'field':'needs_color','value':False,'strength':'hard'}]}]
        reply['next']={'dimension':'device_deployment_region','basis_id':'C-WECHAT','question':'这台打印机实际在哪个省使用？',
            'why':'核对区域适用性','options':[]}
    else:raise PermissionError('synthetic_allowlist_only')
    r=probe(prompt(req),json.dumps(reply,ensure_ascii=False),return_reply=True)
    response=r.pop('fixture_reply',None)
    receipts.append(r)
    if not r.get('passed') or response is None:raise RuntimeError('native_loopback_failed')
    return LocalModelReply(response,'native_dsh_loopback')

if __name__=='__main__':
    try:
        gui(smoke=True,provider=provider,dispatch_smoke=True,expected_source='native_dsh_loopback')
        assert len(receipts)==2 and all(r['passed'] for r in receipts)
    finally:
        print(json.dumps({'native_runtime_receipts':receipts,'external_inferences':0,'real_user':False},ensure_ascii=True))
