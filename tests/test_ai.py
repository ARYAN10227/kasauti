"""What the AI layer lets through. No network: the model's reply is faked."""
import os
import unittest
from unittest import mock

from kasauti import ai

EMAIL = "dear sir ur paper is selected for the bulletin des  sciences mathématiques, kindly deposit 4500 today"
RESULT = {"verdict": "clone", "headline": "btmsjournal.com is a clone of a real journal.",
          "real_site": "https://www.sciencedirect.com/journal/x",
          "rows": [{"rule": "age", "status": "warn", "title": "Domain registered in 2024, journal publishing since 1879", "detail": "Late."},
                   {"rule": "registered", "status": "neutral", "title": "On record", "detail": "Bulletin, publishing since 1879. Found in OpenAlex, Crossref."},
                   {"rule": "issn", "status": "good", "title": "ISSN is well-formed", "detail": "VALID-ISSN"},
                   {"rule": "pressure", "status": "note", "title": "Wording", "detail": "SECRET-FROM-EMAIL"}]}
FACTS = ai.facts_for(RESULT)


class Title(unittest.TestCase):
    def test_title_must_be_in_the_text(self):
        self.assertEqual(ai.accept_title("bulletin des sciences mathématiques", EMAIL), "bulletin des sciences mathématiques")
        self.assertIsNone(ai.accept_title("Bulletin of Mathematical Sciences", EMAIL))

    def test_bad_types_are_dropped(self):
        for bad in (None, 7, ["x"], "", "a" * 500):
            self.assertIsNone(ai.accept_title(bad, EMAIL))


class Explanation(unittest.TestCase):
    def ok(self, s, verdict="clone"):
        return ai.accept_explanation(s, verdict, FACTS)

    def test_grounded_text_passes(self):
        self.assertTrue(self.ok("btmsjournal.com is a clone. Its domain dates from 2024, but the journal began in 1879."))

    def test_invented_number_is_dropped(self):
        self.assertIsNone(self.ok("btmsjournal.com is a clone that has cheated 300 scholars so far."))

    def test_invented_site_is_dropped(self):
        self.assertIsNone(self.ok("btmsjournal.com is a clone. Please use realmath.org for the journal."))

    def test_contradiction_is_dropped(self):
        self.assertIsNone(self.ok("btmsjournal.com is the real site and the journal has a long record."))
        self.assertIsNone(self.ok("btmsjournal.com is a clone of the real journal, sadly.", "likely_clone"))
        self.assertIsNone(self.ok("This is a reputable journal and you can go ahead.", "match"))

    def test_hedges_are_not_claims(self):
        self.assertTrue(self.ok("There is not enough on record to say whether btmsjournal.com is the real site or a clone.", "unconfirmed"))
        self.assertTrue(self.ok("btmsjournal.com is probably not the real journal, but this is not definitely proven.", "likely_clone"))

    def test_a_hedge_does_not_hide_a_claim(self):
        self.assertIsNone(self.ok("We cannot say much here. btmsjournal.com is the real site.", "unconfirmed"))
        self.assertIsNone(self.ok("We cannot say whether it is old, but btmsjournal.com is the real site.", "unconfirmed"))
        self.assertIsNone(self.ok("It is not proven, but btmsjournal.com is a known clone.", "likely_clone"))

    def test_probably_must_stay_probably(self):
        self.assertTrue(self.ok("btmsjournal.com is probably not the real journal. Its domain dates from 2024.", "likely_clone"))
        self.assertIsNone(self.ok("btmsjournal.com is not the real journal, so it is likely a clone.", "likely_clone"))
        self.assertIsNone(self.ok("btmsjournal.com is at an address the registry does not hold.", "likely_clone"))

    def test_accusations_are_dropped(self):
        self.assertIsNone(self.ok("btmsjournal.com is a clone. Therefore the payment request is likely fraudulent."))

    def test_only_addresses_from_the_evidence_pass(self):
        self.assertTrue(self.ok("btmsjournal.com is a clone. The real site is https://www.sciencedirect.com/journal/x."))
        self.assertIsNone(self.ok("btmsjournal.com is a clone. The real site is https://www.sciencedirect.com/pay-here."))

    def test_markup_is_dropped(self):
        self.assertIsNone(self.ok("<b>btmsjournal.com</b> is a clone of a real journal, take care."))

    def test_model_never_sees_the_email_when_explaining(self):
        self.assertNotIn("SECRET-FROM-EMAIL", FACTS)

    def test_rows_that_prove_nothing_are_left_out(self):
        self.assertNotIn("VALID-ISSN", FACTS)
        self.assertNotIn("Crossref", FACTS)
        self.assertIn("1879", FACTS)


class Failure(unittest.TestCase):
    def test_no_key_means_no_call(self):
        with mock.patch.dict(os.environ, {}, clear=True), mock.patch.object(ai, "_chat") as chat:
            self.assertIsNone(ai.read_title(EMAIL))
            self.assertIsNone(ai.explain(RESULT))
            chat.assert_not_called()

    def test_provider_down_returns_none(self):
        with mock.patch.dict(os.environ, {"AI_API_KEY": "x"}), \
                mock.patch("urllib.request.urlopen", side_effect=TimeoutError):
            self.assertIsNone(ai.explain(RESULT))




