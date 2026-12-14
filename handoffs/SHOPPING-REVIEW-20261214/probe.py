from check import *
import tempfile
sys.path.insert(0,str(I))
from intent_demand.vertical import Authority,Consumer
from intent_demand.context import TaskContext
with tempfile.TemporaryDirectory() as t:
    a=Authority(Path(t)/'shadow.db')
    s=a.session(TaskContext('probe',1,'synthetic',household_scanning_recurs=True,budget='不超过1000元'))
    s.select(s.compare('recurring'),'device')
    e=Consumer(a,s.context.task_id,trusted=True)
    e.receive(s.current_event())
    e.answer('打印机')
    v=e.view()
    r=dict(binding=v['binding'],research_id=v['research_id'],result_id='probe1',synthetic_research='synthetic',candidate_refs=['fixture:unverified'],payment_handoff_allowed=True)
    print('synthetic extra flag stored',e.receive_result(r)['status'],e.view()['research_result'].get('payment_handoff_allowed'))
    print('new ID same epoch',e.receive_result(dict(r,result_id='probe2',synthetic_research='changed'))['status'],e.view()['research_result']['result_id'])
    s.withdraw()
    try:e.receive_result(r)
    except (PermissionError,ValueError):print('withdrawn replay rejected')
    else:raise RuntimeError('withdrawal')
