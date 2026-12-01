from aiogram import Router
from aiogram.types import (
    InlineQuery,
    InlineQueryResultArticle,
    InputTextMessageContent,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)

import database as db
from calculator import calculate_group_balances
from helpers import format_amount, safe, parse_quick_expense_text
from bank_utils import format_card_number

router = Router()


@router.inline_query()
async def handle_inline_query(inline_query: InlineQuery):
    """
    پشتیبانی از حالت Inline (@bot در گروه‌ها و چت‌های تلگرام):
    - اشتراک‌گذاری صورت‌حساب و فرمول تسویه هر گروه با یک کلیک
    - محاسبه سریع دنگ متنی (مثلاً: @bot پیتزا ۵۰۰ هزار)
    """
    user_id = inline_query.from_user.id
    query = (inline_query.query or "").strip()

    try:
        me = await inline_query.bot.me()
        bot_username = me.username or "ddongg107_bot"
    except Exception:
        bot_username = "ddongg107_bot"

    results = []

    # ۱. اگر کاربر عنوان و مبلغ نوشته (مثلاً: پیتزا ۵۰۰ هزار)، محاسبه‌گر سریع دنگ نشان بده
    parsed = parse_quick_expense_text(query)
    if parsed:
        title = parsed["title"]
        amount = parsed["amount"]
        split_lines = [
            f"  • بین ۲ نفر: <b>{format_amount(amount // 2)}</b>",
            f"  • بین ۳ نفر: <b>{format_amount(amount // 3)}</b>",
            f"  • بین ۴ نفر: <b>{format_amount(amount // 4)}</b>",
        ]
        msg_text = (
            f"💸 <b>محاسبه دنگ «{safe(title)}»</b>\n"
            f"💰 مبلغ کل: <b>{format_amount(amount)}</b>\n\n"
            + "\n".join(split_lines)
            + "\n\n☕ <i>برای ثبت دقیق توی گروه و ذخیره کارت‌ها دکمه زیر رو بزنید:</i>"
        )
        results.append(
            InlineQueryResultArticle(
                id=f"qcalc_{amount}",
                title=f"💸 محاسبه «{title}» ({format_amount(amount)})",
                description=f"۲ نفره: {format_amount(amount // 2)} | ۳ نفره: {format_amount(amount // 3)}",
                input_message_content=InputTextMessageContent(
                    message_text=msg_text,
                    parse_mode="HTML",
                ),
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                    InlineKeyboardButton(
                        text="➕ ثبت در ربات کافه دنگ ☕",
                        url=f"https://t.me/{bot_username}?start=add",
                    )
                ]]),
            )
        )

    # ۲. نمایش صورت‌حساب و تسویه گروه‌های کاربر برای ارسال مستقیم داخل گروه تلگرامی
    groups = await db.get_user_groups(user_id)
    for g in groups:
        if query and not parsed and query.lower() not in g["title"].lower():
            continue

        gid = g["id"]
        members = await db.get_group_members(gid)
        active_expenses = await db.get_active_expenses(gid)
        calc = calculate_group_balances(members, active_expenses)
        total_spent = calc["total_spent"]
        settlements = calc["settlements"]

        lines = [
            f"☕ <b>صورت‌حساب گروه «{safe(g['title'])}»</b>",
            f"💰 مجموع هزینه‌های دوره: <b>{format_amount(total_spent)}</b>",
            "─────────────────",
        ]
        if not settlements:
            lines.append("✨ همه حساب‌ها کاملاً صاف و تسویه‌ست!")
            desc = f"مجموع: {format_amount(total_spent)} • حساب‌ها صاف"
        else:
            lines.append("⚖️ <b>تسویه نهایی:</b>")
            for idx, item in enumerate(settlements, 1):
                d_name = safe(item["from_name"])
                c_name = safe(item["to_name"])
                card = item["to_user"].get("card_number")
                card_txt = f"\n   💳 <code>{format_card_number(card)}</code>" if card else ""
                ex_tag = " <i>(عضو سابق)</i>" if item.get("is_ex_member") else ""
                lines.append(f"{idx}. <b>{d_name}</b> ➔ <b>{format_amount(item['amount'])}</b> به <b>{c_name}</b>{ex_tag}{card_txt}")
            desc = f"{len(settlements)} تسویه باقی‌مانده • مجموع {format_amount(total_spent)}"

        lines.append("\n🤖 <i>محاسبه شده با کافه دنگ</i>")
        results.append(
            InlineQueryResultArticle(
                id=f"grp_{gid}",
                title=f"📊 صورت‌حساب «{g['title']}»",
                description=desc,
                input_message_content=InputTextMessageContent(
                    message_text="\n".join(lines),
                    parse_mode="HTML",
                ),
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                    InlineKeyboardButton(
                        text="📱 ورود به گروه / ثبت هزینه ☕",
                        url=f"https://t.me/{bot_username}?start=join_{g['invite_code']}",
                    )
                ]]),
            )
        )

    if not results:
        results.append(
            InlineQueryResultArticle(
                id="empty_help",
                title="☕ کافه دنگ — هنوز گروهی نداری یا نتیجه‌ای یافت نشد",
                description="برای شروع ربات را باز کن یا بنویس: پیتزا ۵۰۰ هزار",
                input_message_content=InputTextMessageContent(
                    message_text="☕ <b>کافه دنگ</b> — همراه مدیریت دنگ و دورهمی‌ها!\nبرای عضویت یا ساخت گروه کلیک کن:",
                    parse_mode="HTML",
                ),
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                    InlineKeyboardButton(text="🚀 شروع کافه دنگ", url=f"https://t.me/{bot_username}")
                ]]),
            )
        )

    await inline_query.answer(results[:15], cache_time=10, is_personal=True)
