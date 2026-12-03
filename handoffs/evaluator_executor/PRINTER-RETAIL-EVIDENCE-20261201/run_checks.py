"""Persist fresh independent run evidence without touching historical directories."""
from pathlib import Path
from datetime import datetime, timezone
from uuid import uuid4
import subprocess, sys, json, os, hashlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OLD = HERE.parent / "PRINTER-END-TO-END-DECISION-20261129"
BASE = Path("D:/SoftWare/Anaconda/install/python.exe")
def main():
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + uuid4().hex[:8]
    dest = HERE / "evidence" / stamp
    dest.mkdir(parents=True, exist_ok=False)
    checks = [("new-unit",sys.executable,HERE/"test_retail_evidence.py",[]),
              ("prior-journeys",sys.executable,OLD/"CHECK_E2E.py",["journeys"]),
              ("prior-decision",sys.executable,OLD/"CHECK_DECISION.py",[]),
              ("offline-audit",sys.executable,HERE/"retail_evidence.py",[])]
    if "--full" in sys.argv:
        checks = [("full-regression",str(BASE),OLD/"FULL_REGRESSION.py",[])]
    receipts = []
    for label, interpreter, script, args in checks:
        command = [str(interpreter),"-B","-X","utf8",str(script),*args]
        started = datetime.now(timezone.utc).isoformat()
        try:
            result = subprocess.run(command,cwd=ROOT,capture_output=True,timeout=180,
                                    env={**os.environ,"PYTHONUTF8":"1","PYTHONDONTWRITEBYTECODE":"1"})
            out, err, rc = result.stdout, result.stderr, result.returncode
        except (OSError, subprocess.TimeoutExpired) as e:
            out, err, rc = b"", repr(e).encode("utf8"), 124
        files = {}
        for suffix, data in (("stdout",out),("stderr",err)):
            path = dest / (label+"."+suffix+".log")
            path.write_bytes(data)
            files[path.name] = hashlib.sha256(data).hexdigest()
        receipts.append({"check":label,"command":command,"started_at":started,
                         "ended_at":datetime.now(timezone.utc).isoformat(),"exit_code":rc,
                         "files":files})
        print(label,rc,flush=True)
    (dest/"receipt.json").write_text(json.dumps(receipts,ensure_ascii=False,indent=2),encoding="utf8")
    print("EVIDENCE",dest.relative_to(HERE),flush=True)
    return int(any(x["exit_code"] for x in receipts))
if __name__ == "__main__":
    sys.exit(main())
