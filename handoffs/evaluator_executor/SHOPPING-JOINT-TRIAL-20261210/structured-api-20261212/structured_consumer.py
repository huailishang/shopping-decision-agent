"""Targeted successor: normalize provider claims without promoting them."""
import re,sys,json,hashlib
from collections import Counter
from urllib.parse import urlsplit
from structured_trial import (HERE,ROOT,QUERY,TOOLS,now,digest,write_new,read,decision,
    load_key,req,parse_json_or_sse,parse_content,structure,model_clues,
    _entity_bucket,_parse_parameter_entity,_parse_sku_entity,price_band)
from shopping_decision.retail import allowed_product_url
TARGET='P2206W'
VARIANT=re.compile(r'青春版|youth|青春|套装|套餐|翻新|二手|官翻|拆机|多型号|多规格',re.I)
def strings(x,depth=0):
    if depth>4:return ''
    if isinstance(x,str):return x[:500]
    if isinstance(x,dict):return ' '.join(strings(v,depth+1) for v in list(x.values())[:30])
    if isinstance(x,list):return ' '.join(strings(v,depth+1) for v in x[:30])
    return ''
def brand(text):
    return bool(re.search(r'奔图|(?<![a-z])pantum(?![a-z])',text,re.I))
def exact(text):
    return model_clues(text)==[TARGET]
def normalize_parameter(name,value,description):
    if not isinstance(name,str) or not isinstance(value,str):return {}
    k=re.sub(r'\s+','',name).lower()
    v=re.sub(r'\s+','',value).lower()
    # Only explicit known, closed vocab values; no free-text or provider prose retained.
    out={}
    if k in ('打印类型','打印方式','打印技术','打印色彩','打印颜色','色彩类型','产品类型','打印机类型','打印机功能','功能类型','打印功能'):
        if ('黑白' in v or 'monochrome' in v) and '彩色' not in v:out.update(monochrome_print=True,color_print=False)
        if '彩色' in v and '黑白' not in v:out['color_print']=True
    if '双面' in k:
        if '手动' in v or v in ('不支持','否','无','manual'):out['auto_duplex']=False
        elif '自动' in v and '手动' not in v:out['auto_duplex']=True
    if any(x in k for x in ('连接','接口','网络','无线','wi-fi','wifi')):
        if v in ('不支持','否','无') and ('无线' in k or 'wifi' in k or 'wi-fi' in k):out['wireless']=False
        elif any(x in v for x in ('wifi','wi-fi','无线')) and not any(x in v for x in ('不支持','无无线')):out['wireless']=True
    if k in ('功能','功能类型','产品功能','扫描功能','打印机功能','多功能'):
        if v in ('单功能','仅打印','打印','不支持','无') and k!='扫描功能':out['scan']=False
        if '扫描' in v and '不支持' not in v:out['scan']=True
        if k=='扫描功能' and v in ('不支持','无','否'):out['scan']=False
    if ('微信' in k or '小程序' in k) and v in ('支持','是','有'):out['wechat_miniprogram']=True
    return out
def native_id_hash(url):
    if isinstance(url,str) and allowed_product_url(url):
        return digest(urlsplit(url).path.encode('utf8'))
    return None
