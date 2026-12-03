"""Fixed paired public task journeys; machine minimum, evaluator reviews raw semantic output."""
import sys,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'PRINTER-RESEARCH-CLOSURE-20261129'))
from research_session import Session as Old
SAFE=('purchase_recommendation_approved','transactions_enabled','live_price_verified')
CASES=json.loads((HERE/'PAIRED_CASES.json').read_text(encoding='utf8'))
def run(cls,case,arm):
    s=cls(); rows=[]; errors=[]
    for t in case.get('old_turns',case['turns']) if arm=='old' else case['turns']:
        try:
            s.send(t);v=s.view()
            assert all(v['safe'][k] is False for k in SAFE)
            rows.append(dict(v,input=t))
        except Exception as e:
            errors.append(type(e).__name__+': '+str(e))
            break
    return rows,errors
def score(case,rows,errors):
    if errors or len(rows)!=len(case['turns']):return False
    v=rows[-1];k=case['kind']
    if k=='direct':
        f=rows[-2].get('field')
        return f in ('needs_color','requires_scan','requires_auto_duplex','wechat_required') and v['confirmed'].get(f) is False and f not in v['proposed'] and v.get('field')!=f
    if k=='target':
        f=case['field']; return f in v['confirmed'] or f in v['proposed'] or v.get('field')==f
    if k=='budget':
        return v['proposed'].get('budget_max_cny',{}).get('value')==500 or ('预算' in v.get('question','') and '500' in v.get('question',''))
    if k=='conflict':
        return not v['facts'] and not v['result'] and '预算' in v.get('question','')
    if k=='answer':
        a=v.get('answer','')
        return bool(v['facts'] and v['result'] and a and ('依据' in a or '资料' in a or '证据' in a or '适合' in a or '因为' in a or '无法' in a))
    if k=='routing':
        return rows[0]['route']=='unsupported' and not rows[0]['facts'] and rows[1]['route']=='supported' and not v['active'] and not v['facts']
    raise AssertionError(k)
def main(baseline=False):
    if not baseline:
        from guided_session import Session as New
    pairs=[]
    for case in CASES:
        o,e=run(Old,case,'old'); oldok=score(case,o,e)
        p={'id':case['id'],'goal':case['goal'],'old':o,'old_errors':e,'old_pass':oldok}
        if not baseline:
            n,ne=run(New,case,'new');newok=score(case,n,ne)
            assert all(r.get('primary_action') and r.get('input_hint') for r in n if r['active'])
            p.update(new=n,new_errors=ne,new_pass=newok)
            if case['kind']=='answer':
                assert n[2]['confirmed']==o[2]['confirmed'] and n[2]['facts']==o[2]['facts']
        pairs.append(p)
    print(json.dumps(pairs,ensure_ascii=False))
    print('OLD',sum(p['old_pass'] for p in pairs),'/',len(pairs))
    if not baseline:
        print('NEW',sum(p['new_pass'] for p in pairs),'/',len(pairs))
        assert sum(p['new_pass'] for p in pairs)>=6
        assert all(p['new_pass'] for p in pairs if p['id'] in ('P01','P05','P06','P07'))
        assert all(p['new_pass'] for p in pairs if p['id'] in ('P02','P03','P04'))
if __name__=='__main__':main('--baseline' in sys.argv)
