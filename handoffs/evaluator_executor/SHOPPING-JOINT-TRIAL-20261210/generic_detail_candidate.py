"""Candidate parser for the existing normal-Chrome detail observation.
No browser navigation, no automatic purchase or identity/quote approval.
Use only a live caller's transient visible page fields after host authorization;
synthetic tests are not retail observations.
"""
from pathlib import Path
from urllib.parse import urlsplit
from datetime import datetime,timezone
import re,sys
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/'SHOPPING-DYNAMIC-E2E-20261209'),str(HERE.parents[2])]
from dynamic_discovery import model_clues,ACCESSORY,PRINTER
from shopping_decision.listing_identity import assess_listing_identity
from shopping_decision.retail import allowed_product_url,assess_quote
TOKEN=re.compile(r'[A-Z0-9][A-Z0-9-]{2,39}',re.I)
VARIANT=re.compile(r'青春版|学习版|家用版|(?:\bPLUS\b)|套装|套餐|二手|翻新|兼容|适用于',re.I)
def anchor(text,model):
    return bool(re.search(r'(?<![A-Za-z0-9_-])'+re.escape(model)+r'(?![A-Za-z0-9_-])',text,re.I))
def assess_visible_candidate(data,model,*,observed_at=None,demand=None):
    result={'status':'unverified_detail','model_candidate':model,'identity_verified':False,
            'quote_verified':False,'recommendation_allowed':False,'reasons':[]}
    if not isinstance(model,str) or not TOKEN.fullmatch(model) or not isinstance(data,dict):
        result['reasons']=['invalid_input'];return result
    if data.get('detail') is not True or not allowed_product_url(data.get('url')):
        result['reasons']=['not_native_numeric_detail_url'];return result
    if data.get('access_challenge') is not False:
        result['reasons']=['access_challenge_or_unknown'];return result
    def strings(key):
        v=data.get(key,[])
        return list(dict.fromkeys(v)) if isinstance(v,list) and len(v)<=12 and all(isinstance(x,str) and 0<len(x)<=500 for x in v) else []
    titles,configs=strings('names'),strings('configs')
    if len(titles)!=1 or not configs:
        result['reasons']=['title_or_selected_configuration_missing'];return result
    title=titles[0];config=' '.join(configs);doc=data.get('doc_title')
    if not isinstance(doc,str) or len(doc)>500 or not all(anchor(x,model) for x in (title,config,doc)):
        result['reasons']=['exact_model_missing_in_title_or_selected_config'];return result
    if not PRINTER.search(title) or ACCESSORY.search(title) or VARIANT.search(title+' '+config):
        result['reasons']=['accessory_or_variant_or_condition_ambiguous'];return result
    tokens=set(model_clues(title)+model_clues(config))
    # Extra tokens may denote another model or consumable; do not guess.
    if any(t.upper()!=model.upper() for t in tokens):
        result['reasons']=['multiple_model_tokens'];return result
    if not re.search(r'单机|标准版|标准配置|单位[：:]?台|1台|一台',config):
        result['reasons']=['single_unit_not_established'];return result
    if data.get('purchase_cta_visible') is not True:
        result['reasons']=['sale_button_missing'];return result
    # The selected model is an observation, not authoritative product identity.
    listing={'platform':'JD_UNION','platform_item_id':urlsplit(data['url']).path[1:-5],
             'displayed_title':title,'source_id':'transient_visible_page_candidate',
             'observed_at':observed_at or datetime.now(timezone.utc).isoformat(),
             'selected_model_id':model,'item_kind':'printer'}
    identity=assess_listing_identity(listing,expected_model_id=model,known_aliases={model:[model]})
    quote=assess_quote(None,model_id=model,delivery_region=(demand or {}).get('delivery_region'),
        budget_scope=(demand or {}).get('budget_scope','unknown'),budget_max_cny=(demand or {}).get('budget_max_cny'))
    result.update(status='visible_exact_model_candidate',reasons=identity['reasons'],
                  identity_status=identity['status'],quote_status=quote['status'])
    return result
