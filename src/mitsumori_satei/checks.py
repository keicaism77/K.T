"""査定ルール本体。

Estimate を受け取り、Finding のリストを返す。ルールは独立した関数として並べ、
run_all() でまとめて実行する。各ルールは純粋関数（副作用なし）。
"""

from __future__ import annotations

from decimal import Decimal

from .masters import PriceBook, StandardItems
from .models import Estimate, Finding, Severity

# 数量×単価と金額の許容誤差（端数処理の差を吸収）。
AMOUNT_TOLERANCE = Decimal("1")


def check_line_math(estimate: Estimate) -> list[Finding]:
    """各明細の 数量×単価=金額 を検算する。"""
    findings: list[Finding] = []
    for line in estimate.lines:
        diff = (line.amount - line.expected_amount).copy_abs()
        if diff > AMOUNT_TOLERANCE:
            findings.append(
                Finding(
                    severity=Severity.HIGH,
                    category="計算",
                    row=line.row,
                    item=line.item,
                    impact=line.amount - line.expected_amount,
                    message=(
                        f"金額不整合: 数量 {line.quantity:,} × 単価 {line.unit_price:,} "
                        f"= {line.expected_amount:,} のはずが、記載は {line.amount:,} 円"
                        f"（差 {line.amount - line.expected_amount:+,} 円）"
                    ),
                )
            )
    return findings


def check_total(estimate: Estimate) -> list[Finding]:
    """明細合計と、見積書記載の合計金額の整合を確認する。"""
    findings: list[Finding] = []
    if estimate.stated_total is None:
        return findings
    diff = estimate.stated_total - estimate.subtotal
    if diff.copy_abs() > AMOUNT_TOLERANCE:
        findings.append(
            Finding(
                severity=Severity.HIGH,
                category="計算",
                impact=diff,
                message=(
                    f"合計金額不整合: 明細合計 {estimate.subtotal:,} 円に対し、"
                    f"記載の合計は {estimate.stated_total:,} 円（差 {diff:+,} 円）"
                ),
            )
        )
    return findings


def check_missing_values(estimate: Estimate) -> list[Finding]:
    """数量・単価・金額の欠落や 0、マイナスを検出する。"""
    findings: list[Finding] = []
    for line in estimate.lines:
        if line.quantity <= 0:
            findings.append(
                Finding(
                    severity=Severity.MEDIUM,
                    category="数量",
                    row=line.row,
                    item=line.item,
                    message=f"数量が 0 または未記入です（数量={line.quantity}）",
                )
            )
        if line.unit_price <= 0:
            findings.append(
                Finding(
                    severity=Severity.MEDIUM,
                    category="単価",
                    row=line.row,
                    item=line.item,
                    message=f"単価が 0 または未記入です（単価={line.unit_price}）",
                )
            )
        if not line.unit:
            findings.append(
                Finding(
                    severity=Severity.LOW,
                    category="数量",
                    row=line.row,
                    item=line.item,
                    message="単位が未記入です",
                )
            )
    return findings


def check_unit_price(estimate: Estimate, price_book: PriceBook) -> list[Finding]:
    """社内標準単価と照合し、乖離を指摘する。"""
    findings: list[Finding] = []
    for line in estimate.lines:
        if line.unit_price <= 0:
            continue  # 欠落は check_missing_values 側で扱う
        std = price_book.match(line.item)
        if std is None:
            continue
        problem = std.evaluate(line.unit_price)
        if problem is None:
            continue
        # 標準単価との差分を金額影響として概算
        impact = (line.unit_price - std.standard_price) * line.quantity
        severity = Severity.HIGH if impact.copy_abs() >= 100_000 else Severity.MEDIUM
        findings.append(
            Finding(
                severity=severity,
                category="単価",
                row=line.row,
                item=line.item,
                impact=impact,
                message=f"単価乖離: {problem}（金額影響 概算 {impact:+,} 円）",
            )
        )
    return findings


def check_completeness(estimate: Estimate, standard: StandardItems) -> list[Finding]:
    """標準項目マスタと照合し、見積に含まれるべき項目の欠落を指摘する。

    明細に登場した大分類についてのみ、その必須項目が揃っているかを確認する
    （そもそも計上対象外の工種まで一律に要求しないため）。
    """
    findings: list[Finding] = []
    present_categories = {line.category for line in estimate.lines if line.category}
    all_item_text = " ".join(f"{l.item} {l.spec}" for l in estimate.lines)

    for category in standard.categories:
        if category not in present_categories:
            continue
        for required in standard.required_for(category):
            if required not in all_item_text:
                findings.append(
                    Finding(
                        severity=Severity.MEDIUM,
                        category="網羅性",
                        item=required,
                        message=(
                            f"『{category}』に計上されているべき項目"
                            f"『{required}』が見当たりません（拾い漏れの可能性）"
                        ),
                    )
                )
    return findings


def run_all(
    estimate: Estimate,
    *,
    price_book: PriceBook | None = None,
    standard: StandardItems | None = None,
) -> list[Finding]:
    """全ルールを実行し、重要度→行番号順にソートして返す。"""
    price_book = price_book or PriceBook.default()
    standard = standard or StandardItems.default()

    findings: list[Finding] = []
    findings += check_line_math(estimate)
    findings += check_total(estimate)
    findings += check_missing_values(estimate)
    findings += check_unit_price(estimate, price_book)
    findings += check_completeness(estimate, standard)

    findings.sort(key=lambda f: f.sort_key())
    return findings