class Backup(unittest.TestCase):
    GOOD = {"explanation": "btmsjournal.com is a clone. Its domain dates from 2024, but the journal began in 1879."}

    def ask(self, replies, **env):
        asked = []
        def chat(model, *a):
            asked.append(model)
            return replies[len(asked) - 1]
        with mock.patch.dict(os.environ, {"AI_API_KEY": "x", **env}), mock.patch.object(ai, "_chat", chat):
            return ai.explain(RESULT), asked

    def test_next_model_is_asked_when_one_fails_or_overreaches(self):
        said, asked = self.ask([None, {"explanation": "btmsjournal.com is a clone run by criminals who steal."}, self.GOOD])
        self.assertTrue(said)
        self.assertEqual(asked, [ai.MODEL, ai.READ_MODEL, ai.BACKUP_MODEL])

    def test_stops_at_the_first_good_answer(self):
        self.assertEqual(self.ask([self.GOOD])[1], [ai.MODEL])

    def test_another_provider_is_never_asked_for_our_model_names(self):
        self.assertEqual(self.ask([None], AI_BASE_URL="https://x", AI_MODEL="m")[1], ["m"])


class Hindi(unittest.TestCase):
    def hi(self, s, verdict="clone"):
        return ai.accept_explanation(s, verdict, FACTS, "hi")

    def test_grounded_hindi_passes(self):
        self.assertTrue(self.hi("btmsjournal.com एक असली जर्नल का क्लोन है। इसका डोमेन 2024 में बना, जबकि जर्नल 1879 से छप रहा है।"))

    def test_hindi_digits_are_checked_like_any_number(self):
        self.assertTrue(self.hi("btmsjournal.com एक असली जर्नल का क्लोन है। इसका डोमेन २०२४ में बना, जबकि जर्नल १८७९ से छप रहा है।"))
        self.assertIsNone(self.hi("btmsjournal.com एक असली जर्नल का क्लोन है और इसने ३०० शोधार्थियों को फँसाया है।"))

    def test_invented_site_is_dropped(self):
        self.assertIsNone(self.hi("btmsjournal.com एक असली जर्नल का क्लोन है। असली जर्नल के लिए realmath.org खोलिए।"))

    def test_english_reply_is_dropped(self):
        self.assertIsNone(self.hi("btmsjournal.com is a clone. Its domain dates from 2024, but the journal began in 1879."))

    def test_fraud_and_money_words_are_dropped(self):
        for s in ("btmsjournal.com एक क्लोन है और यह धोखाधड़ी करने वालों की फ़र्ज़ी साइट है, जो 2024 में बनी।",
                  "btmsjournal.com एक असली जर्नल का क्लोन है, इसलिए कोई भुगतान मत कीजिए, यह 2024 में बनी साइट है।"):
            self.assertIsNone(self.hi(s))

    def test_probable_clone_must_keep_shayad_and_stay_unsure(self):
        ok = "btmsjournal.com शायद असली जर्नल की साइट नहीं है, पर यह साबित नहीं हुआ है। इसका डोमेन 2024 में बना।"
        self.assertTrue(self.hi(ok, "likely_clone"))
        for bad in ("btmsjournal.com असली जर्नल की साइट नहीं है। इसका डोमेन 2024 में बना, जबकि जर्नल 1879 से है।",
                    "btmsjournal.com शायद क्लोन है। यह निश्चित रूप से असली जर्नल की साइट से अलग है, डोमेन 2024 का है।",
                    "btmsjournal.com शायद क्लोन है। यह असली जर्नल की साइट नहीं है, इसका डोमेन 2024 में बना।"):
            self.assertIsNone(self.hi(bad, "likely_clone"), bad)

    def test_known_clone_may_not_be_softened(self):
        self.assertIsNone(self.hi("btmsjournal.com शायद एक असली जर्नल का क्लोन है। इसका डोमेन 2024 में बना।"))

    def test_cant_confirm_may_not_take_a_side(self):
        self.assertTrue(self.hi("रिकॉर्ड में इतनी जानकारी नहीं है कि कहा जा सके कि btmsjournal.com असली है या क्लोन।", "unconfirmed"))
        self.assertIsNone(self.hi("btmsjournal.com एक क्लोन है। रिकॉर्ड में जर्नल 1879 से दर्ज है।", "unconfirmed"))
        self.assertIsNone(self.hi("रिकॉर्ड में पर्याप्त जानकारी नहीं है। वास्तविक साइट https://www.sciencedirect.com/journal/x है, जो 1879 से दर्ज है।", "unconfirmed"))

    def test_real_site_may_not_be_called_good(self):
        self.assertIsNone(self.hi("btmsjournal.com इस जर्नल की दर्ज साइट है और यह एक प्रतिष्ठित जर्नल है, जो 1879 से छप रहा है।", "match"))

    def test_off_the_list_is_not_proof_in_either_language(self):
        self.assertIsNone(self.hi("btmsjournal.com इस जर्नल की दर्ज साइट है। यह सूची में नहीं है, इसलिए यह क्लोन नहीं माना जाता।", "match"))
        self.assertTrue(self.hi("btmsjournal.com इस जर्नल की दर्ज साइट है। यह साइट ज्ञात क्लोनों की सूची में नहीं है।", "match"))
        self.assertIsNone(ai.accept_explanation("btmsjournal.com is on record for the journal, so it is not a clone.", "match", FACTS))

    def test_every_verdict_has_hindi_wording(self):
        from kasauti import check, hindi
        self.assertEqual(set(hindi.ADVICE), set(check.ADVICE))
        for v, n in check.ADVICE.items():
            self.assertEqual(len(hindi.ADVICE[v]), len(n))
            if v != "need_issn":  # advice only, not a verdict
                self.assertIn("x.org", hindi.headline({"verdict": v, "site": "x.org", "headline": ""}))

if __name__ == "__main__":
    unittest.main()
