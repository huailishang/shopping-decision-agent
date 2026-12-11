"""Compose the existing normal window; do not grant authority or create approvals.

Default entry is a read-only preflight. An authorized local host must supply
the independent witness and credential loader for the business path. No
credentials, raw model responses or product data are returned by preflight.
"""
from pathlib import Path
from functools import partial
import json,re,sys
from joint_authority import status,require
HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'SHOPPING-DYNAMIC-E2E-20261209'
sys.path.insert(0,str(OLD))

def compose(*,session_task, witness, key_loader):
    # Fail closed before importing the provider or creating a window.
    require('model')
    require('business')
    if not isinstance(session_task,str) or not re.fullmatch(r'[0-9a-f]{32}',session_task):
        raise PermissionError('joint_session_id_invalid')
    if not callable(witness) or not callable(key_loader):
        raise PermissionError('joint_witness_or_key_loader_missing')
    from native_business_provider import native_call
    return dict(provider=partial(native_call,joint=True),session_task=session_task,
                search_permissions=dict(joint=True,receipt_path=HERE/'live-query-approval-1.json',
                                        witness=witness,key_loader=key_loader))

def compose_model_only(*,session_task):
    # Model and product permissions are distinct. The model provider still
    # requires an exact host receipt on each turn; this grants no search.
    require('model')
    if not isinstance(session_task,str) or not re.fullmatch(r'[0-9a-f]{32}',session_task):
        raise PermissionError('joint_session_id_invalid')
    from native_business_provider import native_call
    return dict(provider=partial(native_call,joint=True),session_task=session_task,
                search_permissions=None)

def launch(*,session_task,witness,key_loader):
    args=compose(session_task=session_task,witness=witness,key_loader=key_loader)
    from window import gui
    gui(**args)

def launch_model_only(*,session_task):
    from joint_first_request_preflight import build
    from native_business_provider import approval_for
    args=compose_model_only(session_task=session_task)
    # Stop before displaying an ostensibly live window if its first exact
    # synthetic request is not actually approved.
    approval_for(build(session_task),joint=True)
    from window import gui
    gui(**args)

if __name__=='__main__':
    result=status()
    result['entry']='ordinary_window'
    result['external_calls']=0
    result['preflight_only']=True
    print(json.dumps(result,ensure_ascii=True))
