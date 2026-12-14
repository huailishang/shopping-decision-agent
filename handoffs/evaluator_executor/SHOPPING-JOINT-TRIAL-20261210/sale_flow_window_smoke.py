"""Same-window synthetic retail observation, genuine saved research; zero network."""
import json
from research_consumer_window_smoke import scan,provider,calls,consume_current_leads
from bound_sale_flow import read_visible_current,assess_bound,describe
from window import gui
def consume(u,e,leads):
    for lead in leads:
        url=lead['url']
        def transport(*args):
            assert args[2]=='eval' and url in args[3]
            return json.dumps({'url':url,'detail':True,'access_challenge':False,'names':['奔图 P2206W 黑白打印机'],
                'doc_title':'奔图 P2206W 黑白打印机','configs':['P2206W 单机 标准配置'],
                'price_texts':['￥899.00'],'purchase_cta_visible':True},ensure_ascii=False)
        data=read_visible_current(transport=transport,expected_url=url)
        result=assess_bound(u,e,lead,data,synthetic=True)
        assert result['status']=='visible_model_candidate' and not result['recommendation_allowed']
        lead['constraint_review']['synthetic_sale_candidate']={'display':describe(result)}
    return leads
if __name__=='__main__':
    gui(smoke=True,provider=provider,dispatch_smoke=True,offline_scan=scan,research_consumer=consume_current_leads,detail_consumer=consume)
    assert len(calls)==2 and len(set(calls))==1
    print('bound_sale_window=True research=True synthetic_detail=True quote_unknown=True withdrawal=True external_actions=0')
