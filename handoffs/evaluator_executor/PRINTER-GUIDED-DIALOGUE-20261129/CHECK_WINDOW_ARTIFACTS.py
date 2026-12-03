"""Minimum evidence gate; evaluator must inspect actual screenshots and fresh smoke."""
import struct,json
from pathlib import Path
H=Path(__file__).resolve().parent
p=H/'evidence/window-smoke'
j=json.loads((p/'journeys.json').read_text(encoding='utf8'))
assert j['controls_invoked'] is True and j['keyboard_send'] is True
assert j['supported_journey'] and j['unsupported_journey'] and j['stale_details_closed']
assert j['visible_primary_action_count_max']==1 and j['user_data_collected'] is False
dims=[]
for n in ('wide.png','compact.png'):
    b=(p/n).read_bytes();assert b[:8]==b'\x89PNG\r\n\x1a\n' and len(b)>1024
    dims.append(struct.unpack('>II',b[16:24]))
assert dims[0]!=dims[1],dims
print('WINDOW_ARTIFACTS_PASS',dims)
