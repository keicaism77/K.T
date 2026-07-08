"""査定結果を Markdown レポートに整形する。"""

from __future__ import annotations

from decimal import Decimal

from .models import Estimate, Finding, Severity

_SEVERITY_MARK = {
    Severity.HIGH: "🔴 重大",
    Severity.MEDIUM: "🟡 要確認",
    Severity.LOW: "⚪ 参考",
}


def _yen(value: Decimal | None) -> str:
    if value is None:
        return "—"
    return f"{value:,} 円"


def build_report(estimate: Estimate, findings: list[Finding], *, llm_comment: str = "") -> str:
    lines: list[str] = []
    a = lines.append

    a(f"# 見積査定レポート：{estimate.title or '（無題）'}")
    a("")
    a(f"- 対象ファイル: `{estimate.source_path}`")
    a(f"- 明細件数: {len(estimate.lines)} 件")
    a(f"- 明細合計（税抜）: **{_yen(estimate.subtotal)}**")
    a(f"- 消費税（{estimate.tax_rate * 100:.0f}%）: {_yen(estimate.tax)}")
    a(f"- 税込合計: **{_yen(estimate.total_with_tax)}**")
    if estimate.stated_total is not None:
        a(f"- 見積書記載の合計（税抜）: {_yen(estimate.stated_total)}")
    a("")

    # サマリ
    counts = {sev: 0 for sev in Severity}
    total_impact = Decimal("0")
    for f in findings:
        counts[f.severity] += 1
        if f.impact is not None:
            total_impact += f.impact

    a("## 査定サマリ")
    a("")
    a(f"- {_SEVERITY_MARK[Severity.HIGH]}: {counts[Severity.HIGH]} 件")
    a(f"- {_SEVERITY_MARK[Severity.MEDIUM]}: {counts[Severity.MEDIUM]} 件")
    a(f"- {_SEVERITY_MARK[Severity.LOW]}: {counts[Severity.LOW]} 件")
    a(f"- 金額影響（指摘の合算・概算）: **{total_impact:+,} 円**")
    a("")
    if not findings:
        a("> 指摘事項はありません。計算・単価・網羅性の基本チェックを通過しました。")
        a("")

    # 指摘一覧
    if findings:
        a("## 指摘事項")
        a("")
        a("| 重要度 | 種別 | 行 | 項目 | 内容 | 金額影響 |")
        a("| --- | --- | --- | --- | --- | --- |")
        for f in findings:
            row = str(f.row) if f.row is not None else "—"
            impact = f"{f.impact:+,}" if f.impact is not None else "—"
            # セル内改行・パイプをエスケープ
            msg = f.message.replace("|", "\\|").replace("\n", " ")
            item = (f.item or "—").replace("|", "\\|")
            a(f"| {_SEVERITY_MARK[f.severity]} | {f.category} | {row} | {item} | {msg} | {impact} |")
        a("")

    # LLM 講評（任意）
    if llm_comment.strip():
        a("## 査定コメント（AI講評）")
        a("")
        a(llm_comment.strip())
        a("")

    a("---")
    a("*本レポートはルールベースの自動査定結果です。最終判断は査定担当者が行ってください。*")
    return "\n".join(lines)
