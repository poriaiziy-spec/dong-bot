from aiogram import Router, F
from aiogram.filters import CommandStart, Command, CommandObject
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext

import database as db
import keyboards as kb
from config import ADMIN_IDS
from helpers import safe, format_amount
from name_utils import guess_meaningful_name, clean_input_name, is_clean_persian_name, is_valid_user_name
from states import NamePromptStates

router = Router()


async def build_main_menu_text(user_id: int, calling_name: str, is_returning: bool = False) -> str:
    """تولید متن کوتاه، صمیمی و کاربردی منوی اصلی همراه با تراز مالی زنده کاربر"""
    bal = await db.get_user_overall_balance(user_id)
    net = bal["net_total"]
    cred = bal["total_creditor"]
    debt = bal["total_debtor"]
    grp_cnt = bal["groups_count"]

    if grp_cnt == 0:
        status_block = "📭 هنوز عضو گروهی نیستی — از پایین یه گروه بساز یا با لینک دعوت دوستات وارد شو!"
    elif net > 0:
        status_block = f"💚 <b>وضعیت کلی شما:</b> {format_amount(net)} طلبکار"
    elif net < 0:
        status_block = f"🔴 <b>وضعیت کلی شما:</b> {format_amount(abs(net))} بدهکار"
    else:
        status_block = "✨ <b>وضعیت کلی شما:</b> همه حساب‌هات صاف و تسویه‌ست!"

    if grp_cnt > 0 and (cred > 0 or debt > 0):
        status_block += f"\n<i>(در {grp_cnt} گروه • طلب: {format_amount(cred)} | بدهی: {format_amount(debt)})</i>"

    fp = await db.get_user_fun_profile(user_id)
    fun_line = f"🎭 <b>پروفایل فان شما:</b> {fp['fun_avatar']} {safe(fp['fun_title'])}"

    greeting = (
        f"سلام <b>{safe(calling_name)}</b> عزیز! خوش برگشتی به کافه دنگ ☕"
        if is_returning
        else f"سلام <b>{safe(calling_name)}</b> عزیز! به <b>کافه دنگ ☕</b> خوش اومدی"
    )
    return (
        f"{greeting}\n"
        f"{fun_line}\n\n"
        f"{status_block}\n\n"
        "💡 <i>نکته سریع: همینجا می‌تونی بگی «پیتزا ۳۵۰ هزار» تا فوری ثبتش کنم، یا از دکمه‌های زیر استفاده کنی:</i>"
    )


def get_help_text(calling_name: str) -> str:
    return f"""
☕ <b>راهنمای سریع کافه دنگ</b>

سلام <b>{safe(calling_name)}</b>! کار با ربات خیلی ساده و سریعه:

<b>۱. ثبت هزینه با یک پیام (جدید ⚡):</b>
کافیه همینجا بنویسی: <code>شام ۳۵۰ هزار</code> یا <code>۴ تا نوشابه ۳۵ تومن</code> تا ربات بفهمه و با یک کلیک توی گروه ثبتش کنه!

<b>۲. کارت بانکی:</b>
در بخش <b>«💳 شماره کارت بانکی من»</b> کارتت رو ثبت کن تا هنگام تسویه، هم‌گروهی‌ها مستقیم کارت اصلیت رو ببینن.

<b>۳. گروه‌ها و لحن ربات:</b>
گروه بساز، لینک دعوت بفرست و از تنظیمات گروه بگو لحن ربات چطور باشه:
• 👔 <b>رسمی</b> | 😊 <b>دوستانه</b> | 🔞 <b>بی‌ادب (+18)</b>

<b>۴. تسهیم و تسویه هوشمند:</b>
می‌تونی هزینه رو <b>مساوی</b>، <b>ضریبی (۲×، ۳×)</b> یا با <b>مبلغ دلخواه</b> بین بچه‌ها تقسیم کنی و توی فرمول تسویه، بدهی‌ها با کمترین کارت‌به‌کارت صاف بشن.

<b>۵. دستورات سریع:</b>
• /add — ثبت سریع هزینه
• /balance — مشاهده تراز حساب‌ها در همه گروه‌ها
• /settings — تنظیم پیام صبحگاهی و اعلان‌ها
• /app — باز کردن مینی‌اپ گرافیکی
"""

