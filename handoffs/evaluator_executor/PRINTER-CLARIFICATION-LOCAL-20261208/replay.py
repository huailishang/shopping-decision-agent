"""Public cases only. Run from repo root using Windows agent Python."""
import argparse,json
from pathlib import Path
from baseline import CASES,extract
from local_clarification import Local,fixture,answer_event
H=Path(__file__).resolve().parent

def acceptable(q,case):
    return any(q['action']==a['action'] and all(q.get(k)==v or (k=='pending' and v in q.get(k,[])) for k,v in a.items() if k!='action') for a in case['acceptable'])
def replay(case,provider=None):
    l=Local(case);start=extract(l.s);trace=[];first=l.suggestion(provider)
    q=first
    answers={'needs_color':'否','device_deployment_region':'河南','budget_max_cny':'800','monthly_pages_range':'20-40','wechat_workflow':'暂不确定'}
    stop=None
    if case.get('conflicts'):stop='conflict'
    for _ in range(8):
        if stop:break
        if q['action']=='pause':stop=q['reason'];break
        if q['action']=='research':
            result=l.research(q);trace.append(dict(action=q,result=result,after=extract(l.s)));stop=result;break
        a=answers[q['dimension']]
        if a=='暂不确定':ev=answer_event(q,option='unknown')
        elif q['dimension']=='needs_color':ev=answer_event(q,option='not_required')
        else:ev=answer_event(q,text=a)
        result=l.answer(ev);trace.append(dict(action=q,result=result,after=extract(l.s)))
        if result!='accepted':stop=result;break
        q=l.suggestion(provider)
    return dict(id=case['id'],start=start,first=first,acceptable=acceptable(first,case),trace=trace,turns=len(trace),stop=stop,final=extract(l.s),external_actions=l.external_actions)
def main():
    old=json.loads((H/'baseline.json').read_text(encoding='utf8'))
    results=[]
    for c,base in zip(CASES['snapshots'],old['snapshots']):
        r=replay(c);m=replay(c,fixture)
        assert r['start']==m['start']==base['start'], c['id']
        results.append(dict(id=c['id'],old=base,rule=r,synthetic=m))
    natural=[]
    for c,base in zip(CASES['natural_dialogues'],old['natural']):
        l=Local();trace=[l.natural(t) for t in c['turns']]
        natural.append(dict(id=c['id'],check=c['check'],old=base['turns'],new=trace))
    result=dict(snapshots=results,natural=natural,model_calls=0,business_queries=0,transactions=0)
    (H/'replay_results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    for x in results:
        o,r,m=x['old'],x['rule'],x['synthetic']
        print(x['id'], 'old',o['start']['field'],o.get('turns'), 'rule',r['first']['action'],r['first'].get('dimension'),r['turns'],r['acceptable'],r['final']['facts'], 'synthetic',m['acceptable'],m['first']['source'])
    for x in natural:
        f=x['new'][-1];print(x['id'],'pending',[(n['turn'],n['fields'],n['status']) for n in f['pending']], 'withdrawn',f['withdrawn'])
if __name__=='__main__':main()
