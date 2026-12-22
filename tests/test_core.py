"""One test per rule in the core logic. No network: `python3 -m unittest discover tests`."""
import time
import unittest

from kasauti import domains, issn, reader, verdict

RW = {"available": True, "page": "rw", "entries": [{
    "clone_title": "Bulletin of Mathematical Sciences", "clone_hosts": ["btmsjournal.com"],
    "clone_issns": ["0007-4497"], "original_title": "Bulletin des Sciences Mathématiques",
    "original_issns": ["0007-4497"], "original_url": "https://www.sciencedirect.com/journal/bulletin-des-sciences-mathematiques"}]}
JOURNAL = {"status": "found", "title": "Bulletin des Sciences Mathématiques", "publisher": "Elsevier BV",
           "first_year": 1879, "issns": ["0007-4497"], "found_in": ["OpenAlex"], "link": "x",
           "homepages": [{"url": "https://www.journals.elsevier.com/bulletin-des-sciences-mathematiques", "source": "OpenAlex", "link": "x"}],
           "flagged_hijacked": False}
NO_FIELDS = {"pressure": [], "turnaround": None}


def facts(**kw):
    base = {"site": None, "issn": "0007-4497", "issn_valid": True, "journal": JOURNAL, "whois": None, "rw": RW}
    return base | kw


class Issn(unittest.TestCase):
    def test_check_digit(self):
        self.assertTrue(issn.is_valid("0007-4497"))
        self.assertTrue(issn.is_valid("2434-561X"))
        self.assertFalse(issn.is_valid("0007-4498"))

    def test_find_skips_phone_numbers(self):
        self.assertEqual(issn.find_all("ISSN: 0007-4497, call 98765432"), ["0007-4497"])

    def test_find_keeps_bad_check_digit_when_hyphenated(self):
        self.assertEqual(issn.find_all("ISSN 1234-5678"), ["1234-5678"])


class Domains(unittest.TestCase):
    def test_registered(self):
        self.assertEqual(domains.registered("www.journals.elsevier.com"), "elsevier.com")
        self.assertEqual(domains.registered("journal.iitd.ac.in"), "iitd.ac.in")

    def test_shared_endings_are_not_sites(self):
        self.assertEqual(domains.registered("revista.uce.edu.ec"), "uce.edu.ec")
        self.assertFalse(domains.same_site("a.edu.ec", "b.edu.ec"))
        self.assertFalse(domains.same_site("gov.br", "gov.br"))
        self.assertFalse(domains.same_site("real.wordpress.com", "fake.wordpress.com"))
        self.assertTrue(domains.same_site("www.x.edu.ec", "ojs.x.edu.ec"))

    def test_publisher_family(self):
        self.assertTrue(domains.same_site("sciencedirect.com", "journals.elsevier.com"))
        self.assertFalse(domains.same_site("btmsjournal.com", "journals.elsevier.com"))

    def test_find_hosts(self):
        linked, mail = domains.find_hosts("Submit at https://btmsjournal.com/submit or www.x-journal.org. Mail ed@btms-mail.com")
        self.assertEqual(linked, ["btmsjournal.com", "x-journal.org"])
        self.assertEqual(mail, ["btms-mail.com"])

    def test_version_numbers_are_not_hosts(self):
        self.assertEqual(domains.find_hosts("Vol.12 No.3 pp.4-9 e.g. this")[0], [])


