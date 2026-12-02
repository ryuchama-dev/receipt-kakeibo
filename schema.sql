-- receipt-kakeibo データベース定義（SQLite）
-- 初期化: sqlite3 data/kakeibo.db < schema.sql
-- レシート1枚 = receipts の1行、品目1つ = items の1行。
-- 金額はすべて円の整数で持つ（小数の誤差を避ける）。

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS categories (
  id   INTEGER PRIMARY KEY,
  name TEXT UNIQUE NOT NULL          -- 食費, 日用品, 外食, 交通 など
);

CREATE TABLE IF NOT EXISTS receipts (
  id           INTEGER PRIMARY KEY,
  store        TEXT,
  purchased_at TEXT,                   -- YYYY-MM-DD
  total        INTEGER,                -- 円
  image_path   TEXT,                   -- data/images/YYYY/MM/DD/... の相対パス
  status       TEXT DEFAULT 'pending', -- pending / confirmed
  created_at   TEXT DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(store, purchased_at, total)   -- 二重登録防止（店名＋日付＋合計）
);

CREATE TABLE IF NOT EXISTS items (
  id          INTEGER PRIMARY KEY,
  receipt_id  INTEGER NOT NULL REFERENCES receipts(id),
  name        TEXT,
  price       INTEGER,                 -- 円
  category_id INTEGER REFERENCES categories(id)
);

-- 月別・カテゴリ別の集計用
CREATE INDEX IF NOT EXISTS idx_receipts_purchased_at ON receipts(purchased_at);
CREATE INDEX IF NOT EXISTS idx_items_receipt_id      ON items(receipt_id);
CREATE INDEX IF NOT EXISTS idx_items_category_id     ON items(category_id);

-- 初期カテゴリ（分類係はこの一覧から選ぶ。あとから追加してよい）
INSERT OR IGNORE INTO categories (name) VALUES
  ('食費'),
  ('外食'),
  ('日用品'),
  ('交通'),
  ('趣味・娯楽'),
  ('医療'),
  ('その他');
