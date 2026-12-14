import json
from datetime import date
from independent_live_research import CAT, RUN, SLOT, scoped_plan, consume, REQ
from independent_product_research import independent_research, research_input
from shopping_decision.product_compare import load_official_catalog
AT='2026-12-14T00:00:00+00:00'
DAY=date(2026,12,14)
def row(sample='brother',ref='synthetic:1',title='兄弟 HL-L1238W 打印机'):
    return {'source':'haojingke','sample':sample,'endpoint':'pdd/goodslist','observed_at':AT,'ref':ref,'row':{'goods_id':'123456789','goods_name':title,'price':599}}
def call(sample='brother',code=200):
    return {'source':'haojingke','sample':sample,'endpoint':'pdd/goodslist','at':AT,'http':200,'business_code':code,'status':'candidate_rows'}
def test_plan_bounded():
    assert scoped_plan()==[{'source':'haojingke','sample':'brother'},{'source':'haojingke','sample':'hp'}]
def test_public_catalog():
    c=load_official_catalog(CAT)
    assert c['recorded_on']=='2026-12-14' and c['market_region']=='CN'
    assert {x['model_id'] for x in c['products']}=={'HL-L1238W','M232dw'}
    assert all(x['facts']['wechat_miniprogram']['value'] is True for x in c['products'])
    assert all('live_price_cny' not in x for x in c['products'])
def test_live_shaped_rows_independent():
    d=consume({'calls':[call(),call('hp')],'rows':[row(),row(ref='synthetic:2'),row('hp','synthetic:3','惠普 M232dw 打印机')]},today=DAY)
    assert d['research']['output_count']==3
    assert all(set(x['required_met'])==set(REQ) and not x['purchase_allowed'] and x['quote']['within_budget'] is None for x in d['research']['candidates'])
    assert not d['research']['dedup_required'] and not d['formal_acceptance']
def test_receipt_failure_rejects():
    d=consume({'calls':[call(code=1)],'rows':[row()]},today=DAY)
    assert d['rejected']['receipt_mismatch']==1 and d['research']['output_count']==0
def test_wrong_model_or_accessory_rejected():
    d=consume({'calls':[call()],'rows':[row(title='适用兄弟 HL-L1238W 硒鼓'),row(title='兄弟 HL-L1808W 打印机')]},today=DAY)
    assert d['rejected']['non_exact_or_non_whole']==2
def test_no_source_receipt_rejected():
    d=consume({'calls':[],'rows':[row()]},today=DAY)
    assert d['research']['output_count']==0
def test_stale_catalog_downgrades():
    d=consume({'calls':[call()],'rows':[row()]},today=date(2027,1,15))
    assert d['research']['candidates'][0]['required_met']==[]
    assert set(d['research']['candidates'][0]['required_unknown'])==set(REQ)
def test_real_receipt():
    d=json.loads(RUN.read_text(encoding='utf8'));s=json.loads(SLOT.read_text(encoding='utf8'))
    assert s['max_business_attempts']==2 and s['no_retry'] and s['plan']==scoped_plan()
    assert len(d['calls'])==2 and all(x['http']==200 and x['business_code']==200 for x in d['calls'])
    assert d['received_rows']==13 and d['research']['output_count']==5
    assert d['rejected']['non_exact_or_non_whole']==8
    assert all(set(x['required_met'])==set(REQ) and not x['purchase_allowed'] for x in d['research']['candidates'])
    assert d['verified_live_quote_count']==0 and not d['raw_retained'] and not d['formal_acceptance']
