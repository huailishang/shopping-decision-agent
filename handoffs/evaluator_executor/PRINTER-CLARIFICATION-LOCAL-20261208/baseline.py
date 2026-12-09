"""Actual legacy session baseline; synthetic confirmed snapshot only."""
from pathlib import Path
import sys,json
import yaml
H=Path(__file__).resolve().parent
sys.path.insert(0,str(H.parents[2]))
sys.path.insert(0,str(H.parent/'PRINTER-FULL-RESPONSE-TO-PURCHASE-20261206'))
import source_strategy_window
from purchase_link import Session
CASES=yaml.safe_load((H/'CASES.yaml').read_text(encoding='utf8'))
def seed(case, cls=Session):
    s=cls(test_mode=False)
    s.send('想买打印机')
    s.send('确认这些需求')
    for k,v in case['confirmed'].items():
        s._commit(k,v,'合成用户显式确认')
    s.conflicts.update(case.get('conflicts',{}))
    s.unknown.update(case.get('unknowns',[]))
    if case.get('selection')=='no_purchase':s.send('结束')
    return s
def extract(s):
    v=s.view()
    return dict(phase=v['phase'],field=v['field'],confirmed=v['confirmed'],proposed=v['proposed'],conflicts=v['conflict_fields'],unknown=v['unknown_fields'],facts=len(v['facts']),research=len(v['decision']['research']),eligible=s.eligible(),version=v['version'])
def legacy(case):
    s=seed(case); start=extract(s); trace=[]
    # Same synthetic user accepts remaining unknowns, but not unresolved required fields.
    answers={'needs_color':'否','device_deployment_region':'河南','budget_max_cny':'800','monthly_pages_range':'20-40','wechat_workflow':'暂不确定'}
    if case.get('selection')=='no_purchase':return dict(id=case['id'],start=start,trace=trace,stop='withdrawn')
    if case.get('conflicts'):return dict(id=case['id'],start=start,trace=trace,stop='conflict')
    for _ in range(15):
        v=s.view()
        if v['phase']=='result':break
        if v['phase']=='ask':
            a=answers.get(v['field'],'暂不确定')
        elif v['phase']=='research':a='开始研究'
        else:break
        s.send(a);trace.append(dict(field=v['field'],answer=a,after=extract(s)))
    return dict(id=case['id'],start=start,trace=trace,stop=extract(s),turns=len(trace))
if __name__=='__main__':
    rows=[legacy(c) for c in CASES['snapshots']]
    raw=[dict(id=c['id'],turns=[(s.send(t),extract(s))[1] for t in c['turns']]) for c in CASES['natural_dialogues'] for s in [Session(test_mode=False)]]
    (H/'baseline.json').write_text(json.dumps(dict(snapshots=rows,natural=raw),ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps([dict(id=r['id'],next=r['start']['field'],turns=r.get('turns'),stop=r['stop'] if isinstance(r['stop'],str) else r['stop']['phase']) for r in rows],ensure_ascii=True))