class Reader(unittest.TestCase):
    EMAIL = ("Dear Dr. Sharma, your manuscript is accepted in Bulletin des Sciences Mathématiques (ISSN 0007-4497), "
             "a Scopus indexed journal. Kindly pay the fee of Rs. 4,500 by UPI before Friday. It will be published "
             "within 3 days. Submit at https://btmsjournal.com/submit Regards, editor.btms@gmail.com")

    def test_fields(self):
        f = reader.read(self.EMAIL)
        self.assertEqual(f["hosts"], ["btmsjournal.com"])
        self.assertEqual(f["issns"], ["0007-4497"])
        self.assertEqual(f["titles"][0], "Bulletin des Sciences Mathématiques")
        self.assertEqual(f["fees"], ["Rs. 4,500"])
        self.assertEqual(f["turnaround"], "within 3 days")
        self.assertEqual({p["kind"] for p in f["pressure"]}, {"personal_pay", "index_claim", "deadline"})

    def test_everything_read_is_in_the_text(self):
        f = reader.read(self.EMAIL)
        for value in f["titles"] + f["fees"] + f["issns"] + [f["turnaround"]] + [p["quote"] for p in f["pressure"]]:
            self.assertIn(value, self.EMAIL)

    def test_webmail_is_not_the_journal_site(self):
        self.assertEqual(reader.read("write to editor@gmail.com")["mail_hosts"], [])

    def test_hostile_input_is_fast(self):
        start = time.time()
        for text in ("a." * 10000, "http://" + "a" * 19000, "1234-567" * 2500, "Aa " * 6000 + "of " * 600, "₹" + "1," * 9000):
            reader.read(text)
        self.assertLess(time.time() - start, 0.5)


class Verdict(unittest.TestCase):
    def test_listed_site_is_a_clone(self):
        v = verdict.decide(NO_FIELDS, facts(site="btmsjournal.com"))
        self.assertEqual(v["verdict"], "clone")
        self.assertIn("sciencedirect.com", v["real_site"])

    def test_registered_site_matches(self):
        v = verdict.decide(NO_FIELDS, facts(site="sciencedirect.com", whois={"status": "found", "registered": "1997-03-12"}))
        self.assertEqual(v["verdict"], "match")
        self.assertNotIn("warn", [r["status"] for r in v["rows"]])

    def test_mismatch_alone_is_not_enough(self):
        v = verdict.decide(NO_FIELDS, facts(site="other.org", rw=dict(RW, entries=[]),
                                            whois={"status": "found", "registered": "1998-01-01"}))
        self.assertEqual(v["verdict"], "unconfirmed")

    def test_mismatch_plus_new_domain_is_likely_clone(self):
        v = verdict.decide(NO_FIELDS, facts(site="other.org", rw=dict(RW, entries=[]),
                                            whois={"status": "found", "registered": "2024-09-01"}))
        self.assertEqual(v["verdict"], "likely_clone")

    def test_mismatch_plus_cloned_before_is_likely_clone(self):
        v = verdict.decide(NO_FIELDS, facts(site="other.org", whois={"status": "error"}))
        self.assertEqual(v["verdict"], "likely_clone")

    def test_old_journal_is_measured_from_the_web_era(self):
        row = verdict.rule_domain_age("x.org", {"status": "found", "registered": "1997-03-12"}, JOURNAL)
        self.assertEqual(row["status"], "neutral")

    def test_site_named_real_by_the_list_matches(self):
        j = dict(JOURNAL, homepages=[{"url": "https://old-home.org/", "source": "OpenAlex", "link": None}])
        v = verdict.decide(NO_FIELDS, facts(site="sciencedirect.com", journal=j,
                                            whois={"status": "found", "registered": "2024-09-01"}))
        self.assertEqual(v["verdict"], "match")
        self.assertIn("Retraction Watch", v["headline"])
        self.assertNotIn("bad", [r["status"] for r in v["rows"]])

    def test_named_real_needs_the_same_journal(self):
        j = dict(JOURNAL, issns=["2008-3645"], homepages=[])
        v = verdict.decide(NO_FIELDS, facts(site="sciencedirect.com", journal=j, issn="2008-3645"))
        self.assertEqual(v["verdict"], "unconfirmed")

    def test_listed_beats_named_real(self):
        e = dict(RW["entries"][0], original_url="https://btmsjournal.com/")
        self.assertEqual(verdict.decide(NO_FIELDS, facts(site="btmsjournal.com", rw=dict(RW, entries=[e])))["verdict"], "clone")

    def test_no_homepage_on_record_is_unconfirmed(self):
        j = dict(JOURNAL, homepages=[])
        v = verdict.decide(NO_FIELDS, facts(site="other.org", journal=j, rw=dict(RW, entries=[]),
                                            whois={"status": "found", "registered": "2024-09-01"}))
        self.assertEqual(v["verdict"], "unconfirmed")

    def test_no_site_is_unconfirmed_and_shows_the_real_one(self):
        v = verdict.decide(NO_FIELDS, facts())
        self.assertEqual(v["verdict"], "unconfirmed")
        self.assertIn("elsevier.com", v["real_site"])

    def test_list_down_is_said_out_loud(self):
        v = verdict.decide(NO_FIELDS, facts(site="btmsjournal.com", rw={"available": False, "entries": []}))
        self.assertEqual(v["rows"][0]["status"], "unknown")
        self.assertNotEqual(v["verdict"], "clone")

    def test_bad_check_digit_warns(self):
        self.assertEqual(verdict.rule_issn("0007-4498", False)["status"], "warn")

    def test_dead_domain_warns(self):
        self.assertEqual(verdict.rule_domain_age("x.org", {"status": "not_registered"}, JOURNAL)["status"], "warn")

    def test_pressure_never_decides(self):
        f = {"pressure": [{"kind": "guaranteed", "quote": "guaranteed acceptance"}], "turnaround": None}
        v = verdict.decide(f, facts(site="sciencedirect.com"))
        self.assertEqual(v["verdict"], "match")
        self.assertEqual(v["rows"][-1]["status"], "note")



