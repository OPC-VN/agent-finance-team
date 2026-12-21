from copy import deepcopy
from decimal import Overflow, localcontext
from pathlib import Path
import unittest

from finance_team.analysis import analyze_fixture
from finance_team.validation import parse_fixture, validate_fixture

FIXTURE = Path(__file__).parent / 'fixtures' / 'valid.json'


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        self.data = parse_fixture(FIXTURE.read_bytes())

    def analyze(self):
        return analyze_fixture(validate_fixture(self.data))

    def test_fixture_analysis_and_input_preservation(self):
        before = deepcopy(self.data)
        self.assertEqual(self.analyze(), {
            'status': 'needs_review',
            'finance': {'status': 'available', 'variance': '20.00', 'reason': None},
        })
        self.assertEqual(self.data, before)

    def test_decimal_exactness_zero_normalization_and_ambient_context(self):
        finance = self.data['finance']
        cases = [('0', '0.01', '-0.01'), ('-0', '0', '0.00'),
                 ('0001.20', '1.2', '0.00'),
                 ('999999999999999999.99', '-999999999999999999.99', '1999999999999999999.98'),
                 ('-999999999999999999.99', '999999999999999999.99', '-1999999999999999999.98')]
        with localcontext() as ctx:
            ctx.prec = 3
            for actual, budget, expected in cases:
                with self.subTest(actual=actual, budget=budget):
                    finance['actual'], finance['budget'] = actual, budget
                    self.assertEqual(self.analyze()['finance'], {'status': 'available', 'variance': expected, 'reason': None})

    def test_decimal_result_is_independent_of_caller_exponent_limits(self):
        finance = self.data['finance']
        finance['actual'] = '999999999999999999.99'
        finance['budget'] = '-999999999999999999.99'
        for trap in (True, False):
            with self.subTest(overflow_trap=trap), localcontext() as ctx:
                ctx.Emax = 9
                ctx.traps[Overflow] = trap
                before = ctx.copy()
                self.assertEqual(self.analyze()['finance'], {
                    'status': 'available', 'variance': '1999999999999999999.98', 'reason': None,
                })
                self.assertEqual((ctx.prec, ctx.Emin, ctx.Emax, ctx.rounding, ctx.clamp),
                                 (before.prec, before.Emin, before.Emax, before.rounding, before.clamp))
                self.assertEqual(ctx.traps, before.traps)
                self.assertEqual(ctx.flags, before.flags)

    def test_finance_reason_priority(self):
        f = self.data['finance']
        f.update(actual=None, budget=None, budget_period='other', budget_currency='USD', budget_unit='other')
        for mutation, expected in (({}, 'missing_actual'), ({'actual': '1'}, 'missing_budget'),
                                   ({'budget': '2'}, 'period_mismatch'), ({'budget_period': '2026'}, 'currency_mismatch'),
                                   ({'budget_currency': 'VND'}, 'unit_mismatch')):
            f.update(mutation)
            with self.subTest(reason=expected):
                self.assertEqual(self.analyze()['finance'], {'status': 'unknown', 'variance': None, 'reason': expected})

    def test_finance_matching_is_exact_without_unrequested_normalization(self):
        self.data['finance']['actual_period'] = ' 2026 '
        self.assertEqual(self.analyze()['finance']['reason'], 'period_mismatch')


if __name__ == '__main__':
    unittest.main()
