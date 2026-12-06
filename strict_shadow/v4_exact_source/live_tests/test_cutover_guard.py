import tempfile,unittest
from pathlib import Path
from paper_account import assert_legacy_account_writable
class CutoverGuardTests(unittest.TestCase):
    def test_manual_legacy_account_cannot_write_after_cutover(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            assert_legacy_account_writable(root)
            (root/'active_execution.json').write_text('{}')
            with self.assertRaisesRegex(ValueError,'LEGACY_ACCOUNT_FROZEN'):
                assert_legacy_account_writable(root)