def summarize(tool,payload,at):
    if not isinstance(payload,dict) or type(payload.get('error_code')) is not int or payload['error_code']!=0:
        return {'status':'business_error','business_code':payload.get('error_code') if isinstance(payload,dict) and type(payload.get('error_code')) is int else None}
    rows=payload.get('data')
    if not isinstance(rows,list) or len(rows)>5:return {'status':'invalid_shape'}
    out={'status':'candidate_only','business_code':0,'rows':len(rows),'matched_entities':0,'rejection_counts':{},'entity_model_diagnostics':[],'parameter_count':0,'normalized_parameter_claims':{},'parameter_conflicts':[],'sale_leads':[]}
    reject=Counter();claims={}
    for i,row in enumerate(rows,1):
        if not isinstance(row,dict):reject['invalid_entity']+=1;continue
        name=row.get('entity_name')
        if not isinstance(name,str) or len(name)>500:reject['invalid_name']+=1;continue
        tokens=model_clues(name)
        matched_brand=brand(name+' '+strings(row.get('brand')))
        variant=bool(VARIANT.search(name))
        out['entity_model_diagnostics'].append({'entity_index':i,'target_model_present':TARGET in tokens,'model_token_count':len(tokens),'brand_match':matched_brand,'variant_hint':variant})
        if not matched_brand or not exact(name) or variant:reject['ambiguous_entity_or_variant']+=1;continue
        out['matched_entities']+=1
        b=_entity_bucket({},QUERY,name,at)
        if tool==TOOLS[1]:
            reject['parameter_parser_rejected']+=_parse_parameter_entity(b,row,at)
            out['parameter_count']+=len(b['parameters'])
            for param in b['parameters']:
                for k,v in normalize_parameter(param['name'],param['value'],param['description']).items():
                    claims.setdefault(k,set()).add(v)
        elif tool==TOOLS[2]:
            # Reuse old structural validation/price parser; repair model evidence
            # at the candidate seam without mutating the frozen importer.
            reject['sku_parser_rejected']+=_parse_sku_entity(b,row,QUERY,1,i,at)
            skus=(row.get('sku_result') or {}).get('sku_list') if isinstance(row.get('sku_result'),dict) else None
            if not isinstance(skus,list) or len(skus)>20:continue
            raw_products=[]
            for s in skus:
                if not isinstance(s,dict):continue
                products=s.get('sku_products')
                if not isinstance(products,list) or len(products)>20:continue
                for product in products:
                    if isinstance(product,dict):raw_products.append(product)
            if len(raw_products)!=len(b['sale_leads']):
                reject['sku_alignment_failed']+=1;continue
            for raw,lead in zip(raw_products,b['sale_leads']):
                title=lead.get('title') or ''
                axes=strings(lead['sku_axes_hint'])
                prop=lead['sku_prop_hint'] or ''
                specs=strings(raw.get('union_spec') or raw.get('spec_detail'))
                identity_text=' '.join((title,axes,prop))
                title_tokens=model_clues(title)
                selected_tokens=model_clues(axes+' '+prop)
                model_ok=exact(title) and brand(title) and (not selected_tokens or selected_tokens==[TARGET])
                ambiguous=bool(VARIANT.search(identity_text)) or lead['bundle_or_variant_ambiguous_hint']
                host=lead['product_kind_status']=='printer_host_candidate'
                eligible=model_ok and not ambiguous and not lead['used_or_refurbished_hint'] and host
                if not eligible:reject['sale_candidate_not_exact_whole_device']+=1
                p=lead['supplier_price_hint']
                band=price_band(p.lstrip('¥￥').strip()) if p else None
                native=native_id_hash(raw.get('url'))
                out['sale_leads'].append({'model_tokens':title_tokens,'spec_tokens':selected_tokens,
                    'identity_status':'exact_model_candidate_only' if model_ok else 'model_or_brand_unresolved',
                    'kind':lead['product_kind_status'],'variant_ambiguous':ambiguous,'used_hint':lead['used_or_refurbished_hint'],
                    'axes_present':bool(lead['sku_axes_hint']),'sale_property_present':bool(prop),'spec_present':bool(specs),
                    'provider_id_present':bool(lead['supplier_product_id']),'native_platform_sku_hash':native,
                    'price_band':band if eligible else None,'any_price_field_present':bool(p),
                    'eligible_research_candidate':eligible,'platform_identity_verified':False,'quote_verified':False,
                    'stock_field_present':any(k in raw and raw[k] is not None for k in ('stock','stock_status','inventory','in_stock','availability')),
                    'promotion_field_present':any(k in raw and raw[k] is not None for k in ('coupon','promotion','promotion_info','promotional_info','discount')),
                    'shipping_field_present':any(k in raw and raw[k] is not None for k in ('shipping','shipping_fee','freight'))})
    out['rejection_counts']={k:v for k,v in reject.items() if v}
    out['normalized_parameter_claims']={k:next(iter(v)) for k,v in claims.items() if len(v)==1}
    out['parameter_conflicts']=sorted(k for k,v in claims.items() if len(v)>1)
    return out
