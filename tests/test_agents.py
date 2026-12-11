from datetime import date
from types import SimpleNamespace

import pytest
from pydantic import BaseModel, ValidationError

from kakeibo.agents import llm
from kakeibo.agents.checker import Checker
from kakeibo.agents.classifier import Classifier
from kakeibo.agents.reader import Reader
from kakeibo.agents.schemas import (
    Classification,
    ClassifiedItem,
    ClassifiedReceipt,
    Item,
    ItemCategory,
    Receipt,
)
from tests.fakes import FakeClient

CATS = ["食費", "日用品", "その他"]


def receipt(**kw):
    base = dict(
        store="〇〇スーパー",
        purchased_at="2026-12-02",
        items=[Item(name="牛乳", price=200), Item(name="洗剤", price=300)],
        total=500,
    )
    base.update(kw)
    return Receipt(**base)


def validation_error():
    class M(BaseModel):
        x: int

    with pytest.raises(ValidationError) as e:
        M.model_validate({"x": "nope"})
    return e.value


# ---- 共通処理 ----


def test_parse_retries_once_on_broken_shape():
    client = FakeClient(validation_error(), receipt())
    out = llm.parse(client, model="claude-haiku-5-5", output=Receipt, system="s", content="c")
    assert out.total == 500
    assert len(client.calls) == 2


def test_parse_gives_up_after_two_tries():
    client = FakeClient(validation_error(), validation_error())
    with pytest.raises(llm.AgentError):
        llm.parse(client, model="claude-haiku-5-5", output=Receipt, system="s", content="c")
    assert len(client.calls) == 2


def test_parse_refusal_is_error():
    client = FakeClient(SimpleNamespace(stop_reason="refusal", parsed_output=None))
    with pytest.raises(llm.AgentError):
        llm.parse(client, model="claude-haiku-5-5", output=Receipt, system="s", content="c")


def test_fallbacks_only_on_supported_models():
    client = FakeClient(receipt(), receipt())
    llm.parse(client, model="claude-sonnet-5-5", output=Receipt, system="s", content="c")
    llm.parse(client, model="claude-haiku-5-5", output=Receipt, system="s", content="c")
    assert client.calls[0]["fallbacks"] == "default"
    assert "fallbacks" not in client.calls[1]


# ---- 読み取り係 ----


def test_reader_sends_image_and_returns_receipt():
    client = FakeClient(receipt())
    out = Reader(client, "claude-sonnet-5-5").read(b"\x89PNG", "image/png")
    assert out.store == "〇〇スーパー"
    block = client.calls[0]["messages"][0]["content"][0]
    assert block["type"] == "image"
    assert block["source"]["media_type"] == "image/png"
    assert client.calls[0]["output_format"] is Receipt


# ---- 分類係 ----


def test_classifier_assigns_categories_from_list():
    client = FakeClient(
        Classification(items=[ItemCategory(index=0, category="食費"), ItemCategory(index=1, category="日用品")])
    )
    out = Classifier(client, "claude-haiku-5-5").classify(receipt(), CATS)
    assert [it.category for it in out.items] == ["食費", "日用品"]
    assert "食費" in client.calls[0]["messages"][0]["content"]  # 一覧を渡している


def test_classifier_retries_when_category_not_in_list_then_leaves_none():
    bad = Classification(items=[ItemCategory(index=0, category="食費"), ItemCategory(index=1, category="お酒")])
    client = FakeClient(bad, bad)
    out = Classifier(client, "claude-haiku-5-5").classify(receipt(), CATS)
    assert [it.category for it in out.items] == ["食費", None]
    assert len(client.calls) == 2


def test_classifier_skips_api_when_no_items():
    client = FakeClient()
    out = Classifier(client, "claude-haiku-5-5").classify(receipt(items=[], total=0), CATS)
    assert out.items == []
    assert client.calls == []


# ---- 検算係 ----


def classified(**kw):
    base = dict(
        store="〇〇スーパー",
        purchased_at="2026-12-02",
        items=[
            ClassifiedItem(name="牛乳", price=200, category="食費"),
            ClassifiedItem(name="洗剤", price=300, category="日用品"),
        ],
        total=500,
    )
    base.update(kw)
    return ClassifiedReceipt(**base)


def checker(**kw):
    return Checker(today=lambda: date(2026, 12, 11), **kw)


def test_checker_ok():
    result = checker().check(classified())
    assert result.ok
    assert result.items_sum == 500


def test_checker_total_mismatch():
    result = checker().check(classified(total=580))
    assert not result.ok
    assert "80円合わへん" in result.reasons[0]


def test_checker_future_and_bad_dates():
    assert "未来" in checker().check(classified(purchased_at="2027-01-01")).reasons[0]
    assert "形がおかしい" in checker().check(classified(purchased_at="12/2")).reasons[0]
    assert "日付が読めてへん" in checker().check(classified(purchased_at=None)).reasons


def test_checker_flags_unclassified_and_duplicate():
    r = classified(items=[ClassifiedItem(name="謎", price=500, category=None)])
    result = checker(is_duplicate=lambda _: True).check(r)
    assert any("カテゴリ" in x for x in result.reasons)
    assert any("二重登録" in x for x in result.reasons)
