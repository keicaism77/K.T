"""建築設計業務 見積査定エージェント — ドメインモデル。

見積書（明細の集まり）と、査定で見つかった指摘（Finding）を表すデータ構造を定義する。
金額計算は誤差を避けるため Decimal で扱う。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum


class Severity(str, Enum):
    """指摘の重要度。"""

    HIGH = "重大"      # 計算誤り・大幅な単価乖離など、金額に直結する
    MEDIUM = "要確認"  # 妥当性に疑義があり確認が必要
    LOW = "参考"       # 軽微・情報提供レベル

    @property
    def rank(self) -> int:
        return {"重大": 3, "要確認": 2, "参考": 1}[self.value]


@dataclass
class EstimateLine:
    """見積明細1行。

    Attributes:
        row: 元データ上の行番号（1始まり、ヘッダを除いた通し番号）。
        item: 工種・項目名（例: "鉄筋工事 D13"）。
        spec: 規格・仕様（任意）。
        unit: 単位（例: "m2", "t", "式"）。
        quantity: 数量。
        unit_price: 単価（円）。
        amount: 金額（円）。数量×単価で検算する対象。
        category: 大分類（例: "躯体工事"）。網羅性チェックに使う。
        note: 備考。
    """

    row: int
    item: str
    quantity: Decimal
    unit_price: Decimal
    amount: Decimal
    unit: str = ""
    spec: str = ""
    category: str = ""
    note: str = ""

    @property
    def expected_amount(self) -> Decimal:
        """数量×単価の理論値。"""
        return self.quantity * self.unit_price


@dataclass
class Finding:
    """査定で検出した1件の指摘。"""

    severity: Severity
    category: str          # 指摘の種別（"計算", "単価", "数量", "網羅性" など）
    message: str           # 指摘内容（人間向けの説明）
    row: int | None = None  # 対象の明細行（全体に対する指摘なら None）
    item: str = ""          # 対象項目名
    impact: Decimal | None = None  # 金額影響額（円、判明する場合）

    def sort_key(self) -> tuple[int, int]:
        # 重要度降順 → 行番号昇順
        return (-self.severity.rank, self.row if self.row is not None else 10**9)


@dataclass
class Estimate:
    """1件の見積書全体。"""

    lines: list[EstimateLine] = field(default_factory=list)
    title: str = ""            # 工事名など
    stated_total: Decimal | None = None  # 見積書に記載の合計金額（あれば）
    tax_rate: Decimal = Decimal("0.10")  # 消費税率（既定10%）
    source_path: str = ""

    @property
    def subtotal(self) -> Decimal:
        """明細金額の合計（税抜）。"""
        return sum((line.amount for line in self.lines), Decimal("0"))

    @property
    def tax(self) -> Decimal:
        return (self.subtotal * self.tax_rate).quantize(Decimal("1"))

    @property
    def total_with_tax(self) -> Decimal:
        return self.subtotal + self.tax
