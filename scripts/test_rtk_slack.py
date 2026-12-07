import unittest
from datetime import datetime, timedelta, timezone
from rtk_slack import STATIONS, digest, from_history

NOW = datetime(2026, 12, 8, 9, tzinfo=timezone.utc)

def s(hours, status):
    return {"checked_at": (NOW - timedelta(hours=hours)).isoformat(), "status": status}

def d(first, second=None):
    return from_history({"history": dict(zip(STATIONS, [first, second or [s(0, "healthy")]]))})

class DigestTests(unittest.TestCase):
    def test_short_failure_and_first_failure_are_silent(self):
        for rows in ([s(24,"healthy"),s(0,"failed")], [s(0,"failed")]):
            self.assertEqual(digest(d(rows), {}, NOW)[0], [])

    def test_outage_exact_threshold_and_no_duplicate(self):
        data = d([s(48,"healthy"),s(0,"failed")])
        events, state = digest(data, {}, NOW)
        self.assertEqual(len(events), 1)
        self.assertIn("最終受信から48時間以上", events[0][2])
        self.assertEqual(digest(data, state, NOW)[0], [])
        data = d([s(49,"healthy"),s(1,"failed"),s(0,"failed")], [s(0,"healthy")])
        self.assertEqual(digest(data, state, NOW)[0], [])

    def test_clock_alone_does_not_create_station_outage(self):
        self.assertEqual(digest(d([s(60,"healthy"),s(20,"failed")]), {}, NOW)[0], [])

    def test_stale_is_not_station_outage_and_is_deduplicated(self):
        data = d([s(100,"healthy"),s(48,"failed")])
        events, state = digest(data, {}, NOW)
        self.assertEqual(len(events), 1)
        self.assertIn("受信状態は不明", events[0][2])
        self.assertEqual(digest(data, state, NOW)[0], [])
        self.assertIn("監視の測定が再開", [e[2] for e in digest(d([s(100,"healthy"),s(48,"failed"),s(0,"healthy")]), state, NOW)[0]])

    def test_recovery_and_reset_before_next_failure(self):
        before = d([s(55,"healthy"),s(4,"failed")], [s(2,"healthy")])
        _, state = digest(before, {}, NOW)
        after = d([s(55,"healthy"),s(4,"failed"),s(2,"healthy"),s(0,"failed")])
        events, updated = digest(after, state, NOW)
        self.assertEqual(len(events), 1)
        self.assertIn("受信を再確認", events[0][2])
        self.assertFalse(updated["TTRU-RTCM3"]["outage_alerted"])

    def test_no_success_uses_48_hours_of_observed_failures(self):
        events, _ = digest(d([s(48,"failed"),s(0,"failed")]), {}, NOW)
        self.assertIn("初回の受信失敗", events[0][2])

    def test_station_independence(self):
        data = d([s(49,"healthy"),s(0,"failed")], [s(10,"healthy"),s(0,"failed")])
        self.assertEqual([e[1] for e in digest(data, {}, NOW)[0]], ["鳥取大学"])

    def test_bad_or_missing_samples_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "no measurement history"):
            from_history({"history": {"TTRU-RTCM3": [s(10,"healthy")], "UH-RTCM3": []}})
        with self.assertRaisesRegex(ValueError, "regressing"):
            _, state = digest(d([s(0,"healthy")]), {}, NOW)
            digest(d([s(1,"healthy")]), state, NOW)
        with self.assertRaisesRegex(ValueError, "invalid"):
            digest(d([s(-1,"failed")]), {}, NOW)

if __name__ == "__main__":
    unittest.main()
