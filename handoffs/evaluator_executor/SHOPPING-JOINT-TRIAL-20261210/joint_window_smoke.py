"""Run the ordinary Tk entry with a local fixture model and fixture search.
No external calls or real users. Later unsupported replies visibly fall back.
"""
from test_joint_trial import scan
import json
from window import gui
from turn_dispatch import LocalModelReply

calls=[]
def provider(req):
    raw=req['text']
    reply={k:req[k] for k in ('task_id','revision','turn')}
    if raw=='想买打印机，预算一千块以内。' and not calls:
        reply['units']=[
            {'quote':'想买打印机','status':'understood','candidates':[{'field':'category','value':'printer','strength':'hard'}]},
            {'quote':'预算一千块以内','status':'understood','candidates':[{'field':'budget_max_cny','value':1000,'strength':'hard'}]}]
        reply['next']={'dimension':'needs_color','basis_id':'C-COLOR','question':'家里是否必须打印彩色？','why':'判断技术路线',
                       'options':[{'label':'必须彩印','value':True},{'label':'黑白即可，彩色可外包','value':False}]}
    elif raw=='黑白即可，彩色可外包' and len(calls)==1:
        reply['units']=[{'quote':raw,'status':'understood','candidates':[{'field':'needs_color','value':False,'strength':'hard'}]}]
        reply['next']={'dimension':'device_deployment_region','basis_id':'C-WECHAT','question':'这台打印机实际在哪个省使用？','why':'核对区域适用性','options':[]}
    else:
        raise ValueError('fixture_out_of_scope')
    calls.append(req['task_id'])
    return LocalModelReply(json.dumps(reply,ensure_ascii=False))
if __name__=='__main__':
    gui(smoke=True,provider=provider,dispatch_smoke=True,offline_scan=scan)
    assert len(calls)==2 and len(set(calls))==1
    print('synthetic_model_turns=2 external_inferences=0')