@router.message(CommandStart())
async def handle_start(message: Message, command: CommandObject, state: FSMContext):
    await state.clear()
    user = message.from_user
    if not user:
        return
        
    # پاکسازی تمام پیام‌های مکالمه قبلی از صفحه چت جهت تمیزی و آرامش چت
    await db.cleanup_chat_history(message.bot, user.id)

    await db.upsert_user(user.id, user.username, user.full_name)
    calling_name = await db.get_user_calling_name(user.id)
    if not calling_name:
        guessed = guess_meaningful_name(user.first_name, user.last_name, user.username)
        if guessed and is_clean_persian_name(guessed):
            calling_name = guessed
            await db.set_user_calling_name(user.id, calling_name)

    # اگر اسمی تشخیص داده نشد، از کاربر می‌پرسیم
    if not calling_name:
        args = command.args
        if args and args.startswith("join_"):
            await state.update_data(pending_join_invite=args.replace("join_", "").strip())
            prompt_title = "داری وارد یک جمع باحال میشی ☕"
        else:
            prompt_title = "سلام! به <b>کافه دنگ ☕</b> خوش اومدی"
            
        await state.set_state(NamePromptStates.waiting_for_name)
        text = (
            f"{prompt_title}\n\n"
            "برای اینکه توی حساب‌کتاب‌ها و جمع‌ها اسمت قشنگ و خوانا نمایش داده بشه، دوست داری با چه اسمی صدات بزنم؟\n\n"
            "✍️ <b>اسمت رو (فارسی یا انگلیسی) بنویس و بفرست:</b>"
        )
        sent = await message.answer(text, parse_mode="HTML")
        await db.record_chat_message(user.id, sent.message_id)
        try:
            await message.delete()
        except Exception:
            pass
        return

    # بررسی پیوستن با لینک دعوت یا ورود سریع به ثبت هزینه
    args = command.args
    if args == "add":
        from handlers.expenses import handle_quick_add_entry
        await handle_quick_add_entry(message, state)
        return
    if args and args.startswith("join_"):
        invite_code = args.replace("join_", "").strip()
        group = await db.get_group_by_code(invite_code)
        
        if group:
            added, nickname = await db.add_group_member(group["id"], user.id, calling_name)
            members = await db.get_group_members(group["id"])
            fp = await db.get_user_fun_profile(user.id)
            if added:
                msg = (
                    f"🎉 <b>خوش اومدی {safe(calling_name)}! به جمع «{safe(group['title'])}» اضافه شدی</b> ☕\n"
                    f"🎭 <b>پروفایل رندوم و فان شما:</b> {fp['fun_avatar']} {safe(fp['fun_title'])}\n\n"
                    f"👥 تعداد اعضا: {len(members)} نفر. از داشبورد زیر می‌تونی خرج‌ها و حساب‌ها رو ببینی:"
                )
            else:
                msg = (
                    f"سلام <b>{safe(calling_name)}</b>! تو از قبل عضو گروه <b>«{safe(group['title'])}»</b> هستی 😉\n\n"
                    f"👥 تعداد اعضا: {len(members)} نفر. داشبورد گروه آماده‌ست:"
                )
            
            is_creator = bool(group["created_by"] == user.id)
            sent = await message.answer(
                msg,
                parse_mode="HTML",
                reply_markup=kb.group_dashboard_keyboard(group["id"], is_creator=is_creator, user_id=user.id)
            )
            await db.record_chat_message(user.id, sent.message_id)
            try:
                await message.delete()
            except Exception:
                pass
            return
        else:
            sent = await message.answer("⚠️ این لینک دعوت نامعتبره یا منقضی شده!")
            await db.record_chat_message(user.id, sent.message_id)
            try:
                await message.delete()
            except Exception:
                pass
            return

    welcome_text = await build_main_menu_text(user.id, calling_name, is_returning=False)
    sent = await message.answer(
        welcome_text,
        parse_mode="HTML",
        reply_markup=kb.main_menu_keyboard(user.id)
    )
    await db.record_chat_message(user.id, sent.message_id)
    try:
        await message.delete()
    except Exception:
        pass


