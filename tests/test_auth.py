"""Tests for the optional activation-scoped PIN auth manager."""

import hashlib
import threading
import unittest
from unittest import mock

from knulli_webdrop.auth import AuthManager


class FakeClock:
    """A monotonic clock controlled by the tests."""

    def __init__(self, now=1000.0):
        self.now = float(now)
        self._lock = threading.Lock()

    def __call__(self):
        with self._lock:
            return self.now

    def advance(self, seconds):
        with self._lock:
            self.now += seconds


class FakeRng:
    """A deterministic replacement for secrets.randbelow."""

    def __init__(self, values):
        self._values = list(values)
        self.calls = []

    def __call__(self, upper):
        self.calls.append(upper)
        if not self._values:
            raise AssertionError("unexpected rng call")
        return self._values.pop(0)


class PinGenerationTests(unittest.TestCase):
    def test_generates_six_digits_with_leading_zeros(self):
        for value, expected in ((0, "000000"), (123, "000123"), (999999, "999999")):
            with self.subTest(value=value):
                rng = FakeRng([value])
                auth = AuthManager(enabled=True, rng=rng)
                self.assertTrue(auth.enabled)
                self.assertEqual(auth.pin, expected)
                self.assertEqual(auth.pin_display(), f"{expected[:3]} {expected[3:]}")
                self.assertEqual(rng.calls, [1_000_000])

    def test_explicit_pin_is_kept_and_grouped(self):
        rng = FakeRng([])
        auth = AuthManager(enabled=True, pin="000123", rng=rng)
        self.assertEqual(auth.pin, "000123")
        self.assertEqual(auth.pin_display(), "000 123")
        self.assertEqual(rng.calls, [])

    def test_invalid_explicit_pins_are_rejected(self):
        invalid = (
            "",
            "12345",
            "1234567",
            "12345a",
            "123 456",
            "123-456",
            "١٢٣٤٥٦",
            "１２３４５６",
            "482913\n",
            482913,
            b"482913",
        )
        for pin in invalid:
            with self.subTest(pin=pin):
                with self.assertRaises(ValueError):
                    AuthManager(enabled=True, pin=pin)

    def test_disabled_has_no_pin_and_never_generates_one(self):
        rng = FakeRng([])
        auth = AuthManager(enabled=False, rng=rng)
        self.assertFalse(auth.enabled)
        self.assertIsNone(auth.pin)
        self.assertIsNone(auth.pin_display())
        self.assertEqual(rng.calls, [])
        self.assertFalse(auth.attempt_pin("000000", "192.0.2.1")[0])

    def test_patching_secrets_randbelow_affects_default_generator(self):
        with mock.patch("secrets.randbelow", return_value=42) as patched:
            auth = AuthManager(enabled=True)
        patched.assert_called_once_with(1_000_000)
        self.assertEqual(auth.pin, "000042")


