"""Offline /3 protocol adapter; authority, registry, clock and operation store are host-owned.
No network, database, production registration, quota reservation or new authority.
"""
import copy
import hashlib
import unicodedata
from pathlib import Path
import research_v3 as v3
import research_boundary as v2
import intent_research_consumer as consumer

REQUEST='shopping-research-candidate/3'
RECEIPT='shopping-research-receipt/3'
CAPABILITY='time-bound-original-operation/2'
digest=v2.digest

def implementation():
    # Direct implementation pin; full transitive environment must be locked by Hub.
    modules=[Path(__file__),Path(v3.__file__),Path(v2.__file__),Path(consumer.__file__)]
    return digest({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in modules})

def registration():
    return {'request':REQUEST,'receipt':RECEIPT,'capability':CAPABILITY,
            'implementation_sha256':implementation()}

class RegionClarification(ValueError):
    def __init__(self,source_ref):
        super().__init__('invalid confirmed region; return to intent, no research')
        self.clarification={'field':'delivery_region','target':'intent','status':'unknown',
                            'source_ref':source_ref,'question':'请确认收货省市区即可，不需要详细地址。'}

def region(q):
    x=q['confirmed'].get('delivery_region')
    if x is None:return
    s=x['value']
    placeholders={'unknown','none','null','n/a','na','tbd','待定','未知','不详','未确认','无','暂未确定','请选择','不限','随便','待确认','地区','省市区','中国','cn','china','未知地区','待定地区','未填写','请选择地区','未选择','placeholder','notknown'}
    if (type(s) is not str or not 1<=len(s)<=32 or s!=s.strip() or
        any(unicodedata.category(c).startswith('C') for c in s) or
        unicodedata.normalize('NFKC',s).casefold().replace(' ','') in placeholders or
        not any(c.isalpha() for c in s) or any(c.isdigit() for c in s)):
        raise RegionClarification(v2.ident(x['source_ref']))

def validate_before_region(q, authenticated, observed):
    """Validate all original fields except region VALUE; never use substitute for research.
    Full envelope equality was checked against the actual host projection before this call.
    Preserve field presence, source ref, coverage and every other value in the precheck.
    """
    c=q['confirmed']
    if type(c) is not dict:raise ValueError('confirmed keys')
    if 'delivery_region' not in c:
        v2.validate_request(q,authenticated,observed)
        return
    v2.exact(c['delivery_region'],{'value','source_ref'},'confirmed entry')
    v2.ident(c['delivery_region']['source_ref'])
    # A private validation-only projection permits v2's length/type rule to be
    # handled as the one recoverable error, without modifying the actual ticket.
    test=copy.deepcopy(q); check=copy.deepcopy(authenticated)
    test['confirmed']['delivery_region']['value']='validation-only'
    check['confirmed']['delivery_region']['value']='validation-only'
    v2.validate_request(test,check,observed)

def check_round(binding,expected):
    v2.exact(binding,set(expected),'round binding keys')
    if type(binding['round']) is not int or binding['round']!=expected['round']:
        raise ValueError('round binding integer')
    if digest(binding)!=digest(expected):raise ValueError('round binding digest')

def project(q):
    x=copy.deepcopy(q)
    x['schema']=v2.SCHEMA
    del x['validator_sha256']
    return x

def identity(q):
    a=q['authority']
    return (a['subject_ref'],a['ticket_id'],a['operation_id'],digest(q))

