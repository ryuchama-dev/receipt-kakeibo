"""Claude を呼ぶ共通処理。

- 出力は pydantic のモデルで形を固定する（structured outputs）
- 形が崩れていたら1回だけやり直す（計画書の方針。再試行は1回まで＝コスト超過対策）
"""

from __future__ import annotations

import logging
from typing import Any, TypeVar

import anthropic
from pydantic import BaseModel, ValidationError

log = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

# 断られた（refusal）ときに API 側で別モデルにやり直させる機能。
# 対応しているモデルのときだけ付ける（Haiku などは非対応で 400 になる）。
_FALLBACK_BETA = "server-side-fallback-2026-07-01"
_FALLBACK_MODELS = ("claude-sonnet-5-5", "claude-opus-5-5", "claude-opus-5", "claude-fable-5-")


class AgentError(Exception):
    """係が結果を出せなかったとき。メッセージはそのまま Discord に出す。"""


def _supports_fallback(model: str) -> bool:
    return model.startswith(_FALLBACK_MODELS)


def parse(
    client: Any,
    *,
    model: str,
    output: type[T],
    system: str,
    content: list[dict] | str,
    max_tokens: int = 8000,
    effort: str | None = None,
    attempts: int = 2,
) -> T:
    """Claude に聞いて、output の形で受け取る。形が崩れていたら1回だけやり直す。"""
    kwargs: dict[str, Any] = dict(
        model=model,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": content}],
        output_format=output,
    )
    if effort:
        kwargs["output_config"] = {"effort": effort}
    if _supports_fallback(model):
        kwargs["betas"] = [_FALLBACK_BETA]
        kwargs["fallbacks"] = "default"

    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            response = client.beta.messages.parse(**kwargs)
        except ValidationError as e:
            last_error = e
            log.warning("%s の出力の形が崩れてた（%d回目）: %s", output.__name__, attempt, e)
            continue
        except anthropic.APIError as e:
            raise AgentError(f"AI の API でエラーが出た: {e}") from e

        if response.stop_reason == "refusal":
            raise AgentError("AI に処理を断られた")
        if response.stop_reason == "max_tokens":
            last_error = AgentError("AI の出力が途中で切れた")
            log.warning("%s の出力が max_tokens で切れた（%d回目）", output.__name__, attempt)
            continue
        parsed = response.parsed_output
        if parsed is None:
            last_error = AgentError("AI の出力が読めへんかった")
            log.warning("%s の出力が空（%d回目）", output.__name__, attempt)
            continue
        return parsed

    raise AgentError(f"AI の出力の形が崩れてた（{attempts}回試した）") from last_error
