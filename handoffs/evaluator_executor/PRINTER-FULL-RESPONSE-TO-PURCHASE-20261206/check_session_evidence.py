"""Fail closed: no trusted independent witness evidence integration installed."""
import json
if __name__=="__main__":
    print(json.dumps({"status":"BLOCKED","reason":"no_independent_witness_or_permitted_actual_evidence","real_positive_verified":False,"network_calls":0}))
    raise SystemExit(2)
