"""Offline tests for bounded DSH diagnostics; no transport or ledger mutation."""
from pathlib import Path
import sys,unittest,json
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'SHOPPING-DYNAMIC-E2E-20261209'))
from native_business_provider import transport_diagnostics

class Diagnostics(unittest.TestCase):
    def test_nested_structured_error(self):
        d=transport_diagnostics(b'', [{'type':'status','phase':'turn_end',
            'reason':{'kind':'error','cause':{'httpStatus':429,'code':'RATE_LIMIT','message':'private-marker'}}}])
        self.assertEqual(d['http_status_candidates'],[429])
        self.assertEqual(d['error_categories'],['rate_limit'])
        self.assertNotIn('private-marker',json.dumps(d))
    def test_stderr_explicit_status(self):
        d=transport_diagnostics(b'HTTP status: 503 ECONNRESET bearer private-marker',[])
        self.assertEqual(d['http_status_candidates'],[503])
        self.assertEqual(d['error_categories'],['network'])
        self.assertFalse(d['raw_retained'])
        self.assertNotIn('private-marker',json.dumps(d))
    def test_model_text_not_diagnostic(self):
        d=transport_diagnostics(b'', [{'type':'final','text':'HTTP 401 INVALID_API_KEY'},
            {'type':'tool_call','error':{'status':403}}])
        self.assertEqual(d['classification'],'unknown')
        self.assertEqual(d['http_status_candidates'],[])
    def test_bare_exit_cannot_infer_cause(self):
        d=transport_diagnostics(b'SHOPPING_NATIVE_ONE_REQUEST',[
            {'type':'status','phase':'turn_end','reason':{'kind':'error'}}])
        self.assertEqual(d['classification'],'unknown')
    def test_invalid_status_fields_ignored(self):
        d=transport_diagnostics(b'number 403, 429', [{'type':'error','status':True,'httpStatus':999}])
        self.assertEqual(d['http_status_candidates'],[])
    def test_permit_denial(self):
        d=transport_diagnostics(b'SHOPPING_NATIVE_PERMIT_DENIED',[])
        self.assertEqual(d['error_categories'],['permit_denied'])
if __name__=='__main__':unittest.main()
