from pathlib import Path
import sys,json,copy,hashlib
from datetime import datetime,timedelta
from unittest.mock import patch
L=Path(__file__).resolve().parent
O=L.parent
R=O.parents[1]
J=O/'executor-v5'
sys.path.insert(0,str(J))
import test_research_v5 as t
r=t.r
H=t.HostFixture
def outcome(fn):
    try:fn()
    except r.RegionClarification:return 'clarify'
    except (PermissionError,ValueError) as e:return 'refused: '+str(e)
    return 'accepted'
def invalid():
    h=H()
    h.q['unknown'].remove('delivery_region')
    h.q['confirmed']['delivery_region']={'value':'   ','source_ref':'fixture:region'}
    return h
with patch('socket.socket',side_effect=AssertionError),patch('subprocess.Popen',side_effect=AssertionError):
    h=H();b=h.boundary();x=h.start(b);h.commit(x);h.now+=timedelta(seconds=1)
    print('cached restore',b.recover(h.q)==x,'claims',h.claims,'duplicate start',outcome(h.start))
    print('legacy',outcome(lambda:t.legacy.validate_delivery(h.q,x,x,h.q,h.now)))
    h.revoked=True
    print('revoked restore',outcome(lambda:b.recover(h.q)))
    h=H(datetime.fromisoformat('2027-01-13T23:59:59+00:00'))
    ticks=iter([0,2,3,0,0,0,0,0,0,0,0])
    print('clock rollback',outcome(lambda:h.start(h.boundary(lambda:h.now+timedelta(seconds=next(ticks))))))
    h=invalid();print('blank',outcome(h.start),h.claims)
    h=invalid();h.q['mode']='wrong'
    print('invalid mode + blank',outcome(h.start),h.claims)
    h=invalid();b=h.boundary()
    def observe(k,ts):
        h.revoked=True
        return True
    b.observe=observe
    print('revoked during time observation + blank',outcome(lambda:h.start(b)),h.claims)
    h=H();b=h.boundary();p=h.proposal(b);p['binding']['round']=True
    print('first round boolean',outcome(lambda:b.start(h.q,p)),h.claims)
    h=H();b=h.boundary();x=h.start(b);h.commit(x)
    p=t.old.summary(r.project(h.q),b.unwrap(h.q,x,r.project(h.q)))
    p['binding']=b.round2_binding(h.q,x);p['binding']['round']=2.0
    print('second round float',outcome(lambda:b.validate_summary(h.q,x,x,p)))
    print('registration',r.registration())
    print('loaded local files',len({m.__file__ for m in list(sys.modules.values()) if getattr(m,'__file__',None) and Path(m.__file__).is_relative_to(R)}))

