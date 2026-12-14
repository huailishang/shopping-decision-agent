"""Read-only R2 continuation proposal. Does not create a workflow, permit or request.
A new workflow ID needs explicit evaluator-approved binding to the existing cap.
"""
from pathlib import Path
import hashlib,json,re,sqlite3
from contextlib import closing
from joint_authority import require
HERE=Path(__file__).resolve().parent
FLOW=HERE.name+'-executor-native'
SUCCESSOR=FLOW+'-continuation-01'
PROVIDER='modelscope'
MODEL='Qwen/Qwen3.8-Flash-Next'
DB=HERE.parent/'SHOPPING-DYNAMIC-E2E-20261209'/'model-executor-budget.sqlite'

def fingerprint(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode('utf8')).hexdigest()

def inspect(db,packet,cap):
    if type(cap) is not int or cap!=8:raise PermissionError('unexpected_frozen_cap')
    def rows(name):
        return [json.loads(s) for s in (packet/name).read_text(encoding='utf8').splitlines() if s.strip()]
    with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)) as c:
        c.execute('PRAGMA query_only=ON')
        c.execute('BEGIN')
        flows=c.execute('SELECT task,plan,fingerprint,cap,used,next_stage,phase FROM dh_workflow_budget WHERE task LIKE ?',(HERE.name+'%',)).fetchall()
        if len(flows)!=1 or flows[0][0]!=FLOW:raise PermissionError('unexpected_or_existing_continuation')
        _,encoded,sha,oldcap,used,next_stage,phase=flows[0]
        expected=[[f'turn-{i:02d}',1,PROVIDER,MODEL] for i in range(1,9)]
        if (hashlib.sha256(encoded.encode('utf8')).hexdigest()!=sha or json.loads(encoded)!=expected
                or (oldcap,used,next_stage,phase)!=(cap,1,0,'BLOCKED')):
            raise PermissionError('unexpected_parent_budget')
        stages=c.execute('SELECT idx,name,count,provider,model,phase,evidence FROM dh_workflow_stages WHERE task=?',(FLOW,)).fetchall()
        reservations=rows('native-business-reservations.jsonl')
        results=rows('native-business-results.jsonl')
        if len(reservations)!=1 or len(results)!=1:raise PermissionError('unexpected_evidence_count')
        r,e=reservations[0],results[0]
        keys=('flow','stage','request_digest','session_task','revision','turn','aggregate_reserved','at')
        if any(r.get(k) is None or r[k]!=e.get(k) for k in keys):
            raise PermissionError('reservation_result_mismatch')
        if (r['flow']!=FLOW or r['stage']!='turn-01' or r['aggregate_reserved']!=8
                or not isinstance(r['request_digest'],str) or not re.fullmatch('[0-9a-f]{64}',r['request_digest'])
                or e.get('provider')!=PROVIDER or e.get('model')!=MODEL
                or e.get('outcome') not in ('incomplete_or_unknown','blocked_or_failed','cleanup_unverified')
                or e.get('synthetic_only') is not True or e.get('cleanup_verified') is not True):
            raise PermissionError('failed_receipt_invalid')
        if stages!=[(0,'turn-01',1,PROVIDER,MODEL,'BLOCKED',fingerprint(e))]:
            raise PermissionError('failed_stage_evidence_mismatch')
    return {'parent_used':used,'original_cap':cap,'remaining':cap-used,
            'proposed_successor':SUCCESSOR,'proposed_stage_count':cap-used,
            'first_new_stage':'turn-02','old_request_replay_allowed':False,
            'production_ledger_mutated':False,'live_authorized':False,
            'status':'CANDIDATE_ONLY_EVALUATOR_BINDING_REQUIRED'}

def main():
    try:
        result=inspect(DB,HERE,require('model'))
        print(json.dumps(result,ensure_ascii=True))
    except (PermissionError,OSError,ValueError,TypeError,KeyError,sqlite3.Error) as exc:
        print(json.dumps({'status':'BLOCKED','reason':str(exc) if isinstance(exc,PermissionError) else type(exc).__name__}))
        raise SystemExit(2)
if __name__=='__main__':main()
