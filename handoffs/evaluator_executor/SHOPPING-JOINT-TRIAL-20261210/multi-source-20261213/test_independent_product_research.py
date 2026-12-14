import pytest
from datetime import date,datetime,timezone
from independent_product_research import gtin,relation,research_input,independent_research,replay
AT='2026-12-14T00:00:00+00:00'
NOW=datetime(2026,12,14,6,tzinfo=timezone.utc)
REQ={'monochrome_print':True,'wechat_miniprogram':True}
def item(**kw):
    return {'brand':'HP','model':'M232dw','mpn':'9YF97A','base_mpn':'9YF97A','family':'M232','kind':'printer_candidate',
            'gtin':'4006381333931','color':'white','market':'CN','package':'bare','condition':'new',
            'included_consumables':'starter','warranty':'standard','facts':{'monochrome_print':True,'wireless':True},**kw}
def rel(a,b,**kw):
    r=relation(a,b,**kw)
    assert not r['merge_allowed'] and not r['same_sale_sku_verified'] and not r['price_comparable'] and not r['purchase_allowed']
    return r
@pytest.mark.parametrize('v,valid',[('4006381333931',True),('04006381333931',True),('4006381333932',False),('00000000',False),(4006381333931,False),('bad',False)])
def test_gtin(v,valid):assert bool(gtin(v))==valid
def test_gtin_canonical():assert gtin('4006381333931')==gtin('04006381333931')
def test_exact_synthetic_alias():
    assert rel(item(),item(model='M232-other-name'),mode='synthetic_test')['relation']=='exact_trade_item'
def test_no_real_self_certification():
    assert rel(item(identity_verified=True),item(identity_verified=True))['relation']=='related_variant'
def test_identical_id_inconsistent_color():
    assert rel(item(),item(color='black'),mode='synthetic_test')['relation']=='unknown_or_conflict'
def test_identical_id_inconsistent_mpn():
    assert rel(item(),item(mpn='OTHER'),mode='synthetic_test')['relation']=='unknown_or_conflict'
def test_same_mpn_conflicting_gtin():
    assert rel(item(),item(gtin='4006381333948'),mode='synthetic_test')['relation']=='unknown_or_conflict'
def test_bundle_separate():
    assert rel(item(gtin=None),item(gtin=None,mpn='9YF97A-BN',package='extended_warranty',warranty='3_year'),mode='synthetic_test')['relation']=='same_base_product_different_offer'
def test_family_variant():
    assert rel(item(gtin=None),item(gtin=None,mpn='different',base_mpn='different',model='M232dwc',color='black'),mode='synthetic_test')['relation']=='related_variant'
def test_equivalent_only_scoped():
    a=item(gtin=None,mpn=None,base_mpn=None)
    b=item(gtin=None,mpn=None,base_mpn=None,model='M232other')
    r=rel(a,b,mode='synthetic_test',required_features=['monochrome_print','wireless'])
    assert r['relation']=='functional_equivalent' and len(r['matched_features'])==2
    assert rel(a,b,required_features=['wireless'])['relation']=='related_variant'
def test_missing_feature_not_equivalent():
    assert rel(item(gtin=None,mpn=None),item(gtin=None,mpn=None),mode='synthetic_test',required_features=['wechat_miniprogram'])['relation']!='functional_equivalent'
def test_different_feature():
    a=item(gtin=None,mpn=None,base_mpn=None)
    b=item(gtin=None,mpn=None,base_mpn=None,facts={'wireless':False})
    assert rel(a,b,mode='synthetic_test',required_features=['wireless'])['different_features']==['wireless']
def test_accessory_not_matched():assert rel(item(),item(kind='accessory'))['reasons']==['accessory_not_device']
def test_wrong_brand():assert rel(item(),item(brand='Brother'))['relation']=='unknown_or_conflict'
def test_ambiguous_variant():assert rel(item(),item(variant_ambiguous=True))['relation']=='unknown_or_conflict'
def test_invalid_gtin_not_match():assert rel(item(gtin='bad'),item(gtin='bad'))['reasons']==['invalid_gtin']
def test_real_mode_rejected():
    with pytest.raises(ValueError):relation(item(),item(),mode='real_verified')
def lead(ref,title,source='haojingke',platform='pdd'):
    row={'goods_name':title,'goods_id':'123456789','price':'599'} if source=='haojingke' else {'title':title,'item_id':'123456789','platform':platform,'price_final':'599'}
    return research_input(source,row,AT,ref,endpoint='pdd/goodslist' if source=='haojingke' else 'cps_smart_search',now=NOW)
def test_independent_rows_never_removed():
    rows=[lead('a','兄弟 HL-L1238W 打印机'),lead('b','兄弟 HL-L1238W 激光打印机','yuantoutao','tb'),lead('c','惠普 M232dw 打印机')]
    d=independent_research(rows,required=REQ,today=date(2026,12,14))
    assert d['output_count']==3 and not d['dedup_required'] and d['relations_optional']
    assert [x['source_ref'] for x in d['candidates']]==['a','b','c']
    assert all(not x['purchase_allowed'] and x['quote']['within_budget'] is None for x in d['candidates'])
    assert d['candidates'][0]['catalog_match_candidate'] and d['candidates'][0]['catalog_stale']
    assert d['candidates'][0]['required_met']==[] and len(d['candidates'][0]['required_unknown'])==2
    assert not d['candidates'][2]['catalog_match_candidate']
def test_brand_claim_conflict():
    a=lead('a','惠普 HL-L1238W 打印机')
    d=independent_research([a],required=REQ,today=date(2026,12,14))
    assert not d['candidates'][0]['catalog_match_candidate']
def test_accessory_remains_auditable():
    d=independent_research([lead('a','适用兄弟 HL-L1238W 硒鼓')],required=REQ,today=date(2026,12,14))
    assert d['output_count']==1 and d['candidates'][0]['state']=='excluded_accessory'
def test_duplicate_ref_rejected():
    a=lead('a','兄弟 HL-L1238W 打印机')
    with pytest.raises(ValueError):independent_research([a,a],required=REQ)
def test_replay_no_fabricated_rows():
    d=replay()
    assert d['real_search_rows']==33 and d['candidate_rows_kept']==7 and d['optional_same_platform_pair_count']==2
    assert not d['dedup_performed'] and not d['real_row_research_replay_available']
    assert d['catalog_age_days']==40 and d['missing_catalog_models']==['M232DW']
    assert not d['purchase_allowed'] and d['verified_quote_count']==0 and d['new_api_calls']==0
