"""Claude API を使った査定コメント生成（任意機能）。

ルールベースの指摘（Finding）を材料に、査定担当者向けの講評を日本語で生成する。
anthropic SDK と認証（ANTHROPIC_API_KEY もしくは `ant auth login`）が揃っている
場合のみ動作する。無い場合は明確なメッセージを返し、レポート生成は継続する。

モデルは既定で claude-opus-4-8、adaptive thinking を使用。
"""

from __future__ import annotations

from decimal import Decimal

from .models import Estimate, Finding

DEFAULT_MODEL = "claude-opus-4-8"

SYSTEM_PROMPT = """あなたは建築設計事務所のベテラン積算・査定担当者です。
協力会社から提出された見積書に対する機械的なチェック結果を受け取り、
査定担当者が施主・上長への説明や、協力会社との金額交渉に使えるよう、
簡潔で実務的な講評をまとめます。

方針:
- 金額インパクトの大きい指摘を優先し、要点を先に述べる。
- 断定しすぎず、確認・交渉の余地がある点は「要確認」として扱う。
- 一般的な建築工事の相場観に照らして、機械チェックが見落としがちな観点
  （歩掛の妥当性、諸経費率、一式計上の妥当性など）があれば補足する。
- 最後に、査定担当者が次に取るべきアクションを箇条書きで示す。
- 見出しや箇条書きを使い、日本語で 400 字程度にまとめる。"""


class LLMUnavailable(Exception):
    """SDK 未導入・未認証など、LLM 連携が使えない状態。"""


def _findings_digest(estimate: Estimate, findings: list[Finding]) -> str:
    """LLM に渡す入力テキストを組み立てる。"""
    total_impact = sum((f.impact for f in findings if f.impact is not None), Decimal("0"))
    lines = [
        f"工事名: {estimate.title or '（無題）'}",
        f"明細件数: {len(estimate.lines)}",
        f"明細合計（税抜）: {estimate.subtotal:,} 円",
        f"税込合計: {estimate.total_with_tax:,} 円",
        f"指摘件数: {len(findings)}（金額影響 概算 {total_impact:+,} 円）",
        "",
        "■ 機械チェックによる指摘一覧:",
    ]
    if not findings:
        lines.append("（指摘なし）")
    for f in findings:
        row = f"行{f.row} " if f.row is not None else ""
        impact = f" [金額影響 {f.impact:+,}円]" if f.impact is not None else ""
        lines.append(f"- [{f.severity.value}/{f.category}] {row}{f.item}: {f.message}{impact}")
    return "\n".join(lines)


def generate_comment(
    estimate: Estimate,
    findings: list[Finding],
    *,
    model: str = DEFAULT_MODEL,
) -> str:
    """査定コメントを生成して返す。失敗時は LLMUnavailable を送出。"""
    try:
        import anthropic
    except ModuleNotFoundError as exc:
        raise LLMUnavailable(
            "anthropic SDK が見つかりません。`pip install anthropic` を実行してください。"
        ) from exc

    try:
        client = anthropic.Anthropic()
    except Exception as exc:  # 認証情報が無い場合など
        raise LLMUnavailable(f"Anthropic クライアントを初期化できません: {exc}") from exc

    digest = _findings_digest(estimate, findings)

    try:
        response = client.messages.create(
            model=model,
            max_tokens=1500,
            thinking={"type": "adaptive"},
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": digest}],
        )
    except anthropic.APIError as exc:
        raise LLMUnavailable(f"Claude API 呼び出しに失敗しました: {exc}") from exc

    parts = [block.text for block in response.content if block.type == "text"]
    return "\n".join(parts).strip()