@router.message(NamePromptStates.waiting_for_name)
async def handle_name_input(message: Message, state: FSMContext):
    clean = clean_input_name(message.text or "")
    if not clean or not is_valid_user_name(clean):
        await message.answer("⚠️ لطفاً یک نام معتبر (حداقل ۲ حرف فارسی یا انگلیسی بدون عدد و علامت خاص) بنویس:")
        return

    await state.update_data(temp_name=clean)
    await state.set_state(NamePromptStates.waiting_for_confirm)
    
    text = (
        f"✨ اسمت رو <b>«{safe(clean)}»</b> ثبت کنم؟\n\n"
        "توی همه گروه‌ها و صورت‌حساب‌ها با همین اسم نمایش داده میشی."
    )
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ آره، همین خوبه", callback_data="name:confirm")],
        [InlineKeyboardButton(text="✏️ نه، عوضش می‌کنم", callback_data="name:retry")]
    ])
    await db.cleanup_chat_history(message.bot, message.from_user.id)
    sent = await message.answer(text, parse_mode="HTML", reply_markup=markup)
    await db.record_chat_message(message.from_user.id, sent.message_id)
    try:
        await message.delete()
    except Exception:
        pass


@router.callback_query(F.data == "quote:dismiss")
async def handle_quote_dismiss(callback: CallbackQuery):
    """حذف پیام صبحگاهی پس از اعلام رضایت کاربر تا چت شلوغ نشود"""
    calling_name = await db.get_user_calling_name(callback.from_user.id) or "رفیق"
    await callback.answer(f"روزت پر از اتفاق‌های قشنگ {calling_name}! ☕✨", show_alert=False)
    try:
        await callback.message.delete()
    except Exception:
        pass


@router.callback_query(F.data == "quote:mute")
async def handle_quote_mute(callback: CallbackQuery):
    """خاموش کردن دریافت پیام انگیزشی ۹ صبح با یک کلیک"""
    await db.set_user_preference(callback.from_user.id, "daily_quote_enabled", False)
    await callback.answer("🔕 پیام صبحگاهی ۹ صبح برات خاموش شد. هر وقت خواستی از «تنظیمات» روشنش کن.", show_alert=True)
    try:
        await callback.message.delete()
    except Exception:
        pass


@router.callback_query(F.data == "name:confirm")
async def handle_name_confirm(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    name = data.get("temp_name")
    if not name:
        name = "عزیز دلم"
        
    user_id = callback.from_user.id
    await db.set_user_calling_name(user_id, name)
    await callback.answer(f"✅ اسمت با موفقیت «{name}» ثبت شد جان دلم!", show_alert=True)
    
    pending_invite = data.get("pending_join_invite")
    await state.clear()
    
    if pending_invite:
        group = await db.get_group_by_code(pending_invite)
        if group:
            added, _ = await db.add_group_member(group["id"], user_id, name)
            members = await db.get_group_members(group["id"])
            fp = await db.get_user_fun_profile(user_id)
            text = (
                f"🎉 <b>به به جان دلم {safe(name)} قشنگم! صفا آوردی به دورهمی «{safe(group['title'])}»</b> ☕❤️✨\n"
                f"🎭 <b>پروفایل فان شما:</b> {fp['fun_avatar']} {safe(fp['fun_title'])}\n\n"
                f"👥 جمعمون تا الان {len(members)} نفره شده و با اومدنت حسابی قشنگ‌تر شد! بریم تو داشبورد گروه ببینیم چه خبره عزیز دلم:"
            )
            await callback.message.edit_text(text, parse_mode="HTML", reply_markup=kb.group_dashboard_keyboard(group["id"], user_id=user_id))
            await db.cleanup_chat_history(callback.bot, user_id, keep_message_id=callback.message.message_id)
            return

    fp = await db.get_user_fun_profile(user_id)
    welcome_text = (
        f"فدات شم <b>{safe(name)}</b> جانم! از این به بعد دیگه رسماً همراه و کنارت هستم ☕❤️\n"
        f"🎭 <b>پروفایل فان رندوم شما:</b> {fp['fun_avatar']} {safe(fp['fun_title'])}\n\n"
        "بگو ببینم عزیز دلم، از منوی زیر چه کاری برات انجام بدم؟"
    )
    await callback.message.edit_text(welcome_text, parse_mode="HTML", reply_markup=kb.main_menu_keyboard(user_id))
    await db.cleanup_chat_history(callback.bot, user_id, keep_message_id=callback.message.message_id)


@router.callback_query(F.data == "name:retry")
async def handle_name_retry(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    await state.set_state(NamePromptStates.waiting_for_name)
    await callback.message.edit_text(
        "✍️ <b>لطفاً اسمی که دوست داری باهاش صدات بزنم رو برام بنویس و بفرست جان دلم:</b>",
        parse_mode="HTML"
    )


@router.message(Command("myname", "name", "setname"))
@router.callback_query(F.data == "name:edit")
async def handle_name_edit_prompt(event: Message | CallbackQuery, state: FSMContext):
    user_id = event.from_user.id
    current_name = await db.get_user_calling_name(user_id) or "ثبت نشده"
    await state.set_state(NamePromptStates.waiting_for_name)
    text = (
        f"👤 نام فعلی شما پیش من: <b>«{safe(current_name)}»</b> جانِ دلم ☕❤️\n\n"
        "✍️ <b>اگه دوست داری عوضش کنی یا با یه اسم قشنگ دیگه صدات بزنم، برام بنویس و بفرست عزیز دلم:</b>"
    )
    cancel_markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ انصراف و بازگشت", callback_data="nav:main")]
    ])
    if isinstance(event, CallbackQuery):
        await event.answer()
        await event.message.edit_text(text, parse_mode="HTML", reply_markup=cancel_markup)
        await db.cleanup_chat_history(event.bot, user_id, keep_message_id=event.message.message_id)
    else:
        await db.cleanup_chat_history(event.bot, user_id)
        sent = await event.answer(text, parse_mode="HTML", reply_markup=cancel_markup)
        await db.record_chat_message(user_id, sent.message_id)
        try:
            await event.delete()
        except Exception:
            pass


