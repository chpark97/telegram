"""Crystal Miner - Telegram Bot with Stars Payment"""
import os
import logging
import httpx
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
    WebAppInfo, LabeledPrice,
)
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    PreCheckoutQueryHandler, MessageHandler, filters,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.getenv("BOT_TOKEN", "YOUR_BOT_TOKEN")
WEBAPP_URL = os.getenv("WEBAPP_URL", "https://yourdomain.com")
SERVER_URL = os.getenv("SERVER_URL", "http://localhost:8000")

# Stars shop items
SHOP_ITEMS = {
    "diamond_10": {"title": "💎 10 다이아몬드", "description": "게임 내 프리미엄 화폐 10개", "price": 10},
    "diamond_50": {"title": "💎 55 다이아몬드", "description": "50+5 보너스! 프리미엄 화폐", "price": 45},
    "diamond_100": {"title": "💎 120 다이아몬드", "description": "100+20 보너스! 프리미엄 화폐", "price": 80},
    "starter_pack": {"title": "🎁 스타터 팩", "description": "다이아 30개 + 탭파워 x2 부스트", "price": 30},
}


async def start(update: Update, context):
    keyboard = [
        [InlineKeyboardButton("⛏️ 게임 시작!", web_app=WebAppInfo(url=WEBAPP_URL))],
        [InlineKeyboardButton("🏪 상점", callback_data="shop"),
         InlineKeyboardButton("🏆 랭킹", callback_data="leaderboard")],
        [InlineKeyboardButton("📖 도움말", callback_data="help")],
    ]
    await update.message.reply_text(
        "⛏️ **Crystal Miner** 에 오신 것을 환영합니다!\n\n"
        "크리스탈을 채굴하고, 장비를 업그레이드하고,\n"
        "최강의 광부가 되어보세요! 💎\n\n"
        "🎁 매일 접속하면 보너스 다이아몬드!\n"
        "🏆 랭킹에서 다른 광부들과 경쟁하세요!",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown",
    )


async def button_handler(update: Update, context):
    query = update.callback_query
    await query.answer()

    if query.data == "shop":
        keyboard = []
        for item_id, item in SHOP_ITEMS.items():
            keyboard.append([
                InlineKeyboardButton(
                    f"{item['title']} - ⭐{item['price']}",
                    callback_data=f"buy_{item_id}",
                )
            ])
        keyboard.append([InlineKeyboardButton("🔙 돌아가기", callback_data="back")])
        await query.edit_message_text(
            "🏪 **Stars 상점**\n\n"
            "텔레그램 Stars로 다이아몬드를 구매하세요!\n"
            "다이아몬드로 강력한 업그레이드를 잠금해제할 수 있습니다.\n",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="Markdown",
        )

    elif query.data.startswith("buy_"):
        item_id = query.data[4:]
        item = SHOP_ITEMS.get(item_id)
        if not item:
            return
        await context.bot.send_invoice(
            chat_id=query.from_user.id,
            title=item["title"],
            description=item["description"],
            payload=item_id,
            currency="XTR",  # Telegram Stars
            prices=[LabeledPrice(label=item["title"], amount=item["price"])],
        )

    elif query.data == "leaderboard":
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.get(f"{SERVER_URL}/api/leaderboard")
                data = resp.json()
        except Exception:
            data = []

        if not data:
            text = "🏆 **랭킹**\n\n아직 플레이어가 없습니다. 첫 번째 광부가 되어보세요!"
        else:
            medals = ["🥇", "🥈", "🥉"]
            lines = ["🏆 **Top 10 랭킹**\n"]
            for entry in data[:10]:
                rank = entry["rank"]
                medal = medals[rank - 1] if rank <= 3 else f"{rank}."
                crystals = entry["total_crystals"]
                if crystals >= 1e12:
                    crystal_str = f"{crystals/1e12:.1f}T"
                elif crystals >= 1e9:
                    crystal_str = f"{crystals/1e9:.1f}B"
                elif crystals >= 1e6:
                    crystal_str = f"{crystals/1e6:.1f}M"
                elif crystals >= 1e3:
                    crystal_str = f"{crystals/1e3:.1f}K"
                else:
                    crystal_str = f"{crystals:.0f}"
                lines.append(f"{medal} **{entry['username']}** - {crystal_str} 💎 (P{entry['prestige_level']})")
            text = "\n".join(lines)

        keyboard = [[InlineKeyboardButton("🔙 돌아가기", callback_data="back")]]
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

    elif query.data == "help":
        text = (
            "📖 **Crystal Miner 도움말**\n\n"
            "⛏️ **기본 플레이**\n"
            "크리스탈을 탭하여 채굴하세요!\n\n"
            "🔧 **업그레이드**\n"
            "• 곡괭이 강화: 탭당 채굴량 증가\n"
            "• 자동 채굴기: 자동으로 크리스탈 생산\n"
            "• 폭발 장치: 대량 채굴\n\n"
            "💎 **다이아몬드**\n"
            "프리미엄 업그레이드 구매에 사용\n"
            "매일 출석 보상으로 획득 가능!\n\n"
            "🔄 **프레스티지**\n"
            "리셋 후 영구 보너스 획득!\n"
            "총 채굴량이 많을수록 보너스 UP\n\n"
            "🏆 **랭킹**\n"
            "총 채굴량 기준 글로벌 랭킹 경쟁!"
        )
        keyboard = [[InlineKeyboardButton("🔙 돌아가기", callback_data="back")]]
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

    elif query.data == "back":
        keyboard = [
            [InlineKeyboardButton("⛏️ 게임 시작!", web_app=WebAppInfo(url=WEBAPP_URL))],
            [InlineKeyboardButton("🏪 상점", callback_data="shop"),
             InlineKeyboardButton("🏆 랭킹", callback_data="leaderboard")],
            [InlineKeyboardButton("📖 도움말", callback_data="help")],
        ]
        await query.edit_message_text(
            "⛏️ **Crystal Miner** 에 오신 것을 환영합니다!\n\n"
            "크리스탈을 채굴하고, 장비를 업그레이드하고,\n"
            "최강의 광부가 되어보세요! 💎\n\n"
            "🎁 매일 접속하면 보너스 다이아몬드!\n"
            "🏆 랭킹에서 다른 광부들과 경쟁하세요!",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="Markdown",
        )


async def precheckout(update: Update, context):
    """Approve all pre-checkout queries."""
    await update.pre_checkout_query.answer(ok=True)


async def successful_payment(update: Update, context):
    """Handle successful Stars payment."""
    payment = update.message.successful_payment
    user_id = update.effective_user.id
    item_id = payment.invoice_payload

    # Notify server to grant rewards
    try:
        async with httpx.AsyncClient() as client:
            await client.post(f"{SERVER_URL}/api/purchase", json={
                "user_id": user_id,
                "item_id": item_id,
                "stars_amount": payment.total_amount,
                "telegram_charge_id": payment.telegram_payment_charge_id,
            })
    except Exception as e:
        logger.error(f"Failed to confirm purchase: {e}")

    item = SHOP_ITEMS.get(item_id, {})
    await update.message.reply_text(
        f"✅ 결제 완료!\n\n"
        f"{item.get('title', item_id)} 구매 성공!\n"
        f"게임에 접속하면 보상이 적용됩니다. 🎉",
    )


def main():
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(PreCheckoutQueryHandler(precheckout))
    app.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, successful_payment))

    logger.info("Bot started!")
    app.run_polling()


if __name__ == "__main__":
    main()
