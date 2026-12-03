"""Owner-directed 2026-12-02 two-query experiment; not frozen AC01 evidence."""
from pathlib import Path
from haina_live import MODELS, evaluate_access_gate
from haina_live_gui import gui
import json

if __name__ == "__main__":
    receipt = {
        "mode": "owner_directed_one_shot_20261202",
        "authorized_at": "2026-12-02T13:51:32Z",
        "owner_statement": "assume_free_quota_sufficient_and_call",
        "scope": list(MODELS),
        "account_verified": False,
        "zero_charge_verified": False,
    }
    gate = evaluate_access_gate(receipt)
    print(json.dumps(gate, ensure_ascii=False), flush=True)
    if gate["status"] != "DISPLAY":
        raise SystemExit(2)
    raise SystemExit(gui(owner_receipt=receipt, owner_run_dir=Path(__file__).parent / "evidence/executor/owner-one-shot-20261202"))
