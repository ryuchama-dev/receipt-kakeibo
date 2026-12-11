# ラズパイで 24 時間動かす手順

receipt-kakeibo をラズパイに入れて、電源を入れたら勝手に起動し、落ちても勝手に立ち直るようにする手順。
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

## 1. ラズパイの OS と Python を確認

```bash
$ cat /etc/os-release | head -3
$ uname -m          # aarch64 なら 64bit。armv7l でも動くはずやけど 64bit 推奨
$ python3 --version # 3.10 以上なら OK
```

Raspberry Pi OS（Bookworm 以降）なら Python 3.11 以上が入ってるので、そのままでええ。
ついでに OS を最新にして、git と venv を入れておく。

```bash
$ sudo apt update && sudo apt full-upgrade -y
$ sudo apt install -y git python3-venv
```

時刻がずれてると Discord や API につながらへんので、合ってるか見ておく。

```bash
$ timedatectl       # "System clock synchronized: yes" ならOK
$ sudo timedatectl set-timezone Asia/Tokyo   # 未設定なら
```

---

## 2. リポジトリを clone

ホームの下に置く（以下 `~/receipt-kakeibo` の前提で書く。別の場所でも動く）。

```bash
$ cd ~
$ git clone https://github.com/ryuchama-dev/receipt-kakeibo.git
$ cd receipt-kakeibo
```

リポジトリが非公開のあいだは、HTTPS だとパスワード代わりに GitHub の Personal Access Token、
または SSH 鍵（`git@github.com:ryuchama-dev/receipt-kakeibo.git`）が必要。

---

## 3. venv を作って依存を入れる

Raspberry Pi OS ではシステムの Python に直接 `pip install` できへん（PEP 668）ので、必ず venv を使う。

```bash
$ python3 -m venv .venv
$ source .venv/bin/activate
(.venv) $ pip install --upgrade pip
(.venv) $ pip install -r requirements.txt
```

`pydantic-core` などは ARM 用のビルド済みパッケージがあるので普通は数分で終わる。
もし長時間ビルドが始まったら、OS が 32bit かどうかを確認する。

---

## 4. `.env` を作る

```bash
(.venv) $ cp .env.example .env
(.venv) $ chmod 600 .env      # 自分以外は読めへんようにする
(.venv) $ nano .env
```

0 で用意した値を入れる。

| 項目 | 中身 |
|---|---|
| `DISCORD_BOT_TOKEN` | ボットのトークン |
| `DISCORD_CHANNEL_ID` | #レシート の ID |
| `DISCORD_OWNER_ID` | 自分のユーザー ID |
| `ANTHROPIC_API_KEY` | API キー |
| `DB_PATH` / `IMAGE_DIR` / `BACKUP_DIR` / `LOG_DIR` | 保存先（下を参照） |

### 保存先はあとで変えられる

DB・画像・バックアップ・ログの置き場所はまだ決め打ちしてへん。
初期値はリポジトリの中（`data/`、`logs/`）で、相対パスはリポジトリのフォルダからの相対になる。

USB SSD など別の場所にしたいときは、絶対パスを書けばええ。

```ini
DB_PATH=/mnt/ssd/kakeibo/kakeibo.db
IMAGE_DIR=/mnt/ssd/kakeibo/images
BACKUP_DIR=/mnt/ssd/kakeibo/backups
LOG_DIR=/mnt/ssd/kakeibo/logs
```

そのフォルダはボットを動かすユーザーが書き込めるようにしておく（`sudo chown -R $USER: /mnt/ssd/kakeibo`）。
SD カードは書き込みが多いと傷みやすいので、長く使うなら SSD に置くのがおすすめ。

---

## 5. まず手で動かしてみる

いきなり常駐させる前に、手で起動して動作確認する。

```bash
(.venv) $ python -m kakeibo
```

- Discord の #レシート で「ping」→「pong」が返ってきたら接続 OK
- レシート画像を 1 枚投稿して、読み取り結果が返ってくるか見る
- 終わったら `Ctrl+C` で止める

「設定エラー: 〜が .env に入ってへん」と出たら `.env` を見直す。

---

## 6. systemd に登録して常駐させる

```bash
(.venv) $ deactivate
$ bash deploy/install-service.sh
$ sudo systemctl start kakeibo
$ systemctl status kakeibo     # "active (running)" ならOK（q で抜ける）
```

`install-service.sh` は、`deploy/kakeibo.service` の中のユーザー名とフォルダを今の環境に置き換えて
`/etc/systemd/system/kakeibo.service` に置き、起動時に自動で立ち上がるよう登録する。

このユニットは次のように動く。

- 電源を入れてネットワークがつながったら自動で起動
- 落ちたら 10 秒後に自動で再起動（5 分で 5 回落ちたらあきらめて止まる）
- `.venv` の Python で動き、リポジトリの `.env` を読む
- root ではなく自分のユーザーで動く

再起動して本当に勝手に立ち上がるか、一度確かめておくと安心。

```bash
$ sudo reboot
# しばらくして SSH で入り直して
$ systemctl status kakeibo
```

---

## 7. ログを見る

```bash
$ journalctl -u kakeibo -f              # リアルタイムで流す（Ctrl+C で抜ける）
$ journalctl -u kakeibo -n 100          # 直近 100 行
$ journalctl -u kakeibo --since today   # 今日の分
$ journalctl -u kakeibo -b              # 今回の起動以降
```

ボットは journald とは別に `LOG_DIR/kakeibo.log` にも書いてる。

```bash
$ tail -f logs/kakeibo.log
```

> いまの `kakeibo.log` は自動で分割・削除されへんので、ずっと動かすと少しずつ大きくなる。
> ログのローテーションはフェーズ4で入れる予定。

---

## 8. よく使う操作

```bash
$ sudo systemctl restart kakeibo   # 再起動（.env を書き換えたあとなど）
$ sudo systemctl stop kakeibo      # 止める
$ sudo systemctl start kakeibo     # 動かす
$ sudo systemctl disable kakeibo   # 自動起動をやめる
```

5 分で 5 回落ちて止まったときは、ログで原因を直してから次で復帰させる。

```bash
$ sudo systemctl reset-failed kakeibo
$ sudo systemctl start kakeibo
```

---

## 9. 更新するとき

```bash
$ cd ~/receipt-kakeibo
$ git pull
$ .venv/bin/pip install -r requirements.txt   # requirements.txt が変わったときだけ必要
$ sudo systemctl restart kakeibo
$ journalctl -u kakeibo -n 30                  # ちゃんと起動したか確認
```

`.env.example` に新しい項目が増えてたら、自分の `.env` にも足す（`diff .env.example .env` で比べられる）。

`deploy/kakeibo.service` が変わったときは、もう一度 `bash deploy/install-service.sh` を実行してから restart する。

---

## うまくいかないとき

| 症状 | 見るところ |
|---|---|
| 「ping」に反応せえへん | Message Content Intent がオンか / `DISCORD_CHANNEL_ID` が合ってるか / ボットがそのチャンネルを見られるか |
| 他の人の投稿に反応せえへん | 仕様（`DISCORD_OWNER_ID` 以外は無視する） |
| `systemctl status` が failed | `journalctl -u kakeibo -n 50` でエラーを見る |
| `Permission denied` | 保存先フォルダの持ち主（`ls -ld フォルダ`） |
| 401 / authentication エラー | トークンや API キーの貼り間違い（前後の空白も） |
| SSL / 証明書エラー | ラズパイの時刻（`timedatectl`） |
