# Business-side use of model semantics that rules cannot independently decode.
# Synthetic proposals only; no real provider calls.
import unittest
from model_proposal import request
import test_model_session as fixtures
from test_model_session import encode
from turn_dispatch import TurnDispatch
import time

def semantic():
    u,_,r=fixtures.FollowupChecks().ready()
    raw='彩页都交给楼下文印店'
    req=request(u,raw)
    r.update({k:req[k] for k in ('task_id','revision','turn')})
    r['units'][0]['quote']=raw
    return u,req,r

class Checks(unittest.TestCase):
    def test_business_consumption_via_dispatch(self):
        u,req,r=semantic()
        d=TurnDispatch(u,lambda actual:encode(r))
        self.assertTrue(d.start(req['text']))
        deadline=time.monotonic()+5
        status=None
        while time.monotonic()<deadline and status is None:
            status=d.poll()
            time.sleep(.01)
        self.assertEqual(status,'pending_semantic_confirmation')
        self.assertEqual(u.suggestion()['action'],'confirm_semantic')
        self.assertNotIn('needs_color',u.s.view()['confirmed'])
        self.assertIsNone(u.plan())
        self.assertFalse(d.start('确认模型理解'))
        self.assertEqual(u.submit('确认模型理解'),'accepted')
        self.assertIs(u.s.view()['confirmed']['needs_color'],False)
        self.assertEqual(u.s.mapping['needs_color']['source'],req['text'])
        self.assertEqual(u.suggestion()['dimension'],'device_deployment_region')
        self.assertEqual(u.submit('确认模型理解'),'rejected_no_semantic_candidate')
    def test_decline_or_withdraw(self):
        for cmd in ('重新回答','撤回'):
            u,req,r=semantic()
            self.assertEqual(u.offer_followup(req,encode(r)),'pending_semantic_confirmation')
            u.submit(cmd)
            self.assertNotIn('needs_color',u.s.view()['confirmed'])
            self.assertIsNone(u.plan())
            self.assertEqual(u.submit('确认模型理解'),'rejected_no_semantic_candidate')
    def test_uncertain_candidate_not_confirmable(self):
        u,req,r=semantic()
        r['units'][0]['status']='uncertain'
        self.assertEqual(u.offer_followup(req,encode(r)),'rejected_value')
        self.assertNotEqual(u.suggestion()['action'],'confirm_semantic')
        self.assertNotIn('needs_color',u.s.view()['confirmed'])

if __name__=='__main__':unittest.main()
