"""分類係：品目ごとにカテゴリを決める。

カテゴリ一覧は DB（categories テーブル）から毎回渡し、その中から選ばせる。
一覧にないカテゴリを返したら1回だけやり直させ、それでもだめなら未分類（None）にして
検算係に「要確認」を出してもらう。
"""

from __future__ import annotations

import json
import logging
from typing import Any

from kakeibo.agents import llm
from kakeibo.agents.schemas import Classification, ClassifiedItem, ClassifiedReceipt, Receipt

log = logging.getLogger(__name__)

SYSTEM = """\
あなたは家計簿の分類係です。レシートの品目それぞれに、渡されたカテゴリ一覧の中から
いちばん合うカテゴリを1つ選んでください。一覧にないカテゴリ名は使わないでください。
迷ったときは店名も手がかりにしてください。値引きや消費税の行は、直前の品目か
レシート全体でいちばん多いカテゴリに合わせてください。
"""


class Classifier:
    """Receipt ＋ カテゴリ一覧 → ClassifiedReceipt。"""

    def __init__(self, client: Any, model: str, attempts: int = 2):
        self.client = client
        self.model = model
        self.attempts = attempts

    def classify(self, receipt: Receipt, categories: list[str]) -> ClassifiedReceipt:
        assigned: dict[int, str] = {}
        if receipt.items and categories:
            assigned = self._ask(receipt, categories)

        items = [
            ClassifiedItem(name=item.name, price=item.price, category=assigned.get(i))
            for i, item in enumerate(receipt.items)
        ]
        return ClassifiedReceipt(
            store=receipt.store,
            purchased_at=receipt.purchased_at,
            items=items,
            total=receipt.total,
        )

    def _ask(self, receipt: Receipt, categories: list[str]) -> dict[int, str]:
        allowed = set(categories)
        payload = {
            "store": receipt.store,
            "categories": categories,
            "items": [{"index": i, "name": it.name, "price": it.price} for i, it in enumerate(receipt.items)],
        }
        content = json.dumps(payload, ensure_ascii=False)

        result: dict[int, str] = {}
        for attempt in range(1, self.attempts + 1):
            out = llm.parse(
                self.client,
                model=self.model,
                output=Classification,
                system=SYSTEM,
                content=content,
                max_tokens=4000,
                effort="low",
            )
            result = {
                c.index: c.category
                for c in out.items
                if c.category in allowed and 0 <= c.index < len(receipt.items)
            }
            if len(result) == len(receipt.items):
                return result
            log.warning("分類係: 一覧にないカテゴリか抜けがあった（%d回目）", attempt)
        return result
