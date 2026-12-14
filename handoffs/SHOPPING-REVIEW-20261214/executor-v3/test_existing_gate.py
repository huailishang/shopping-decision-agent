"""Existing gate and budget components only. No production DB or transport."""
import sys,threading
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
import pytest
ROOT=Path(__file__).resolve().parents[3]
D=ROOT/'handoffs/evaluator_executor/SHOPPING-DYNAMIC-E2E-20261209'
sys.path[:0]=[str(D),str(ROOT.parent/'organization-os/src')]
from native_route_prepare import validate_composition,PROVIDER,MODEL,ENDPOINT
from organization_os.kernel import Kernel,Contract
from organization_os.dh_workflow_budget import WorkflowBudget

def test_missing_native_hook_blocks():
    rows=[{'id':'llm-pi-ai','config':{'providers':{PROVIDER:{'baseURL':ENDPOINT,'retryPolicy':{'maxRetries':0},'models':[{'id':MODEL,'maxTokens':4096}],'timeoutMs':90000}}}},
          {'id':'agent-default-model','config':{'provider':PROVIDER,'model':MODEL}},
          {'id':'credentials','disabled':False},
          {'id':'shopping-native-request-gate','name':'fixture:hook','config':{'id':'r','permit':'p','claim':'c'}}]
    validate_composition(rows,[],'fixture:hook','p','c','r')
    with pytest.raises(PermissionError):validate_composition(rows[:-1],[],'fixture:hook','p','c','r')

def test_last_slot_race_existing_ledger(tmp_path):
    db=tmp_path/'fixture.sqlite'
    k=Kernel(db)
    task='fixture-last-slot'
    try:
        k.register(Contract(task,'fixture-only',1))
        WorkflowBudget(k).bind(task,(('r1',1,PROVIDER,MODEL),))
    finally:k.close()
    barrier=threading.Barrier(2)
    def race():
        k=Kernel(db)
        try:
            b=WorkflowBudget(k);barrier.wait(timeout=10)
            try:return b.reserve(task,'r1',1,PROVIDER,MODEL)
            except PermissionError:return 'blocked'
        finally:k.close()
    with ThreadPoolExecutor(max_workers=2) as pool:
        f=[pool.submit(race) for _ in range(2)]
        actual=[x.result(timeout=15) for x in f]
    assert sorted(map(str,actual))==['1','blocked']
    k=Kernel(db)
    try:
        b=WorkflowBudget(k);s=b.status(task)
        assert s['used']==1 and s['phase']=='PENDING'
        with pytest.raises(PermissionError):b.reserve(task,'r1',1,PROVIDER,MODEL)
    finally:k.close()
