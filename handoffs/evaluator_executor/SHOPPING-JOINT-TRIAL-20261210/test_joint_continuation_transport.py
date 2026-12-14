"""Isolated transport integration: only external DSH and permission evidence are fixtures.
Never uses production SQLite, model credentials, or network.
"""
import json,sys,tempfile,time,unittest
from pathlib import Path
from types import SimpleNamespace
from contextlib import contextmanager,ExitStack
from unittest.mock import patch
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'SHOPPING-DYNAMIC-E2E-20261209'))
import native_business_provider as n
import joint_continuation as j
from model_session import ModelUnified
from model_proposal import request
from turn_dispatch import TurnDispatch
from test_model_session import fixture,CASE

class Transport(unittest.TestCase):
    def test_two_native_provider_rounds_after_failed_parent(self):
        with tempfile.TemporaryDirectory() as temp, ExitStack() as stack:
            p=Path(temp)/j.HERE.name;p.mkdir();db=p/'fixture.sqlite'
            k=n.Kernel(db)
            try:
                b=n.WorkflowBudget(k)
                for t in n.HISTORICAL:
                    k.register(n.Contract(t,'fixture',1));b.bind(t,(('old',1,n.PROVIDER,n.MODEL),))
                    b.reserve(t,'old',1,n.PROVIDER,n.MODEL);b.finish(t,'old','a'*64,success=False)
                k.register(n.Contract(n.FLOW,'fixture',2));b.bind(n.FLOW,(('a',1,n.PROVIDER,n.MODEL),('b',1,n.PROVIDER,n.MODEL)))
                for st in ('a','b'):
                    b.reserve(n.FLOW,st,1,n.PROVIDER,n.MODEL);b.finish(n.FLOW,st,'b'*64,success=True)
                k.register(n.Contract(j.FLOW,'shopping-native-business-joint',8))
                b.bind(j.FLOW,tuple((f'turn-{i:02d}',1,n.PROVIDER,n.MODEL) for i in range(1,9)))
                b.reserve(j.FLOW,'turn-01',1,n.PROVIDER,n.MODEL)
                rr=dict(flow=j.FLOW,stage='turn-01',request_digest='c'*64,session_task='old-fixture',revision=0,turn=1,aggregate_reserved=8,at='fixture')
                ee=dict(rr,provider=n.PROVIDER,model=n.MODEL,outcome='incomplete_or_unknown',cleanup_verified=True,synthetic_only=True)
                for name,row in [('reservations',rr),('results',ee)]:
                    (p/f'native-business-{name}.jsonl').write_text(json.dumps(row)+'\n',encoding='utf8')
                b.finish(j.FLOW,'turn-01',j.fingerprint(ee),success=False)
            finally:k.close()
            active={};calls=[]
            @contextmanager
            def prepare(**kwargs):
                with tempfile.TemporaryDirectory(dir=p) as raw:
                    root=Path(raw);work=root/'work';work.mkdir()
                    route=SimpleNamespace(work=work,permit=root/'permit.json',claim=root/'claim.json',rid='fixture-rid',args=['fixture'],env={})
                    active['route']=route
                    yield route
            u=ModelUnified()
            def run(*args,**kwargs):
                route=active['route']
                permit=json.loads(route.permit.read_text(encoding='utf8'))
                self.assertEqual(permit['maxRequests'],1)
                req=active['request']
                self.assertEqual(permit['request_digest'],n.request_hash(req))
                route.claim.write_text(json.dumps({'id':route.rid,'model':n.MODEL,'provider':n.PROVIDER}),encoding='utf8')
                reply=active['reply']
                calls.append(req['turn'])
                events=[{'type':'final','text':json.dumps(reply,ensure_ascii=False)},{'type':'status','phase':'turn_end','reason':{'kind':'completed'},'usage':{'inputTokens':10,'outputTokens':10,'totalTokens':20}}]
                return SimpleNamespace(returncode=0,stderr=b'SHOPPING_NATIVE_GATE_MOUNTED\nSHOPPING_NATIVE_ONE_REQUEST',stdout='\n'.join(json.dumps(x,ensure_ascii=False) for x in events).encode('utf8'))
            for obj,key,value in [(n,'DB',db),(n,'JOINT',p),(n,'joint_limits',lambda:(8,12)),(n,'approval_for',lambda req,**kw:{'max_units_per_request':2,'fixture_only':True}),(n,'prepare',prepare),(n,'probe',lambda:{'balance_verified':True,'estimated_calls':100}),(j,'binding',lambda:{'fixture_only':True}),(n.subprocess,'run',run)]:
                stack.enter_context(patch.object(obj,key,value))
            d=TurnDispatch(u,lambda req:n.native_call(req,joint=True))
            def drive(raw,reply):
                active['request']=request(u,raw);active['reply']=reply
                self.assertTrue(d.start(raw))
                until=time.monotonic()+5
                while time.monotonic()<until:
                    result=d.poll()
                    if result is not None:return result
                    time.sleep(.01)
                self.fail('worker timeout')
            req,first=fixture(u)
            self.assertEqual(drive(CASE,first),'pending_confirmation')
            self.assertFalse(u.s.view()['confirmed'])
            self.assertEqual(u.route_status,'native_dsh_live')
            u.submit('确认这些需求')
            q=u.suggestion()
            raw=next(o['label'] for o in q['options'] if o['value'] is False)
            req=request(u,raw)
            reply={key:req[key] for key in ('task_id','revision','turn')}
            reply['units']=[{'quote':raw,'status':'understood','candidates':[{'field':'needs_color','value':False,'strength':'hard'}]}]
            reply['next']={'dimension':'device_deployment_region','basis_id':'C-WECHAT','question':'这台打印机实际在哪个省使用？','why':'核对区域适用性','options':[]}
            self.assertEqual(drive(raw,reply),'accepted_followup_question')
            self.assertIs(u.s.view()['confirmed']['needs_color'],False)
            self.assertEqual(u.route_status,'native_dsh_live')
            self.assertEqual(len(calls),2)
            k=n.Kernel(db)
            try:
                b=n.WorkflowBudget(k)
                self.assertEqual(b.status(j.FLOW)['used'],1)
                self.assertEqual(b.status(j.SUCCESSOR)['used'],2)
                rows=[json.loads(s) for s in (p/'native-business-results.jsonl').read_text(encoding='utf8').splitlines()]
                self.assertEqual([r['aggregate_reserved'] for r in rows],[8,9,10])
                self.assertEqual(len({r['session_task'] for r in rows[1:]}),1)
            finally:k.close()
if __name__=='__main__':unittest.main()
