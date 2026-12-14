"""Expired unrelated approval must not shadow a new exact host authorization."""
import json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'SHOPPING-DYNAMIC-E2E-20261209'))
import native_business_provider as n
import joint_model_host as h

class ApprovalRouting(unittest.TestCase):
    def test_unrelated_old_approval_does_not_shadow_host(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp);(p/'native-approval-turn-01-old.json').write_text(json.dumps({'request_digest':'a'*64}),encoding='utf8')
            req={'task_id':'synthetic-fixture','turn':1}
            with patch.object(n,'JOINT',p),patch.object(h,'derive',return_value={'fixture_only':True}) as derive:
                self.assertEqual(n.approval_for(req,joint=True),{'fixture_only':True})
                derive.assert_called_once_with(req,n.request_hash(req))
    def test_duplicate_matching_approval_fails_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp);req={'task_id':'fixture'}
            for i in (1,2):(p/f'native-approval-turn-0{i}-old.json').write_text(json.dumps({'request_digest':n.request_hash(req)}),encoding='utf8')
            with patch.object(n,'JOINT',p),patch.object(h,'derive',side_effect=AssertionError('must not fall back')):
                with self.assertRaisesRegex(PermissionError,'native_business_approval_missing_or_invalid'):n.approval_for(req,joint=True)
    def test_exact_invalid_approval_does_not_fall_back(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp);req={'task_id':'fixture'}
            (p/'native-approval-turn-01-old.json').write_text(json.dumps({'request_digest':n.request_hash(req)}),encoding='utf8')
            with patch.object(n,'JOINT',p),patch.object(h,'derive',side_effect=AssertionError('must not fall back')):
                with self.assertRaisesRegex(PermissionError,'native_business_approval_missing_or_invalid'):n.approval_for(req,joint=True)
if __name__=='__main__':unittest.main()
