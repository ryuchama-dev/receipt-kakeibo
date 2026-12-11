#!/usr/bin/env bash
# kakeibo.service を今のユーザーと今のフォルダで作って登録する。
# 使い方（リポジトリのフォルダで）： bash deploy/install-service.sh
set -euo pipefail

APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
RUN_USER="${SUDO_USER:-$USER}"
TEMPLATE="$APP_DIR/deploy/kakeibo.service"
TARGET=/etc/systemd/system/kakeibo.service

if [ "$RUN_USER" = "root" ]; then
  echo "root では動かさへんで。普段のユーザーで実行してな。" >&2
  exit 1
fi
if [ ! -x "$APP_DIR/.venv/bin/python" ]; then
  echo "$APP_DIR/.venv がない。先に python3 -m venv .venv と pip install をやってな。" >&2
  exit 1
fi
if [ ! -f "$APP_DIR/.env" ]; then
  echo "$APP_DIR/.env がない。cp .env.example .env して値を入れてな。" >&2
  exit 1
fi

echo "ユーザー: $RUN_USER"
echo "フォルダ: $APP_DIR"
sed -e "s|__USER__|$RUN_USER|g" -e "s|__APP_DIR__|$APP_DIR|g" "$TEMPLATE" \
  | sudo tee "$TARGET" > /dev/null
sudo systemctl daemon-reload
sudo systemctl enable kakeibo.service
echo "登録したで。起動は： sudo systemctl start kakeibo"
