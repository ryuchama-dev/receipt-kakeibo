"""読み取り係：レシート画像から店名・日付・品目・合計を抜き出す。"""

from __future__ import annotations

import base64
from typing import Any

from kakeibo.agents import llm
from kakeibo.agents.schemas import Receipt

SYSTEM = """\
あなたは日本のレシートを読み取る係です。画像から次の情報を抜き出してください。

- store: 店名（チェーン名＋店舗名が分かればそれも）
- purchased_at: 購入日を YYYY-MM-DD で。和暦や「26/12/02」のような表記も西暦4桁に直す
- items: 品目ごとの名前と支払額（円の整数）
  - 値引き・割引の行は、その金額を負の数の品目として入れる
  - 外税のレシートで「消費税」の行があれば、それも1つの品目として入れる
  - 小計・合計・お預り・お釣り・ポイントの行は品目に入れない
- total: レシートの合計（実際に支払った総額）

読めない項目は推測せず null にしてください。金額のカンマや「¥」「円」は取り除いて整数にしてください。
"""


class Reader:
    """画像 → Receipt。"""

    def __init__(self, client: Any, model: str):
        self.client = client
        self.model = model

    def read(self, image: bytes, media_type: str) -> Receipt:
        data = base64.standard_b64encode(image).decode("ascii")
        content = [
            {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": data}},
            {"type": "text", "text": "このレシートを読み取ってください。"},
        ]
        return llm.parse(
            self.client,
            model=self.model,
            output=Receipt,
            system=SYSTEM,
            content=content,
        )
