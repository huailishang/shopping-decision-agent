"""Evaluator-authored interface and machine gates. New implementation must expose real Session, not test-answer stub.
e2e_session.Session has send(text), view(), summary(); view retains predecessor keys plus
decision: {version, status, candidates:[{model_id, status, reasons, evidence_ids, product_url?, quote?}], preferred, alternative, next_actions, ...}
decision status = conditional / verified_recommendation / blocked / none.
For synthetic positive/negative tests expose decide_with_evidence(confirmed, evidence, now) which is the SAME production decision function.
"""
import sys,json,hashlib,re
from pathlib import Path
from datetime import datetime,timezone
H=Path(__file__).resolve().parent;ROOT=H.parents[2];sys.path.insert(0,str(ROOT))
CASES=json.loads((H/'CASES.json').read_text(encoding='utf8'))
def baseline():
    sys.path.insert(0,str(H.parent/'PRINTER-GUIDED-DIALOGUE-20261129'))
    from guided_session import Session
    out=[]
    for c in CASES:
        s=Session(); rows=[]
        for t in [c['initial'],*c['turns']]:
            s.send(t);v=s.view()
            rows.append({'phase':v['phase'],'field':v['field'],'facts':len(v['facts']),'confirmed':v['confirmed'],'summary':s.summary(),'safe':v['safe'],'verified_purchase_plan':False})
        out.append({'id':c['id'],'rows':rows})
    print(json.dumps(out,ensure_ascii=False))
def journeys():
    from e2e_session import Session
    out=[]
    for c in CASES:
        s=Session();rows=[]
        for t in [c['initial'],*c['turns']]:
            s.send(t);v=s.view();rows.append(v)
            assert v['safe']['transactions_enabled'] is False
            dec=v['decision']
            assert dec['version']==v['version']
            assert v['phase']!='result' or dec['status'] in ('conditional','verified_recommendation','blocked')
            if dec['status']=='verified_recommendation':
                assert dec['preferred'] and all(x.get('quote') for x in dec['candidates'] if x['status']=='verified')
        v=rows[-1];dec=v['decision'];k=c['type']
        if k=='conditional':assert v['facts'] and dec['next_actions'] and dec['candidates']
        if k=='scan':assert v['field']=='requires_scan' or 'requires_scan' in v['proposed'] or 'requires_scan' in v['confirmed']
        if k=='idle':assert v['field']=='idle_weeks_pattern' or 'idle_weeks_pattern' in v['proposed'] or 'idle_weeks_pattern' in v['confirmed']
        if k=='conflict':assert v['conflict_fields'] and not v['facts'] and dec['status']!='verified_recommendation'
        if k=='invalidate':assert not v['facts'] and dec['status'] in ('none','blocked') and not dec['candidates'] and v['version']!=rows[-2]['version']
        if k=='unsupported':assert not v['active'] and not dec['candidates']
        out.append({'id':c['id'],'rows':rows,'summary':s.summary()})
    print(json.dumps(out,ensure_ascii=False))
def receipt(mode):
    # Real capture originals are separate from generated decision; verifier rejects fabricated fixtures.
    from shopping_decision.retail import assess_quote, allowed_product_url
    role=sys.argv[2] if len(sys.argv)>2 else 'executor'
    assert role in ('executor','evaluator')
    p=H/'evidence/live'/role/'receipt.json'
    r=json.loads(p.read_text(encoding='utf8')); now=datetime.now(timezone.utc)
    attempts=r['attempts'];assert 2<=len(attempts)<=24
    assert len({x['path_kind'] for x in attempts})>=2
    assert all(x['kind']=='public_read_only' and x['status'] in ('ok','restricted','error','unavailable') for x in attempts)
    assert all(not x.get('auth_used') for x in attempts)
    from urllib.parse import urlsplit
    from collections import Counter
    assert max(Counter(urlsplit(x['url']).hostname for x in attempts).values())<=8
    assert max(Counter(x['url'] for x in attempts).values())<=2
    for x in attempts:
        assert urlsplit(x['url']).scheme=='https' and urlsplit(x['url']).hostname in {'item.jd.com','www.jd.com','search.jd.com','dir.jd.com','s.taobao.com','item.taobao.com','detail.tmall.com','www.brother.cn','www.hp.com','www.hpstore.cn','hpstore.cn','h10032.www1.hp.com'}
        assert x['retrieved_at'] and x['status']
        if x['status']=='ok':
            f=(H/x['artifact']).resolve();assert (H/'evidence/live'/role).resolve() in f.parents and f.is_file()
            assert hashlib.sha256(f.read_bytes()).hexdigest()==x['sha256']
    items=[x for x in r['listings'] if x.get('source_kind')=='direct_platform_page' and x.get('identity_verified') and x.get('model_id') and x.get('source_url') and x.get('attempt_id') in {a['id'] for a in attempts if a['status']=='ok'}]
    assert items,'no direct platform identity proof'
    if mode=='live':
        valid=[]
        for x in items:
            a=assess_quote(x.get('quote'),model_id=x['model_id'],delivery_region=r['confirmed'].get('delivery_region'),budget_scope=r['confirmed'].get('budget_scope'),budget_max_cny=r['confirmed'].get('budget_max_cny'),now=now)
            if a['status']=='verified_within_budget' and x.get('all_hard_requirements_verified') is True:
                valid.append(x['model_id'])
        assert valid,'no current authoritative purchasable listing with all hard conditions'
        decision=r['decision'];assert decision['status']=='verified_recommendation' and decision['preferred'] in valid
    print('LIVE_RECEIPT_MACHINE_CHECK',mode,len(items),'requires manual source and decision verification')
def gui():
    role=sys.argv[2] if len(sys.argv)>2 else 'executor'
    assert role in ('executor','evaluator')
    p=H/'evidence/gui'/role; dirs=[x for x in p.iterdir() if x.is_dir()];assert dirs
    for d in dirs:
        j=json.loads((d/'journeys.json').read_text(encoding='utf8'))
        assert j['real_controls'] and j['keyboard'] and j['target_client_only'] and j['result_visible'] and j['no_real_user_recording']
        for n in ('wide.png','compact.png'):
            b=(d/n).read_bytes();assert b[:8]==b'\x89PNG\r\n\x1a\n' and len(b)>1024
    print('GUI_ARTIFACTS',len(dirs),'manual visual review mandatory')
if __name__=='__main__':
    {'baseline':baseline,'journeys':journeys,'identity':lambda:receipt('identity'),'live':lambda:receipt('live'),'gui':gui}[sys.argv[1]]()
