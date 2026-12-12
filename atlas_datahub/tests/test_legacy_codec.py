"""Integration with the pinned legacy codec using a synthetic frame."""
from datetime import date
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from atlas_datahub.shadow import ingest
from atlas_datahub.store import Store


@unittest.skipUnless(os.environ.get("ATLAS_LEGACY_INTEGRATION") == "1", "requires pinned legacy codec")
class LegacyIntegrationTests(unittest.TestCase):
    def test_lossless_roundtrip_with_original_codec(self):
        import pandas as pd
        import shared_inputs

        session = date(2026, 12, 4)
        roster = "a" * 64
        frame = pd.DataFrame(
            {"raw_close": [10.0, 11.0], "adj_close": [10.0, 11.0]},
            index=pd.DatetimeIndex(["2026-12-03", "2026-12-04"]),
        )
        rate = pd.Series([0.01, 0.02], index=frame.index, name="rate")
        with TemporaryDirectory() as work:
            forward = Path(work) / "forward"
            descriptor = shared_inputs.publish(
                forward, session, [(session, session, roster)], {"TEST": frame}, rate,
                {"roster_sha256": roster, "roster_recorded_date": str(session)},
                "2026-12-05T00:00:00Z",
            )
            store = Store(Path(work) / "shadow.db")
            key = ingest(store, forward, descriptor, str(session), roster, shared_inputs)
            payload = store.read(store.status(key)["legacy_sha256"])
            archive = forward / shared_inputs.RELATIVE_PATH
            self.assertEqual(archive.read_bytes(), payload)
            archive.unlink()
            archive.write_bytes(payload)
            _, actual, actual_rate = shared_inputs.load(forward, descriptor, session, roster)
            pd.testing.assert_frame_equal(frame, actual["TEST"], check_exact=True)
            pd.testing.assert_series_equal(rate, actual_rate, check_exact=True)