class FirstYear(unittest.TestCase):
    def test_a_blank_1970_date_is_ignored(self):
        from kasauti.sources import _first_year as f
        self.assertEqual(f([1970, 2012, 2013]), 2012)
        self.assertEqual(f([1970, 1971, 1972]), 1970)
        self.assertEqual(f([1970]), 1970)
        self.assertIsNone(f([]))


class TitleMatch(unittest.TestCase):
    def test_accents_and_case_do_not_matter(self):
        from kasauti.sources import _norm_title as n
        self.assertEqual(n("bulletin des sciences mathematiques"), n("Bulletin des Sciences Mathématiques"))

    def test_other_scripts_do_not_all_look_alike(self):
        from kasauti.sources import _norm_title as n
        self.assertNotEqual(n("Вестник"), n("Известия"))
        self.assertTrue(n("学报"))




class BareLink(unittest.TestCase):
    RW = {"available": True, "entries": [], "updated": "x"}

    def run_with(self, homepage, text="https://www.nature.com/nature/"):
        from kasauti import check, sources
        rec = {"https://api.openalex.org/sources?per-page=5&search=nature":
               [200, {"results": [{"display_name": "Nature", "homepage_url": homepage, "issn": ["0028-0836"], "first_publication_year": 1869}]}]}
        return check.check(text, fetcher=sources.Replay(rec), rw_data=self.RW)

    def test_names_come_from_the_link_only(self):
        from kasauti import check
        self.assertEqual(check.link_names("https://www.nature.com/nature/"), ["nature"])
        self.assertEqual(check.link_names("https://www.thelancet.com/journals/lancet/home"), ["lancet"])
        self.assertEqual(check.link_names("see https://www.nature.com/nature/ please"), [])

    def test_guess_confirms_when_the_registry_holds_that_site(self):
        self.assertEqual(self.run_with("https://www.nature.com/nature/")["verdict"], "match")

    def test_guess_never_accuses(self):
        r = self.run_with("https://real-nature.org/")
        self.assertEqual((r["verdict"], r["journal"], r["advice_id"]), ("unconfirmed", None, "need_issn"))



class NoSuchRegistry(unittest.TestCase):
    def test_a_country_without_date_lookups_is_unknown_not_unregistered(self):
        from kasauti import sources
        listing = [200, {"services": [[["in"], ["https://x/"]]]}]
        rec = {sources.RDAP_LIST: listing, "https://rdap.org/domain/google.de": [404, None], "https://rdap.org/domain/gone.in": [404, None]}
        sources._rdap_tlds.clear()
        self.assertEqual(sources.rdap(sources.Replay(rec), "google.de")["status"], "error")
        self.assertEqual(sources.rdap(sources.Replay(rec), "gone.in")["status"], "not_registered")
        sources._rdap_tlds.clear()

if __name__ == "__main__":
    unittest.main()
