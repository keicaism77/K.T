# 見積査定エージェント（mitsumori-satei）

建築設計業務で、協力会社・下請けから提出された**見積書を機械的に査定**するツールです。
CSV / Excel の見積書を読み込み、以下の観点でチェックして Markdown の査定レポートを出力します。

- **計算チェック** … 各明細の `数量 × 単価 = 金額`、および合計金額の整合
- **単価チェック** … 社内標準単価マスタと照合し、高すぎ／安すぎを金額影響つきで指摘
- **数量・記入チェック** … 数量0・単価0・単位未記入などの欠落
- **網羅性チェック** … 標準項目マスタと照合し、計上されるべき項目の拾い漏れを検出
- **（任意）AI講評** … Claude API で査定担当者向けの講評・交渉ポイントを生成

依存ゼロ（Python 標準ライブラリのみ）で動きます。Excel と AI 連携だけ任意の追加パッケージが要ります。

---

## クイックスタート

```bash
# 同梱のサンプル見積書を査定
python -m mitsumori_satei data/sample_estimate.csv
```

同梱サンプルには計算誤り・単価乖離・拾い漏れなどをわざと仕込んであるので、
どんな指摘が出るかすぐ確認できます。重大な指摘があると終了コード `1` を返すので、
CI やバッチのゲートにも組み込めます。

### レポートをファイルに出す

```bash
python -m mitsumori_satei data/sample_estimate.csv -o report.md
```

### 見積書記載の合計金額と照合する

```bash
python -m mitsumori_satei data/sample_estimate.csv --total 14669000
```

### AI 講評つき（要 Claude API）

```bash
pip install anthropic
export ANTHROPIC_API_KEY=sk-ant-...        # または `ant auth login`
python -m mitsumori_satei data/sample_estimate.csv --ai -o report.md
```

`anthropic` 未導入や未認証でも、AI講評だけスキップしてレポートは出力されます。

---

## インストール（任意）

`python -m mitsumori_satei ...` で直接動きますが、コマンドとして入れる場合:

```bash
pip install -e .            # 基本のみ
pip install -e ".[all]"     # Excel(.xlsx) + AI連携も
mitsumori-satei data/sample_estimate.csv
```

---

## 入力フォーマット

見積書 CSV / Excel の1行目を見出しとして読みます。列名の表記ゆれは自動で吸収します
（例：「項目」「名称」「工種」いずれも項目名として認識）。

| 内部名 | 認識する見出しの例 | 必須 |
| --- | --- | --- |
| 項目 | 項目 / 名称 / 工種 / 品名 / 摘要 | ✅ |
| 数量 | 数量 / 員数 | ✅ |
| 単価 | 単価 / 設計単価 | ✅ |
| 金額 | 金額 / 計 | ✅ |
| 大分類 | 大分類 / 工種区分 / 科目 | 網羅性チェックに使用 |
| 規格 | 規格 / 仕様 / サイズ | 任意 |
| 単位 | 単位 | 任意 |
| 備考 | 備考 / メモ | 任意 |

金額の `,`・`¥`・`円`・全角空白は自動で除去します。項目名が空の行（小計・合計行など）は読み飛ばします。

---

## マスタのカスタマイズ

査定基準は `data/` の CSV で差し替えられます。自社の基準に合わせて編集してください。

- **単価マスタ** `data/unit_price_master.csv`
  列: `項目, 単位, 標準単価, 下限, 上限`。下限・上限は空欄なら標準単価の ±20% を自動採用。
  項目名は見積の項目名との**部分一致**で引き当てます（例：マスタ「鉄筋 D13」→ 見積「鉄筋 D13 SD295」）。

- **標準項目マスタ** `data/standard_items.csv`
  列: `大分類, 必須項目`。見積に登場した大分類についてのみ、必須項目の有無を確認します。

別ファイルを使う場合:

```bash
python -m mitsumori_satei 見積.csv \
  --price-master 自社単価.csv --items-master 自社標準項目.csv
```

---

## 構成

```
src/mitsumori_satei/
  models.py    ... データ構造（見積・明細・指摘）
  loader.py    ... CSV/Excel 読み込みと列名正規化
  masters.py   ... 単価マスタ・標準項目マスタ
  checks.py    ... 査定ルール本体（計算・単価・数量・網羅性）
  report.py    ... Markdown レポート生成
  llm.py       ... Claude API 連携（任意）
  cli.py       ... コマンドライン
data/          ... サンプル見積書とマスタ
tests/         ... 単体テスト（unittest）
```

## テスト

```bash
PYTHONPATH=src python -m unittest discover -s tests
```

---

## 今後の拡張候補

- PDF 見積書の読み取り（表抽出）
- 歩掛・数量根拠（拾い）との突合
- 諸経費率・一般管理費率の妥当性チェック
- 複数見積の相見積比較
- Web UI 化（アップロード→査定結果表示）

これらは要望に応じて追加できます。