@router.message(Command("help"))
@router.callback_query(F.data == "nav:help")
async def handle_help(event: Message | CallbackQuery, state: FSMContext):
    await state.clear()
    calling_name = await db.get_user_calling_name(event.from_user.id) or "جانِ دلم"
    help_text = get_help_text(calling_name)
    reply_markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 منوی اصلی", callback_data="nav:main")]
    ])
    
    if isinstance(event, CallbackQuery):
        await event.answer()
        await event.message.edit_text(help_text, parse_mode="HTML", reply_markup=reply_markup)
        await db.cleanup_chat_history(event.bot, event.from_user.id, keep_message_id=event.message.message_id)
    else:
        await db.cleanup_chat_history(event.bot, event.from_user.id)
        sent = await event.answer(help_text, parse_mode="HTML", reply_markup=reply_markup)
        await db.record_chat_message(event.from_user.id, sent.message_id)
        try:
            await event.delete()
        except Exception:
            pass


@router.message(Command("cancel"))
@router.message(F.text.in_(["لغو", "انصراف", "کنسل", "cancel", "Cancel"]))
async def handle_cancel(message: Message, state: FSMContext):
    """لغو عملیات جاری و پاکسازی حالت FSM"""
    current_state = await state.get_state()
    await state.clear()
    await db.cleanup_chat_history(message.bot, message.from_user.id)
    if current_state:
        sent = await message.answer("❌ عملیات جاری لغو شد و به منوی اصلی برگشتیم جان دلم.", reply_markup=kb.main_menu_keyboard(message.from_user.id))
    else:
        sent = await message.answer("ℹ️ در حال حاضر عملیات فعالی وجود ندارد عزیز دلم.", reply_markup=kb.main_menu_keyboard(message.from_user.id))
    await db.record_chat_message(message.from_user.id, sent.message_id)
    try:
        await message.delete()
    except Exception:
        pass


