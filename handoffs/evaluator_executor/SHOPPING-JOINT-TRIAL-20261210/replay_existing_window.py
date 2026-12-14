"""Ordinary Windows window from a verified historical response; zero external calls."""
import json,sys,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'SHOPPING-DYNAMIC-E2E-20261209'))
from test_joint_trial import scan
from window import gui
if __name__=='__main__':
    d=json.loads(sys.stdin.buffer.read().decode('utf8'))
    assert hashlib.sha256(d['reply'].encode('utf8')).hexdigest()==d['response_sha256']
    assert hashlib.sha256(json.dumps(d['request'],sort_keys=True,separators=(',',':'),ensure_ascii=False).encode('utf8')).hexdigest()==d['request_digest']
    gui(smoke=True,replay=d,offline_scan=scan)
