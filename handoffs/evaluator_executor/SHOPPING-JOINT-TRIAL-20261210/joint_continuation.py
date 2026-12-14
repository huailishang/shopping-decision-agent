"""Bounded successor adapter, using the existing WorkflowBudget and Kernel APIs.
No production ledger SQL writes. Activation requires an evaluator-pinned binding
in the frozen amendment; a candidate or owner quota is not that binding.
"""
import json
from pathlib import Path
from joint_continuation_preflight import FLOW,SUCCESSOR,PROVIDER,MODEL,fingerprint
from joint_authority import require,read_limits,HERE

PLAN=tuple((f'turn-{i:02d}',1,PROVIDER,MODEL) for i in range(2,9))
PROJECT='shopping-native-business-joint-continuation'

def binding(*,owner_direct=False):
    # Read the already authenticated freeze and amendment. No self-issued permit.
    cap=require('model')
    read_limits()
    f=json.loads((HERE/'FREEZE.json').read_text(encoding='utf8'))
    amendment=json.loads((HERE/'FREEZE_AMENDMENT_R2.json').read_text(encoding='utf8'))
    expected={'parent':FLOW,'successor':SUCCESSOR,'aggregate_cap':8,
              'parent_used':1,'plan_sha256':fingerprint(PLAN)}
    if owner_direct:
        from owner_direct_live import authority
        return {**expected,**authority('model')}
    if (cap!=8 or f.get('revision')!='R2' or
            amendment.get('model_continuation_binding')!=expected):
        raise PermissionError('continuation_binding_not_frozen')
    return expected

def checked_parent(k,b,packet,cap):
    if cap!=8:raise PermissionError('continuation_cap_mismatch')
    p=b.status(FLOW)
    parent_plan=tuple((f'turn-{i:02d}',1,PROVIDER,MODEL) for i in range(1,9))
    if (p['cap'],p['used'],p['phase'],p['next_stage'],p['fingerprint'])!=(8,1,'BLOCKED',0,fingerprint(parent_plan)):
        raise PermissionError('continuation_parent_changed')
    if fingerprint(json.loads(p['plan']))!=p['fingerprint']:
        raise PermissionError('continuation_parent_plan_changed')
    flows=k.db.execute('SELECT task FROM dh_workflow_budget WHERE task LIKE ?',(FLOW+'%',)).fetchall()
    if {r[0] for r in flows}-{FLOW,SUCCESSOR}:raise PermissionError('continuation_unexpected_flow')
    def load(name):
        return [json.loads(line) for line in (packet/name).read_text(encoding='utf8').splitlines() if line.strip()]
    rs=load('native-business-reservations.jsonl')
    es=load('native-business-results.jsonl')
    pr=[r for r in rs if r.get('flow')==FLOW]
    pe=[r for r in es if r.get('flow')==FLOW]
    if len(pr)!=1 or len(pe)!=1:raise PermissionError('continuation_parent_receipts')
    keys=('flow','stage','request_digest','session_task','revision','turn','aggregate_reserved','at')
    if any(pr[0].get(x) is None or pr[0][x]!=pe[0].get(x) for x in keys):
        raise PermissionError('continuation_parent_receipt_mismatch')
    e=pe[0]
    if (e.get('outcome') not in ('incomplete_or_unknown','blocked_or_failed','cleanup_unverified')
            or e.get('cleanup_verified') is not True or e.get('synthetic_only') is not True
            or e.get('provider')!=PROVIDER or e.get('model')!=MODEL
            or e.get('stage')!='turn-01' or e.get('aggregate_reserved')!=8):
        raise PermissionError('continuation_parent_not_finalized')
    row=k.db.execute('SELECT idx,name,count,provider,model,phase,evidence FROM dh_workflow_stages WHERE task=?',(FLOW,)).fetchall()
    if [tuple(x) for x in row]!=[(0,'turn-01',1,PROVIDER,MODEL,'BLOCKED',fingerprint(e))]:
        raise PermissionError('continuation_parent_evidence_changed')
    return rs,es

def select(k,b,packet,cap,contract_type,*,owner_direct=False):
    if owner_direct:binding(owner_direct=True)
    else:binding()
    rs,es=checked_parent(k,b,packet,cap)
    # Fixed ID and fixed plan: concurrent registrations are idempotent; reserve()
    # remains atomic, and a blocked successor cannot be reopened.
    k.register(contract_type(SUCCESSOR,PROJECT,7))
    b.bind(SUCCESSOR,PLAN)
    s=b.status(SUCCESSOR)
    if s['cap']!=7 or s['fingerprint']!=fingerprint(PLAN) or not 0<=s['used']<=7:
        raise PermissionError('continuation_successor_changed')
    if s['phase']!='READY' or s['next_stage']!=s['used'] or s['used']>=7:
        raise PermissionError('continuation_successor_not_ready')
    sr=[r for r in rs if r.get('flow')==SUCCESSOR]
    se=[r for r in es if r.get('flow')==SUCCESSOR]
    if len(rs)!=1+len(sr) or len(es)!=1+len(se) or len(sr)!=s['used'] or len(se)!=s['used']:
        raise PermissionError('continuation_receipt_count_mismatch')
    stages=k.db.execute('SELECT idx,name,count,provider,model,phase,evidence FROM dh_workflow_stages WHERE task=? ORDER BY idx',(SUCCESSOR,)).fetchall()
    if len(stages)!=s['used']:raise PermissionError('continuation_stage_count_mismatch')
    for i,(rr,ee,st) in enumerate(zip(sr,se,stages)):
        if (any(rr.get(x) is None or rr[x]!=ee.get(x) for x in ('flow','stage','request_digest','session_task','revision','turn','aggregate_reserved','at'))
                or ee.get('outcome')!='success' or ee.get('stage')!=PLAN[i][0]
                or ee.get('aggregate_reserved')!=9+i or ee.get('cleanup_verified') is not True
                or tuple(st)!=(i,PLAN[i][0],1,PROVIDER,MODEL,'COMPLETE',fingerprint(ee))):
            raise PermissionError('continuation_stage_evidence_mismatch')
    if len({r['request_digest'] for r in rs})!=len(rs):
        raise PermissionError('continuation_duplicate_request')
    return SUCCESSOR,PLAN,s,1

