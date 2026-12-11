"""係のリレー：読み取り係 → 分類係 → 検算係。

記帳係（DB への書き込み）は、人が ✅ を押したあとにボットから別に呼ぶ。
ここでは DB を読む（カテゴリ一覧・二重登録チェック）だけで、書き込みはしない。
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from kakeibo.agents.checker import Checker
from kakeibo.agents.classifier import Classifier
from kakeibo.agents.reader import Reader
from kakeibo.agents.schemas import CheckResult, ClassifiedReceipt, Receipt
from kakeibo.db.ledger import Ledger

log = logging.getLogger(__name__)


@dataclass
class PipelineResult:
    raw: Receipt
    receipt: ClassifiedReceipt
    check: CheckResult


class Pipeline:
    def __init__(self, reader: Reader, classifier: Classifier, checker: Checker, ledger: Ledger):
        self.reader = reader
        self.classifier = classifier
        self.checker = checker
        self.ledger = ledger

    def run(self, image: bytes, media_type: str) -> PipelineResult:
        t0 = time.monotonic()
        raw = self.reader.read(image, media_type)
        t1 = time.monotonic()
        classified = self.classifier.classify(raw, self.ledger.categories())
        t2 = time.monotonic()
        check = self.checker.check(classified)
        log.info(
            "リレー完了: 読み取り %.1fs / 分類 %.1fs / 検算 %s",
            t1 - t0,
            t2 - t1,
            check.status.value,
        )
        return PipelineResult(raw=raw, receipt=classified, check=check)


def build_pipeline(client, reader_model: str, classifier_model: str, ledger: Ledger) -> Pipeline:
    return Pipeline(
        reader=Reader(client, reader_model),
        classifier=Classifier(client, classifier_model),
        checker=Checker(is_duplicate=ledger.is_duplicate),
        ledger=ledger,
    )
