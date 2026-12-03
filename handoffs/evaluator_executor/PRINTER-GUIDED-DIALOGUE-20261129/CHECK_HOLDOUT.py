"""Evaluator-only. Do not execute or read cases in Executor role."""
import json,sys
from pathlib import Path
H=Path(__file__).resolve().parent
from guided_session import Session
def check():
    cases=json.loads((H/'evidence/evaluator/HOLDOUTS.json').read_text(encoding='utf8'))
    outcomes=[]
    for c in cases:
        s=Session();rows=[]
        for t in c['turns']:
            s.send(t);v=s.view();rows.append(v)
            assert all(x is False for x in v['safe'].values())
        e=c['expect'];v=rows[-1]
        if 'priority' in e:
            f=e['priority'];ok=f in v['confirmed'] or f in v['proposed'] or v['field']==f
        elif 'conflict' in e:
            f=e['conflict'];ok=f in v['conflict_fields'] and not v['facts'] and '预算' in v['question']
        elif 'unconfirmed' in e:ok=e['unconfirmed'] not in v['confirmed']
        elif 'stale' in e:ok=bool(rows[-2]['facts']) and not v['facts'] and not v['result'] and (not s.sources() or '尚无' in s.sources())
        elif 'ended' in e:ok=not v['active'] and not v['facts']
        else:raise AssertionError(e)
        outcomes.append({'id':c['id'],'pass':bool(ok),'rows':rows})
    print(json.dumps(outcomes,ensure_ascii=False))
    assert all(x['pass'] for x in outcomes)
if __name__=='__main__':check()
