import json
from joint_live_candidate import plan,summarize,exact_candidate,RUN,SLOT
from multi_source_candidate import normalized
AT='2026-12-14T00:00:00+00:00'
def row(source='haojingke',sample='hp',ident='123456789',title='惠普 M232dw 激光打印机',platform='pdd'):
    endpoint='pdd/goodslist' if source=='haojingke' else 'cps_smart_search'
    data={'goods_id':ident,'goods_name':title,'price':699} if source=='haojingke' else {'item_id':ident,'title':title,'platform':platform,'price_final':699}
    return {'source':source,'sample':sample,'endpoint':endpoint,'observed_at':AT,'ref':'synthetic:'+source,'row':data}
def test_plan():
    p=plan()
    assert len(p)==4 and {x['source'] for x in p}=={'haojingke','yuantoutao'}
    assert {x['sample'] for x in p}=={'brother','hp'}
def test_same_platform_candidate_not_quote():
    d=summarize({'rows':[row(),row('yuantoutao')]})
    assert d['pair_counts']=={'same_item_candidate_only':1}
    assert d['verified_sale_sku_count']==0 and d['purchase_allowed'] is False
    assert d['quote']['within_budget'] is None
def test_different_platform_collision():
    assert summarize({'rows':[row(),row('yuantoutao',platform='tb')]})['pair_counts']=={'different_platform':1}
def test_different_model_or_brand():
    for title in ('惠普 M232dwXL 打印机','兄弟 M232dw 打印机','惠普 M232dw 适用硒鼓','惠普 M232dw 打印机 套餐'):
        r=row(title=title)
        n=normalized(r['source'],r['row'],AT,r['ref'],endpoint=r['endpoint'])
        assert not exact_candidate('hp',r['row'],n)
def test_scope_rejection():
    d=summarize({'rows':[row(source='onebound')]})
    assert d['rejected']['normalization_rejected']==1
def test_missing_identifier_not_same():
    d=summarize({'rows':[row(),row('yuantoutao',ident='unknown')]})
    assert d['pair_counts']=={'unresolved_item_identity':1}
def test_reservation_and_receipt():
    d=json.loads(RUN.read_text(encoding='utf8'));s=json.loads(SLOT.read_text(encoding='utf8'))
    assert s['plan']==plan() and s['max_business_attempts']==4 and s['no_retry']
    assert sum(x['business_attempted'] for x in d['calls'])==4
    assert all(x['http']==200 and x['status']=='candidate_rows' for x in d['calls'])
    assert sum(x['normalized'] for x in d['summaries'])==33
    assert d['pair_counts']['same_item_candidate_only']==2
    assert not d['raw_retained'] and not d['production_enabled'] and not d['formal_acceptance']
    assert d['verified_sale_sku_count']==0 and not d['purchase_allowed']
