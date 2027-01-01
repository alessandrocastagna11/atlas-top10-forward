import datetime as dt
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock
from atlas_datahub import pac_exact_pair as pair


class SealedWait(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.now = dt.datetime(2027, 1, 1, 10, tzinfo=dt.timezone.utc)
        self.adapter = Mock()
        self.adapter.legacy.completed_cutoff.return_value = dt.date(2026, 12, 30)
        self.adapter.legacy.read.return_value = {'equity_ticker': 'EUNL.DE'}
        self.adapter.digest.return_value = 'same'
        self.adapter.publication.return_value = self.now - dt.timedelta(days=2)
        self.wait = self.adapter.wait_for_next_completed_session
        modules = patch.dict('sys.modules', exact_forward_adapter=self.adapter, exact_seed_bridge=Mock())
        modules.start()
        self.addCleanup(modules.stop)
        self.fetch = patch.object(pair, 'fetch_history', side_effect=RuntimeError('fetch'))
        self.http = self.fetch.start()
        self.addCleanup(self.fetch.stop)
        self.primary = self.root / 'primary'
        self.primary.mkdir()
        (self.primary / 'latest.json').write_text(json.dumps({'session': '2026-12-30', 'nav_eur': 32}))
        self.ledger = self.root / 'ledger.json'
        self.ledger.write_text(json.dumps({'state': {'last_session': '2026-12-30'}, 'state_sha256': 'same'}))

    def advance(self):
        pair.run(self.root, self.root, self.primary, self.now)

    def test_wait_is_idempotent_and_does_not_refetch(self):
        self.wait.side_effect = lambda *a: dict(status='WAITING_NEXT_COMPLETED_SESSION', nav_eur=30)
        before = self.ledger.read_bytes()
        for _ in range(2):
            self.advance()
            self.assertEqual(self.ledger.read_bytes(), before)
            report = pair.read(self.root / 'latest.json')
            self.assertEqual(report['nav_delta_eur'], -2)
            self.assertFalse(report['full_independent_parity'])
            self.assertFalse(report['independent_source'])
        self.http.assert_not_called()

    def test_invalid_plan_does_not_fall_through(self):
        self.wait.side_effect = ValueError('PLAN_STATE_OR_CONFIG_CHANGED')
        with self.assertRaisesRegex(ValueError, 'PLAN_STATE_OR_CONFIG_CHANGED'):
            self.advance()
        self.http.assert_not_called()

    def test_new_session_uses_normal_verification(self):
        self.wait.return_value = None
        self.adapter.legacy.completed_cutoff.return_value = dt.date(2027, 1, 4)
        with self.assertRaisesRegex(RuntimeError, 'fetch'):
            self.advance()
        self.http.assert_called_once()

    def test_invalid_state_rejected_before_wait(self):
        self.adapter.digest.return_value = 'changed'
        with self.assertRaisesRegex(ValueError, 'SHADOW_STATE_HASH_CHANGED'):
            self.advance()
        self.wait.assert_not_called()
