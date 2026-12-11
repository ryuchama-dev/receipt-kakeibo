"""検算係：品目合計とレシート合計を比べ、日付や金額の不自然さを見つける。

いまは Python の計算だけで判定する（計画書の「必要なら AI」は、Python で拾えない
ケースが実際に出てきたら足す）。
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Callable

from kakeibo.agents.schemas import CheckResult, CheckStatus, ClassifiedReceipt

# 1品でこれを超えたら念のため確認を出す（円）
LARGE_ITEM_YEN = 100_000
# これより古い日付は読み間違いを疑う
OLDEST_DAYS = 365


class Checker:
    """ClassifiedReceipt → OK／要確認＋理由。"""

    def __init__(
        self,
        is_duplicate: Callable[[ClassifiedReceipt], bool] | None = None,
        today: Callable[[], date] = date.today,
    ):
        self.is_duplicate = is_duplicate
        self.today = today

    def check(self, receipt: ClassifiedReceipt) -> CheckResult:
        reasons: list[str] = []
        items_sum = sum(it.price for it in receipt.items)

        if not receipt.items:
            reasons.append("品目が1つも読めてへん")
        if receipt.total is None:
            reasons.append("合計が読めてへん")
        elif receipt.items and items_sum != receipt.total:
            diff = receipt.total - items_sum
            more_or_less = "足りへん" if diff > 0 else "多い"
            reasons.append(
                f"合計が {abs(diff):,}円合わへん（品目の合計 {items_sum:,}円が"
                f"レシート合計 {receipt.total:,}円より{more_or_less}）"
            )
        if receipt.total is not None and receipt.total <= 0:
            reasons.append(f"合計が {receipt.total:,}円になってる")

        if not receipt.store:
            reasons.append("店名が読めてへん")

        reasons.extend(self._check_date(receipt.purchased_at))

        for it in receipt.items:
            if it.price > LARGE_ITEM_YEN:
                reasons.append(f"「{it.name}」が {it.price:,}円と高額やけど合ってる？")
        unclassified = [it.name for it in receipt.items if it.category is None]
        if unclassified:
            reasons.append("カテゴリが決まってへん品目がある：" + "、".join(unclassified))

        if self.is_duplicate and self.is_duplicate(receipt):
            reasons.append("同じ店・同じ日・同じ合計のレシートがもう登録されてる（二重登録かも）")

        status = CheckStatus.NEEDS_REVIEW if reasons else CheckStatus.OK
        return CheckResult(status=status, reasons=reasons, items_sum=items_sum)

    def _check_date(self, value: str | None) -> list[str]:
        if not value:
            return ["日付が読めてへん"]
        try:
            d = date.fromisoformat(value)
        except ValueError:
            return [f"日付「{value}」の形がおかしい"]
        today = self.today()
        if d > today:
            return [f"日付が未来（{d:%Y-%m-%d}）になってる"]
        if d < today - timedelta(days=OLDEST_DAYS):
            return [f"日付が1年以上前（{d:%Y-%m-%d}）やけど合ってる？"]
        return []
