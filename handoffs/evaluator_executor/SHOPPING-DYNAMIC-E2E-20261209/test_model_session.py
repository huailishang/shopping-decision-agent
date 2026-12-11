"""Actual prior-native-response replay and adversarial local unit tests."""
import json,sys,unittest
from copy import deepcopy
from model_session import ModelUnified
from model_proposal import request,validate

CASE='想买打印机，预算一千块以内。'
def fixture(u,raw=CASE):
    req=request(u,raw)
    return req,{'task_id':req['task_id'],'revision':req['revision'],'turn':req['turn'],
        'units':[{'quote':'想买打印机','status':'understood','candidates':[{'field':'category','value':'打印机','strength':'hard'}]},
                 {'quote':raw.split('，')[1].rstrip('。'),'status':'understood','candidates':[{'field':'budget_max_cny','value':1000,'strength':'preference'}]}],
        'next':{'dimension':'needs_color','basis_id':'C-COLOR','question':'主要需要彩色还是黑白？','why':'是否必须在家彩印影响技术路线','options':[{'label':'必须支持彩色打印','value':'彩色必需'},{'label':'黑白即可，彩色可外包','value':'黑白即可'},{'label':'偶尔彩色，希望机器也能打印','value':'偶尔彩色'}]}}
def encode(x):return json.dumps(x,ensure_ascii=False)
def exercise(u,req,reply,source,typed=False):
    assert u.offer(req,reply,source=source)=='pending_confirmation'
    assert not u.s.view()['confirmed']
    assert u.s.view()['proposed']['budget_max_cny']['value']==1000
    assert u.s.view()['proposed']['category']['value']=='printer'
    u.submit('确认这些需求')
    assert u.s.view()['confirmed']['budget_max_cny']==1000
    q=u.suggestion()
    assert q['source']=='model_replay_validated',q
    assert q['dimension']=='needs_color'
    opt=next(x for x in q['options'] if x.get('value') is False)
    assert (u.submit(opt['label']) if typed else u.choose(q,opt['id']))=='accepted'
    assert u.s.view()['confirmed']['needs_color'] is False
    assert u.choose(q,opt['id'])=='rejected_stale_or_wrong_task'
    assert u.plan() is None
    u.submit('结束')
    assert u.withdrawn and u.plan() is None
    return {'draft_budget':1000,'canonical_category':'printer','question':q['question'],
            'dynamic_options':q['options'],'typed':typed,'stale_rejected':True,'withdrawal':True}
class Checks(unittest.TestCase):
    def test_button_text_equivalence(self):
        for typed in (True,False):
            u=ModelUnified();req,r=fixture(u);exercise(u,req,encode(r),'synthetic_fixture',typed)
    def test_explicit_budget(self):
        u=ModelUnified();req,r=fixture(u)
        p=validate(req,encode(r))
        self.assertEqual(p['candidates'][1]['strength'],'hard')
        self.assertEqual([x['value'] for x in p['next']['options']],[True,False])
        self.assertEqual(len(p['next']['unresolved_options']),1)
    def test_approximate_not_hard(self):
        u=ModelUnified();req,r=fixture(u,'想买打印机，预算1000元左右。')
        r['units'][1]['candidates'][0]['strength']='hard'
        self.assertEqual(validate(req,encode(r))['candidates'][1]['strength'],'unknown')
        self.assertEqual(u.offer(req,encode(r),source='synthetic_fixture'),'pending_confirmation')
        self.assertNotIn('budget_max_cny',u.s.view()['proposed'])
    def test_wrong_amount_rejected(self):
        u=ModelUnified();req,r=fixture(u);r['units'][1]['candidates'][0]['value']=999
        self.assertEqual(u.offer(req,encode(r),source='synthetic_fixture'),'rejected_schema')
        self.assertFalse(u.s.active)
    def test_wrong_option_type(self):
        u=ModelUnified();req,r=fixture(u);r['next']['options'][0]['value']='random'
        self.assertEqual(u.offer(req,encode(r),source='synthetic_fixture'),'rejected_schema')
    def test_stale_binding(self):
        u=ModelUnified();req,r=fixture(u);r['revision']+=1
        self.assertEqual(u.offer(req,encode(r),source='synthetic_fixture'),'rejected_schema')
    def test_old_response_after_withdrawal(self):
        u=ModelUnified();req,r=fixture(u);u.submit('结束')
        self.assertEqual(u.offer(req,encode(r),source='synthetic_fixture'),'rejected_active_or_blocked')
    def test_usage_paraphrase_does_not_block_confirmation(self):
        u=ModelUnified();req,r=fixture(u)
        r['units'][0]['candidates'].append({'field':'usage','value':'购买打印机','strength':'hard'})
        self.assertEqual(u.offer(req,encode(r),source='synthetic_fixture'),'pending_confirmation')
        self.assertFalse(u.s.view()['conflict_fields'])
        u.submit('确认这些需求')
        self.assertEqual(u.s.view()['confirmed']['usage'],req['text'])
        self.assertEqual(u.s.view()['confirmed']['budget_max_cny'],1000)

    def test_no_auto_commit(self):
        u=ModelUnified();req,r=fixture(u)
        self.assertEqual(u.offer(req,encode(r),source='synthetic_fixture'),'pending_confirmation')
        self.assertFalse(u.s.view()['confirmed'])
        self.assertIsNone(u.plan())
