"""査定の基準となるマスタデータ（社内標準単価・標準項目）を扱う。

- 単価マスタ: 項目名 → 標準単価と許容レンジ。実績・相場と照合する。
- 標準項目マスタ: 工事種別ごとに「本来あるべき項目」を定義し、網羅性チェックに使う。

いずれも CSV から読める。指定が無い場合は同梱のサンプルにフォールバックする。
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from .loader import _to_decimal

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"


@dataclass
class PriceStandard:
    """1項目分の標準単価と許容レンジ。"""

    item: str
    unit: str
    standard_price: Decimal
    low: Decimal   # これ未満は「安すぎ（品質・拾い漏れ懸念）」
    high: Decimal  # これ超は「高すぎ」

    def evaluate(self, price: Decimal) -> str | None:
        """単価を評価。問題なければ None、あれば説明文を返す。"""
        if price > self.high:
            over = (price / self.standard_price - 1) * 100
            return f"標準単価 {self.standard_price:,} 円/{self.unit} を {over:.0f}% 上回っています"
        if price < self.low:
            under = (1 - price / self.standard_price) * 100
            return f"標準単価 {self.standard_price:,} 円/{self.unit} を {under:.0f}% 下回っています"
        return None


class PriceBook:
    """単価マスタ。項目名の部分一致で標準単価を引く。"""

    def __init__(self, standards: list[PriceStandard]):
        self._standards = standards

    def match(self, item: str) -> PriceStandard | None:
        """明細項目名に最も適合する標準を返す。

        マスタの項目名が明細項目名に含まれる（部分一致）ものを採用。
        複数該当する場合は、より長い（=具体的な）項目名を優先する。
        """
        candidates = [s for s in self._standards if s.item in item]
        if not candidates:
            return None
        return max(candidates, key=lambda s: len(s.item))

    @classmethod
    def from_csv(cls, path: str | Path) -> "PriceBook":
        standards: list[PriceStandard] = []
        with Path(path).open(encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                std = _to_decimal(r.get("標準単価", "0"))
                # レンジ列が空なら標準単価の ±20% を既定レンジとする
                low_raw = (r.get("下限") or "").strip()
                high_raw = (r.get("上限") or "").strip()
                low = _to_decimal(low_raw) if low_raw else (std * Decimal("0.8")).quantize(Decimal("1"))
                high = _to_decimal(high_raw) if high_raw else (std * Decimal("1.2")).quantize(Decimal("1"))
                standards.append(
                    PriceStandard(
                        item=(r.get("項目") or "").strip(),
                        unit=(r.get("単位") or "").strip(),
                        standard_price=std,
                        low=low,
                        high=high,
                    )
                )
        return cls(standards)

    @classmethod
    def default(cls) -> "PriceBook":
        return cls.from_csv(DATA_DIR / "unit_price_master.csv")


class StandardItems:
    """標準項目マスタ。大分類ごとに必須項目キーワードを持つ。"""

    def __init__(self, required: dict[str, list[str]]):
        # {大分類: [必須項目キーワード, ...]}
        self._required = required

    @property
    def categories(self) -> list[str]:
        return list(self._required)

    def required_for(self, category: str) -> list[str]:
        return self._required.get(category, [])

    @classmethod
    def from_csv(cls, path: str | Path) -> "StandardItems":
        required: dict[str, list[str]] = {}
        with Path(path).open(encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                cat = (r.get("大分類") or "").strip()
                item = (r.get("必須項目") or "").strip()
                if cat and item:
                    required.setdefault(cat, []).append(item)
        return cls(required)

    @classmethod
    def default(cls) -> "StandardItems":
        return cls.from_csv(DATA_DIR / "standard_items.csv")
