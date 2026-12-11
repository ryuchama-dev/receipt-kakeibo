# ラズパイで 24 時間動かす手順

receipt-kakeibo を Docker でラズパイに入れて、電源を入れたら勝手に起動し、落ちても勝手に立ち直るようにする手順。
Python のライブラリは uv で管理してて、Docker イメージの中で `uv.lock` どおりに入る。ラズパイに Python や uv を入れる必要はない。
作業は Mac などから SSH でラズパイに入ってやる前提。

コマンドの `$` はラズパイ上で打つという意味（`$` 自体は打たない）。

---

## 0. 先に用意しておくもの

ラズパイを触る前に、次の 3 つ（＋ID 2 つ）をそろえておく。どれも `.env` に書く。

### Discord ボットのトークン

1. [Discord Developer Portal](https://discord.com/developers/applications) で「New Application」を作る
2. 左の **Bot** を開いて「Reset Token」→ 出てきたトークンをコピー（一度しか表示されへん）
3. 同じ画面の **Privileged Gateway Intents** で **Message Content Intent** をオンにして保存
   - これを忘れると「ping」に反応せえへん
4. 左の **OAuth2 → URL Generator** で、Scopes は `bot`、Bot Permissions は次をチェック
   - View Channels / Send Messages / Read Message History / Attach Files
5. できた URL をブラウザで開いて、自分のサーバーにボットを招待する

→ `.env` の `DISCORD_BOT_TOKEN`

### Discord のチャンネル ID と自分のユーザー ID

1. Discord アプリの **設定 → 詳細設定 → 開発者モード** をオン
2. #レシート チャンネルを右クリック →「チャンネル ID をコピー」→ `DISCORD_CHANNEL_ID`
3. 自分のアイコンを右クリック →「ユーザー ID をコピー」→ `DISCORD_OWNER_ID`

### Anthropic の API キー

1. [Anthropic Console](https://console.anthropic.com/) でアカウントを作り、Billing でクレジットを入れる
2. **API Keys** で新しいキーを作ってコピー

→ `.env` の `ANTHROPIC_API_KEY`

> トークンと API キーはパスワードと同じ扱い。チャットやスクショに貼らんこと。
> もし漏れたら、すぐ Developer Portal / Console で作り直す（古いのは無効になる）。

---

## 1. ラズパイの OS を確認

```bash
$ cat /etc/os-release | head -3
$ uname -m          # aarch64 なら 64bit。Docker を使うので 64bit 推奨
```

32bit（`armv7l`）やったら、Raspberry Pi Imager で 64bit 版の Raspberry Pi OS (Lite で十分) を入れ直すのがおすすめ。
OS を最新にして、git を入れておく。

```bash
$ sudo apt update && sudo apt full-upgrade -y
$ sudo apt install -y git
```

時刻がずれてると Discord や API につながらへんので、合ってるか見ておく。

```bash
$ timedatectl       # "System clock synchronized: yes" ならOK
$ sudo timedatectl set-timezone Asia/Tokyo   # 未設定なら
```

---

## 2. Docker を入れる

Docker 公式のインストールスクリプトを使う（Compose も一緒に入る）。

```bash
$ curl -fsSL https://get.docker.com -o get-docker.sh
$ sudo sh get-docker.sh
$ sudo usermod -aG docker $USER   # sudo なしで docker を使えるようにする
```

ここで一度 SSH を抜けて入り直す（グループの変更を反映するため）。

```bash
$ docker version          # Client と Server の両方が出ればOK
$ docker compose version
$ systemctl is-enabled docker   # enabled なら、ラズパイ起動時に Docker も起動する
```

---

## 3. リポジトリを clone

ホームの下に置く（以下 `~/receipt-kakeibo` の前提で書く。別の場所でも動く）。

```bash
$ cd ~
$ git clone https://github.com/ryuchama-dev/receipt-kakeibo.git
$ cd receipt-kakeibo
```

リポジトリが非公開のあいだは、HTTPS だとパスワード代わりに GitHub の Personal Access Token、
または SSH 鍵（`git@github.com:ryuchama-dev/receipt-kakeibo.git`）が必要。

---

## 4. `.env` を作る

```bash
$ cp .env.example .env
$ chmod 600 .env      # 自分以外は読めへんようにする
$ nano .env
```

0 で用意した値を入れる。

| 項目 | 中身 |
|---|---|
| `DISCORD_BOT_TOKEN` | ボットのトークン |
| `DISCORD_CHANNEL_ID` | #レシート の ID |
| `DISCORD_OWNER_ID` | 自分のユーザー ID |
| `ANTHROPIC_API_KEY` | API キー |
| `KAKEIBO_DATA_DIR` / `KAKEIBO_LOG_DIR` | ホスト側の保存先（下を参照） |

### データはどこに溜まる？

コンテナは作り直すと中身が消えるので、DB・画像・バックアップ・ログはコンテナの外（ラズパイ側のフォルダ）に置いてる。
`docker compose up --build` で作り直しても、ここのデータは残る。

| コンテナの中 | ラズパイ側（初期値） | 中身 |
|---|---|---|
| `/app/data/kakeibo.db` | `./data/kakeibo.db` | SQLite の DB |
| `/app/data/images/` | `./data/images/` | レシート画像（日付別） |
| `/app/data/backups/` | `./data/backups/` | DB バックアップ（フェーズ4で作る予定） |
| `/app/logs/` | `./logs/` | ログファイル |

置き場所はまだ決め打ちしてへん。USB SSD など別の場所にしたいときは、`.env` に絶対パスを書けばええ。

```ini
KAKEIBO_DATA_DIR=/mnt/ssd/kakeibo/data
KAKEIBO_LOG_DIR=/mnt/ssd/kakeibo/logs
```

そのフォルダは **先に自分のユーザーで作っておく**（Docker に作らせると root の持ち物になって書き込めへん）。

```bash
$ mkdir -p /mnt/ssd/kakeibo/data /mnt/ssd/kakeibo/logs
$ sudo chown -R $USER: /mnt/ssd/kakeibo
```

コンテナの中のボットは UID 1000 で動く。ラズパイの最初のユーザーはふつう 1000 なのでそのままでええ。
`id -u` が 1000 以外やったら、`.env` に `APP_UID=…` と `APP_GID=…`（`id -g` の値）を足してからビルドする。

SD カードは書き込みが多いと傷みやすいので、長く使うなら SSD に置くのがおすすめ。

---

## 5. ビルドして起動

```bash
$ docker compose up -d --build
```

初回はイメージのダウンロードとライブラリのインストールで数分かかる。

```bash
$ docker compose ps         # STATUS が Up ならOK
$ docker compose logs -f    # ログを流す（Ctrl+C で抜ける。ボットは止まらへん）
```

- Discord の #レシート で「ping」→「pong」が返ってきたら接続 OK
- レシート画像を 1 枚投稿して、読み取り結果が返ってくるか見る

「設定エラー: 〜が .env に入ってへん」と出たら `.env` を直して `docker compose up -d` し直す。

`compose.yaml` は `restart: unless-stopped` にしてあるので、

- ボットが落ちたら Docker が自動で再起動する
- ラズパイを再起動したら、Docker と一緒にボットも自動で起動する
- `docker compose down`（または `stop`）で自分で止めたときだけ止まったままになる

再起動して本当に勝手に立ち上がるか、一度確かめておくと安心。

```bash
$ sudo reboot
# しばらくして SSH で入り直して
$ cd ~/receipt-kakeibo && docker compose ps
```

---

## 6. ログを見る

```bash
$ docker compose logs -f            # リアルタイムで流す
$ docker compose logs --tail 100    # 直近 100 行
$ docker compose logs --since 1h    # 直近 1 時間
$ tail -f logs/kakeibo.log          # ボットが書いてるログファイル
```

Docker 側のログは 10MB × 3 ファイルまでにしてある（`compose.yaml` の `logging`）。

> いまの `logs/kakeibo.log` は自動で分割・削除されへんので、ずっと動かすと少しずつ大きくなる。
> ログのローテーションはフェーズ4で入れる予定。

---

## 7. よく使う操作

```bash
$ docker compose restart       # 再起動
$ docker compose up -d         # .env を書き換えたあと（restart だと .env を読み直さへん）
$ docker compose down          # 止める（自動起動もしなくなる）
$ docker compose up -d         # また動かす
$ docker compose exec kakeibo sh   # コンテナの中に入る（調べもの用）
```

---

## 8. 更新するとき

```bash
$ cd ~/receipt-kakeibo
$ git pull
$ docker compose up -d --build     # 作り直して入れ替え。データは残る
$ docker compose logs --tail 30    # ちゃんと起動したか確認
$ docker image prune -f            # 古いイメージを消して SD カードを空ける
```

`.env.example` に新しい項目が増えてたら、自分の `.env` にも足す（`diff .env.example .env` で比べられる）。

---

## うまくいかないとき

| 症状 | 見るところ |
|---|---|
| 「ping」に反応せえへん | Message Content Intent がオンか / `DISCORD_CHANNEL_ID` が合ってるか / ボットがそのチャンネルを見られるか |
| 他の人の投稿に反応せえへん | 仕様（`DISCORD_OWNER_ID` 以外は無視する） |
| `docker compose ps` で Restarting を繰り返す | `docker compose logs --tail 50` でエラーを見る |
| `Permission denied`（DB やログ） | 保存先フォルダの持ち主（`ls -ln フォルダ` で 1000 になってるか） |
| `permission denied ... docker.sock` | `usermod -aG docker` のあと SSH を入り直したか |
| 401 / authentication エラー | トークンや API キーの貼り間違い（前後の空白も） |
| SSL / 証明書エラー | ラズパイの時刻（`timedatectl`） |

---

## （おまけ）Docker を使わずに動かすとき

開発用の Mac などで直接動かすなら [uv](https://docs.astral.sh/uv/) を入れて：

```bash
$ uv sync              # .venv を作って uv.lock どおりにライブラリを入れる
$ uv run python -m kakeibo
$ uv run pytest        # テスト（API も Discord も呼ばない）
```

ライブラリを足すときは `uv add パッケージ名`（`pyproject.toml` と `uv.lock` が更新される）。
