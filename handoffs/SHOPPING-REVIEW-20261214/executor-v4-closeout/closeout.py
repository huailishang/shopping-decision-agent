"""Read-only closeout for remaining D/E/F; no production registration or external send."""
from pathlib import Path
from datetime import timedelta
import hashlib,json,sys,os
from unittest.mock import patch
root=Path.cwd()
base=Path(__file__).resolve().parent
old=base.parent/'executor-v4'
multi=root/'handoffs/evaluator_executor/SHOPPING-JOINT-TRIAL-20261210/multi-source-20261213'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text('utf-8-sig'))
candidate=read(old/'CANDIDATE.json')
assert sha(old/'CANDIDATE.json')=='81d8f9a595d343468ebefd0659e6697f0600c220b369bee854c333ac34c1f2d0'
assert all(sha(old/n)==v for n,v in candidate['files'].items())
lock=base.parent/'review-v3/FREEZE.json'
assert sha(lock)==candidate['review_freeze_sha256']
# Validate only the already frozen shopping inputs, not re-run already passed suites.
f=read(lock)
assert all(sha(root/n)==v for n,v in f['files'].items() if not n.startswith('../'))
sys.path[:0]=[str(root),str(multi),str(root/'tests')]
with patch('socket.socket',side_effect=AssertionError('network prohibited')),patch('subprocess.Popen',side_effect=AssertionError('child process prohibited')):
    from independent_product_research import replay
    from multi_source_candidate import replay as haina_replay, normalized
    from shopping_decision.retail import assess_quote
    from test_p0_2_conditions_retail import synthetic_quote,NOW
    # Existing replay functions; read retained derivatives only. Do not infer raw rows.
    a=replay()
    h=haina_replay()
    p=multi/'independent-live-receipt-20261214.json'
    d=read(p)
    assert d['received_rows']==sum(x['rows'] for x in d['calls'])==13
    rows=d['research']['candidates']
    assert len(rows)==d['research']['output_count']==5
    assert len({x['source_ref'] for x in rows})==5
    assert d['raw_retained'] is False
    assert d['catalog_sha256']==sha(multi/'manufacturer_candidate_20261214.json')
    summaries=[]
    for x in rows:
        assert x['purchase_allowed'] is False
        gate=assess_quote(None,model_id=x['model_candidate'],delivery_region=None,budget_scope='unknown',budget_max_cny=1000,now=NOW)
        assert gate==x['quote'] and gate['within_budget'] is None
        summaries.append({'source_ref':x['source_ref'],'source':x['source'],'platform':x['platform'],'model':x['model_candidate'],'historical_required_met':x['required_met'],'historical_required_failed':x['required_failed'],'historical_required_unknown':x['required_unknown'],'current_quote':gate,'decision':'defer_purchase'})
    assert a['real_search_rows']==33 and a['candidate_rows_kept']==7 and not a['real_row_research_replay_available']
    assert a['verified_quote_count']==h['verified_sale_sku_count']==0
    negatives={}
    q=synthetic_quote()
    kwargs={'model_id':q['model_id'],'delivery_region':q['delivery_region'],'budget_scope':'device_delivered','budget_max_cny':1000}
    for name,delta,at in [
        ('expired_at_boundary',{},NOW+timedelta(minutes=10)),
        ('wrong_region',{'delivery_region':'其他合成省市区'},NOW),
        ('accessory',{'kind':'toner'},NOW),
        ('missing_stock',{'stock':None},NOW),
        ('conflicting_model',{'selected_model_id':'another-model'},NOW),
        ('missing_shipping',{'shipping_minor':None},NOW)]:
        z=assess_quote({**q,**delta},**kwargs,now=at)
        assert z['status']=='unverified_quote_rejected' and z['within_budget'] is None
        negatives[name]=z
    # Verify two historical datasets without reconstructing lost payloads.
    result={'pid':os.getpid(),'candidate_sha256':sha(old/'CANDIDATE.json'),'candidate_files_verified':len(candidate['files']),
            'historical_batch_33':a,'historical_batch_13':{'sha256':sha(p),'observed_rows':13,'derived_rows':summaries,'raw_retained':False,'raw_replay':'NOT_POSSIBLE'},'historical_haina':h,
            'synthetic_quote_negative_checks':negatives,'actual_new_model_calls':0,'actual_new_api_calls':0,'actual_transactions':0,'actual_quota_claims':0,'verified_live_quote_count':0,'production_loaded':False}
print(json.dumps(result,ensure_ascii=False,indent=2))