class PinAttemptTests(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.auth = AuthManager(enabled=True, pin="482913", clock=self.clock)

    def test_correct_pin_succeeds(self):
        self.assertEqual(self.auth.attempt_pin("482913", "192.0.2.1"), (True, None, None))

    def test_leading_zero_pin_matches_exactly(self):
        auth = AuthManager(enabled=True, pin="000123", clock=self.clock)
        self.assertEqual(auth.attempt_pin("123", "192.0.2.1")[0], False)
        self.assertEqual(auth.attempt_pin("000123", "192.0.2.1"), (True, None, None))

    def test_wrong_and_malformed_values_return_invalid_pin(self):
        auth = AuthManager(
            enabled=True, pin="482913", clock=self.clock, global_limit=100
        )
        bad_values = (
            "482914",
            "48291",
            "4829130",
            " 482913",
            "482 913",
            "abcdef",
            "٤٨٢٩١٣",
            "",
            None,
            482913,
        )
        for index, value in enumerate(bad_values):
            with self.subTest(value=value):
                self.assertEqual(
                    auth.attempt_pin(value, f"198.51.100.{index + 1}"),
                    (False, "invalid_pin", None),
                )

    def test_per_ip_limit_and_retry_after(self):
        ip = "192.0.2.10"
        for _ in range(5):
            self.assertEqual(
                self.auth.attempt_pin("000000", ip), (False, "invalid_pin", None)
            )
        self.assertEqual(
            self.auth.attempt_pin("000000", ip), (False, "rate_limited", 300)
        )
        # Even the correct PIN is not compared while rate limited.
        self.assertEqual(
            self.auth.attempt_pin("482913", ip), (False, "rate_limited", 300)
        )
        self.clock.advance(100)
        self.assertEqual(
            self.auth.attempt_pin("482913", ip), (False, "rate_limited", 200)
        )
        self.clock.advance(100.2)
        self.assertEqual(
            self.auth.attempt_pin("482913", ip), (False, "rate_limited", 100)
        )
        self.clock.advance(99.8)  # exactly 300 s after the first failure
        self.assertEqual(self.auth.attempt_pin("482913", ip), (True, None, None))

    def test_sliding_window_refills_one_slot_at_a_time(self):
        ip = "192.0.2.11"
        for _ in range(5):
            self.auth.attempt_pin("000000", ip)
            self.clock.advance(1)
        # Oldest failure was at t=0; now t=5, retry after 295.
        self.assertEqual(
            self.auth.attempt_pin("000000", ip), (False, "rate_limited", 295)
        )
        self.clock.advance(295)  # t=300, first failure expires, four remain
        self.assertEqual(
            self.auth.attempt_pin("000000", ip), (False, "invalid_pin", None)
        )
        # Five failures again: oldest now at t=1, expires at t=301.
        self.assertEqual(
            self.auth.attempt_pin("000000", ip), (False, "rate_limited", 1)
        )
        self.clock.advance(1)
        self.assertEqual(self.auth.attempt_pin("482913", ip), (True, None, None))

    def test_other_ip_has_its_own_window(self):
        for _ in range(5):
            self.auth.attempt_pin("000000", "192.0.2.12")
        self.assertEqual(
            self.auth.attempt_pin("000000", "192.0.2.12")[1], "rate_limited"
        )
        self.assertEqual(
            self.auth.attempt_pin("482913", "192.0.2.13"), (True, None, None)
        )

    def test_success_clears_ip_window(self):
        auth = AuthManager(
            enabled=True, pin="482913", clock=self.clock, global_limit=100
        )
        ip = "192.0.2.20"
        for _ in range(4):
            auth.attempt_pin("000000", ip)
        self.assertEqual(auth.attempt_pin("482913", ip), (True, None, None))
        for _ in range(5):
            self.assertEqual(
                auth.attempt_pin("000000", ip), (False, "invalid_pin", None)
            )
        self.assertEqual(
            auth.attempt_pin("000000", ip), (False, "rate_limited", 300)
        )

    def test_success_does_not_restore_global_budget(self):
        a = "192.0.2.20"
        b = "192.0.2.21"
        c = "192.0.2.22"
        for _ in range(4):
            self.auth.attempt_pin("000000", a)
        for _ in range(5):
            self.auth.attempt_pin("000000", b)
        # Global failures are 9; a valid PIN on A clears only A's window.
        self.assertEqual(self.auth.attempt_pin("482913", a), (True, None, None))
        # The 10th global failure is still reported as invalid_pin.
        self.assertEqual(
            self.auth.attempt_pin("000000", a), (False, "invalid_pin", None)
        )
        self.assertEqual(
            self.auth.attempt_pin("000000", c), (False, "pin_locked", None)
        )
        # Success on A had not restored the global budget.
        self.assertEqual(
            self.auth.attempt_pin("482913", a), (False, "pin_locked", None)
        )

    def test_global_lock_after_ten_failures_across_ips(self):
        ips = [f"198.51.100.{i}" for i in range(1, 6)]
        for ip in ips:
            for _ in range(2):
                self.assertEqual(
                    self.auth.attempt_pin("000000", ip), (False, "invalid_pin", None)
                )
        # Tenth failure still reports invalid_pin; subsequent attempts are locked.
        self.assertEqual(
            self.auth.attempt_pin("482913", "198.51.100.99"),
            (False, "pin_locked", None),
        )
        self.assertEqual(
            self.auth.attempt_pin("000000", "198.51.100.100"),
            (False, "pin_locked", None),
        )

    def test_global_lock_takes_precedence_over_per_ip_limit(self):
        ip = "192.0.2.30"
        for index in range(10):
            self.auth.attempt_pin("000000", f"203.0.113.{index + 1}")
        # This IP is fresh (not per-IP limited) but global lock applies.
        self.assertEqual(
            self.auth.attempt_pin("482913", ip), (False, "pin_locked", None)
        )

    def test_rate_limited_attempts_do_not_consume_global_budget(self):
        ip = "192.0.2.40"
        for _ in range(5):
            self.auth.attempt_pin("000000", ip)
        for _ in range(10):
            self.assertEqual(
                self.auth.attempt_pin("000000", ip)[1], "rate_limited"
            )
        # Only the first 5 counted globally, so another IP can still try.
        self.assertEqual(
            self.auth.attempt_pin("000000", "192.0.2.41"),
            (False, "invalid_pin", None),
        )


class ClientIpTests(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.auth = AuthManager(
            enabled=True, pin="482913", clock=self.clock, global_limit=100
        )

    def test_ipv6_grouped_by_64_prefix(self):
        for _ in range(5):
            self.auth.attempt_pin("000000", "2001:db8:1:2::1")
        self.assertEqual(
            self.auth.attempt_pin("000000", "2001:db8:1:2:ffff:1:2:3")[1],
            "rate_limited",
        )
        self.assertEqual(
            self.auth.attempt_pin("482913", "2001:db8:1:3::1"),
            (True, None, None),
        )

    def test_ipv6_compressed_and_expanded_forms_share_prefix(self):
        for _ in range(5):
            self.auth.attempt_pin("000000", "2001:0db8:0000:0001:0000:0000:0000:0001")
        self.assertEqual(
            self.auth.attempt_pin("000000", "2001:db8:0:1::abcd")[1],
            "rate_limited",
        )

    def test_ipv4_mapped_ipv6_shares_bucket_with_ipv4(self):
        for _ in range(3):
            self.auth.attempt_pin("000000", "::ffff:192.0.2.50")
        for _ in range(2):
            self.auth.attempt_pin("000000", "192.0.2.50")
        self.assertEqual(
            self.auth.attempt_pin("000000", "192.0.2.50")[1], "rate_limited"
        )
        self.assertEqual(
            self.auth.attempt_pin("000000", "::ffff:192.0.2.50")[1],
            "rate_limited",
        )

    def test_unparseable_ip_does_not_crash(self):
        for _ in range(5):
            self.auth.attempt_pin("000000", "not-an-ip")
        self.assertEqual(
            self.auth.attempt_pin("000000", "not-an-ip")[1], "rate_limited"
        )


class BoundedStateTests(unittest.TestCase):
    def test_ip_store_is_bounded_and_evicts_oldest(self):
        clock = FakeClock()
        auth = AuthManager(
            enabled=True,
            pin="482913",
            clock=clock,
            ip_limit=5,
            global_limit=100_000,
        )
        for index in range(300):
            ip = f"10.0.{index // 256}.{index % 256}"
            auth.attempt_pin("000000", ip)
        self.assertLessEqual(len(auth._ip_failures), 256)
        self.assertNotIn("10.0.0.0", auth._ip_failures)
        self.assertIn("10.0.1.43", auth._ip_failures)  # 299th key
        # Evicted key starts fresh.
        self.assertEqual(
            auth.attempt_pin("482913", "10.0.0.0"), (True, None, None)
        )

    def test_expired_ip_entries_are_pruned(self):
        clock = FakeClock()
        auth = AuthManager(
            enabled=True,
            pin="482913",
            clock=clock,
            ip_limit=5,
            global_limit=100_000,
        )
        for index in range(100):
            auth.attempt_pin("000000", f"10.1.0.{index}")
        self.assertEqual(len(auth._ip_failures), 100)
        clock.advance(300)
        # Any access prunes expired keys.
        self.assertEqual(
            auth.attempt_pin("482913", "10.1.0.0"), (True, None, None)
        )
        self.assertEqual(len(auth._ip_failures), 0)

    def test_bad_session_store_is_bounded_and_pruned(self):
        clock = FakeClock()
        auth = AuthManager(enabled=True, pin="482913", clock=clock)
        for index in range(300):
            self.assertTrue(auth.note_bad_session(f"10.2.{index // 256}.{index % 256}"))
        self.assertLessEqual(len(auth._bad_session_failures), 256)
        self.assertNotIn("10.2.0.0", auth._bad_session_failures)
        clock.advance(300)
        auth.note_bad_session("10.2.9.9")
        self.assertLessEqual(len(auth._bad_session_failures), 1)


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.auth = AuthManager(enabled=True, pin="482913", clock=self.clock)

    def test_new_session_is_long_random_and_only_hash_is_stored(self):
        token = self.auth.new_session()
        self.assertIsInstance(token, str)
        self.assertGreaterEqual(len(token), 43)
        self.assertEqual(self.auth.session_count, 1)
        self.assertTrue(self.auth.validate_session(token))
        self.assertEqual(len(self.auth._sessions), 1)
        stored_key = next(iter(self.auth._sessions))
        self.assertEqual(stored_key, hashlib.sha256(token.encode("ascii")).digest())
        self.assertNotIn(token, repr(self.auth._sessions))
        self.assertNotIn(token.encode("ascii"), repr(self.auth._sessions).encode())

    def test_tokens_are_distinct_and_sessions_independent(self):
        tokens = [self.auth.new_session() for _ in range(3)]
        self.assertEqual(len(set(tokens)), 3)
        self.assertEqual(self.auth.session_count, 3)
        self.assertTrue(all(self.auth.validate_session(t) for t in tokens))

    def test_revoke_only_presented_session(self):
        first = self.auth.new_session()
        second = self.auth.new_session()
        self.auth.revoke_session(first)
        self.assertFalse(self.auth.validate_session(first))
        self.assertTrue(self.auth.validate_session(second))
        self.assertEqual(self.auth.session_count, 1)
        # Idempotent and tolerant of missing/None tokens.
        self.auth.revoke_session(first)
        self.auth.revoke_session(None)
        self.auth.revoke_session("does-not-exist")
        self.assertEqual(self.auth.session_count, 1)

    def test_invalid_tokens_are_rejected(self):
        self.auth.new_session()
        for token in (None, "", "nope", "x" * 43, 123, "ñ" * 43):
            with self.subTest(token=token):
                self.assertFalse(self.auth.validate_session(token))

    def test_idle_expiry_updates_last_seen_on_validation(self):
        token = self.auth.new_session()
        idle = 12 * 3600
        self.clock.advance(idle - 1)
        self.assertTrue(self.auth.validate_session(token))
        self.clock.advance(idle - 1)
        self.assertTrue(self.auth.validate_session(token))
        self.clock.advance(idle)
        self.assertFalse(self.auth.validate_session(token))
        self.assertEqual(self.auth.session_count, 0)

    def test_untouched_session_expires_at_idle_limit(self):
        token = self.auth.new_session()
        self.clock.advance(12 * 3600)
        self.assertFalse(self.auth.validate_session(token))

    def test_session_cap_evicts_oldest(self):
        tokens = [self.auth.new_session() for _ in range(33)]
        self.assertEqual(self.auth.session_count, 32)
        self.assertFalse(self.auth.validate_session(tokens[0]))
        self.assertTrue(self.auth.validate_session(tokens[1]))
        self.assertTrue(self.auth.validate_session(tokens[-1]))
        self.assertEqual(self.auth.session_count, 32)

    def test_custom_session_cap_and_idle(self):
        auth = AuthManager(
            enabled=True,
            pin="482913",
            clock=self.clock,
            max_sessions=2,
            session_idle=10,
        )
        first = auth.new_session()
        second = auth.new_session()
        third = auth.new_session()
        self.assertEqual(auth.session_count, 2)
        self.assertFalse(auth.validate_session(first))
        self.assertTrue(auth.validate_session(second))
        self.clock.advance(10)
        self.assertFalse(auth.validate_session(second))
        self.assertFalse(auth.validate_session(third))
        self.assertEqual(auth.session_count, 0)

    def test_new_session_prunes_expired_sessions(self):
        for _ in range(32):
            self.auth.new_session()
        self.clock.advance(12 * 3600)
        fresh = self.auth.new_session()
        self.assertEqual(self.auth.session_count, 1)
        self.assertTrue(self.auth.validate_session(fresh))

    def test_disabled_manager_still_has_no_implicit_auth(self):
        auth = AuthManager(enabled=False, clock=self.clock)
        token = auth.new_session()
        # Session store itself works, but attempt_pin never authenticates.
        self.assertFalse(auth.attempt_pin("000000", "192.0.2.1")[0])


class BadSessionBucketTests(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.auth = AuthManager(
            enabled=True,
            pin="482913",
            clock=self.clock,
            global_limit=100,
        )

    def test_bad_session_limit_and_refill(self):
        ip = "192.0.2.60"
        for _ in range(20):
            self.assertTrue(self.auth.note_bad_session(ip))
        self.assertFalse(self.auth.note_bad_session(ip))
        # Separate IP is unaffected.
        self.assertTrue(self.auth.note_bad_session("192.0.2.61"))
        self.clock.advance(299)
        self.assertFalse(self.auth.note_bad_session(ip))
        self.clock.advance(1)
        self.assertTrue(self.auth.note_bad_session(ip))

    def test_bad_session_uses_same_ip_normalization(self):
        for _ in range(20):
            self.assertTrue(self.auth.note_bad_session("2001:db8:5:6::1"))
        self.assertFalse(self.auth.note_bad_session("2001:db8:5:6::99"))
        self.assertTrue(self.auth.note_bad_session("2001:db8:5:7::1"))

    def test_bad_session_bucket_is_separate_from_pin_budget(self):
        ip = "192.0.2.70"
        for _ in range(20):
            self.auth.note_bad_session(ip)
        self.assertFalse(self.auth.note_bad_session(ip))
        # PIN attempts from the same IP are unaffected.
        self.assertEqual(self.auth.attempt_pin("482913", ip), (True, None, None))
        # PIN failures on another IP do not affect its bad-session bucket.
        for _ in range(5):
            self.auth.attempt_pin("000000", "192.0.2.71")
        self.assertTrue(self.auth.note_bad_session("192.0.2.71"))

    def test_custom_bad_session_limit(self):
        auth = AuthManager(
            enabled=True, pin="482913", clock=self.clock, bad_session_limit=3
        )
        ip = "192.0.2.80"
        self.assertEqual(
            [auth.note_bad_session(ip) for _ in range(4)],
            [True, True, True, False],
        )


class ConcurrencyTests(unittest.TestCase):
    def test_concurrent_same_ip_attempts_are_serialized(self):
        clock = FakeClock()
        auth = AuthManager(
            enabled=True, pin="482913", clock=clock, ip_limit=5, global_limit=100
        )
        barrier = threading.Barrier(10)
        results = []
        lock = threading.Lock()

        def worker():
            barrier.wait()
            result = auth.attempt_pin("000000", "192.0.2.90")
            with lock:
                results.append(result)

        threads = [threading.Thread(target=worker) for _ in range(10)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        invalid = [r for r in results if r == (False, "invalid_pin", None)]
        limited = [r for r in results if r[1] == "rate_limited"]
        self.assertEqual(len(invalid), 5)
        self.assertEqual(len(limited), 5)
        self.assertEqual(auth._global_failures, 5)
        self.assertEqual(len(auth._ip_failures["192.0.2.90"]), 5)

    def test_concurrent_sessions_and_pin_attempts(self):
        clock = FakeClock()
        auth = AuthManager(
            enabled=True,
            pin="482913",
            clock=clock,
            ip_limit=1000,
            global_limit=1000,
            max_sessions=32,
        )
        errors = []
        tokens = []
        tokens_lock = threading.Lock()

        def worker(index):
            try:
                for _ in range(10):
                    token = auth.new_session()
                    with tokens_lock:
                        tokens.append(token)
                    auth.validate_session(token)
                    auth.attempt_pin("000000", f"10.3.0.{index}")
                    auth.revoke_session(token)
            except Exception as exc:  # pragma: no cover - failure path
                errors.append(exc)

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(errors, [])
        self.assertLessEqual(auth.session_count, 32)
        self.assertEqual(auth._global_failures, 80)
        self.assertLessEqual(len(auth._ip_failures), 256)
        # All issued tokens were revoked by their worker.
        self.assertEqual(auth.session_count, 0)


if __name__ == "__main__":
    unittest.main()
