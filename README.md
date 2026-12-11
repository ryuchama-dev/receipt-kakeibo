# receipt-kakeibo

スマホで撮ったレシートを Discord に投稿すると、ラズパイ上の AI エージェントが読み取って SQLite に記帳する家計簿ボット。

A household budget bot: post a receipt photo to Discord, and AI agents on a Raspberry Pi read, categorize, verify, and record it in SQLite.

## しくみ

```
スマホ ──投稿──▶ Discord #レシート ◀──常駐接続── ラズパイ（discord.py）
                                                   │
                         読み取り係 → 分類係 → 検算係（AI の API）
                                                   │  ✅ で確定
                                                記帳係（Python）──▶ SQLite
```

| 係 | 担当 | 実装 |
|---|---|---|
| 読み取り係 | 画像から店名・日付・品目・金額・合計を抜き出す | 画像を読める AI モデル |
| 分類係 | 品目ごとにカテゴリを決める | AI モデル（軽量で可） |
| 検算係 | 品目合計とレシート合計の突き合わせ、不自然さの検出 | Python ＋必要なら AI |
| 記帳係 | 確認済みデータを DB に登録 | Python の固定関数（AI は使わない） |

ボットはラズパイから Discord へ接続しに行くので、ルーター設定やドメインは不要。

## フォルダ構成

```
receipt-kakeibo/
├── kakeibo/            # アプリ本体（Python パッケージ）
│   ├── __main__.py     # python -m kakeibo で起動
│   ├── bot.py          # Discord ボット（ping、画像受付、✅ ボタン）
│   ├── pipeline.py     # 係のリレー：読み取り係 → 分類係 → 検算係
│   ├── agents/         # 読み取り係・分類係・検算係（schemas.py が受け渡しの形）
│   └── db/ledger.py    # 記帳係（DB への書き込み）
├── scripts/            # DB 初期化・バックアップなどの補助スクリプト
├── docs/               # 手順書（ラズパイのセットアップなど）
├── tests/              # テスト
├── data/
│   ├── images/         # レシート画像（日付別、Git 管理外）
│   └── backups/        # DB バックアップ（Git 管理外）
├── logs/               # ログ（Git 管理外）
├── schema.sql          # DB 定義
├── pyproject.toml      # 依存ライブラリ（uv で管理、uv.lock で固定）
├── uv.lock
├── Dockerfile          # ボットのイメージ
├── compose.yaml        # ラズパイで常駐させる設定（自動再起動、データはホスト側）
└── .env.example        # 環境変数のひな形
```

## セットアップ（ラズパイ）

Docker で動かす。くわしい手順（Discord ボットや API キーの用意、Docker のインストール、ログの見方、更新方法）は
**[docs/raspberry-pi-setup.md](docs/raspberry-pi-setup.md)** を見てな。

```bash
git clone https://github.com/ryuchama-dev/receipt-kakeibo.git
cd receipt-kakeibo

cp .env.example .env && chmod 600 .env   # トークンと API キーを入れる
docker compose up -d --build             # 起動（落ちても・再起動しても自動で立ち上がる）
docker compose logs -f                   # ログ
```

Discord の Developer Portal でボットの **Message Content Intent** をオンにしておくこと。
#レシート で「ping」と送って「pong」が返ってきたら接続 OK。
DB・画像・ログはコンテナの外（初期値は `data/` と `logs/`）に溜まるので、作り直しても消えへん。

## 開発（Docker なし）

依存ライブラリは [uv](https://docs.astral.sh/uv/) で管理してる。

```bash
uv sync                      # .venv を作って uv.lock どおりに入れる
uv run python -m kakeibo     # 直接起動
uv run pytest                # テスト（API も Discord も呼ばない）
uv add パッケージ名           # ライブラリを足す
```

必要なもの：Raspberry Pi 4 以上（64bit OS 推奨）、Docker、Discord ボット（Developer Portal で作成）、Anthropic の API キー。

## いま動くところ

- 「ping」→「pong」
- 画像を投稿 → 画像を `data/images/YYYY/MM/DD/` に保存 → 読み取り係 → 分類係 → 検算係 → 結果を返信
- 検算でおかしいところがあれば理由つきで「要確認」を出す（合計のずれ、日付、未分類、二重登録など）
- ✅ を押すと記帳係が SQLite に登録する（同じ店・日・合計は登録しない）
- ✏️ 修正フォームはまだ（フェーズ3）

## 使い方（v1.0 の予定）

1. スマホでレシートを撮り、#レシート に投稿する
2. ボットが「読み取り中…」と返信し、読み取り → 分類 → 検算を行う
3. 結果が返ってきたら ✅ で登録、✏️ で修正
4. 合計が合わないときは理由つきで警告が出る

自分以外の投稿や画像以外の投稿は無視する。

## 開発ステップ

- [ ] フェーズ0：準備（ラズパイ、Discord ボット、API キー）→ ボットが「ping」に返事する
- [ ] フェーズ1：読み取り → レシート10枚で合計金額が正しく読める
- [ ] フェーズ2：分類と検算 → 合計が合わないデータで警告が出る
- [ ] フェーズ3：登録と修正（SQLite、✅✏️、二重登録防止）→ 1週間分を実際に登録できる
- [ ] フェーズ4：運用（Docker 常駐、ログ、自動バックアップ）→ v1.0 完成

## 注意

- `.env`（トークン・API キー）、DB ファイル、レシート画像はコミットしない（`.gitignore` で除外済み）
- API の管理画面で月の利用上限を設定しておく
- レシート画像は外部の API に送られるので、利用する API のデータの扱いを確認してから使う
