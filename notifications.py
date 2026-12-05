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


async def _resolve_member_name(uid: int, member_map: dict[int, dict]) -> str:
    """دریافت نام نمایشی خوانا برای عضو در اعلان‌ها"""
    calling = await db.get_user_calling_name(uid)
    if calling:
        return calling
    m = member_map.get(uid)
    if m:
        return m.get("display_name") or m.get("nickname") or m.get("full_name") or "هم‌گروهی"
    return "هم‌گروهی"


async def _dispatch_notifications(
    tasks_data: list[tuple[int, str]],
    buttons: list[list[tuple[str, str]]],
    bot=None,
) -> int:
    """ارسال موازی اعلان‌ها به کاربران از طریق بات Aiogram یا HTTP API"""
    if not tasks_data:
        return 0

    aiogram_markup = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=txt, callback_data=cb) for txt, cb in row]
            for row in buttons
        ]
    )
    json_markup = {
        "inline_keyboard": [
            [{"text": txt, "callback_data": cb} for txt, cb in row]
            for row in buttons
        ]
    }

    if bot is not None:
        async def _send_via_bot(uid: int, txt: str) -> bool:
            try:
                await bot.send_message(uid, txt, parse_mode="HTML", reply_markup=aiogram_markup)
                return True
            except Exception as exc:
                logger.debug(f"Notify skipped for {uid}: {exc}")
                return False

        results = await asyncio.gather(*[_send_via_bot(u, t) for u, t in tasks_data], return_exceptions=True)
        return sum(1 for r in results if r is True)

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
                    logger.debug(f"HTTP notify skipped for {uid}: {exc}")
                    return False

            results = await asyncio.gather(*[_send_via_http(u, t) for u, t in tasks_data], return_exceptions=True)
            return sum(1 for r in results if r is True)
    except Exception as exc:
        logger.debug(f"Notify session error: {exc}")
        return 0


async def notify_expense_event(
    event_type: str,
    group_id: int,
    actor_id: int,
    title: str,
    amount: int,
    payer_id: int,
    shares: dict[int, int] | None = None,
    bot=None,
    expense_id: int | None = None,
) -> int:
    """
    اطلاع‌رسانی خودکار و محترمانه به اعضای درگیر در هزینه (به جز ثبت‌کننده/ویرایش‌کننده)
    با احترام به تنظیمات بی‌صدا بودن اعلان کاربر و امکان ثبت کامنت روی هزینه.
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
    actor_name = await _resolve_member_name(actor_id, member_map)
    payer_name = await _resolve_member_name(payer_id, member_map)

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

    buttons: list[list[tuple[str, str]]] = []
    if expense_id and event_type != "deleted":
        buttons.append([
            ("💬 گذاشتن کامنت", f"exp:cmt:{expense_id}:{group_id}"),
            ("🔍 جزئیات هزینه", f"exp:view:{expense_id}:{group_id}"),
        ])
    buttons.append([
        ("📊 حساب گروه", f"grp:report:{group_id}"),
        ("🔕 بی‌صدا کردن", "set:mute_exp"),
    ])
    return await _dispatch_notifications(tasks_data, buttons, bot=bot)


async def notify_expense_comment(
    expense_id: int,
    group_id: int,
    commenter_id: int,
    comment_text: str,
    bot=None,
) -> int:
    """اطلاع‌رسانی کامنت جدید به پرداخت‌کننده و اعضای سهیم در هزینه"""
    if not bot and not BOT_TOKEN:
        return 0

    group = await db.get_group_by_id(group_id)
    expense = await db.get_expense_by_id(expense_id, group_id)
    if not group or not expense:
        return 0

    members = await db.get_group_members(group_id)
    if not members:
        return 0

    tone = await db.get_group_tone(group_id)
    member_map = {m["id"]: m for m in members}
    commenter_name = await _resolve_member_name(commenter_id, member_map)

    share_ids = {int(s["user_id"]) for s in expense.get("shares", [])}
    candidate_ids = (share_ids | {int(expense["payer_id"])}) - {commenter_id}
    recipient_ids = [uid for uid in candidate_ids if uid in member_map]
    if not recipient_ids:
        return 0

    g_title = safe(group["title"])
    exp_title = safe(expense["title"])
    amt_str = format_amount(expense["amount"])
    if tone == "formal":
        header = f"💬 <b>یادداشت جدید روی هزینه «{exp_title}»</b>"
    elif tone == "toxic":
        header = f"💬 <b>کامنت جدید رو خرج «{exp_title}»!</b>"
    else:
        header = f"💬 <b>کامنت جدید روی هزینه «{exp_title}»</b> ☕"

    msg_text = (
        f"{header}\n"
        f"👥 گروه: <b>«{g_title}»</b> • 💰 <b>{amt_str}</b>\n\n"
        f"🗣️ <b>{safe(commenter_name)}:</b>\n"
        f"<i>«{safe(comment_text)}»</i>"
    )

    tasks_data = []
    for uid in recipient_ids:
        prefs = await db.get_user_preferences(uid)
        if not prefs.get("notify_expenses", True):
            continue
        tasks_data.append((uid, msg_text))

    buttons = [
        [
            ("💬 پاسخ / کامنت جدید", f"exp:cmt:{expense_id}:{group_id}"),
            ("🔍 جزئیات و کامنت‌ها", f"exp:view:{expense_id}:{group_id}"),
        ],
        [
            ("📊 حساب گروه", f"grp:report:{group_id}"),
            ("🔕 بی‌صدا کردن", "set:mute_exp"),
        ],
    ]
    return await _dispatch_notifications(tasks_data, buttons, bot=bot)
