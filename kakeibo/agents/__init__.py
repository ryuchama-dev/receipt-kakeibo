"""AI の係（読み取り係・分類係・検算係）。

- reader.py     : 読み取り係  画像 → 店名・日付・品目・合計の JSON
- classifier.py : 分類係      品目ごとにカテゴリを付ける
- checker.py    : 検算係      合計の突き合わせ・不自然さの検出（Python の計算）
- schemas.py    : 係のあいだで受け渡す JSON の形（pydantic）
- llm.py        : Claude の呼び出しと「形が崩れたら1回だけやり直す」共通処理

係をつなぐリレーは kakeibo/pipeline.py。
DB への書き込みはここではせず、kakeibo/db/ledger.py（記帳係）が行う。
"""
