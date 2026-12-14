"""Actual R8 intent authority -> current shopping research candidate, synthetic only.
Temporary authority DB, separate process for shopping; no DSH/HTTP/payment.
"""
import sys,json,subprocess,tempfile,re,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
INTENT=ROOT.parent/'intent-demand-lab'
sys.path.insert(0,str(INTENT))
from intent_demand.vertical import Authority,Consumer
from intent_demand.context import TaskContext
def deny(fn):
    try:fn()
    except (ValueError,PermissionError):return True
    return False
def run():
    with tempfile.TemporaryDirectory(prefix='shop-intent-research-') as t:
        a=Authority(Path(t)/'state.db')
        s=a.session(TaskContext('fixture-shopping-research',1,'synthetic',household_scanning_recurs=True,budget='不超过1000元'))
        c=s.compare('recurring')
        e=Consumer(a,s.context.task_id,trusted=True)
        assert deny(lambda:e.receive(s.current_event()))
        s.select(c,'device');event=s.current_event()
        assert e.receive(event)==e.receive(event)
        assert deny(lambda:e.receive({**event,'scope':'payment'}))
        e.answer('打印机');e.answer('在家打印纸质材料')
        for field,text in [('needs_color','否'),('wechat_required','是'),('wechat_workflow','微信小程序直接打印')]:e.change_condition(field,text)
        v=e.view()
        assert v['active'] and v['confirmed']['category']=='printer'
        assert v['confirmed']['needs_color'] is False and v['confirmed']['wechat_required'] is True
        # Read confirmed budget from upstream authority, not a model.
        m=re.fullmatch(r'不超过(\d+)元',event['draft']['confirmed_context']['budget'])
        assert m
        confirmed={k:v['confirmed'][k] for k in ('category','needs_color','wechat_required','wechat_workflow')}
        assert confirmed['wechat_workflow']=='miniprogram'
        payload={'binding':v['binding'],'confirmed':confirmed,'budget':int(m.group(1)),'topics':['printer_discovery','model_specs','independent_comparison','consumables_cost','item_detail','price_hint']}
        # Input is only fixed synthetic structured facts. No raw intent conversation.
        p=subprocess.run([sys.executable,'-B','-X','utf8',str(HERE/'intent_research_consumer.py')],input=json.dumps(payload),cwd=ROOT,capture_output=True,text=True,encoding='utf8',timeout=30,check=True)
        out=json.loads(p.stdout);assert out['binding']==v['binding'] and not out['purchase_allowed'] and not out['payment_handoff_allowed']
        assert len(out['research_candidates'])==2
        assert all(set(x['required_met'])=={'monochrome_print','wechat_miniprogram'} and not x['required_failed'] and not x['required_unknown'] for x in out['research_candidates'])
        assert e.view()['binding']==v['binding']
        # R8 accepts synthetic evidence only, not a real commercial listing or payment authority.
        result={'binding':v['binding'],'research_id':v['research_id'],'result_id':'fixture-research-result-v1','synthetic_research':'本地合成需求对厂商公开资料的候选研究，非实际销售SKU或报价','candidate_refs':['fixture:'+x['model_id'] for x in out['research_candidates']]}
        receipt=e.receive_result(result)
        assert e.receive_result(result)==receipt
        assert deny(lambda:e.receive_result({**result,'synthetic_research':'tampered'}))
        s.withdraw()
        assert not e.view()['active'] and deny(lambda:e.receive(event)) and deny(lambda:e.receive_result(result))
        return {'status':'LOCAL_SYNTHETIC_CONSUMER_PASS','authority':'existing R8 SQLite Authority/Consumer','before_selection_denied':True,'wrong_scope_denied':True,'duplicate_receipt_idempotent':True,'conflict_denied':True,'withdrawal_and_late_result_denied':True,'confirmed_features':{k:True for k in out['research_candidates'][0]['required_met']},'budget_max_cny':payload['budget'],'research_candidates':out['research_candidates'],'routes':out['plan']['routes'],'verified_quotes':0,'new_api_calls':0,'new_model_calls':0,'payment_handoff_allowed':False,'formal_acceptance':False,'production_enabled':False}
if __name__=='__main__':print(json.dumps(run(),ensure_ascii=True))