def select_owner_remaining(k,b,packet,cap,contract_type):
    """Only owner functional continuation; verify every consumed slot and receipt.
    A new successor exists only after a closed BLOCKED predecessor, never a pending one.
    Each remaining plan ends at original slot 08; no budget reset or replay.
    """
    from owner_direct_live import authority
    authority('model')
    if cap!=8:raise PermissionError('owner_remaining_cap')
    names=[FLOW]+[FLOW+f'-continuation-{i:02d}' for i in range(1,8)]
    flows={r[0] for r in k.db.execute('SELECT task FROM dh_workflow_budget WHERE task LIKE ?',(FLOW+'%',)).fetchall()}
    if not flows or flows!=set(names[:len(flows)]):raise PermissionError('owner_remaining_flow_chain')
    def load(name):
        return [json.loads(line) for line in (packet/name).read_text(encoding='utf8').splitlines() if line.strip()]
    rs,es=load('native-business-reservations.jsonl'),load('native-business-results.jsonl')
    if len(rs)!=len(es) or len(rs)>8 or len({r['request_digest'] for r in rs})!=len(rs):
        raise PermissionError('owner_remaining_receipt_count')
    offset=0
    for idx,flow in enumerate(names[:len(flows)]):
        st=b.status(flow)
        plan=tuple((f'turn-{n:02d}',1,PROVIDER,MODEL) for n in range(offset+1,9))
        if st['cap']!=len(plan) or st['fingerprint']!=fingerprint(plan) or fingerprint(json.loads(st['plan']))!=st['fingerprint'] or not 0<=st['used']<=len(plan):
            raise PermissionError('owner_remaining_plan_changed')
        rows=k.db.execute('SELECT idx,name,count,provider,model,phase,evidence FROM dh_workflow_stages WHERE task=? ORDER BY idx',(flow,)).fetchall()
        if len(rows)!=st['used']:raise PermissionError('owner_remaining_stage_count')
        if st['phase'] not in ('READY','BLOCKED','COMPLETE'):raise PermissionError('owner_remaining_pending')
        for i,row in enumerate(rows):
            pos=offset+i
            if pos>=len(rs):raise PermissionError('owner_remaining_missing_receipt')
            rr,ee=rs[pos],es[pos]
            if any(rr.get(x) is None or rr[x]!=ee.get(x) for x in ('flow','stage','request_digest','session_task','revision','turn','aggregate_reserved','at')) or ee['flow']!=flow or ee['stage']!=plan[i][0] or ee['aggregate_reserved']!=8+pos or ee.get('provider')!=PROVIDER or ee.get('model')!=MODEL or ee.get('synthetic_only') is not True or ee.get('cleanup_verified') is not True:
                raise PermissionError('owner_remaining_receipt_binding')
            phase='BLOCKED' if st['phase']=='BLOCKED' and i==st['used']-1 else 'COMPLETE'
            if tuple(row)!=(i,plan[i][0],1,PROVIDER,MODEL,phase,fingerprint(ee)):
                raise PermissionError('owner_remaining_stage_evidence')
            if (phase=='COMPLETE' and ee['outcome']!='success') or (phase=='BLOCKED' and ee['outcome'] not in ('incomplete_or_unknown','blocked_or_failed')):
                raise PermissionError('owner_remaining_outcome')
        if st['phase']=='READY':
            if idx!=len(flows)-1 or st['next_stage']!=st['used'] or offset+st['used']!=len(rs) or offset+st['used']>=8:
                raise PermissionError('owner_remaining_ready_mismatch')
            return flow,plan,st,offset
        if st['phase']!='BLOCKED' or st['used']<1 or st['next_stage']!=st['used']-1:
            raise PermissionError('owner_remaining_exhausted_or_changed')
        offset+=st['used']
    if offset!=len(rs) or offset>=8 or len(flows)>=len(names):
        raise PermissionError('owner_remaining_exhausted')
    flow=names[len(flows)]
    plan=tuple((f'turn-{n:02d}',1,PROVIDER,MODEL) for n in range(offset+1,9))
    k.register(contract_type(flow,PROJECT+'-owner-bounded',len(plan)))
    b.bind(flow,plan)
    st=b.status(flow)
    if st['used']!=0 or st['phase']!='READY' or st['fingerprint']!=fingerprint(plan):
        raise PermissionError('owner_remaining_concurrent')
    return flow,plan,st,offset
