"""Discord ボット本体。

- 「ping」に「pong」と返す（フェーズ0の動作確認）
- #レシート に自分が画像を投稿したら、画像を保存して係のリレーに回し、結果を返信する
- 結果に ✅ ボタンを付け、押されたら記帳係が DB に登録する
- 自分以外の投稿、別チャンネルの投稿、画像以外の投稿は無視する
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from pathlib import Path

import anthropic
import discord

from kakeibo.agents.llm import AgentError
from kakeibo.config import Settings
from kakeibo.db.ledger import DuplicateReceipt, Ledger
from kakeibo.formatting import summary
from kakeibo.pipeline import Pipeline, PipelineResult, build_pipeline

log = logging.getLogger(__name__)

IMAGE_TYPES = {"image/jpeg", "image/png", "image/gif", "image/webp"}


def save_image(image_dir: Path, data: bytes, filename: str, now: datetime | None = None) -> Path:
    """data/images/YYYY/MM/DD/HHMMSS_<元のファイル名> に保存する。"""
    now = now or datetime.now()
    folder = image_dir / f"{now:%Y}" / f"{now:%m}" / f"{now:%d}"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{now:%H%M%S}_{Path(filename).name}"
    path.write_bytes(data)
    return path


class ConfirmView(discord.ui.View):
    """✅ 登録ボタン。押せるのは持ち主だけ。"""

    def __init__(self, ledger: Ledger, result: PipelineResult, image_path: str, owner_id: int):
        super().__init__(timeout=24 * 60 * 60)
        self.ledger = ledger
        self.result = result
        self.image_path = image_path
        self.owner_id = owner_id

    @discord.ui.button(label="登録", emoji="✅", style=discord.ButtonStyle.success)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message("これは持ち主しか押されへんで", ephemeral=True)
            return
        try:
            receipt_id = await asyncio.to_thread(
                self.ledger.record, self.result.receipt, self.image_path
            )
        except DuplicateReceipt:
            await interaction.response.send_message(
                "同じ店・同じ日・同じ合計のレシートがもう登録されてるから、登録せえへんかった",
                ephemeral=True,
            )
            return
        button.disabled = True
        self.stop()
        await interaction.response.edit_message(view=self)
        await interaction.followup.send(f"登録したで（No.{receipt_id}）")


class KakeiboBot(discord.Client):
    def __init__(self, settings: Settings, pipeline: Pipeline, ledger: Ledger):
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(intents=intents)
        self.settings = settings
        self.pipeline = pipeline
        self.ledger = ledger

    async def on_ready(self):
        log.info("ログインした: %s", self.user)

    async def on_message(self, message: discord.Message):
        if message.author.bot or message.author.id != self.settings.discord_owner_id:
            return
        if message.channel.id != self.settings.discord_channel_id:
            return

        if message.content.strip().lower() == "ping":
            await message.reply("pong")
            return

        images = [a for a in message.attachments if (a.content_type or "").split(";")[0] in IMAGE_TYPES]
        for attachment in images:
            await self.handle_receipt(message, attachment)

    async def handle_receipt(self, message: discord.Message, attachment: discord.Attachment):
        reply = await message.reply("読み取り中…")
        data = await attachment.read()
        media_type = (attachment.content_type or "image/jpeg").split(";")[0]
        path = save_image(self.settings.image_dir, data, attachment.filename)
        log.info("画像を保存: %s", path)

        try:
            result = await asyncio.to_thread(self.pipeline.run, data, media_type)
        except AgentError as e:
            log.warning("リレー失敗: %s", e)
            await reply.edit(content=f"読み取りに失敗した：{e}")
            return
        except Exception:
            log.exception("リレー中に想定外のエラー")
            await reply.edit(content="読み取り中に想定外のエラーが出た。ログを見てな")
            return

        view = ConfirmView(self.ledger, result, str(path), self.settings.discord_owner_id)
        await reply.edit(content=summary(result), view=view)


def run(settings: Settings) -> None:
    ledger = Ledger(settings.db_path)
    ledger.init_db()
    pipeline = build_pipeline(
        anthropic.Anthropic(), settings.reader_model, settings.classifier_model, ledger
    )
    bot = KakeiboBot(settings, pipeline, ledger)
    bot.run(settings.discord_bot_token, log_handler=None)
