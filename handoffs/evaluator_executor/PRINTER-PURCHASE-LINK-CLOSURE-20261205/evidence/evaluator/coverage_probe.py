import hashlib,json,pathlib,subprocess,sys
from datetime import datetime,timezone
root=pathlib.Path.cwd(); old=root/'handoffs/evaluator_executor/PRINTER-PURCHASE-LINK-CLOSURE-20261205'; prior=root/'handoffs/evaluator_executor/PRINTER-HAINA-LIVE-CLOSURE-20261202'
f=json.loads((old/'FREEZE.json').read_text(encoding='utf-8')); head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(); matches={p:hashlib.sha256((root/p).read_bytes()).hexdigest()==v for p,v in f['sha256'].items()}
sys.path.insert(0,str(prior)); import haina_live as h
from test_live_closure import product,payload
rows=[product('HP M232dw 粉盒',item_id='synthetic-'+str(i)) for i in range(5)]+[product('HP M232dw 黑白激光打印机 全新',item_id='synthetic-exact')]+[product('HP M232dw 粉盒',item_id='synthetic-'+str(i)) for i in range(6,15)]
now=datetime.now(timezone.utc); kw=dict(captured_at=now.isoformat(),now=now,allow_display=True,allow_links=True)
def run():
 r=h.normalize_sku_payload('M232dw',h.QUERIES['M232dw'],payload(rows),**kw); return {k:r[k] for k in ['returned_count','inspected_count','not_inspected_count','accepted_count','status']}
before=run(); old_cap=h.MAX_PRODUCTS_INSPECTED
try:
 h.MAX_PRODUCTS_INSPECTED=15; after=run()
finally:h.MAX_PRODUCTS_INSPECTED=old_cap
assert head==f['baseline_head'] and all(matches.values()); assert before['inspected_count']==5 and before['accepted_count']==0 and after['inspected_count']==15 and after['accepted_count']==1
print(json.dumps(dict(head=head,freeze_match=sum(matches.values()),freeze_total=len(matches),synthetic_only=True,baseline=before,in_process_counterfactual=after,actual_live_gain_proven=False),indent=2))
