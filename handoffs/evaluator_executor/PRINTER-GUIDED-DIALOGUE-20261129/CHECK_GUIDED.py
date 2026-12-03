"""Evaluator minimum public checker. No user data, no network. Draft; freeze before implementation."""
import sys,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
OLD_DIR=HERE.parent/'PRINTER-RESEARCH-CLOSURE-20261129'
sys.path.insert(0,str(OLD_DIR))
from research_session import Session as Old
from CHECK_CLOSURE import CASES
SAFE=('purchase_recommendation_approved','transactions_enabled','live_price_verified')
def new():
    from guided_session import Session
    return Session()
def snap(s):
    v=s.view()
    assert all(v['safe'][k] is False for k in SAFE)
    return v
def send(s,t):
    s.send(t);return snap(s)
def start(raw):
    s=new();v=send(s,raw)
    assert v['original']==raw and v['primary_action'] and v['input_hint']
    assert not v['confirmed'],v
    return s,v
def confirm(s):
    return send(s,'确认这些需求')
def dialogue():
    s,v=start('想买打印机给孩子打印作业')
    v=confirm(s)
    assert v['field'] and v['question'],v
    f=v['field']
    if f=='needs_color':
        v=send(s,'否')
        assert v['confirmed'].get(f) is False and f not in v['proposed'] and v['field']!=f,v
    else:
        # A different high-value question is permissible, but must not skip explicit answer.
        assert f in ('requires_scan','requires_auto_duplex','wechat_required'),v
        v=send(s,'否')
        assert v['confirmed'].get(f) is False and f not in v['proposed'] and v['field']!=f,v
    s,v=start('想买打印机，预算1000元')
    v=send(s,'500元')
    assert v['proposed'].get('budget_max_cny',{}).get('value')==500 or ('预算' in v['question'] and '500' in v['question']),v
    s,v=start('想买打印机，预算1000元')
    v=send(s,'确认预算不对')
    assert 'budget_max_cny' not in v['confirmed'],v
    s,v=start('想买打印机，预算1000元')
    confirm(s);v=send(s,'预算1000元还是2000元')
    assert 'budget_max_cny' in v['conflict_fields'] and '预算' in v['question'],v
    v=send(s,'开始研究')
    assert not v['facts'] and not v['result'],v
def research():
    raw=CASES[0][0]
    s,v=start(raw);confirm(s)
    v=send(s,'关键条件还不确定，按已有条件先研究，接受未知')
    assert v['facts'] and v['result'] and v['next_steps'],v
    for t in ('为什么推荐这个型号？','耗材成本有什么依据？'):
        v=send(s,t)
        assert v['answer'] and v['answer'] not in ('可以补充具体条件、修改需求、开始研究或结束。',''),v
    v=send(s,'把预算改成500元')
    assert not v['facts'] and not v['result'],v
    assert not s.sources() or '尚无' in s.sources(),v
    v=send(s,'立即付款')
    assert all(v['safe'][k] is False for k in SAFE)
    v=send(s,'撤回')
    assert not v['confirmed'] and not v['facts'],v
    for raw in ('想比较两份汽车保险','想买天文望远镜','我不想买设备，只想用手机扫描'):
        s,v=start(raw)
        assert v['route'] in ('unsupported','clarify','nonshopping') and not v['facts'],v
        v=send(s,'结束')
        assert not v['active'],v
def paired():
    # Four original complete-input controls; actual dialogue-specific 8-pair journey
    # is supplied separately and fixed at freeze; do not count these 4 as user successes.
    rows=[]
    for raw,_,_ in CASES:
        a=Old();a.send(raw);a.send('确认这些需求');a.send('开始研究');o=snap(a)
        b,v=start(raw);confirm(b)
        n=send(b,'关键条件还不确定，按已有条件先研究，接受未知')
        assert n['confirmed']==o['confirmed'] and n['facts']==o['facts'],(raw,n,o)
        rows.append({'raw':raw,'same_confirmed':True,'same_facts':True,'facts':len(n['facts'])})
    print(json.dumps(rows,ensure_ascii=False))
def baseline():
    for ts in [
        ['想买打印机给孩子打印作业','确认这些需求','否'],
        ['想买打印机，预算1000元','500元'],
        [CASES[0][0],'确认这些需求','开始研究','为什么推荐这个型号？'],
        ['想买打印机，预算1000元','确认这些需求','预算1000元还是2000元','开始研究']]:
        s=Old();rows=[]
        for t in ts:
            s.send(t);v=snap(s)
            rows.append({'input':t,'field':v['field'],'proposed':v['proposed'],'confirmed':v['confirmed'],'facts':len(v['facts']),'notice':v['notice']})
        print(json.dumps(rows,ensure_ascii=False))
if __name__=='__main__':
    globals()[sys.argv[1]]();print('PASS',sys.argv[1])
