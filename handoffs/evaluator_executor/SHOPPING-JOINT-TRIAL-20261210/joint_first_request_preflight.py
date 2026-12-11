"""Prepare one new synthetic first turn for a trusted host; never authorize it.
No external calls, raw personal input, or credentials.
"""
from pathlib import Path
from uuid import uuid4
from datetime import datetime,timezone
import json,sys
from joint_authority import require
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'SHOPPING-DYNAMIC-E2E-20261209'))
from model_session import ModelUnified
from model_proposal import request
from native_business_provider import request_hash, approval_for, PROVIDER, MODEL, ENDPOINT

# Fixed wholly synthetic fixture, not copied from a real person's information.
FIRST='想买一台家用打印机，预算八百元以内。'

def build(task_id):
    u=ModelUnified()
    u.task=task_id
    u.query_mode='category_discovery'
    return request(u,FIRST)

def main():
    require('model')
    path=HERE/'first-live-request-pending.json'
    if path.exists():
        row=json.loads(path.read_text(encoding='utf8'))
        req=build(row['session_task'])
        if request_hash(req)!=row['request_digest']:
            raise ValueError('prepared_request_changed')
    else:
        req=build(uuid4().hex)
        row={'task':HERE.name,'session_task':req['task_id'],'revision':req['revision'],
             'turn':req['turn'],'request_digest':request_hash(req),
             'provider':PROVIDER,'model':MODEL,'endpoint':ENDPOINT,
             'scope':'exact_synthetic_request','status':'PENDING_TRUSTED_APPROVAL',
             'at':datetime.now(timezone.utc).isoformat(),'external_calls':0}
        with path.open('x',encoding='utf8') as f:
            json.dump(row,f,ensure_ascii=True,indent=2)
    try:
        approval_for(req,joint=True)
        result='REQUEST_APPROVAL_PRESENT_NOT_TRANSMITTED'
    except PermissionError as exc:
        result=str(exc)
    print(json.dumps({**row,'preflight':result},ensure_ascii=True))

if __name__=='__main__':main()
