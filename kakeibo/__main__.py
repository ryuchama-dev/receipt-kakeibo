"""python -m kakeibo でボットを起動する。"""

from __future__ import annotations

import logging
import sys

from kakeibo.config import load_settings


def main() -> int:
    try:
        settings = load_settings()
    except RuntimeError as e:
        print(f"設定エラー: {e}", file=sys.stderr)
        return 1

    settings.log_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=settings.log_level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(settings.log_dir / "kakeibo.log", encoding="utf-8"),
        ],
    )

    from kakeibo.bot import run

    run(settings)
    return 0


if __name__ == "__main__":
    sys.exit(main())
