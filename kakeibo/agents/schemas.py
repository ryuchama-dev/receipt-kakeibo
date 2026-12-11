"""係のあいだで受け渡すデータの形。AI の出力もこの形に固定する。"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class Item(BaseModel):
    name: str = Field(description="品目名（レシートの表記どおり）")
    price: int = Field(description="その品目の支払額（円の整数、税込み、値引き後）。値引き行は負の数")


class Receipt(BaseModel):
    """読み取り係の出力。"""

    store: str | None = Field(description="店名。読めなければ null")
    purchased_at: str | None = Field(description="購入日 YYYY-MM-DD。読めなければ null")
    items: list[Item] = Field(description="品目のリスト")
    total: int | None = Field(description="レシートの合計（支払総額、円の整数）。読めなければ null")


class ItemCategory(BaseModel):
    index: int = Field(description="品目リストの番号（0 始まり）")
    category: str = Field(description="カテゴリ一覧から選んだカテゴリ名")


class Classification(BaseModel):
    """分類係の出力（AI が返す形）。"""

    items: list[ItemCategory]


class ClassifiedItem(Item):
    category: str | None = None


class ClassifiedReceipt(BaseModel):
    """分類係のあと、検算係・記帳係に渡す形。"""

    store: str | None
    purchased_at: str | None
    items: list[ClassifiedItem]
    total: int | None


class CheckStatus(str, Enum):
    OK = "ok"
    NEEDS_REVIEW = "needs_review"


class CheckResult(BaseModel):
    """検算係の出力。"""

    status: CheckStatus
    reasons: list[str] = Field(default_factory=list)
    items_sum: int = 0

    @property
    def ok(self) -> bool:
        return self.status is CheckStatus.OK
