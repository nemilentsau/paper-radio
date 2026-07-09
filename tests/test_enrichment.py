import unittest

from paper_radio.discovery.enrichment import parse_venue_acceptance


class VenueAcceptanceTest(unittest.TestCase):
    def test_accepted_at_known_venue_returns_venue_and_year(self):
        self.assertEqual(parse_venue_acceptance("Accepted as oral at ICML 2026"), "ICML 2026")

    def test_to_appear_without_year_returns_bare_venue(self):
        self.assertEqual(parse_venue_acceptance("To appear in TMLR"), "TMLR")

    def test_submitted_to_is_not_acceptance(self):
        self.assertEqual(parse_venue_acceptance("Submitted to NeurIPS 2026"), "")

    def test_under_review_is_not_acceptance(self):
        self.assertEqual(parse_venue_acceptance("Under review at ICLR 2027"), "")

    def test_acceptance_marker_without_known_venue_returns_empty(self):
        self.assertEqual(parse_venue_acceptance("Accepted at the Workshop on Fun"), "")

    def test_marker_inside_larger_word_does_not_count(self):
        self.assertEqual(parse_venue_acceptance("Unaccepted draft mentioning ICML 2026"), "")

    def test_shorter_venue_name_does_not_capture_suffix_of_longer_venue(self):
        self.assertEqual(parse_venue_acceptance("Accepted at NAACL 2026"), "NAACL 2026")

    def test_empty_comment_returns_empty(self):
        self.assertEqual(parse_venue_acceptance(""), "")


if __name__ == "__main__":
    unittest.main()
