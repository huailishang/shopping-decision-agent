"""Continue the hash-verified archived synthetic native reply into a search plan.
No new provider calls, no real products, no raw reply persisted or rebound.
Run archive extraction in WSL, existing business code in Windows Conda.
"""
import hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'SHOPPING-DYNAMIC-E2E-20261209'
sys.path.insert(0,str(OLD))

def replay(d):
    from model_session import ModelUnified
    from model_proposal import validate,request
    from native_business_provider import normalize_json_reply,schema_error_code
    from search_binding import prepare,is_current,request_body
    from dynamic_discovery import inspect
    from datetime import datetime,timezone
    from copy import deepcopy
    req,reply=d['request'],d['reply']
    h=lambda t:hashlib.sha256(t.encode('utf8')).hexdigest()
    assert h(reply)==d['response_sha256']
    assert h(json.dumps(req,ensure_ascii=False,sort_keys=True,separators=(',',':')))==d['request_digest']
    u=ModelUnified();u.task=req['task_id'];u.query_mode='category_discovery'
    assert request(u,req['text'])==req
    parsed,mode=normalize_json_reply(reply)
    try:p=validate(req,parsed)
    except (ValueError,TypeError,KeyError) as exc:
        raise AssertionError(schema_error_code(exc)) from None
    fields={x['field']:x for x in p['candidates']}
    assert fields['category']['value']=='printer'
    assert fields['budget_max_cny']['value']==1000 and fields['budget_max_cny']['strength']=='hard'
    assert [x['value'] for x in p['next']['options']]==[True,False]
    assert len(p['next']['unresolved_options'])==1
    assert u.offer(req,parsed,source='native_dsh_replay')=='pending_confirmation'
    assert not u.s.view()['confirmed'] and prepare(u) is None
    u.submit('确认这些需求')
    assert u.s.view()['confirmed']['budget_max_cny']==1000
    q=u.suggestion();assert q['source']=='model_replay_validated' and q['dimension']=='needs_color'
    opt=next(x for x in q['options'] if x.get('value') is False)
    assert u.choose(q,opt['id'])=='accepted'
    assert u.choose(q,opt['id'])=='rejected_stale_or_wrong_task'
    trace=['archived_model_validated','synthetic_confirmation','archived_dynamic_color_option']
    for _ in range(8):
        q=u.suggestion()
        if q['action']=='research':break
        assert q['action']=='ask', (q['action'],q.get('reason'))
        ans={'device_deployment_region':'河南','monthly_pages_range':'每月20页','budget_max_cny':'1000元'}
        assert q['dimension'] in ans,q['dimension']
        assert u.submit(ans[q['dimension']])=='accepted',q['dimension']
        trace.append('local_synthetic_answer:'+q['dimension'])
    else:raise AssertionError('research_not_reached')
    assert u.research(q) is not None
    e=prepare(u)
    assert e and is_current(u,e)
    assert e['task_id']==req['task_id'] and e['confirmed']['budget_max_cny']==1000
    assert e['confirmed']['needs_color'] is False and e['confirmed']['monthly_pages_range']==[20,20]
    body=request_body(u,e)
    assert body['product_query']==e['query'] and e['pending_confirmation_count']==0
    trace+=['research','search_envelope']
    payload={'error_code':0,'data':{'rows':[
        {'title':'合成测试 HL-L1238W 打印机','mall_name':'京东','mall_id':183,'direct_link':'https://item.jd.com/123456789012.html'},
        {'title':'合成测试打印机硒鼓','mall_name':'京东','mall_id':183,'direct_link':'https://item.jd.com/123456789013.html'}]}}
    scan=inspect(u,e,payload,captured_at=datetime.now(timezone.utc).isoformat(),transient=True)
    leads=scan.pop('transient_leads',[])
    assert scan['returned_count']==scan['inspected_count']==2
    assert len(leads)==1 and not leads[0]['recommendation_allowed']
    assert not scan['recommendation_allowed'] and not scan['quote_verified']
    trace.append('synthetic_search_response_scanned')
    # Mutated and withdrawn query may never proceed.
    bad=deepcopy(e);bad['query']='手机'
    assert not is_current(u,bad)
    u.submit('结束');assert not is_current(u,e) and prepare(u) is None
    trace.append('withdrawal_invalidated')
    # Count-only summary; no raw reply or synthetic listing persisted.
    return {'status':'PASS','source':'hash_verified_historical_native_reply','archive_sha256':d['archive_sha256'],
        'request_digest':d['request_digest'],'response_sha256':d['response_sha256'],
        'normalization':mode,'archived_model_turns':1,'new_model_calls':0,'new_search_calls':0,
        'trace':trace,'confirmed_fields':sorted(e['confirmed']),
        'budget':e['confirmed']['budget_max_cny'],'research_basis_count':len(e['basis_ids']),
        'query_prepared':True,'query':e['query'],'synthetic_scan_counts':scan['reason_counts'],
        'historical_search_not_rebound':True,'recommendation_allowed':False,'formal_acceptance':False}
if __name__=='__main__':
    print(json.dumps(replay(json.loads(sys.stdin.buffer.read().decode('utf8'))),ensure_ascii=True))
