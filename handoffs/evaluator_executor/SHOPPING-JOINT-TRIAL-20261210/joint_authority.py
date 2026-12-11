"""Read-only gate for the new frozen packet. Never creates permission.
Historical authorizations and slots are not acceptable for this packet.
"""
from pathlib import Path
import hashlib,json,re
HERE=Path(__file__).resolve().parent
TASK='SHOPPING-JOINT-TRIAL-20261210'
ROOT=HERE.parents[2]
def read_limits():
    f=json.loads((HERE/'FREEZE.json').read_text(encoding='utf8'))
    if f.get('task_id')!=TASK or f.get('status')!='FROZEN_CONDITIONAL_EXECUTOR':
        raise PermissionError('joint_freeze_invalid')
    expected={'CONTRACT.md','VALIDATION_PLAN.yaml','BASELINE.json','FREEZE_BASELINE.json',
              'OWNER_AUTHORIZATION.json','START_HERE.md','READINESS_REVIEW.md'}
    if set(f['contract_sha256'])!=expected or any(
            hashlib.sha256((HERE/k).read_bytes()).hexdigest()!=v for k,v in f['contract_sha256'].items()):
        raise PermissionError('joint_frozen_file_changed')
    if f.get('revision')=='R2':
        amendment=f.get('amendment_sha256',{})
        if set(amendment)!={'FREEZE_AMENDMENT_R2.json','REVIEW_R2.md','OWNER_DECISION_20261211_1648.md'} or any(
            hashlib.sha256((HERE/k).read_bytes()).hexdigest()!=v for k,v in amendment.items()):
            raise PermissionError('joint_amendment_changed')
    a=json.loads((HERE/'OWNER_AUTHORIZATION.json').read_text(encoding='utf8'))
    if a.get('task_id')!=TASK or a.get('local_execution') is not True:
        raise PermissionError('joint_owner_record_invalid')
    current=(ROOT/'CURRENT.md').read_text(encoding='utf8')
    if not re.search(r'^task_id: '+TASK+r'$',current,re.M) or not re.search(r'^current_role: Executor$',current,re.M):
        raise PermissionError('joint_role_invalid')
    limits=a['limits']
    for field,cap in [('model_executor',8),('model_evaluator',12),('business_executor',1),
                      ('business_evaluator',1),('detail_executor',2),('detail_evaluator',1)]:
        if type(limits.get(field)) is not int or not 0<=limits[field]<=cap:
            raise PermissionError('joint_budget_invalid')
    if limits.get('new_cost_cny')!=0 or any(a.get(k) is not False for k in ('transactions','commit','push','cross_repo_write','history_rewrite')):
        raise PermissionError('joint_scope_invalid')
    return a,current

def require(kind):
    a,current=read_limits()
    flags={'model':'authorization_existing_local_model_cli','business':'authorization_platform_business_api'}
    if kind not in flags:raise PermissionError('joint_unknown_resource')
    limit=a['limits'][kind+'_executor']
    if a['status']=='FROZEN_LOCAL_ONLY' or limit<=0 or not re.search(r'^'+flags[kind]+r': true$',current,re.M):
        raise PermissionError('joint_live_authorization_missing')
    return limit

def status():
    a,_=read_limits()
    result={'task_id':TASK,'limits':a['limits'],'model_enabled':False,'business_enabled':False}
    for kind in ('model','business'):
        try:require(kind);result[kind+'_enabled']=True
        except PermissionError as e:result[kind+'_reason']=str(e)
    return result
if __name__=='__main__':
    print(json.dumps(status(),ensure_ascii=True))
