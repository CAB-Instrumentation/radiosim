import unittest

from . import reference


class TestReference(unittest.TestCase):
    def test_results_match_reference(self):
        diffs = reference.differences(reference.compute(), reference.load())
        if diffs:
            self.fail(
                f'{len(diffs)} cases differ from the reference. If the change is '
                'intended: python -m tests.reference --update\n' + reference.report(diffs))