class Boundary:
    """Callbacks MUST be trusted host functions, not supplied by a user/worker.
    observe_time atomically persists high-water for the original operation;
    lookup and claim_new use the existing operation transaction/unique key.
    """
    def __init__(self, read_registry,read_current,clock,observe_time,lookup,claim_new):
        self.registry=read_registry
        self.current=read_current
        self.clock=clock
        self.observe=observe_time
        self.lookup=lookup
        self.claim=claim_new

    def negotiate(self,q):
        v2.exact(q,v2.REQ|{'validator_sha256'},'request version fields')
        reg=registration()
        if self.registry()!=reg or q['schema']!=REQUEST or q['validator_sha256']!=reg['implementation_sha256']:
            raise PermissionError('version or implementation not negotiated')
        return reg

    def session(self,q):
        self.negotiate(q)
        q=v2.bounded(q,v2.MAX_IN)
        internal=project(q)
        key=identity(q)
        last=None
        def now():
            nonlocal last
            self.negotiate(q)
            observed=v3.trusted_now(self.clock)
            if last is not None and observed<last:raise ValueError('clock rollback')
            # Host may decline (missing durable high-water or rollback). Never reset.
            if self.observe(key,observed) is not True:raise PermissionError('trusted clock unavailable or rollback')
            last=observed
            return observed
        def current():
            self.negotiate(q)
            x=self.current()
            if x is None or digest(x)!=digest(q):raise PermissionError('request no longer current')
            return project(x)
        authenticated=current()
        observed=now()
        validate_before_region(internal,authenticated,observed)
        try:
            region(q)
        except RegionClarification:
            # Observe time first, then reread actual authority, so a revocation
            # or registry change during the clock/observation callback wins.
            latest=now()
            current()
            v2.validate_authority(internal['authority'],latest)
            self.negotiate(q)
            raise
        v2.validate_request(internal,authenticated,observed)
        return internal,key,current,now

    def state(self,key):
        s=self.lookup(key)
        if type(s) is not dict or s.get('identity')!=list(key):
            raise PermissionError('operation state unknown or conflict')
        return s

    def round1_binding(self,q):
        return {'round':1,'request_digest':digest(q),'authority_digest':digest(q['authority']),
                'validator_sha256':q['validator_sha256']}

    def wrap(self,q,b):
        x=copy.deepcopy(b)
        x['plan']['request_digest']=digest(q)
        r=x['receipt']
        r.update(schema=RECEIPT,request_digest=digest(q),plan_digest=digest(x['plan']),
                 result_id='result:'+digest({'authority':q['authority'],'request':digest(q)}),
                 validator_sha256=q['validator_sha256'])
        return v2.bounded(x,v2.MAX_OUT)

    def unwrap(self,q,b,internal):
        b=v2.bounded(b,v2.MAX_OUT)
        v2.exact(b,{'receipt','plan','evidence','result'},'bundle')
        r=b['receipt']
        v2.exact(r,v2.RECEIPT|{'validator_sha256'},'receipt fields')
        if r['schema']!=RECEIPT or r['validator_sha256']!=q['validator_sha256'] or r['request_digest']!=digest(q) or b['plan']['request_digest']!=digest(q):
            raise ValueError('receipt version/request binding')
        if r['plan_digest']!=digest(b['plan']) or r['result_id']!='result:'+digest({'authority':q['authority'],'request':digest(q)}):
            raise ValueError('plan or result identity')
        x=copy.deepcopy(b)
        x['plan']['request_digest']=digest(internal)
        old=x['receipt']
        del old['validator_sha256']
        old.update(schema='shopping-research-receipt/2',request_digest=digest(internal),
                   plan_digest=digest(x['plan']),
                   result_id='result:'+digest({'authority':internal['authority'],'request':digest(internal)}))
        return x

    def _validate(self,q,b,trusted,internal,current,now):
        if digest(b)!=digest(trusted):raise PermissionError('not original trusted bundle')
        x=self.unwrap(q,b,internal)
        y=self.unwrap(q,trusted,internal)
        v3.validate_delivery(internal,x,y,current,now)
        self.negotiate(q)
        current()
        return b['receipt']

    def start(self,q,proposal):
        internal,key,current,now=self.session(q)
        s=self.state(key)
        if s.get('state')!='new':raise PermissionError('not new; recover original operation, never recompute')
        proposal=v2.bounded(proposal,v2.MAX_IN)
        v2.exact(proposal,{'binding','steps'},'round1 envelope')
        check_round(proposal['binding'],self.round1_binding(q))
        inner={'binding':v3.round1_binding(internal),'steps':proposal['steps']}
        v3.round1(internal,inner,current(),now())
        if self.claim(key) is not True:raise PermissionError('operation already claimed or unknown')
        b=self.wrap(q,v3.research(internal,inner,current,now))
        self._validate(q,b,b,internal,current,now)
        # Candidate only; host commits in its own transaction after rechecking.
        return b

    def validate_delivery(self,q,b,trusted,prior=None):
        internal,key,current,now=self.session(q)
        if prior is not None and prior!=b['receipt']:raise PermissionError('operation conflict')
        return self._validate(q,b,trusted,internal,current,now)

    def recover(self,q):
        internal,key,current,now=self.session(q)
        s=self.state(key)
        if s.get('state')!='committed' or 'bundle' not in s or 'receipt' not in s:
            raise PermissionError('original operation pending or original artifact unknown')
        b=s['bundle']
        if s['receipt']!=b['receipt']:raise PermissionError('stored original receipt conflict')
        self._validate(q,b,b,internal,current,now)
        return copy.deepcopy(b)

    def round2_binding(self,q,b):
        r=b['receipt']
        return {'round':2,'authority_digest':digest(q['authority']),'validator_sha256':q['validator_sha256'],
                **{k:r[k] for k in ('request_digest','plan_digest','evidence_digest','result_digest','result_id')}}

    def validate_summary(self,q,b,trusted,proposal):
        internal,key,current,now=self.session(q)
        self._validate(q,b,trusted,internal,current,now)
        p=v2.bounded(proposal,v2.MAX_IN)
        v2.exact(p,{'binding','items'},'round2 envelope')
        check_round(p['binding'],self.round2_binding(q,b))
        x=self.unwrap(q,b,internal);y=self.unwrap(q,trusted,internal)
        inner={'binding':v3.round2_binding(internal,x),'items':p['items']}
        out=v3.validate_summary(internal,x,y,inner,current,now)
        self._validate(q,b,trusted,internal,current,now)
        return {**out,'binding':p['binding'],'summary_digest':digest(p)}
