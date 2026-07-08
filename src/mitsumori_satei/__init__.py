"""建築設計業務 見積査定エージェント。

見積書（CSV/Excel）を読み込み、計算・単価・網羅性の観点でルールベース査定を行い、
Markdown レポートを生成する。任意で Claude API による査定コメントを付与できる。
"""

from __future__ import annotations

from .models import Estimate, EstimateLine, Finding, Severity

__all__ = ["Estimate", "EstimateLine", "Finding", "Severity", "__version__"]
__version__ = "0.1.0"
