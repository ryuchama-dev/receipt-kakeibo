"""Discord に返す文面。"""

from __future__ import annotations

from collections import Counter
from datetime import date

from kakeibo.pipeline import PipelineResult


def _short_date(value: str | None) -> str:
    if not value:
        return "日付不明"
    try:
        d = date.fromisoformat(value)
    except ValueError:
        return value
    return f"{d.month}/{d.day}"


def summary(result: PipelineResult) -> str:
    r = result.receipt
    store = r.store or "店名不明"
    total = f"{r.total:,}円" if r.total is not None else "合計不明"
    counts = Counter(it.category or "未分類" for it in r.items)
    breakdown = "・".join(f"{cat}{n}点" for cat, n in counts.items()) or "品目なし"

    lines = [f"**{store}** {_short_date(r.purchased_at)} {total}／{breakdown}"]
    for it in r.items:
        lines.append(f"- {it.name} {it.price:,}円（{it.category or '未分類'}）")

    if result.check.ok:
        lines.append("")
        lines.append("検算OK。✅ で登録するで")
    else:
        lines.append("")
        lines.append("⚠️ 要確認")
        lines.extend(f"- {reason}" for reason in result.check.reasons)
    text = "\n".join(lines)
    # Discord のメッセージは 2000 文字まで
    return text if len(text) <= 1900 else text[:1900] + "\n…（長いので省略）"
