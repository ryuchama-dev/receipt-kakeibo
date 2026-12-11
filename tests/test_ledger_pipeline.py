import pytest

from kakeibo.agents.checker import Checker
from kakeibo.agents.classifier import Classifier
from kakeibo.agents.reader import Reader
from kakeibo.agents.schemas import Classification, Item, ItemCategory, Receipt
from kakeibo.db.ledger import DuplicateReceipt, Ledger
from kakeibo.formatting import summary
from kakeibo.pipeline import Pipeline
from tests.fakes import FakeClient


@pytest.fixture
def ledger(tmp_path):
    lg = Ledger(tmp_path / "kakeibo.db")
    lg.init_db()
    return lg


def make_pipeline(ledger, total=500):
    client = FakeClient(
        Receipt(
            store="〇〇スーパー",
            purchased_at="2026-12-02",
            items=[Item(name="牛乳", price=200), Item(name="洗剤", price=300)],
            total=total,
        ),
        Classification(items=[ItemCategory(index=0, category="食費"), ItemCategory(index=1, category="日用品")]),
    )
    pipe = Pipeline(
        reader=Reader(client, "claude-sonnet-5-5"),
        classifier=Classifier(client, "claude-haiku-5-5"),
        checker=Checker(is_duplicate=ledger.is_duplicate),
        ledger=ledger,
    )
    return pipe, client


def test_categories_come_from_db(ledger):
    assert "食費" in ledger.categories()


def test_relay_runs_all_agents_in_order(ledger):
    pipe, client = make_pipeline(ledger)
    result = pipe.run(b"img", "image/jpeg")
    assert [c["model"] for c in client.calls] == ["claude-sonnet-5-5", "claude-haiku-5-5"]
    assert result.check.ok
    assert [it.category for it in result.receipt.items] == ["食費", "日用品"]
    assert "検算OK" in summary(result)


def test_relay_warns_on_mismatch(ledger):
    pipe, _ = make_pipeline(ledger, total=580)
    result = pipe.run(b"img", "image/jpeg")
    assert not result.check.ok
    assert "80円合わへん" in summary(result)


def test_record_and_duplicate(ledger):
    pipe, _ = make_pipeline(ledger)
    result = pipe.run(b"img", "image/jpeg")
    rid = ledger.record(result.receipt, "data/images/2026/12/02/x.jpg")
    with ledger.connect() as conn:
        rows = conn.execute(
            "SELECT i.name, i.price, c.name FROM items i JOIN categories c ON c.id = i.category_id"
            " WHERE receipt_id = ? ORDER BY i.id",
            (rid,),
        ).fetchall()
        status = conn.execute("SELECT status FROM receipts WHERE id = ?", (rid,)).fetchone()[0]
    assert rows == [("牛乳", 200, "食費"), ("洗剤", 300, "日用品")]
    assert status == "confirmed"

    # 2回目は検算係が二重登録を指摘し、記帳係も登録を断る
    pipe2, _ = make_pipeline(ledger)
    again = pipe2.run(b"img", "image/jpeg")
    assert any("二重登録" in r for r in again.check.reasons)
    with pytest.raises(DuplicateReceipt):
        ledger.record(again.receipt)
