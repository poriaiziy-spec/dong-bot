import asyncio
import logging
import aiohttp
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

import database as db
from config import BOT_TOKEN
from helpers import format_amount, safe

logger = logging.getLogger(__name__)


def _build_expense_notice_text(
    event_type: str,
    tone: str,
    group_title: str,
    actor_name: str,
    payer_name: str,
    title: str,
    amount: int,
    user_share: int | None = None,
) -> str:
    """تولید متن کوتاه و محترمانه اعلان هزینه متناسب با لحن گروه"""
    g_title = safe(group_title)
    a_name = safe(actor_name)
    p_name = safe(payer_name)
    exp_title = safe(title)
    amt_str = format_amount(amount)

    share_line = ""
    if user_share and user_share > 0:
        share_line = f"\n📌 <b>سهم شما:</b> {format_amount(user_share)}"

    if event_type == "deleted":
        if tone == "formal":
            return (
                f"🗑️ <b>حذف هزینه در گروه «{g_title}»</b>\n\n"
                f"هزینه <b>«{exp_title}»</b> به مبلغ <b>{amt_str}</b> توسط {a_name} حذف شد و تراز حساب‌ها به‌روزرسانی گردید."
            )
        elif tone == "toxic":
            return (
                f"🗑️ <b>یه خرج تو «{g_title}» پرید!</b>\n\n"
                f"{a_name} هزینه <b>«{exp_title}»</b> ({amt_str}) رو پاک کرد. حسابا دوباره ردیف شد!"
            )
        else:
            return (
                f"🗑️ <b>حذف هزینه در «{g_title}»</b>\n\n"
                f"{a_name} هزینه <b>«{exp_title}»</b> به مبلغ <b>{amt_str}</b> رو حذف کرد و حساب‌ها آپدیت شد."
            )

    if event_type == "updated":
        if tone == "formal":
            return (
                f"✏️ <b>ویرایش هزینه در گروه «{g_title}»</b>\n\n"
                f"هزینه <b>«{exp_title}»</b> توسط {a_name} به مبلغ <b>{amt_str}</b> (پرداخت‌کننده: {p_name}) ویرایش شد.{share_line}"
            )
        elif tone == "toxic":
            return (
                f"✏️ <b>دخل و تصرف تو خرج «{g_title}»!</b>\n\n"
                f"{a_name} فاکتور <b>«{exp_title}»</b> رو ادیت زد؛ کلش شد <b>{amt_str}</b> (حساب‌کننده: {p_name}).{share_line}"
            )
        else:
            return (
                f"✏️ <b>ویرایش هزینه در «{g_title}»</b>\n\n"
                f"{a_name} هزینه <b>«{exp_title}»</b> رو ویرایش کرد:\n"
                f"💰 مبلغ: <b>{amt_str}</b> | 👤 پرداخت‌کننده: {p_name}{share_line}"
            )

    # پیش‌فرض: ثبت هزینه جدید ("added")
    if tone == "formal":
        return (
            f"💸 <b>ثبت هزینه جدید در گروه «{g_title}»</b>\n\n"
            f"🏷️ شرح: <b>{exp_title}</b>\n"
            f"💰 مبلغ کل: <b>{amt_str}</b>\n"
            f"👤 پرداخت‌کننده: {p_name}{share_line}"
        )
    elif tone == "toxic":
        return (
            f"💸 <b>خرج جدید تو «{g_title}» افتاد گردن جمع!</b>\n\n"
            f"🏷️ بابت: <b>{exp_title}</b>\n"
            f"💰 مبلغ: <b>{amt_str}</b> (کارت کشنده: {p_name}){share_line}"
        )
    else:
        return (
            f"💸 <b>هزینه جدید در «{g_title}»</b> ☕\n\n"
            f"🏷️ بابت: <b>{exp_title}</b>\n"
            f"💰 مبلغ: <b>{amt_str}</b> • 👤 حساب‌کننده: {p_name}{share_line}"
        )


