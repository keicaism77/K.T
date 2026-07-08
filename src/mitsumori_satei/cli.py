"""コマンドラインインターフェース。

使い方:
    python -m mitsumori_satei 見積書.csv
    python -m mitsumori_satei 見積書.xlsx --total 12345000 --ai -o report.md
"""

from __future__ import annotations

import argparse
import sys
from decimal import Decimal
from pathlib import Path

from . import checks, report
from .loader import LoaderError, load
from .masters import PriceBook, StandardItems
from .models import Severity


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="mitsumori-satei",
        description="建築設計業務の見積査定エージェント（計算・単価・網羅性チェック）",
    )
    p.add_argument("estimate", help="査定する見積書ファイル（.csv / .xlsx）")
    p.add_argument(
        "--total",
        type=str,
        default=None,
        help="見積書に記載の合計金額（税抜）。指定すると明細合計と照合します。",
    )
    p.add_argument(
        "--price-master",
        type=str,
        default=None,
        help="単価マスタCSV（未指定なら同梱のサンプルを使用）",
    )
    p.add_argument(
        "--items-master",
        type=str,
        default=None,
        help="標準項目マスタCSV（未指定なら同梱のサンプルを使用）",
    )
    p.add_argument(
        "--ai",
        action="store_true",
        help="Claude API で査定コメントを生成する（要 anthropic SDK / 認証）",
    )
    p.add_argument(
        "-o",
        "--output",
        type=str,
        default=None,
        help="レポートの出力先ファイル（未指定なら標準出力）",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        estimate = load(args.estimate)
    except LoaderError as exc:
        print(f"[エラー] 見積書を読み込めません: {exc}", file=sys.stderr)
        return 2

    if args.total is not None:
        from .loader import _to_decimal

        try:
            estimate.stated_total = _to_decimal(args.total)
        except LoaderError as exc:
            print(f"[エラー] --total の値が不正です: {exc}", file=sys.stderr)
            return 2

    price_book = (
        PriceBook.from_csv(args.price_master) if args.price_master else PriceBook.default()
    )
    standard = (
        StandardItems.from_csv(args.items_master)
        if args.items_master
        else StandardItems.default()
    )

    findings = checks.run_all(estimate, price_book=price_book, standard=standard)

    llm_comment = ""
    if args.ai:
        from .llm import LLMUnavailable, generate_comment

        try:
            llm_comment = generate_comment(estimate, findings)
        except LLMUnavailable as exc:
            print(f"[注意] AI講評はスキップしました: {exc}", file=sys.stderr)

    md = report.build_report(estimate, findings, llm_comment=llm_comment)

    if args.output:
        Path(args.output).write_text(md, encoding="utf-8")
        print(f"レポートを書き出しました: {args.output}", file=sys.stderr)
    else:
        print(md)

    # 重大な指摘があれば終了コード 1（CI等での検知用）
    has_high = any(f.severity is Severity.HIGH for f in findings)
    return 1 if has_high else 0


if __name__ == "__main__":
    raise SystemExit(main())
