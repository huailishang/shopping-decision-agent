"""Demand-specific research criteria; reuse the existing criteria pack."""
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[3]

def assess(confirmed):
    data=json.loads((ROOT/'knowledge/printer_selection_criteria.json').read_text(encoding='utf8'))
    if confirmed.get('category')!='printer':return []
    registry=data['source_registry']
    result=[]
    for c in data['criteria']:
        k=c['user_field'];value=confirmed.get(k)
        if k=='wechat_required' and value is True and not confirmed.get('wechat_workflow'):
            status='clarify_workflow'
        elif k not in confirmed or value is None:status='unknown'
        elif c['activation']=='true_only' and value is False:status='not_required'
        else:status='active'
        result.append({'id':c['id'],'field':k,'status':status,'why':c['why'],
                       'unknown':c['unknown'],'sources':[{'id':i,**registry[i]} for i in c['source_ids']]})
    return result

def query_terms(c):
    terms=['家用打印机','彩色打印' if c['needs_color'] else '黑白打印需求']
    for k,word in [('requires_scan','扫描复印'),('requires_auto_duplex','自动双面'),('wechat_required','微信打印')]:
        if c.get(k) is True:terms.append(word)
    if c.get('wechat_required') is True and c.get('wechat_workflow')=='miniprogram':
        terms.append('微信小程序')
    if type(c.get('budget_max_cny')) is int and c['budget_max_cny']>0:
        terms.append('预算上限'+str(c['budget_max_cny'])+'元')
    return terms

def discovery_query_terms(c):
    # Broad retrieval hints; every hard constraint stays in confirmed demand.
    if c.get('category')!='printer':return []
    return ['彩色打印机' if c.get('needs_color') is True else '黑白打印机']
