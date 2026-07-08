"""査定ルールの単体テスト（標準ライブラリの unittest のみで実行可能）。"""

from __future__ import annotations

import unittest
from decimal import Decimal

from mitsumori_satei import checks
from mitsumori_satei.masters import PriceBook, PriceStandard, StandardItems
from mitsumori_satei.models import Estimate, EstimateLine, Severity


def line(**kw) -> EstimateLine:
    base = dict(row=1, item="項目", quantity=Decimal("1"), unit_price=Decimal("100"), amount=Decimal("100"))
    base.update(kw)
    return EstimateLine(**base)  # type: ignore[arg-type]


class TestMath(unittest.TestCase):
    def test_math_ok(self):
        est = Estimate(lines=[line(quantity=Decimal("10"), unit_price=Decimal("200"), amount=Decimal("2000"))])
        self.assertEqual(checks.check_line_math(est), [])

    def test_math_mismatch_flagged(self):
        est = Estimate(lines=[line(quantity=Decimal("10"), unit_price=Decimal("200"), amount=Decimal("2500"))])
        findings = checks.check_line_math(est)
        self.assertEqual(len(findings), 1)
        self.assertIs(findings[0].severity, Severity.HIGH)
        self.assertEqual(findings[0].impact, Decimal("500"))

    def test_rounding_tolerated(self):
        # 1円以内の差は許容
        est = Estimate(lines=[line(quantity=Decimal("3"), unit_price=Decimal("33.3"), amount=Decimal("100"))])
        self.assertEqual(checks.check_line_math(est), [])


class TestTotal(unittest.TestCase):
    def test_total_mismatch(self):
        est = Estimate(
            lines=[line(amount=Decimal("1000")), line(row=2, amount=Decimal("2000"))],
            stated_total=Decimal("3500"),
        )
        findings = checks.check_total(est)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].impact, Decimal("500"))

    def test_no_stated_total_no_finding(self):
        est = Estimate(lines=[line(amount=Decimal("1000"))])
        self.assertEqual(checks.check_total(est), [])


class TestMissingValues(unittest.TestCase):
    def test_zero_quantity_and_price(self):
        est = Estimate(lines=[line(quantity=Decimal("0"), unit_price=Decimal("0"), unit="m2")])
        findings = checks.check_missing_values(est)
        cats = {f.category for f in findings}
        self.assertIn("数量", cats)
        self.assertIn("単価", cats)

    def test_missing_unit_is_low(self):
        est = Estimate(lines=[line(unit="")])
        findings = [f for f in checks.check_missing_values(est) if "単位" in f.message]
        self.assertEqual(len(findings), 1)
        self.assertIs(findings[0].severity, Severity.LOW)


class TestUnitPrice(unittest.TestCase):
    def setUp(self):
        self.book = PriceBook([
            PriceStandard("鉄筋 D13", "t", Decimal("145000"), Decimal("130000"), Decimal("165000")),
        ])

    def test_over_high_flagged(self):
        est = Estimate(lines=[line(item="鉄筋 D13 SD295", quantity=Decimal("12"), unit_price=Decimal("190000"), amount=Decimal("2280000"))])
        findings = checks.check_unit_price(est, self.book)
        self.assertEqual(len(findings), 1)
        self.assertIs(findings[0].severity, Severity.HIGH)  # 影響 54万円 ≥ 10万
        self.assertEqual(findings[0].impact, Decimal("540000"))

    def test_within_range_ok(self):
        est = Estimate(lines=[line(item="鉄筋 D13", unit_price=Decimal("150000"))])
        self.assertEqual(checks.check_unit_price(est, self.book), [])

    def test_unknown_item_skipped(self):
        est = Estimate(lines=[line(item="謎の工事", unit_price=Decimal("999999"))])
        self.assertEqual(checks.check_unit_price(est, self.book), [])


class TestCompleteness(unittest.TestCase):
    def test_missing_required_item(self):
        std = StandardItems({"躯体工事": ["掘削", "埋戻し", "鉄筋"]})
        est = Estimate(lines=[
            line(item="土工事 掘削", category="躯体工事"),
            line(row=2, item="鉄筋 D13", category="躯体工事"),
        ])
        findings = checks.check_completeness(est, std)
        # 埋戻し が欠落
        self.assertEqual(len(findings), 1)
        self.assertIn("埋戻し", findings[0].message)

    def test_category_not_present_not_required(self):
        std = StandardItems({"電気設備工事": ["分電盤"]})
        est = Estimate(lines=[line(item="土工事", category="躯体工事")])
        # 電気設備工事の明細が無いので要求しない
        self.assertEqual(checks.check_completeness(est, std), [])


class TestRunAllSorting(unittest.TestCase):
    def test_sorted_by_severity(self):
        est = Estimate(lines=[
            line(item="不明項目", quantity=Decimal("10"), unit_price=Decimal("200"), amount=Decimal("2500"), unit=""),
        ])
        findings = checks.run_all(est, price_book=PriceBook([]), standard=StandardItems({}))
        ranks = [f.severity.rank for f in findings]
        self.assertEqual(ranks, sorted(ranks, reverse=True))


if __name__ == "__main__":
    unittest.main()