class FollowupChecks(unittest.TestCase):
    def ready(self):
        u=ModelUnified();req,r=fixture(u)
        self.assertEqual(u.offer(req,encode(r),source='synthetic_fixture'),'pending_confirmation')
        u.submit('确认这些需求')
        q=u.suggestion()
        raw=next(o['label'] for o in q['options'] if o.get('value') is False)
        req=request(u,raw)
        reply={k:req[k] for k in ('task_id','revision','turn')}
        reply['units']=[{'quote':raw,'status':'understood','candidates':[{'field':'needs_color','value':False,'strength':'hard'}]}]
        reply['next']={'dimension':'device_deployment_region','basis_id':'C-WECHAT',
            'question':'这台打印机实际在哪个省使用？','why':'核对区域适用性','options':[]}
        return u,req,reply
    def test_dynamic_followup(self):
        u,req,r=self.ready()
        self.assertEqual(u.offer_followup(req,encode(r)),'accepted_followup_question')
        self.assertIs(u.s.view()['confirmed']['needs_color'],False)
        q=u.suggestion()
        self.assertEqual(q['question'],r['next']['question'])
        self.assertEqual(q['source'],'model_replay_validated')
        self.assertIsNone(u.plan())
    def test_stale_question_same_revision(self):
        u,req,r=self.ready()
        u.suggestion()
        self.assertEqual(u.offer_followup(req,encode(r)),'rejected_stale')
        self.assertNotIn('needs_color',u.s.view()['confirmed'])
    def test_disagreement_preserves_answer(self):
        u,req,r=self.ready();r['units'][0]['candidates'][0]['value']=True
        self.assertEqual(u.offer_followup(req,encode(r)),'accepted_rule_fallback')
        self.assertIs(u.s.view()['confirmed']['needs_color'],False)
        self.assertEqual(u.route_status,'offline_rule_fallback')
    def test_no_multi_field_auto_commit(self):
        u,req,r=self.ready()
        r['units'][0]['candidates'].append({'field':'monthly_pages_range','value':[10,20],'strength':'hard'})
        self.assertEqual(u.offer_followup(req,encode(r)),'rejected_requires_general_confirmation')
        self.assertNotIn('monthly_pages_range',u.s.view()['confirmed'])
        self.assertNotIn('needs_color',u.s.view()['confirmed'])
    def test_withdrawal_rejects_late_reply(self):
        u,req,r=self.ready();u.submit('结束')
        self.assertEqual(u.offer_followup(req,encode(r)),'rejected_active_or_blocked')
        self.assertIsNone(u.plan())
    def test_unknown_transport_source(self):
        u,req,r=self.ready()
        self.assertEqual(u.offer_followup(req,encode(r),source='unverified_live'),'rejected_source')
        self.assertNotIn('needs_color',u.s.view()['confirmed'])

if __name__=='__main__':
    if sys.argv[1:]==['--native-replay']:
        data=json.loads(sys.stdin.buffer.read().decode('utf8'))
        rows=[]
        for typed in (False,True):
            u=ModelUnified();u.task=data['request']['task_id']
            rows.append(exercise(u,data['request'],data['reply'],'native_dsh_replay',typed))
        print(encode({'source':'actual_native_dsh_prior_reply_replay','new_model_calls':0,
                      'request_digest':data['request_digest'],'response_sha256':data['response_sha256'],
                      'archive_sha256':data['archive_sha256'],'checks':rows}))
    else:unittest.main()
