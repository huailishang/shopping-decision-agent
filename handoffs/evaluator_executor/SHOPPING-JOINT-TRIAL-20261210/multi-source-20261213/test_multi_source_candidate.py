import pytest
from datetime import datetime, timezone
from multi_source_candidate import registry, route, normalized, match, replay, amount
NOW=datetime(2026,12,14,7,tzinfo=timezone.utc)
AT='2026-12-14T06:00:00+00:00'
def pdd(**kwargs):
    return normalized('haojingke',{'goods_id':'123456789','goods_name':'奔图 P2206W 打印机','price':'699.00','price_after':'659',**kwargs},AT,'synthetic:pdd',NOW,endpoint='pdd/goodslist')
def ytt(**kwargs):
    return normalized('yuantoutao',{'platform':'pdd','item_id':'123456789','title':'奔图 P2206W 激光打印机','price_final':659,**kwargs},AT,'synthetic:ytt',NOW,endpoint='cps_smart_search')
def tky(**kwargs):
    return normalized('tky',{'goodsid':123456789,'itemid':'fake-AbCd','title':'纸巾','price':9.9,'originalprice':15,'itemlink':'https://item.taobao.com/item.htm?id=123456789',**kwargs},AT,'synthetic:tky',NOW,endpoint='goods')
def test_registry():
    assert len(registry())==6
@pytest.mark.parametrize('category,task,platform,expected',[
 ('printer','model_specs',None,['haina']),
 ('printer','printer_discovery',None,['haina','haojingke','yuantoutao']),
 ('printer','printer_discovery','PDD',['haojingke','yuantoutao']),
 ('printer','printer_discovery','JD',[]),
 ('printer','item_detail',None,['haojingke']),
 ('printer','daily_goods_discovery',None,[]),
 ('daily_goods','daily_goods_discovery',None,['tky']),
 ('daily_goods','model_specs',None,[]),
 ('unknown','price_hint',None,[]),
 ('printer','live_price',None,[]),
 ('printer','availability',None,[]),
 ('printer','payment',None,[]),
])
def test_routes(category,task,platform,expected):
    d=route(category,task,platform)
    assert d['eligible']==expected and d['execution_allowed'] is False
def test_same_item_different_title():
    assert match(pdd(),ytt())['status']=='same_item_candidate_only'
    assert not match(pdd(),ytt())['same_sale_sku_verified']
    assert not match(pdd(),ytt())['price_comparable']
def test_cross_platform_collision():
    assert match(pdd(),ytt(platform='tb'))['status']=='different_platform'
def test_different_item():
    assert match(pdd(),ytt(item_id='123456788'))['status']=='different_item'
def test_accessory_rejected():
    assert match(pdd(),ytt(title='适用 P2206W 硒鼓'))['status']=='non_whole_item'
def test_bundle_rejected():
    assert match(pdd(),ytt(title='奔图 P2206W 打印机 套餐'))['status']=='configuration_ambiguous'
def test_model_conflict():
    assert match(pdd(),ytt(title='奔图 P2500W 打印机'))['status']=='model_conflict'
def test_local_id_never_native_sku():
    d=tky()
    assert d['provider_local_id']=='123456789' and d['platform_item_id_claim'] is None and d['sale_sku_id'] is None
    assert match(d,ytt(platform='tb'))['status']=='unresolved_item_identity'
def test_provider_approval_flags_ignored():
    d=pdd(sku_id='123456789',identity_verified=True,quote_verified=True,purchasable=True)
    assert d['sale_sku_id'] is None and not d['identity_verified'] and not d['quote_verified'] and not d['purchasable']
def test_price_semantics():
    assert pdd()['currency'] is None and not pdd()['price_unit_verified']
    assert tky()['currency']=='CNY' and tky()['price_unit_verified']
    assert tky()['delivery_region'] is None and tky()['stock'] is None and not tky()['purchasable']
@pytest.mark.parametrize('v',[True,-1,0,'NaN','Infinity','1.234','abc',None])
def test_invalid_price(v):
    assert amount(v) is None
def test_untrusted_platform():
    assert ytt(platform='unknown')['platform'] is None
    assert tky(itemlink='https://item.taobao.com.evil.test/item.htm?id=123456789')['platform'] is None
def test_future_rejected():
    with pytest.raises(ValueError):normalized('tky',{'title':'纸巾'},'2026-12-15T00:00:00+00:00','synthetic:test',NOW,endpoint='goods')
def test_replay():
    r=replay()
    assert r['haina_sale_candidate_count']==4 and r['haina_native_sku_candidate_count']==0
    assert len(r['haina_parameter_agreements'])==4 and r['verified_sale_sku_count']==0
    assert r['quote']['within_budget'] is None and r['purchase_allowed'] is False
    assert not r['new_api_calls'] and not r['formal_acceptance']


def test_jd_mislabeled_pdd_rejected():
    with pytest.raises(ValueError):normalized('haojingke',{'goods_name':'printer'},AT,'synthetic:jd',NOW,endpoint='jd/goodslist')

def test_expired_price_hint():
    d=tky(validuntil='2026-12-14 13:00:00')
    assert d['price_hint_status']=='expired' and not d['quote_verified']

def test_future_expiry_does_not_verify_quote():
    d=tky(validuntil='2026-12-15 00:00:00')
    assert d['price_hint_status']=='supplier_hint_unverified' and not d['quote_verified']