@router.message(Command("app", "miniapp"))
async def handle_miniapp_command(message: Message, state: FSMContext):
    """باز کردن مینی‌اپ اختصاصی کافه دنگ"""
    await state.clear()
    user = message.from_user
    if not user:
        return
    await db.cleanup_chat_history(message.bot, user.id)
    calling_name = await db.get_user_calling_name(user.id) or "جان دلم"
    text = (
        f"📱 <b>مینی‌اپ اختصاصی کافه دنگ ☕✨</b>\n\n"
        f"سلام <b>{safe(calling_name)}</b> قشنگم! برای اینکه همه‌چیز رو با گرافیک دلنشین و توی یک نگاه ببینی، "
        f"روی دکمه زیر بزن تا مینی‌اپ اختصاصی کافه دنگ برات باز بشه ❤️\n\n"
        f"✨ <b>امکانات مینی‌اپ:</b>\n"
        f"• 📊 داشبورد زنده طلبکاری‌ها و بدهکاری‌ها\n"
        f"• 💳 دسترسی و کپی سریع شماره کارت‌ها\n"
        f"• ⚖️ مشاهده فرمول تسویه حساب بدهی‌ها\n"
        f"• 💸 ثبت سریع و مستقیم هزینه با تسهیم هوشمند\n"
        f"• 🛒 فاکتور و لیست خرید با ضرب فی در تعداد\n"
        f"• 🍕 گردونه شانس چی بخوریم دورهمی!"
    )
    sent = await message.answer(text, parse_mode="HTML", reply_markup=kb.miniapp_keyboard(user_id=user.id))
    await db.record_chat_message(user.id, sent.message_id)
    try:
        await message.delete()
    except Exception:
        pass


@router.callback_query(F.data == "nav:main")
async def handle_nav_main(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.answer()
    user = callback.from_user
    calling_name = await db.get_user_calling_name(user.id)
    if not calling_name:
        guessed = guess_meaningful_name(user.first_name, user.last_name, user.username)
        if guessed and is_clean_persian_name(guessed):
            calling_name = guessed
            await db.set_user_calling_name(user.id, calling_name)
        else:
            calling_name = "رفیق"

    welcome_text = await build_main_menu_text(user.id, calling_name, is_returning=True)
    await callback.message.edit_text(
        welcome_text,
        parse_mode="HTML",
        reply_markup=kb.main_menu_keyboard(user.id)
    )
    await db.cleanup_chat_history(callback.bot, user.id, keep_message_id=callback.message.message_id)


@router.message(Command("balance"))
@router.callback_query(F.data == "nav:balance")
async def handle_user_balance(event: Message | CallbackQuery, state: FSMContext):
    """نمایش سریع تراز حساب‌های کاربر در تمام گروه‌ها"""
    await state.clear()
    user_id = event.from_user.id
    calling_name = await db.get_user_calling_name(user_id) or "رفیق"
    bal = await db.get_user_overall_balance(user_id)

    lines = [f"💰 <b>خلاصه حساب‌های {safe(calling_name)}:</b>\n"]
    if not bal["per_group"]:
        lines.append("📭 هنوز عضو هیچ گروهی نیستی.")
    else:
        for g in bal["per_group"]:
            n = g["net"]
            if n > 0:
                s = f"🟢 +{format_amount(n)} طلبکار"
            elif n < 0:
                s = f"🔴 {format_amount(abs(n))} بدهکار"
            else:
                s = "⚪ صاف و بی‌حساب"
            lines.append(f"▫️ <b>{safe(g['title'])}</b>: {s}")

        net = bal["net_total"]
        net_line = (
            f"🟢 <b>جمع خالص: +{format_amount(net)} طلبکار</b>"
            if net > 0
            else (f"🔴 <b>جمع خالص: {format_amount(abs(net))} بدهکار</b>" if net < 0 else "✨ <b>جمع خالص: کاملاً صاف!</b>")
        )
        lines.append(f"\n───────────────\n{net_line}")

    text = "\n".join(lines)
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👥 رفتن به گروه‌ها", callback_data="nav:my_groups")],
        [InlineKeyboardButton(text="🔙 منوی اصلی", callback_data="nav:main")]
    ])

    if isinstance(event, CallbackQuery):
        await event.answer()
        await event.message.edit_text(text, parse_mode="HTML", reply_markup=markup)
        await db.cleanup_chat_history(event.bot, user_id, keep_message_id=event.message.message_id)
    else:
        await db.cleanup_chat_history(event.bot, user_id)
        sent = await event.answer(text, parse_mode="HTML", reply_markup=markup)
        await db.record_chat_message(user_id, sent.message_id)
        try:
            await event.delete()
        except Exception:
            pass


