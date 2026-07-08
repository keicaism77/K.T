"""見積書ファイル（CSV / Excel）を読み込んで Estimate に変換する。

CSV は標準ライブラリのみで読める。Excel(.xlsx) は openpyxl があれば対応する
（無い場合は分かりやすいエラーで CSV への変換を促す）。

列名は日本語の揺れを吸収するため、エイリアス表で正規化する。
"""

from __future__ import annotations

import csv
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .models import Estimate, EstimateLine

# 列名のゆらぎを正規化するためのエイリアス。
# キー: 内部の正規名、値: 見積書で使われがちな見出しの候補。
COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    "category": ("大分類", "工種区分", "分類", "科目"),
    "item": ("項目", "名称", "工種", "品名", "摘要", "工事項目"),
    "spec": ("規格", "仕様", "規格・仕様", "サイズ"),
    "unit": ("単位",),
    "quantity": ("数量", "数量計", "員数"),
    "unit_price": ("単価", "単価(円)", "設計単価"),
    "amount": ("金額", "金額(円)", "合計金額", "計"),
    "note": ("備考", "摘要備考", "メモ"),
}


class LoaderError(Exception):
    """読み込み時のエラー。"""


def _to_decimal(value: str) -> Decimal:
    """カンマや円記号、空白を除去して Decimal に変換する。空欄は 0。"""
    if value is None:
        return Decimal("0")
    cleaned = (
        str(value)
        .replace(",", "")
        .replace("¥", "")
        .replace("円", "")
        .replace("　", "")  # 全角スペース
        .strip()
    )
    if cleaned == "" or cleaned == "-":
        return Decimal("0")
    try:
        return Decimal(cleaned)
    except InvalidOperation as exc:
        raise LoaderError(f"数値に変換できません: {value!r}") from exc


def _build_header_map(header: list[str]) -> dict[str, int]:
    """ヘッダ行から {正規名: 列インデックス} を作る。"""
    index_of: dict[str, int] = {}
    for col_idx, raw in enumerate(header):
        name = (raw or "").replace("　", "").strip()
        for canonical, aliases in COLUMN_ALIASES.items():
            if canonical in index_of:
                continue
            if name == canonical or name in aliases:
                index_of[canonical] = col_idx
                break
    return index_of


def _rows_to_estimate(
    rows: list[list[str]], *, source_path: str, title: str
) -> Estimate:
    if not rows:
        raise LoaderError("空のファイルです。")

    header_map = _build_header_map(rows[0])
    for required in ("item", "quantity", "unit_price", "amount"):
        if required not in header_map:
            raise LoaderError(
                f"必須列『{required}』の見出しが見つかりません。"
                f"認識した列: {sorted(header_map)}"
            )

    estimate = Estimate(source_path=source_path, title=title)
    line_no = 0
    for raw in rows[1:]:
        # 完全な空行はスキップ
        if not any((c or "").strip() for c in raw):
            continue

        def cell(name: str) -> str:
            idx = header_map.get(name)
            if idx is None or idx >= len(raw):
                return ""
            return raw[idx] or ""

        item = cell("item").strip()
        # 小計・合計行など、項目名が無い集計行はスキップ
        if item == "":
            continue

        line_no += 1
        estimate.lines.append(
            EstimateLine(
                row=line_no,
                item=item,
                spec=cell("spec").strip(),
                unit=cell("unit").strip(),
                quantity=_to_decimal(cell("quantity")),
                unit_price=_to_decimal(cell("unit_price")),
                amount=_to_decimal(cell("amount")),
                category=cell("category").strip(),
                note=cell("note").strip(),
            )
        )

    if not estimate.lines:
        raise LoaderError("明細行が1件も読み込めませんでした。")
    return estimate


def load_csv(path: str | Path) -> Estimate:
    p = Path(path)
    with p.open(encoding="utf-8-sig", newline="") as f:
        rows = [list(r) for r in csv.reader(f)]
    return _rows_to_estimate(rows, source_path=str(p), title=p.stem)


def load_xlsx(path: str | Path) -> Estimate:
    try:
        from openpyxl import load_workbook
    except ModuleNotFoundError as exc:
        raise LoaderError(
            "Excel(.xlsx) の読み込みには openpyxl が必要です。"
            "`pip install openpyxl` を実行するか、CSVに変換してください。"
        ) from exc

    p = Path(path)
    wb = load_workbook(p, read_only=True, data_only=True)
    ws = wb.active
    rows = [
        ["" if c is None else str(c) for c in row]
        for row in ws.iter_rows(values_only=True)
    ]
    return _rows_to_estimate(rows, source_path=str(p), title=p.stem)


def load(path: str | Path) -> Estimate:
    """拡張子から読み込み方法を判別する。"""
    p = Path(path)
    suffix = p.suffix.lower()
    if suffix in (".csv", ".txt"):
        return load_csv(p)
    if suffix in (".xlsx", ".xlsm"):
        return load_xlsx(p)
    raise LoaderError(f"未対応の拡張子です: {suffix}（.csv か .xlsx を指定してください）")
