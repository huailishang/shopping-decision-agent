"""Bounded, anonymous public-page observation; no business API, cookies, credentials, quote fabrication or redirects."""
from pathlib import Path
from datetime import datetime,timezone
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
from urllib.parse import urlsplit
import json,hashlib,re
from shopping_decision.retail import TARGETS,MAX_BYTES,inspect_public_page,VisibleText
H=Path(__file__).resolve().parent
TARGET_LIST=[
 ('manufacturer','M232dw','https://www.hpstore.cn/hp-laserjet-m232dw-9yf97a.html'),
 ('direct_detail','HL-L1238W',TARGETS[0]['url']),
 ('manufacturer_reference','M232dw','https://www.hp.com/cn-zh/printers/home-laser-printers.html'),
 ('manufacturer_reference','HL-L1238W','https://www.brother.cn/-/media/ap/cn/products/pdf-file/prt/size/122812381808size.ashx'),
]
ALLOWED={'item.jd.com','www.jd.com','search.jd.com','dir.jd.com','s.taobao.com','item.taobao.com','detail.tmall.com','www.brother.cn','www.hp.com','www.hpstore.cn','hpstore.cn','h10032.www1.hp.com'}
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def now():return datetime.now(timezone.utc).isoformat()
class PublicDiscovery:
    def __init__(self,role='executor',record=True):
        self.record=record;self.role=role;self.folder=H/'evidence/live'/role
        self.attempts=[];self.listings=[];self.cache={};self.denied=set();self.user_targets=[]
        if record:
            self.folder.mkdir(parents=True,exist_ok=True)
            ledger=self.folder/'attempts.jsonl'
            if ledger.exists():
                for line in ledger.read_text(encoding='utf8').splitlines():
                    e=json.loads(line)
                    if e['event']=='start':self.attempts.append(e['attempt'])
                    elif e['event']=='finish':
                        a=next((a for a in self.attempts if a['id']==e['attempt']['id']),None)
                        if a:a.update(e['attempt'])
                for a in self.attempts:
                    if a['status']=='restricted':self.denied.add(urlsplit(a['url']).hostname)
    def log(self,event,a):
        if self.record:
            with (self.folder/'attempts.jsonl').open('a',encoding='utf8') as f:f.write(json.dumps({'event':event,'attempt':a},ensure_ascii=False)+'\n')
    def access(self,kind,mid,url):
        u=urlsplit(url)
        if u.scheme!='https' or u.hostname not in ALLOWED or u.username or u.password or u.query or u.fragment or u.port or u.hostname in self.denied:return
        if len(self.attempts)>=24 or sum(urlsplit(x['url']).hostname==u.hostname for x in self.attempts)>=8 or sum(x['url']==url for x in self.attempts)>=2:return
        if any(x['url']==url and (x['status'] in ('ok','restricted') or x.get('http_status')==200) for x in self.attempts):return
        a={'id':f'public-{len(self.attempts)+1:02}','path_kind':kind,'kind':'public_read_only','url':url,'model_id':mid,'retrieved_at':now(),'status':'unavailable','auth_used':False}
        self.attempts.append(a);self.log('start',a)
        try:
            req=Request(url,headers={'User-Agent':'ShoppingDecisionReadOnlyCheck/1.0','Accept':'text/html'})
            with build_opener(NoRedirect()).open(req,timeout=12) as resp:
                a['http_status']=resp.status
                if resp.url!=url or 'text/html' not in resp.headers.get('Content-Type','').lower():raise ValueError('unexpected response type or URL')
                body=resp.read(MAX_BYTES+1)
                if len(body)>MAX_BYTES:raise ValueError('response too large')
                info=inspect_public_page(body,mid)
                a.update(status='restricted' if info['access_status']=='restricted_or_login_page' else 'ok',model_anchor=info['model_anchor_found'],identity_verified=False,quote_verified=False,missing_fields=info['missing_fields'])
                # Save only visible public text, not cookies, hidden payloads, or request credentials.
                parser=VisibleText();parser.feed(body.decode('utf8','replace'))
                visible=' '.join(parser.parts)
                visible=re.sub(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}','[redacted email]',visible)
                visible=re.sub(r'(?<!\d)1[3-9]\d{9}(?!\d)','[redacted phone]',visible)
                raw=visible.encode('utf8')
                a['response_sha256']=hashlib.sha256(body).hexdigest();a['sha256']=hashlib.sha256(raw).hexdigest();a['bytes']=len(body)
                if self.record:
                    p=self.folder/(a['id']+'-visible.txt')
                    with p.open('xb') as f:f.write(raw)
                    a['artifact']=p.relative_to(H).as_posix()
                if a['status']=='restricted':self.denied.add(u.hostname)
        except HTTPError as e:
            a.update(http_status=e.code,status='restricted' if e.code in (301,302,303,307,308,401,403,429) else 'error',error_type=type(e).__name__)
            if a['status']=='restricted':self.denied.add(u.hostname)
        except Exception as e:a.update(status='error',error_type=type(e).__name__)
        self.log('finish',a)
    def add_target(self,mid,url):
        from shopping_decision.retail import allowed_product_url
        if mid not in ('HL-L1238W','M232dw') or not allowed_product_url(url):return False
        item=('user_direct_detail',mid,url)
        if item not in self.user_targets:self.user_targets.append(item)
        return True
    def __call__(self,confirmed):
        for kind,mid,url in self.user_targets+TARGET_LIST:
            self.access(kind,mid,url)
        rows=[]
        for mid in ('HL-L1238W','M232dw'):
            obs=[a for a in self.attempts if a['model_id']==mid]
            detail=next((a for a in reversed(obs) if a['path_kind']=='user_direct_detail'),None) or next((a for a in obs if a['path_kind']=='direct_detail'),None)
            rows.append({'model_id':mid,'identity_verified':False,'quote':None,'source_kind':'direct_platform_page' if detail else 'model_research',
                         'source_url':detail['url'] if detail else next((a['url'] for a in obs),None),
                         'attempt_id':detail['id'] if detail else None,
                         'reasons':['公开访问记录：'+('；'.join(a['path_kind']+' '+a['status'] for a in obs) or '暂无'),
                                    '厂家型号或网页锚点不能证明实际销售配置和地区报价；缺少完整字段时不生成报价。']})
        self.listings=rows
        return rows
    def receipt(self,view):
        if not self.record:return
        p=self.folder/'receipt.json'
        if p.exists():
            from uuid import uuid4
            p.rename(self.folder/('receipt-'+uuid4().hex+'.json'))
        payload={'attempts':self.attempts,'listings':self.listings,'confirmed':view['confirmed'],'decision':view['decision'],'version':view['version'],'transactions_enabled':False,'model_calls':0}
        with p.open('x',encoding='utf8') as f:json.dump(payload,f,ensure_ascii=False,indent=2)
