"""Explicit owner-directed functional pilot, not formal acceptance.
No balance lookup; owner confirmed remaining free allowance. Bound to this one
record, existing provider route, synthetic input, unchanged cumulative caps.
"""
from pathlib import Path
import hashlib,json
from joint_authority import require,read_limits,HERE
DECISION=HERE/'OWNER_DIRECT_LIVE_20261212.md'
DECISION_SHA='08593a26e09a78aa521c9912e9736a92b2383019be41d3d58ca07e64511f8b3a'
def authority(kind):
    if hashlib.sha256(DECISION.read_bytes()).hexdigest()!=DECISION_SHA:
        raise PermissionError('owner_direct_decision_changed')
    a,_=read_limits()
    if a['personal_data_transfer'] is not False:
        raise PermissionError('owner_direct_scope_changed')
    cap=require(kind)
    if cap!={'model':8,'business':1}[kind]:
        raise PermissionError('owner_direct_cap_changed')
    return {'decision_sha256':DECISION_SHA,'kind':kind,'cap':cap,
            'owner_confirmed_quota':True,'quota_rechecked':False,
            'formal_acceptance':False,'synthetic_only':True}

# Owner continued the same functional task at 08:46:59 UTC.
# The prior request returned successfully at transport level but failed schema.
# A fresh fixed successor retains both failed reservations and the original cap.