@router.message(Command("settings"))
@router.callback_query(F.data == "nav:settings")
async def handle_user_settings(event: Message | CallbackQuery, state: FSMContext):
    """صفحه تنظیمات شخصی کاربر"""
    await state.clear()
    user_id = event.from_user.id
    calling_name = await db.get_user_calling_name(user_id) or "ثبت نشده"
    prefs = await db.get_user_preferences(user_id)
    fp = await db.get_user_fun_profile(user_id)

    text = (
        f"⚙️ <b>تنظیمات شخصی</b>\n\n"
        f"👤 نام فعلی شما: <b>{safe(calling_name)}</b>\n"
        f"🎭 پروفایل فان: <b>{fp['fun_avatar']} {safe(fp['fun_title'])}</b>\n\n"
        "از گزینه‌های زیر می‌تونی پیام صبحگاهی ۹ صبح، اعلان‌های هزینه و پروفایل فانت رو کنترل کنی:"
    )
    markup = kb.user_settings_keyboard(prefs)

    if isinstance(event, CallbackQuery):
        await event.answer()
        await event.message.edit_text(text, parse_mode="HTML", reply_markup=markup)
        await db.cleanup_chat_history(event.bot, user_id, keep_message_id=event.message.message_id)
    else:
        await db.cleanup_chat_history(event.bot, user_id)
        sent = await event.answer(text, parse_mode="HTML", reply_markup=markup)
        await db.record_chat_message(user_id, sent.message_id)
        try:
            await event.delete()
        except Exception:
            pass


@router.callback_query(F.data.startswith("set:tgl:"))
async def handle_toggle_setting(callback: CallbackQuery):
    key = callback.data.split(":")[2]
    user_id = callback.from_user.id
    prefs = await db.get_user_preferences(user_id)

    if key == "quote":
        new_val = not prefs.get("daily_quote_enabled", True)
        await db.set_user_preference(user_id, "daily_quote_enabled", new_val)
        await callback.answer("☀️ پیام انگیزشی ۹ صبح روشن شد!" if new_val else "🔕 پیام انگیزشی ۹ صبح خاموش شد.")
    elif key == "exp":
        new_val = not prefs.get("notify_expenses", True)
        await db.set_user_preference(user_id, "notify_expenses", new_val)
        await callback.answer("🔔 اعلان هزینه‌های جدید روشن شد!" if new_val else "🔕 اعلان هزینه‌های جدید خاموش شد.")
    else:
        await callback.answer()
        return

    updated_prefs = await db.get_user_preferences(user_id)
    await callback.message.edit_reply_markup(reply_markup=kb.user_settings_keyboard(updated_prefs))


@router.callback_query(F.data == "profile:reroll")
async def handle_reroll_fun_profile(callback: CallbackQuery):
    """تغییر شانسی پروفایل و لقب فان کاربر"""
    user_id = callback.from_user.id
    fp = await db.reroll_user_fun_profile(user_id)
    calling_name = await db.get_user_calling_name(user_id) or "ثبت نشده"
    prefs = await db.get_user_preferences(user_id)

    await callback.answer(f"🎲 پروفایل جدیدت: {fp['fun_avatar']} {fp['fun_title']}", show_alert=True)
    text = (
        f"⚙️ <b>تنظیمات شخصی</b>\n\n"
        f"👤 نام فعلی شما: <b>{safe(calling_name)}</b>\n"
        f"🎭 پروفایل فان: <b>{fp['fun_avatar']} {safe(fp['fun_title'])}</b>\n\n"
        "از گزینه‌های زیر می‌تونی پیام صبحگاهی ۹ صبح، اعلان‌های هزینه و پروفایل فانت رو کنترل کنی:"
    )
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=kb.user_settings_keyboard(prefs))


@router.callback_query(F.data == "set:mute_exp")
async def handle_mute_expense_notifications(callback: CallbackQuery):
    """خاموش کردن سریع اعلان هزینه‌ها مستقیم از زیر پیام نوتیفیکیشن"""
    await db.set_user_preference(callback.from_user.id, "notify_expenses", False)
    await callback.answer("🔕 اعلان هزینه‌های جدید برات خاموش شد. از بخش تنظیمات می‌تونی دوباره روشنش کنی.", show_alert=True)


