"""Business chain regression. No live provider or marketplace requests."""
import unittest
from copy import deepcopy
from unittest.mock import patch
from datetime import datetime,timezone
import test_model_session as fixtures
from model_proposal import request
from model_session import ModelUnified
from research_dynamic import assess,query_terms
from search_binding import prepare,request_body
import live_search

def multi():
    u,_,r=fixtures.FollowupChecks().ready()
    raw='彩页都交给楼下文印店，每月20到30页，必须扫描'
    req=request(u,raw)
    r.update({k:req[k] for k in ('task_id','revision','turn')})
    r['units']=[
        {'quote':'彩页都交给楼下文印店','status':'understood','candidates':[{'field':'needs_color','value':False,'strength':'hard'}]},
        {'quote':'每月20到30页','status':'understood','candidates':[{'field':'monthly_pages_range','value':[20,30],'strength':'hard'}]},
        {'quote':'必须扫描','status':'understood','candidates':[{'field':'requires_scan','value':True,'strength':'hard'}]}]
    return u,req,r

class Checks(unittest.TestCase):
    def test_multiple_demands(self):
        u,req,r=multi()
        self.assertEqual(u.offer_followup(req,fixtures.encode(r)),'pending_batch_confirmation')
        self.assertEqual(u.suggestion()['action'],'confirm_batch')
        self.assertNotIn('needs_color',u.s.view()['confirmed'])
        self.assertIsNone(u.plan())
        self.assertEqual(u.submit('确认多项需求'),'accepted')
        c=u.s.view()['confirmed']
        self.assertIs(c['needs_color'],False)
        self.assertIs(c['requires_scan'],True)
        self.assertEqual(c['monthly_pages_range'],[20,30])
        self.assertEqual(u.suggestion()['dimension'],'device_deployment_region')
        self.assertEqual(u.submit('确认多项需求'),'rejected_no_semantic_candidate')

    def test_withdraw_batch(self):
        u,req,r=multi()
        self.assertEqual(u.offer_followup(req,fixtures.encode(r)),'pending_batch_confirmation')
        u.submit('撤回')
        self.assertIsNone(u.plan())
        self.assertEqual(u.submit('确认多项需求'),'rejected_no_semantic_candidate')
        self.assertNotIn('needs_color',u.s.view()['confirmed'])

    def test_research_changes_with_demands(self):
        a={'category':'printer','needs_color':False,'requires_scan':True,'wechat_required':True,'budget_max_cny':1000}
        b={'category':'printer','needs_color':True,'requires_scan':False,'requires_auto_duplex':True,'budget_max_cny':1600}
        A={x['id']:x for x in assess(a)}
        B={x['id']:x for x in assess(b)}
        self.assertEqual(A['C-COLOR']['status'],'not_required')
        self.assertEqual(A['C-SCAN']['status'],'active')
        self.assertEqual(A['C-WECHAT']['status'],'clarify_workflow')
        self.assertEqual(B['C-COLOR']['status'],'active')
        self.assertEqual(B['C-SCAN']['status'],'not_required')
        self.assertEqual(B['C-DUPLEX']['status'],'active')
        self.assertTrue(all(x['sources'] for x in A.values()))
        self.assertNotEqual(query_terms(a),query_terms(b))

    def test_revision_retires_plan_and_rebuilds(self):
        import test_search_binding as search_fixtures
        u=search_fixtures.Checks().ready(1000);old=prepare(u)
        self.assertIsNotNone(old)
        u.suggestion()
        raw='预算改成800元以内，必须自动双面'
        req=request(u,raw)
        r={k:req[k] for k in ('task_id','revision','turn')}
        r['units']=[
            {'quote':'预算改成800元以内','status':'understood','candidates':[{'field':'budget_max_cny','value':800,'strength':'hard'}]},
            {'quote':'必须自动双面','status':'understood','candidates':[{'field':'requires_auto_duplex','value':True,'strength':'hard'}]}]
        r['next']=None
        self.assertEqual(u.offer_revision(req,fixtures.encode(r)),'pending_batch_confirmation')
        self.assertIsNone(prepare(u))
        self.assertEqual(u.s.view()['confirmed']['budget_max_cny'],1000)
        self.assertEqual(u.submit('确认多项需求'),'accepted')
        q=u.suggestion()
        self.assertEqual(q['action'],'research')
        u.research(q);new=prepare(u)
        self.assertIsNotNone(new)
        self.assertNotEqual(old['request_digest'],new['request_digest'])
        self.assertIn('预算上限800元',request_body(u,new)['product_query'])
        self.assertIn('自动双面',new['query'])
        with patch('live_search._fetch',side_effect=AssertionError('must not send')):
            report=live_search.execute(u,new)
        self.assertEqual(report['actual_queries'],0)

    def test_research_gap_affects_actual_question(self):
        import test_search_binding as search_fixtures
        u=search_fixtures.Checks().ready()
        u.s._commit('wechat_required',True,'必须微信打印')
        q=u.suggestion()
        self.assertEqual(q['dimension'],'wechat_workflow')
        u.s._commit('wechat_workflow','miniprogram','必须微信小程序')
        self.assertEqual(u.suggestion()['action'],'research')

    def test_default_live_search_no_transport(self):
        with patch('live_search._fetch',side_effect=AssertionError('must not send')):
            report=live_search.execute(ModelUnified(),None)
        self.assertEqual(report['actual_queries'],0)
        self.assertFalse(report['recommendation_allowed'])

if __name__=='__main__':unittest.main()
