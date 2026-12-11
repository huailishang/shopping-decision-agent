"""Focused async boundary checks. No network or external model."""
import unittest,time
from threading import Event
from model_session import ModelUnified
from turn_dispatch import TurnDispatch,LocalModelReply
from test_model_session import CASE,fixture,encode

class Checks(unittest.TestCase):
    def drain(self,d):
        end=time.monotonic()+10
        while time.monotonic()<end:
            r=d.poll()
            if r is not None:return r
            time.sleep(.01)
        self.fail('worker did not finish')
    def test_provider_error_fallback_once(self):
        u=ModelUnified()
        def fail(req):raise TimeoutError()
        d=TurnDispatch(u,fail)
        self.assertTrue(d.start(CASE))
        self.assertFalse(d.start(CASE))
        self.assertEqual(self.drain(d),'fallback:provider_error')
        self.assertEqual(len(u.raw),1)
        self.assertEqual(u.s.view()['proposed']['budget_max_cny']['value'],1000)
        self.assertFalse(u.s.view()['confirmed'])
    def test_cancel_late_reply(self):
        u=ModelUnified();req,r=fixture(u)
        done=Event()
        def provider(request):
            if not done.wait(5):raise TimeoutError()
            return encode(r)
        d=TurnDispatch(u,provider)
        self.assertTrue(d.start(CASE))
        d.cancel();u.submit('结束');done.set()
        self.assertEqual(self.drain(d),'discarded')
        self.assertTrue(u.withdrawn)
        self.assertFalse(u.s.view()['confirmed'])
        self.assertIsNone(u.plan())
    def test_local_commands_and_unapproved_default(self):
        u=ModelUnified()
        self.assertFalse(TurnDispatch(u).start(CASE))
        d=TurnDispatch(u,lambda _:self.fail('must not dispatch'))
        for text in ('结束','先不买打印机','我不购买','下单','确认这些需求'):
            self.assertFalse(d.start(text),text)
    def test_native_loopback_source_preserved(self):
        u=ModelUnified();req,r=fixture(u)
        d=TurnDispatch(u,lambda _:LocalModelReply(encode(r),'native_dsh_loopback'))
        self.assertTrue(d.start(CASE))
        self.assertEqual(self.drain(d),'pending_confirmation')
        self.assertEqual(u.route_status,'native_dsh_loopback')
        self.assertFalse(u.s.view()['confirmed'])
    def test_unapproved_live_source_rejected(self):
        u=ModelUnified();req,r=fixture(u)
        with self.assertRaises(ValueError):
            LocalModelReply(encode(r),'native_dsh_live')
        self.assertEqual(u.offer(req,encode(r),source='native_dsh_live'),'rejected_source')
        self.assertFalse(u.raw)
    def test_forged_native_receipt_rejected(self):
        from native_business_provider import NativeBusinessReply
        u=ModelUnified();req,r=fixture(u)
        self.assertEqual(u.offer(req,encode(r),source='native_dsh_live',receipt={}),
                         'rejected_source')
        d=TurnDispatch(u,lambda _:NativeBusinessReply(encode(r),{}))
        self.assertTrue(d.start(CASE))
        self.assertEqual(self.drain(d),'fallback:provider_error')
        self.assertEqual(u.route_status,'offline_rule_fallback')
        self.assertFalse(u.s.view()['confirmed'])

    def test_stale_question_rejected(self):
        u=ModelUnified();req,r=fixture(u)
        self.assertEqual(u.offer(req,encode(r),source='synthetic_fixture'),'pending_confirmation')
        u.submit('确认这些需求');q=u.suggestion()
        raw=next(o['label'] for o in q['options'] if o.get('value') is False)
        done=Event()
        def provider(request):
            if not done.wait(5):raise TimeoutError()
            return '{}'
        d=TurnDispatch(u,provider)
        self.assertTrue(d.start(raw))
        u.suggestion()
        done.set()
        self.assertEqual(self.drain(d),'discarded_stale')
        self.assertNotIn('needs_color',u.s.view()['confirmed'])

if __name__=='__main__':unittest.main()