def compose(calls):
    # Keep actual provider statements as an independent corroboration layer,
    # never pass off a provider field as an official manufacturer claim.
    d=decision(calls)
    cat=read(HERE.parent/'haina-manufacturer-research-candidate-20261212.json')
    official=next(x for x in cat['products'] if x['model_id']==TARGET)['facts']
    claims={k:v for c in calls for k,v in c.get('summary',{}).get('normalized_parameter_claims',{}).items()}
    conflict=[k for c in calls for k in c.get('summary',{}).get('parameter_conflicts',[])]
    d['provider_claims']=claims
    d['provider_agrees_with_manufacturer']=sorted(k for k,v in claims.items() if official.get(k,{}).get('value') is v)
    d['provider_conflicts_with_manufacturer']=sorted(set(conflict+[k for k,v in claims.items() if type(official.get(k,{}).get('value')) is bool and official[k]['value'] is not v]))
    d['provider_only_unverified_claims']=sorted(k for k in claims if official.get(k,{}).get('value') is None)
    leads=[l for c in calls for l in c.get('summary',{}).get('sale_leads',[])]
    d['eligible_research_sale_candidates']=sum(bool(l['eligible_research_candidate']) for l in leads)
    d['native_sku_candidate_count']=sum(bool(l['native_platform_sku_hash']) for l in leads)
    d['sale_field_coverage']={k:sum(bool(l[k]) for l in leads) for k in ('axes_present','sale_property_present','spec_present','any_price_field_present','stock_field_present','promotion_field_present','shipping_field_present')}
    d['price_hint_source']='current_mcp_candidate' if any(l['price_band'] for l in leads) else 'historical_discount_model_clue_only'
    if d['provider_conflicts_with_manufacturer']:
        d['decision']='暂不推荐购买：商品参数来源冲突，销售SKU与完整报价仍需核实'
    return d
def live():
    scope=HERE/'OWNER_CONTINUATION.md'
    if digest(scope.read_bytes())!='e0208094e1a9fbedc3573e423c56f9603576dadc3f67f116426dcb5d4df151da':raise PermissionError('scope_changed')
    slot=HERE/'reservation-continuation.json';out=HERE/'live-continuation.json'
    if slot.exists() or out.exists() or not (HERE/'reservation.json').exists():raise PermissionError('reservation_state_invalid')
    key=load_key()
    write_new(slot,{'at':now(),'scope_sha256':digest(scope.read_bytes()),'previous_reservation_sha256':digest((HERE/'reservation.json').read_bytes()),'tools':TOOLS[1:],'max_business_requests':2,'max_transport_requests':4,'retries':0,'quota_basis':'owner_confirmed_not_current_meter'})
    result={'at':now(),'calls':[],'business_attempts':0,'transport_attempts':0,'raw_retained':False,'browser_calls':0,'transactions':0,'formal_acceptance':False}
    try:
        result['transport_attempts']+=1
        init=req(key,{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-06-18','capabilities':{},'clientInfo':{'name':'shopping-structured-consumer','version':'0.2'}}})
        result['init_http']=init['http']
        if init['http']!=200 or not isinstance(parse_json_or_sse(init['raw']).get('result'),dict):return result
        result['transport_attempts']+=1
        note=req(key,{'jsonrpc':'2.0','method':'notifications/initialized'},init['session'])
        result['notification_http']=note['http']
        if note['http'] not in (200,202,204):return result
        for i,tool in enumerate(TOOLS[1:],3):
            result['business_attempts']+=1;result['transport_attempts']+=1
            at=now()
            r=req(key,{'jsonrpc':'2.0','id':i,'method':'tools/call','params':{'name':tool,'arguments':{'query':QUERY}}},init['session'])
            entry={'tool':tool,'at':at,'http':r['http'],'response_bytes':len(r['raw']),'response_sha256':digest(r['raw'])}
            result['calls'].append(entry)
            if r['http']!=200 or len(r['raw'])>400000:break
            rpc=parse_json_or_sse(r['raw'])
            if 'error' in rpc or (rpc.get('result') or {}).get('isError'):break
            p=parse_content(rpc)
            entry['field_paths']=[x['path'] for x in structure(p)]
            entry['summary']=summarize(tool,p,at)
            if entry['summary']['status']!='candidate_only':break
        result['decision']=compose(result['calls'])
        return result
    except Exception as e:
        result['error_type']=type(e).__name__;return result
    finally:write_new(out,result)
if __name__=='__main__':
    if sys.argv[1:]==['--live']:res=live()
    else:res=compose(read(HERE/'live-continuation.json')['calls'])
    print(json.dumps(res,ensure_ascii=True,allow_nan=False))
