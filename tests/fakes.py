"""テスト用の偽 Claude クライアント。API を呼ばずに決まった答えを返す。"""

from __future__ import annotations

from types import SimpleNamespace


class FakeMessages:
    def __init__(self, outputs):
        # outputs: 返す値のリスト。Exception を入れるとそれを投げる
        self.outputs = list(outputs)
        self.calls = []

    def parse(self, **kwargs):
        self.calls.append(kwargs)
        out = self.outputs.pop(0)
        if isinstance(out, Exception):
            raise out
        if isinstance(out, SimpleNamespace):
            return out
        return SimpleNamespace(stop_reason="end_turn", parsed_output=out)


class FakeClient:
    def __init__(self, *outputs):
        self.beta = SimpleNamespace(messages=FakeMessages(outputs))

    @property
    def calls(self):
        return self.beta.messages.calls
