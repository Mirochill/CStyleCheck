"""Regression tests for case-pattern handling.

Issue #74:
`lower` and `upper` styles incorrectly accepted underscores because the
regex patterns were identical to `lower_snake` and `upper_snake`.
"""

import unittest

from src.cstylecheck import matches_case


class TestCasePatterns(unittest.TestCase):
    """Validate strict lower/upper case styles."""

    def test_lower_rejects_underscore(self):
        self.assertFalse(matches_case("bad_name", "lower"))

    def test_lower_accepts_alphanumeric(self):
        self.assertTrue(matches_case("goodname1", "lower"))

    def test_upper_rejects_underscore(self):
        self.assertFalse(matches_case("BAD_NAME", "upper"))

    def test_upper_accepts_alphanumeric(self):
        self.assertTrue(matches_case("GOODNAME1", "upper"))

    def test_lower_snake_still_accepts_underscore(self):
        self.assertTrue(matches_case("good_name", "lower_snake"))

    def test_upper_snake_still_accepts_underscore(self):
        self.assertTrue(matches_case("GOOD_NAME", "upper_snake"))
