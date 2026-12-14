"""Existing ordinary window, simulated provider and listing; real source research cache."""
import sys
from pathlib import Path
from datetime import datetime,timezone
from execute_product_research import consume_current_leads
from joint_window_smoke import provider,calls
from window import gui
from dynamic_discovery import inspect

def scan(u,e):
    payload={'error_code':0,'data':{'rows':[
        {'title':'合成测试 奔图 P2206W 打印机','mall_name':'京东','mall_id':183,'direct_link':'https://item.jd.com/123456789012.html','price':800},
        {'title':'合成测试打印机硒鼓','mall_name':'京东','mall_id':183,'direct_link':'https://item.jd.com/123456789013.html'}]}}
    return inspect(u,e,payload,captured_at=datetime.now(timezone.utc).isoformat(),transient=True)
if __name__=='__main__':
    gui(smoke=True,provider=provider,dispatch_smoke=True,offline_scan=scan,research_consumer=consume_current_leads)
    assert len(calls)==2 and len(set(calls))==1
    print('candidate_research_window=True synthetic_listing=True external_actions=0')
