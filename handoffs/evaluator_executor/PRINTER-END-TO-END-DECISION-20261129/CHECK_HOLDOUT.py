"""Evaluator only; cases fixed before implementation, role separation not technical secrecy."""
import json
from pathlib import Path
from e2e_session import Session
H=Path(__file__).resolve().parent
out=[]
for c in json.loads((H/'evidence/evaluator/HOLDOUTS.json').read_text(encoding='utf8')):
 s=Session();rows=[]
 for t in c['turns']:
  s.send(t);v=s.view();rows.append(v);assert v['safe']['transactions_enabled'] is False
 v=rows[-1];d=v['decision'];e=c['expect']
 if e in ('scan','idle'):
  f='requires_scan' if e=='scan' else 'idle_weeks_pattern'
  ok=f in v['confirmed'] or f in v['proposed'] or v['field']==f
 elif e=='invalidate':ok=bool(rows[-2]['facts']) and not v['facts'] and not d['candidates'] and d['version']!=rows[-2]['decision']['version']
 else:ok=bool(v['conflict_fields']) and d['status']!='verified_recommendation' and not v['facts']
 out.append({'id':c['id'],'pass':ok,'rows':rows})
print(json.dumps(out,ensure_ascii=False));assert all(x['pass'] for x in out)
