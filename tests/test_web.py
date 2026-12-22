"""The endpoint against bad input. No network."""
import time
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



class RateLimit(unittest.TestCase):
    def test_thirteenth_check_in_a_minute_is_refused_then_allowed_later(self):
        web._hits.clear()
        self.assertTrue(all(web.allow("a", now=100 + i) for i in range(web.RATE_MAX)))
        self.assertFalse(web.allow("a", now=120))
        self.assertTrue(web.allow("b", now=120))  # another visitor is not affected
        self.assertTrue(web.allow("a", now=100 + web.RATE_WINDOW + 1))

    def test_saved_samples_are_never_limited(self):
        web._hits.clear()
        web._hits["a"] = [time.time()] * web.RATE_MAX
        self.assertEqual(web.run_check(b'{"case": "1-clone"}', client="a")[0], 200)
        self.assertEqual(web.run_check(b'{"text": "hello"}', client="a")[0], 429)



class Language(unittest.TestCase):
    def test_hindi_changes_the_wording_and_nothing_else(self):
        en = web.run_check(b'{"case": "1-clone"}')[1]
        hi = web.run_check(b'{"case": "1-clone", "lang": "hi"}')[1]
        self.assertEqual((hi["verdict"], hi["rows"], hi["real_site"]), (en["verdict"], en["rows"], en["real_site"]))
        self.assertIn(en["site"], hi["hi"]["headline"])
        self.assertEqual(len(hi["hi"]["advice"]), len(en["advice"]))
        self.assertNotIn("hi", en)

    def test_unknown_language_falls_back_to_english(self):
        self.assertEqual(web.run_check(b'{"case": "1-clone", "lang": "xx"}')[1]["lang"], "en")

if __name__ == "__main__":
    unittest.main()