@router.message(Command("reset", "reset_all_data"))
async def handle_reset_prompt(message: Message, state: FSMContext):
    await state.clear()
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("⛔ شما مجاز به اجرای دستورات مدیریتی سیستم نیستید.")
        return

    text = (
        "⚠️ <b>هشدار پاکسازی و ریست کامل اطلاعات (مخصوص مدیر):</b>\n\n"
        "آیا مطمئن هستید که می‌خواهید <b>تمام داده‌های ربات</b> را پاک کنید؟\n"
        "• تمام گروه‌ها، اعضا، دنگ‌ها، هزینه‌ها و شماره کارت‌ها کاملاً پاک خواهند شد و ربات از صفر شروع به کار می‌کند."
    )
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔥 بله، تمام داده‌ها پاک شوند", callback_data="admin:reset:confirm")],
        [InlineKeyboardButton(text="❌ انصراف", callback_data="nav:main")]
    ])
    await message.answer(text, parse_mode="HTML", reply_markup=markup)


@router.callback_query(F.data == "admin:reset:confirm")
async def handle_reset_execute(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("⛔ دسترسی غیرمجاز!", show_alert=True)
        return

    await db.reset_all_database()
    await callback.answer("✅ تمام داده‌های ربات پاک شدند!", show_alert=True)
    
    text = (
        "🧹 <b>تمام داده‌های ربات با موفقیت پاکسازی و صفر شدند!</b>\n\n"
        "ربات به حالت اولیه و صفر بازگشت."
    )
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=kb.main_menu_keyboard(callback.from_user.id))


@router.message(Command("server", "status"))
async def handle_server_status_command(message: Message):
    """مشاهده وضعیت سلامت سرور و ساعات هاست رایگان رندر (مخصوص ادمین)"""
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("⛔ این دستور مخصوص مدیریت سیستم است.")
        return

    from server_monitor import get_server_status_data, format_server_status_text
    data = await get_server_status_data()
    text = format_server_status_text(data)
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 به‌روزرسانی وضعیت", callback_data="admin:server:refresh")],
        [InlineKeyboardButton(text="🔋 تغییر وضعیت خواب شبانه (Eco)", callback_data="admin:server:toggle_eco")],
        [InlineKeyboardButton(text="🏠 منوی اصلی", callback_data="nav:main")]
    ])
    await message.answer(text, parse_mode="HTML", reply_markup=markup)


@router.callback_query(F.data == "admin:server:refresh")
async def handle_server_status_refresh(callback: CallbackQuery):
    """به‌روزرسانی آنی وضعیت سرور"""
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("⛔ دسترسی غیرمجاز!", show_alert=True)
        return

    from server_monitor import get_server_status_data, format_server_status_text
    await callback.answer("🔄 در حال دریافت آخرین وضعیت...", show_alert=False)
    data = await get_server_status_data()
    text = format_server_status_text(data)
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 به‌روزرسانی وضعیت", callback_data="admin:server:refresh")],
        [InlineKeyboardButton(text="🔋 تغییر وضعیت خواب شبانه (Eco)", callback_data="admin:server:toggle_eco")],
        [InlineKeyboardButton(text="🏠 منوی اصلی", callback_data="nav:main")]
    ])
    try:
        await callback.message.edit_text(text, parse_mode="HTML", reply_markup=markup)
    except Exception:
        pass


@router.callback_query(F.data == "admin:server:toggle_eco")
async def handle_server_status_toggle_eco(callback: CallbackQuery):
    """تغییر وضعیت فعال/غیرفعال بودن حالت صرفه‌جویی سهمیه شبانه"""
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("⛔ دسترسی غیرمجاز!", show_alert=True)
        return

    from server_monitor import toggle_eco_mode, get_server_status_data, format_server_status_text
    new_state = await toggle_eco_mode()
    state_msg = "فعال شد (خواب از ۰۱:۳۰ تا ۰۸:۰۰)" if new_state else "غیرفعال شد (روشن ۲۴ ساعته)"
    await callback.answer(f"🌱 حالت اکو {state_msg}!", show_alert=True)
    
    data = await get_server_status_data()
    text = format_server_status_text(data)
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 به‌روزرسانی وضعیت", callback_data="admin:server:refresh")],
        [InlineKeyboardButton(text="🔋 تغییر وضعیت خواب شبانه (Eco)", callback_data="admin:server:toggle_eco")],
        [InlineKeyboardButton(text="🏠 منوی اصلی", callback_data="nav:main")]
    ])
    try:
        await callback.message.edit_text(text, parse_mode="HTML", reply_markup=markup)
    except Exception:
        pass

