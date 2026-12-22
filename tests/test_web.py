"""The endpoint against bad input. No network."""
import unittest
from unittest import mock

from kasauti import web


class BadInput(unittest.TestCase):
    def test_bad_requests_get_a_plain_answer(self):
        for body, status in ((b"nope", 400), (b"[1]", 400), (b"", 400), (b'{"text": ["a"]}', 400), (b'{"text": "  "}', 400),
                             (b"[" * 30_000, 400), (b"x" * 70_000, 413), (b'{"case": "../../backtest/summary"}', 404)):
            got, out = web.run_check(body)
            self.assertEqual(got, status, body[:40])
            self.assertIn("error", out)

    def test_a_crash_does_not_leak(self):
        with mock.patch.object(web.checker, "check", side_effect=RuntimeError("PASTED TEXT")):
            status, out = web.run_check(b'{"text": "hello there"}')
        self.assertEqual(status, 500)
        self.assertNotIn("PASTED", out["error"])

    def test_samples_replay_offline(self):
        with mock.patch("urllib.request.urlopen", side_effect=AssertionError("network used")):
            got = [web.run_check(('{"case": "%s"}' % c).encode())[1] for c in ("1-clone", "2-real", "3-unsure")]
        self.assertEqual([r["verdict"] for r in got], ["clone", "match", "unconfirmed"])
        self.assertTrue(all(r["explanation"] for r in got))


if __name__ == "__main__":
    unittest.main()
