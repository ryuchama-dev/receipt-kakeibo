# receipt-kakeibo の Docker イメージ（ラズパイの arm64 でも Mac/PC の amd64 でもビルドできる）
FROM python:3.13-slim

# uv は公式イメージからバイナリだけもらう
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH"

# タイムゾーン（日付別フォルダやログの時刻を日本時間にするため）
RUN apt-get update \
    && apt-get install -y --no-install-recommends tzdata \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# 依存だけ先に入れる（コードを変えても、ここはキャッシュが効く）
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev

# アプリ本体
COPY schema.sql ./
COPY kakeibo ./kakeibo

# root では動かさない。UID/GID はホスト側のユーザー（ラズパイの最初のユーザーは 1000）に合わせると
# data/ や logs/ をホストからそのまま触れる
ARG APP_UID=1000
ARG APP_GID=1000
RUN groupadd -g "${APP_GID}" app \
    && useradd -u "${APP_UID}" -g app -M -s /usr/sbin/nologin app \
    && mkdir -p /app/data/images /app/data/backups /app/logs \
    && chown -R app:app /app/data /app/logs
USER app

CMD ["python", "-m", "kakeibo"]