async def notify_expense_event(
    event_type: str,
    group_id: int,
    actor_id: int,
    title: str,
    amount: int,
    payer_id: int,
    shares: dict[int, int] | None = None,
    bot=None,
) -> int:
    """
    اطلاع‌رسانی خودکار و محترمانه به اعضای درگیر در هزینه (به جز ثبت‌کننده/ویرایش‌کننده)
    با احترام به تنظیمات بی‌صدا بودن اعلان کاربر.
    """
    if not bot and not BOT_TOKEN:
        return 0

    group = await db.get_group_by_id(group_id)
    if not group:
        return 0

    members = await db.get_group_members(group_id)
    if not members:
        return 0

    tone = await db.get_group_tone(group_id)
    member_map = {m["id"]: m for m in members}

    def _name_of(uid: int) -> str:
        m = member_map.get(uid)
        if m:
            return m.get("display_name") or m.get("nickname") or m.get("full_name") or "هم‌گروهی"
        return "هم‌گروهی"

    actor_name = await db.get_user_calling_name(actor_id) or _name_of(actor_id)
    payer_name = await db.get_user_calling_name(payer_id) or _name_of(payer_id)

    shares_map = {int(k): int(v) for k, v in (shares or {}).items()}
    candidate_ids = (set(shares_map.keys()) | {payer_id}) - {actor_id}
    # فقط اعضای فعال فعلی گروه پیام می‌گیرند
    recipient_ids = [uid for uid in candidate_ids if uid in member_map]
    if not recipient_ids:
        return 0

    # فیلتر کاربرانی که اعلان هزینه را خاموش کرده‌اند و ساخت پیام اختصاصی هر نفر
    tasks_data = []
    for uid in recipient_ids:
        prefs = await db.get_user_preferences(uid)
        if not prefs.get("notify_expenses", True):
            continue
        user_share = shares_map.get(uid) if uid != payer_id else None
        msg_text = _build_expense_notice_text(
            event_type=event_type,
            tone=tone,
            group_title=group["title"],
            actor_name=actor_name,
            payer_name=payer_name,
            title=title,
            amount=amount,
            user_share=user_share,
        )
        tasks_data.append((uid, msg_text))

    if not tasks_data:
        return 0

    aiogram_markup = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="📊 حساب گروه", callback_data=f"grp:report:{group_id}"),
            InlineKeyboardButton(text="🔕 بی‌صدا کردن", callback_data="set:mute_exp"),
        ]
    ])
    json_markup = {
        "inline_keyboard": [
            [
                {"text": "📊 حساب گروه", "callback_data": f"grp:report:{group_id}"},
                {"text": "🔕 بی‌صدا کردن", "callback_data": "set:mute_exp"},
            ]
        ]
    }

    sent_count = 0

    if bot is not None:
        async def _send_via_bot(uid: int, txt: str) -> bool:
            try:
                await bot.send_message(uid, txt, parse_mode="HTML", reply_markup=aiogram_markup)
                return True
            except Exception as exc:
                logger.debug(f"Expense notify skipped for {uid}: {exc}")
                return False

        results = await asyncio.gather(*[_send_via_bot(u, t) for u, t in tasks_data], return_exceptions=True)
        sent_count = sum(1 for r in results if r is True)
    else:
        api_url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        timeout = aiohttp.ClientTimeout(total=2.5)
        try:
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async def _send_via_http(uid: int, txt: str) -> bool:
                    try:
                        payload = {
                            "chat_id": uid,
                            "text": txt,
                            "parse_mode": "HTML",
                            "reply_markup": json_markup,
                        }
                        async with session.post(api_url, json=payload) as resp:
                            return resp.status == 200
                    except Exception as exc:
                        logger.debug(f"HTTP expense notify skipped for {uid}: {exc}")
                        return False

                results = await asyncio.gather(*[_send_via_http(u, t) for u, t in tasks_data], return_exceptions=True)
                sent_count = sum(1 for r in results if r is True)
        except Exception as exc:
            logger.debug(f"Expense notify session error: {exc}")

    return sent_count
