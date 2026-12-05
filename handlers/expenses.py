from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import default_state

import database as db
import keyboards as kb
from states import ExpenseCreationStates, ExpenseEditStates, QuickExpenseStates, ExpenseCommentStates
from helpers import (
    clean_amount_input,
    format_amount,
    safe,
    parse_amount_or_quantity_expression,
    parse_quantity,
    format_quantity,
    compute_weighted_shares,
    parse_quick_expense_text,
)
from notifications import notify_expense_event, notify_expense_comment
from tones import (
    msg_expense_title_prompt,
    msg_expense_amount_prompt,
    msg_expense_payer_prompt,
    msg_expense_shares_prompt,
    msg_expense_saved
)

router = Router()
fallback_router = Router()


@router.message(Command("add"))
@router.callback_query(F.data == "nav:quick_add")
async def handle_quick_add_entry(event: Message | CallbackQuery, state: FSMContext):
    """نقطه ورود سریع ثبت هزینه از منوی اصلی یا دستور /add"""
    await state.clear()
    user_id = event.from_user.id
    groups = await db.get_user_groups(user_id)

    if not groups:
        text = "📭 هنوز عضو هیچ گروهی نیستی! اول یه گروه بساز یا با لینک دعوت دوستات وارد شو:"
        markup = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="➕ ساخت گروه جدید", callback_data="nav:new_group")],
            [InlineKeyboardButton(text="🔙 منوی اصلی", callback_data="nav:main")]
        ])
    elif len(groups) == 1:
        gid = groups[0]["id"]
        tone = await db.get_group_tone(gid)
        await state.update_data(group_id=gid, tone=tone)
        await state.set_state(ExpenseCreationStates.waiting_for_title)
        text = (
            f"⚡ <b>ثبت سریع هزینه در «{safe(groups[0]['title'])}»</b>\n\n"
            + msg_expense_title_prompt(tone)
            + "\n\n💡 <i>تایپ یک‌جا هم قبوله؛ مثلاً: <code>پیتزا ۳۵۰ هزار</code></i>"
        )
        markup = kb.cancel_keyboard(gid)
    else:
        last_grp = await db.get_last_active_group(user_id)
        buttons = []
        if last_grp:
            buttons.append([InlineKeyboardButton(
                text=f"⚡ ادامه در «{last_grp['title']}» (آخرین گروه)",
                callback_data=f"exp:add:{last_grp['id']}"
            )])
        for g in groups:
            if not last_grp or g["id"] != last_grp["id"]:
                buttons.append([InlineKeyboardButton(
                    text=f"📁 {g['title']}",
                    callback_data=f"exp:add:{g['id']}"
                )])
        buttons.append([InlineKeyboardButton(text="🔙 منوی اصلی", callback_data="nav:main")])
        text = (
            "⚡ <b>ثبت سریع هزینه</b>\n\n"
            "می‌خوای هزینه رو کدوم گروه ثبت کنی؟\n"
            "💡 <i>راحت‌ترش اینه که مستقیم همینجا بنویسی: <code>شام ۳۵۰ هزار</code></i>"
        )
        markup = InlineKeyboardMarkup(inline_keyboard=buttons)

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


@router.callback_query(F.data.startswith("exp:add:"))
async def handle_start_add_expense(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    group_id = int(callback.data.split(":")[2])
    
    members = await db.get_group_members(group_id)
    if not members:
        await callback.answer("گروه عضوی ندارد!", show_alert=True)
        return
        
    tone = await db.get_group_tone(group_id)
    await state.clear()
    await state.update_data(group_id=group_id, tone=tone)
    await state.set_state(ExpenseCreationStates.waiting_for_title)
    
    text = msg_expense_title_prompt(tone) + "\n\n💡 <i>اگه عنوان و مبلغ رو با هم بنویسی (مثلاً: <code>شام ۳۵۰ هزار</code>) یه مرحله جلو میفتی!</i>"
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=kb.cancel_keyboard(group_id))


@router.message(ExpenseCreationStates.waiting_for_title)
async def handle_expense_title(message: Message, state: FSMContext):
    raw_text = (message.text or "").strip()
    calling_name = await db.get_user_calling_name(message.from_user.id) or "رفیق"

    data = await state.get_data()
    group_id = data.get("group_id")
    tone = data.get("tone") or (await db.get_group_tone(group_id) if group_id else "friendly")

    # اگر کاربر عنوان و مبلغ را یکجا نوشته (مثلاً: پیتزا ۳۵۰ هزار)، مستقیم به انتخاب پرداخت‌کننده برو
    quick_parsed = parse_quick_expense_text(raw_text)
    if quick_parsed and group_id:
        title = quick_parsed["title"]
        amount = quick_parsed["amount"]
        await state.update_data(title=title, amount=amount)
        await state.set_state(ExpenseCreationStates.waiting_for_payer)
        members = await db.get_group_members(group_id)
        await db.cleanup_chat_history(message.bot, message.from_user.id)
        text = msg_expense_payer_prompt(tone, title, format_amount(amount))
        sent = await message.answer(text, parse_mode="HTML", reply_markup=kb.payer_select_keyboard(group_id, members, message.from_user.id))
        await db.record_chat_message(message.from_user.id, sent.message_id)
        try:
            await message.delete()
        except Exception:
            pass
        return

    if len(raw_text) < 2 or len(raw_text) > 80:
        await message.answer(f"⚠️ {safe(calling_name)}، لطفاً عنوانی بین ۲ تا ۸۰ حرف برام بنویس:")
        return

    await state.update_data(title=raw_text)
    await state.set_state(ExpenseCreationStates.waiting_for_amount)
    
    await db.cleanup_chat_history(message.bot, message.from_user.id)
    text = msg_expense_amount_prompt(tone, raw_text)
    sent = await message.answer(text, parse_mode="HTML", reply_markup=kb.expense_amount_choice_keyboard(group_id))
    await db.record_chat_message(message.from_user.id, sent.message_id)
    try:
        await message.delete()
    except Exception:
        pass


@router.callback_query(F.data.startswith("exp:mode_qty:"))
async def handle_start_unit_price_mode(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    group_id = int(callback.data.split(":")[2])
    data = await state.get_data()
    title = data.get("title", "هزینه")
    calling_name = await db.get_user_calling_name(callback.from_user.id) or "جان دلم"

    await state.set_state(ExpenseCreationStates.waiting_for_unit_price)

    text = (
        f"🏷️ شرح هزینه: <b>«{safe(title)}»</b>\n\n"
        f"💵 <b>قیمت واحد (فی هر یک عدد)</b> چقدره {safe(calling_name)} قشنگم؟\n"
        "لطفاً مبلغ رو به <b>تومان</b> برام بفرست:\n"
        "<i>(مثلاً: <code>35000</code> یا <code>۳۵ هزار</code> یا <code>35k</code>)</i>"
    )
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ انصراف", callback_data=f"grp:sec_exp:{group_id}")]
    ])
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=markup)


@router.message(ExpenseCreationStates.waiting_for_unit_price)
async def handle_expense_unit_price(message: Message, state: FSMContext):
    user_id = message.from_user.id
    calling_name = await db.get_user_calling_name(user_id) or "جان دلم"
    data = await state.get_data()
    group_id = data.get("group_id")
    title = data.get("title", "هزینه")

    unit_price = clean_amount_input(message.text)
    if not unit_price or unit_price <= 0:
        sent = await message.answer(
            f"⚠️ مبلغ قیمت واحد نامعتبر است {safe(calling_name)} جانم! لطفاً عددی به تومان بفرست (مثلاً: <code>35000</code> یا <code>۳۵ هزار</code>):",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="❌ انصراف", callback_data=f"grp:sec_exp:{group_id}")]
            ])
        )
        await db.record_chat_message(user_id, sent.message_id)
        try:
            await message.delete()
        except Exception:
            pass
        return

    await state.update_data(unit_price=unit_price)
    await state.set_state(ExpenseCreationStates.waiting_for_quantity)
    await db.cleanup_chat_history(message.bot, user_id)

    prompt_text = (
        f"🏷️ شرح هزینه: <b>«{safe(title)}»</b>\n"
        f"💵 قیمت واحد: <b>{format_amount(unit_price)}</b>\n\n"
        f"🔢 <b>تعداد یا مقدارش</b> چنده {safe(calling_name)} قشنگم؟\n"
        "<i>(مثلاً: <code>4</code> یا <code>۲</code> یا حتی اعشاری مثل <code>1.5</code>)</i>"
    )
    sent = await message.answer(
        prompt_text,
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="❌ انصراف", callback_data=f"grp:sec_exp:{group_id}")]
        ])
    )
    await db.record_chat_message(user_id, sent.message_id)
    try:
        await message.delete()
    except Exception:
        pass


@router.message(ExpenseCreationStates.waiting_for_quantity)
async def handle_expense_quantity(message: Message, state: FSMContext):
    user_id = message.from_user.id
    calling_name = await db.get_user_calling_name(user_id) or "جان دلم"
    data = await state.get_data()
    group_id = data.get("group_id")
    title = data.get("title", "هزینه")
    unit_price = data.get("unit_price", 0)
    tone = data.get("tone") or (await db.get_group_tone(group_id) if group_id else "friendly")

    qty = parse_quantity(message.text)
    if not qty or qty <= 0:
        sent = await message.answer(
            f"⚠️ مقدار یا تعداد نامعتبر است {safe(calling_name)} قشنگم! لطفاً عددی مانند <code>4</code> یا <code>1.5</code> بفرست:",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="❌ انصراف", callback_data=f"grp:sec_exp:{group_id}")]
            ])
        )
        await db.record_chat_message(user_id, sent.message_id)
        try:
            await message.delete()
        except Exception:
            pass
        return

    total_amount = int(round(unit_price * qty))
    calc_desc = f"{format_amount(unit_price)} × {format_quantity(qty)}"
    await state.update_data(amount=total_amount)
    await state.set_state(ExpenseCreationStates.waiting_for_payer)

    members = await db.get_group_members(group_id)
    await db.cleanup_chat_history(message.bot, user_id)

    prompt = msg_expense_payer_prompt(tone, title, f"{format_amount(total_amount)} ({calc_desc})")
    sent = await message.answer(
        prompt,
        parse_mode="HTML",
        reply_markup=kb.payer_select_keyboard(group_id, members, user_id)
    )
    await db.record_chat_message(user_id, sent.message_id)
    try:
        await message.delete()
    except Exception:
        pass


@router.message(ExpenseCreationStates.waiting_for_amount)
async def handle_expense_amount(message: Message, state: FSMContext):
    user_id = message.from_user.id
    calling_name = await db.get_user_calling_name(user_id) or "عزیز دلم"
    data = await state.get_data()
    group_id = data.get("group_id")
    title = data.get("title", "هزینه")
    tone = data.get("tone") or (await db.get_group_tone(group_id) if group_id else "friendly")

    amount, calc_detail = parse_amount_or_quantity_expression(message.text)
    if not amount or amount <= 0:
        sent = await message.answer(
            f"⚠️ مبلغ یا فرمول نامعتبره {safe(calling_name)} قشنگم! لطفاً مبلغ کل (مثلاً: <code>250000</code>) یا ضرب قیمت واحد در تعداد (مثلاً: <code>35000 * 4</code> یا <code>۴ تا ۳۵ هزار</code>) رو برام بفرست:",
            parse_mode="HTML",
            reply_markup=kb.expense_amount_choice_keyboard(group_id)
        )
        await db.record_chat_message(user_id, sent.message_id)
        try:
            await message.delete()
        except Exception:
            pass
        return

    calc_desc = ""
    if calc_detail:
        calc_desc = f" ({format_amount(calc_detail['unit_price'])} × {format_quantity(calc_detail['quantity'])})"

    await state.update_data(amount=amount)
    members = await db.get_group_members(group_id)
    await state.set_state(ExpenseCreationStates.waiting_for_payer)

    await db.cleanup_chat_history(message.bot, user_id)
    text = msg_expense_payer_prompt(tone, title, f"{format_amount(amount)}{calc_desc}")
    sent = await message.answer(
        text,
        parse_mode="HTML",
        reply_markup=kb.payer_select_keyboard(group_id, members, user_id)
    )
    await db.record_chat_message(user_id, sent.message_id)
    try:
        await message.delete()
    except Exception:
        pass


@router.callback_query(F.data.startswith("fsm:payer:"))
async def handle_payer_selected(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    payer_id = int(callback.data.split(":")[2])
    
    data = await state.get_data()
    group_id = data.get("group_id")
    if not group_id:
        await callback.message.edit_text("جلسه منقضی شده است.", reply_markup=kb.main_menu_keyboard(callback.from_user.id))
        return
        
    await state.update_data(payer_id=payer_id)
    
    members = await db.get_group_members(group_id)
    # به صورت پیش‌فرض همه اعضا انتخاب می‌شوند
    all_member_ids = {m["id"] for m in members}
    await state.update_data(selected_shares=list(all_member_ids))
    await state.set_state(ExpenseCreationStates.waiting_for_shares)
    
    payer_user = next((m for m in members if m["id"] == payer_id), None)
    payer_name = (payer_user.get("display_name") or payer_user.get("nickname") or payer_user["full_name"]) if payer_user else "نامشخص"
    tone = data.get("tone") or (await db.get_group_tone(group_id) if group_id else "friendly")
    
    text = msg_expense_shares_prompt(tone, data["title"], format_amount(data["amount"]), payer_name)
    await callback.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=kb.shares_select_keyboard(group_id, members, all_member_ids)
    )


@router.callback_query(F.data.startswith("fsm:share:toggle:"))
async def handle_share_toggle(callback: CallbackQuery, state: FSMContext):
    toggle_id = int(callback.data.split(":")[3])
    data = await state.get_data()
    group_id = data["group_id"]
    
    selected_set = set(data.get("selected_shares", []))
    raw_weights = {int(k): float(v) for k, v in (data.get("share_weights") or {}).items()}
    if toggle_id in selected_set:
        if len(selected_set) == 1:
            await callback.answer("حداقل یک نفر باید سهیم باشد!", show_alert=True)
            return
        selected_set.remove(toggle_id)
        if toggle_id in raw_weights:
            raw_weights[toggle_id] = 0
    else:
        selected_set.add(toggle_id)
        if raw_weights:
            raw_weights[toggle_id] = raw_weights.get(toggle_id, 1) or 1
        
    await state.update_data(selected_shares=list(selected_set), share_weights=raw_weights)
    members = await db.get_group_members(group_id)
    
    await callback.message.edit_reply_markup(
        reply_markup=kb.shares_select_keyboard(group_id, members, selected_set, weights=raw_weights or None, weight_mode=bool(data.get("weight_mode")))
    )
    await callback.answer()


@router.callback_query(F.data.in_(["fsm:share:weights", "fsm:share:simple"]))
async def handle_toggle_weight_mode(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    group_id = data.get("group_id")
    if not group_id:
        await callback.answer("جلسه منقضی شده!", show_alert=True)
        return
    members = await db.get_group_members(group_id)
    selected_set = set(data.get("selected_shares", [m["id"] for m in members]))
    weight_mode = (callback.data == "fsm:share:weights")

    weights = {int(k): float(v) for k, v in (data.get("share_weights") or {}).items()}
    if not weights:
        weights = {m["id"]: (1 if m["id"] in selected_set else 0) for m in members}

    await state.update_data(weight_mode=weight_mode, share_weights=weights)
    await callback.message.edit_reply_markup(
        reply_markup=kb.shares_select_keyboard(group_id, members, selected_set, weights=weights, weight_mode=weight_mode)
    )
    await callback.answer("⚖️ با + و − ضریب سهم هر نفر رو تنظیم کن" if weight_mode else "☑️ برگشت به حالت انتخاب ساده")


@router.callback_query(F.data.startswith("fsm:w_"))
async def handle_adjust_member_weight(callback: CallbackQuery, state: FSMContext):
    parts = callback.data.split(":")
    action = parts[1]  # w_inc یا w_dec
    uid = int(parts[2])

    data = await state.get_data()
    group_id = data.get("group_id")
    if not group_id:
        await callback.answer("جلسه منقضی شده!", show_alert=True)
        return
    members = await db.get_group_members(group_id)
    selected_set = set(data.get("selected_shares", [m["id"] for m in members]))
    weights = {int(k): float(v) for k, v in (data.get("share_weights") or {}).items()}
    if not weights:
        weights = {m["id"]: (1 if m["id"] in selected_set else 0) for m in members}

    cur_w = float(weights.get(uid, 0))
    if action == "w_inc":
        new_w = cur_w + 1
    else:
        new_w = max(0.0, cur_w - 1)
        if new_w == 0 and sum(1 for k, v in weights.items() if (v if k != uid else 0) > 0) == 0:
            await callback.answer("حداقل یک نفر باید سهم داشته باشد!", show_alert=True)
            return

    weights[uid] = new_w
    if new_w > 0:
        selected_set.add(uid)
    else:
        selected_set.discard(uid)

    await state.update_data(share_weights=weights, selected_shares=list(selected_set), weight_mode=True)
    await callback.message.edit_reply_markup(
        reply_markup=kb.shares_select_keyboard(group_id, members, selected_set, weights=weights, weight_mode=True)
    )
    await callback.answer()


@router.callback_query(F.data == "fsm:share:custom_amt")
async def handle_start_custom_amounts(callback: CallbackQuery, state: FSMContext):
    """ورود دستی مبلغ سهم دقیق هر نفر"""
    data = await state.get_data()
    group_id = data.get("group_id")
    amount = data.get("amount")
    if not (group_id and amount):
        await callback.answer("جلسه منقضی شده!", show_alert=True)
        return
    members = await db.get_group_members(group_id)
    await state.set_state(ExpenseCreationStates.waiting_for_custom_amounts)

    member_lines = "\n".join(
        f"{idx}. <b>{safe(m.get('display_name', m['full_name']))}</b>"
        for idx, m in enumerate(members, 1)
    )
    example_nums = " ".join(["50000"] * len(members))
    text = (
        f"✍️ <b>تعیین مبلغ دقیق سهم هر نفر</b>\n"
        f"💰 مبلغ کل فاکتور: <b>{format_amount(amount)}</b>\n\n"
        f"👥 <b>اعضای گروه به ترتیب:</b>\n{member_lines}\n\n"
        f"لطفاً سهم هر نفر را به ترتیب بالا و با فاصله یا خط جدید بفرستید (برای کسی که سهمی ندارد <code>0</code> بگذارید):\n"
        f"<i>مثال: <code>{example_nums}</code></i>"
    )
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 بازگشت به انتخاب سهم‌ها", callback_data="fsm:share:back_to_list")]
    ])
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=markup)
    await callback.answer()


@router.callback_query(F.data == "fsm:share:back_to_list")
async def handle_back_to_shares_list(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    group_id = data.get("group_id")
    if not group_id:
        await callback.answer("جلسه منقضی شده!", show_alert=True)
        return
    await state.set_state(ExpenseCreationStates.waiting_for_shares)
    members = await db.get_group_members(group_id)
    selected_set = set(data.get("selected_shares", [m["id"] for m in members]))
    weights = {int(k): float(v) for k, v in (data.get("share_weights") or {}).items()}
    payer_id = data.get("payer_id")
    payer = next((m for m in members if m["id"] == payer_id), None)
    payer_name = (payer.get("display_name") or payer["full_name"]) if payer else "نامشخص"
    tone = data.get("tone") or await db.get_group_tone(group_id)
    text = msg_expense_shares_prompt(tone, data.get("title", "هزینه"), format_amount(data.get("amount", 0)), payer_name)
    await callback.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=kb.shares_select_keyboard(group_id, members, selected_set, weights=weights or None, weight_mode=bool(data.get("weight_mode")))
    )
    await callback.answer()


@router.message(ExpenseCreationStates.waiting_for_custom_amounts)
async def handle_custom_amounts_input(message: Message, state: FSMContext):
    data = await state.get_data()
    group_id = data.get("group_id")
    payer_id = data.get("payer_id")
    title = data.get("title")
    amount = data.get("amount")
    if not (group_id and payer_id and title and amount):
        await state.clear()
        await message.answer("⚠️ اطلاعات ثبت هزینه منقضی شده است.", reply_markup=kb.main_menu_keyboard(message.from_user.id))
        return

    members = await db.get_group_members(group_id)
    raw = (message.text or "").strip()
    tokens = [t.strip() for t in raw.replace("،", " ").replace(",", " ").splitlines() for t in t.split() if t.strip()]

    # اگر تعداد اعداد دقیقاً برابر تعداد اعضا باشد
    parsed_vals = []
    for t in tokens:
        if t in ("0", "۰"):
            parsed_vals.append(0)
        else:
            v = clean_amount_input(t)
            parsed_vals.append(v if v is not None else -1)

    if len(parsed_vals) != len(members) or any(v < 0 for v in parsed_vals):
        await message.answer(
            f"⚠️ لطفاً دقیقاً <b>{len(members)}</b> عدد (به ترتیب لیست اعضا) بفرست! برای سهم صفر عدد <code>0</code> بذار.",
            parse_mode="HTML"
        )
        return

    total_entered = sum(parsed_vals)
    if total_entered != amount:
        diff = amount - total_entered
        diff_hint = f"{format_amount(abs(diff))} کم داری" if diff > 0 else f"{format_amount(abs(diff))} اضافه زدی"
        await message.answer(
            f"⚠️ جمع مبالغ واردشده (<b>{format_amount(total_entered)}</b>) با مبلغ کل فاکتور (<b>{format_amount(amount)}</b>) برابر نیست ({diff_hint}). لطفاً دوباره بفرست:",
            parse_mode="HTML"
        )
        return

    shares_dict = {m["id"]: amt for m, amt in zip(members, parsed_vals) if amt > 0}
    if not shares_dict:
        await message.answer("⚠️ حداقل یک نفر باید سهم بیشتر از صفر داشته باشد.")
        return

    exp_id = await db.add_expense(group_id, payer_id, title, amount, shares_dict)
    if data.get("from_shopping_list"):
        await db.clear_group_shopping_items(group_id)
    await state.clear()

    await notify_expense_event("added", group_id, message.from_user.id, title, amount, payer_id, shares_dict, bot=message.bot, expense_id=exp_id)

    await db.cleanup_chat_history(message.bot, message.from_user.id)
    payer = next((m for m in members if m["id"] == payer_id), None)
    payer_name = (payer.get("display_name") or payer["full_name"]) if payer else "نامشخص"
    breakdown = "\n".join(
        f"▫️ <b>{safe(next((m.get('display_name', m['full_name']) for m in members if m['id'] == uid), 'عضو'))}</b>: {format_amount(s_amt)}"
        for uid, s_amt in shares_dict.items()
    )
    text = (
        f"✅ <b>هزینه با سهم‌های دلخواه ثبت شد!</b>\n\n"
        f"🏷️ بابت: <b>{safe(title)}</b>\n"
        f"💰 مبلغ کل: <b>{format_amount(amount)}</b>\n"
        f"👤 پرداخت‌کننده: <b>{safe(payer_name)}</b>\n\n"
        f"📊 <b>تقسیم‌بندی:</b>\n{breakdown}"
    )
    group = await db.get_group_by_id(group_id)
    is_creator = bool(group and group["created_by"] == message.from_user.id)
    sent = await message.answer(text, parse_mode="HTML", reply_markup=kb.group_dashboard_keyboard(group_id, is_creator=is_creator, user_id=message.from_user.id))
    await db.record_chat_message(message.from_user.id, sent.message_id)
    try:
        await message.delete()
    except Exception:
        pass


@router.callback_query(F.data == "fsm:share:all")
async def handle_share_all_quick(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    data = await state.get_data()
    group_id = data["group_id"]
    members = await db.get_group_members(group_id)
    all_member_ids = [m["id"] for m in members]
    await state.update_data(selected_shares=all_member_ids, share_weights=None)
    await save_expense_final(callback, state)


@router.callback_query(F.data == "fsm:share:done")
async def handle_share_done(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    await save_expense_final(callback, state)


async def save_expense_final(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    group_id = data.get("group_id")
    payer_id = data.get("payer_id")
    title = data.get("title")
    amount = data.get("amount")
    selected_ids = data.get("selected_shares", [])
    raw_weights = {int(k): float(v) for k, v in (data.get("share_weights") or {}).items()}
    tone = data.get("tone") or (await db.get_group_tone(group_id) if group_id else "friendly")
    
    if not (group_id and payer_id and title and amount):
        await callback.answer("اطلاعات ثبت هزینه منقضی شده است!", show_alert=True)
        await state.clear()
        if group_id:
            await callback.message.edit_text("جلسه ثبت هزینه منقضی شده است.", reply_markup=kb.group_dashboard_keyboard(group_id, user_id=callback.from_user.id))
        else:
            await callback.message.edit_text("جلسه ثبت هزینه منقضی شده است.", reply_markup=kb.main_menu_keyboard(callback.from_user.id))
        return

    # محاسبه سهم بر اساس ضریب (اگر تنظیم شده) یا تقسیم مساوی
    active_weights = {uid: raw_weights[uid] for uid in selected_ids if raw_weights.get(uid, 0) > 0}
    has_non_uniform = active_weights and len(set(active_weights.values())) > 1
    if active_weights and len(active_weights) == len(selected_ids) and has_non_uniform:
        shares_dict = compute_weighted_shares(amount, active_weights)
    else:
        if not selected_ids:
            await callback.answer("حداقل یک نفر باید در دنگ سهیم باشد!", show_alert=True)
            return
        count = len(selected_ids)
        base_share = amount // count
        remainder = amount % count
        shares_dict = {}
        for i, uid in enumerate(selected_ids):
            shares_dict[uid] = base_share + (remainder if i == 0 else 0)
        
    exp_id = await db.add_expense(group_id, payer_id, title, amount, shares_dict)
    if data.get("from_shopping_list"):
        await db.clear_group_shopping_items(group_id)
    await state.clear()

    # ارسال اعلان زنده به اعضای درگیر
    await notify_expense_event("added", group_id, callback.from_user.id, title, amount, payer_id, shares_dict, bot=callback.bot, expense_id=exp_id)
    
    members = await db.get_group_members(group_id)
    payer = next((m for m in members if m["id"] == payer_id), None)
    payer_name = (payer.get("display_name") or payer.get("nickname") or payer["full_name"]) if payer else "نامشخص"
    
    involved_ids = list(shares_dict.keys())
    involved_members = [m.get("display_name") or m.get("nickname") or m["full_name"] for m in members if m["id"] in involved_ids]
    involved_text = "، ".join(involved_members)
    avg_share = amount // len(involved_ids) if involved_ids else amount
    
    text = msg_expense_saved(
        tone=tone,
        title=title,
        amt_str=format_amount(amount),
        payer_name=payer_name,
        count=len(involved_ids),
        base_share_str=format_amount(avg_share),
        involved_text=involved_text
    )
    if has_non_uniform:
        breakdown = "\n".join(
            f"  • {safe(next((m.get('display_name', m['full_name']) for m in members if m['id'] == uid), 'عضو'))} ({active_weights[uid]:g}×): <b>{format_amount(s_amt)}</b>"
            for uid, s_amt in shares_dict.items()
        )
        text += f"\n⚖️ <b>تسهیم ضریبی:</b>\n{breakdown}\n"
    
    group = await db.get_group_by_id(group_id)
    is_creator = bool(group and group["created_by"] == callback.from_user.id)
    
    await callback.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=kb.group_dashboard_keyboard(group_id, is_creator=is_creator, user_id=callback.from_user.id)
    )


@router.callback_query(F.data.startswith("grp:history:"))
async def handle_expense_history(callback: CallbackQuery):
    await callback.answer()
    group_id = int(callback.data.split(":")[2])
    
    history = await db.get_group_history(group_id, limit=15)
    group = await db.get_group_by_id(group_id)
    calling_name = await db.get_user_calling_name(callback.from_user.id) or "جان دلم"
    
    if not history:
        text = f"📜 هنوز هیچ هزینه‌ای برای دورهمی <b>«{safe(group['title'])}»</b> ثبت نشده {safe(calling_name)} قشنگم! ☕❤️\n\nهر وقت خریدی انجام شد، با دکمه ثبت هزینه اضافه‌ش کن تا با عشق برات حساب کنم."
        markup = kb.InlineKeyboardMarkup(inline_keyboard=[
            [kb.InlineKeyboardButton(text="🔙 بازگشت به گروه", callback_data=f"grp:view:{group_id}")]
        ])
    else:
        text = (
            f"📜 <b>تاریخچه هزینه‌های دورهمی «{safe(group['title'])}»، {safe(calling_name)} جانم:</b> ☕❤️\n\n"
            "برای دیدن جزئیات یا حذف هر هزینه، روی اون بزن عزیز دلم:\n"
            "(علامت ✅: تسویه شده / علامت ⏳: فعال در این دوره)"
        )
        markup = kb.expense_history_keyboard(history, group_id)
        
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=markup)


@router.callback_query(F.data.startswith("exp:view:"))
async def handle_view_single_expense(callback: CallbackQuery, state: FSMContext = None):
    if state:
        await state.clear()
    await callback.answer()
    parts = callback.data.split(":")
    exp_id = int(parts[2])
    group_id = int(parts[3])
    
    active_expenses = await db.get_active_expenses(group_id)
    expense = next((e for e in active_expenses if e["id"] == exp_id), None)
    
    if not expense:
        # جستجو در کل هزینه‌ها
        all_hist = await db.get_group_history(group_id, limit=100)
        expense = next((e for e in all_hist if e["id"] == exp_id), None)
        
    if not expense:
        await callback.answer("هزینه یافت نشد عزیز دلم!", show_alert=True)
        return

    group = await db.get_group_by_id(group_id)
    is_settled = bool(expense.get("settled"))
    members = await db.get_group_members(group_id)
    is_member = any(m["id"] == callback.from_user.id for m in members)
    can_edit = bool(group and (group["created_by"] == callback.from_user.id or expense.get("payer_id") == callback.from_user.id or is_member) and not is_settled)

    exp_shares = expense.get("shares")
    if not exp_shares:
        full_exp = await db.get_expense_by_id(exp_id, group_id)
        if full_exp:
            exp_shares = full_exp.get("shares", [])
    
    shares_text = ""
    if exp_shares:
        shares_lines = "\n".join(
            f"• {safe(s.get('display_name') or s.get('full_name') or 'عضو')}: <b>{format_amount(s['share_amount'])}</b>"
            for s in exp_shares
        )
        shares_text = f"\n👥 <b>افراد سهیم در این هزینه ({len(exp_shares)} نفر):</b>\n{shares_lines}\n"

    calling_name = await db.get_user_calling_name(callback.from_user.id) or "جان دلم"
    status = "تسویه شده ✅" if is_settled else "فعال در دوره جاری ⏳"
    comments = expense.get("comments")
    if comments is None:
        comments = await db.get_expense_comments(exp_id)

    comments_text = ""
    if comments:
        comments_lines = "\n".join(
            f"  • <b>{safe(c.get('author_name') or 'عضو')}:</b> {safe(c['comment_text'])}"
            for c in comments[-10:]
        )
        comments_text = f"\n💬 <b>کامنت‌ها ({len(comments)}):</b>\n{comments_lines}\n"

    text = (
        f"🔍 <b>جزئیات این هزینه برای شما، {safe(calling_name)} جانم:</b> ☕❤️\n\n"
        f"🏷️ بابت: <b>{safe(expense['title'])}</b>\n"
        f"💰 مبلغ: <b>{format_amount(expense['amount'])}</b>\n"
        f"👤 پرداخت‌کننده: <b>{safe(expense.get('payer_name', 'نامشخص'))}</b>\n"
        f"{shares_text}"
        f"{comments_text}"
        f"📅 تاریخ: {expense.get('created_at', '')}\n"
        f"📊 وضعیت: <b>{status}</b>\n"
    )
    await callback.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=kb.single_expense_keyboard(exp_id, group_id, can_edit=can_edit, comment_count=len(comments))
    )


@router.callback_query(F.data.startswith("exp:cmt:"))
async def handle_start_expense_comment(callback: CallbackQuery, state: FSMContext):
    """شروع ثبت کامنت روی یک هزینه (از زیر نوتیفیکیشن یا صفحه جزئیات هزینه)"""
    parts = callback.data.split(":")
    exp_id = int(parts[2])
    group_id = int(parts[3])

    group = await db.get_group_by_id(group_id)
    if not group:
        await callback.answer("گروه یافت نشد!", show_alert=True)
        return

    expense = await db.get_expense_by_id(exp_id, group_id)
    if not expense:
        await callback.answer("⚠️ این هزینه دیگر وجود ندارد یا حذف شده است.", show_alert=True)
        return

    members = await db.get_group_members(group_id)
    is_authorized = (
        callback.from_user.id == group["created_by"]
        or expense.get("payer_id") == callback.from_user.id
        or any(m["id"] == callback.from_user.id for m in members)
    )
    if not is_authorized:
        await callback.answer("⚠️ فقط اعضای این گروه می‌توانند روی هزینه کامنت بگذارند.", show_alert=True)
        return

    await state.clear()
    comments = expense.get("comments") or []
    existing_block = ""
    if comments:
        lines = "\n".join(
            f"  • <b>{safe(c.get('author_name') or 'عضو')}:</b> {safe(c['comment_text'])}"
            for c in comments[-8:]
        )
        existing_block = f"\n📜 <b>کامنت‌های قبلی ({len(comments)}):</b>\n{lines}\n"

    calling_name = await db.get_user_calling_name(callback.from_user.id) or "رفیق"
    prompt_text = (
        f"💬 <b>ثبت کامنت روی هزینه «{safe(expense['title'])}»</b>\n"
        f"💰 مبلغ: <b>{format_amount(expense['amount'])}</b> • 👥 گروه: <b>«{safe(group['title'])}»</b>\n"
        f"{existing_block}\n"
        f"{safe(calling_name)} جان، نظرت یا یادداشتت رو به صورت متن همینجا بفرست تا به بقیه اطلاع داده بشه:"
    )
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ انصراف", callback_data=f"exp:cmt_cancel:{exp_id}:{group_id}")]
    ])
    sent = await callback.message.answer(prompt_text, parse_mode="HTML", reply_markup=markup)
    await state.set_state(ExpenseCommentStates.waiting_for_comment)
    await state.update_data(
        comment_exp_id=exp_id,
        comment_group_id=group_id,
        comment_prompt_msg_id=sent.message_id,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("exp:cmt_cancel:"))
async def handle_cancel_expense_comment(callback: CallbackQuery, state: FSMContext):
    """انصراف از نوشتن کامنت بدون پاک کردن کارت نوتیفیکیشن اصلی"""
    await state.clear()
    await callback.answer("ثبت کامنت لغو شد")
    try:
        await callback.message.delete()
    except Exception:
        try:
            await callback.message.edit_text("❌ ثبت کامنت لغو شد.")
        except Exception:
            pass


@router.message(ExpenseCommentStates.waiting_for_comment)
async def handle_expense_comment_input(message: Message, state: FSMContext):
    """ذخیره متن کامنت کاربر روی هزینه و ارسال اعلان آن به اعضای درگیر"""
    user_id = message.from_user.id
    data = await state.get_data()
    exp_id = data.get("comment_exp_id")
    group_id = data.get("comment_group_id")
    prompt_msg_id = data.get("comment_prompt_msg_id")

    if not exp_id or not group_id:
        await state.clear()
        await message.answer("⚠️ اطلاعات هزینه برای ثبت کامنت منقضی شده است.", reply_markup=kb.main_menu_keyboard(user_id))
        return

    raw_text = (message.text or "").strip()
    if not raw_text:
        await message.answer("⚠️ لطفاً کامنت خود را به صورت متن ارسال کنید یا دکمه انصراف را بزنید.")
        return

    comment_text = raw_text[:500]
    expense = await db.get_expense_by_id(exp_id, group_id)
    if not expense:
        await state.clear()
        await message.answer("⚠️ این هزینه دیگر در دسترس نیست یا حذف شده است.", reply_markup=kb.main_menu_keyboard(user_id))
        return

    comment_id = await db.add_expense_comment(exp_id, group_id, user_id, comment_text)
    await state.clear()

    if prompt_msg_id:
        try:
            await message.bot.delete_message(chat_id=message.chat.id, message_id=prompt_msg_id)
        except Exception:
            pass
    try:
        await message.delete()
    except Exception:
        pass

    if not comment_id:
        await message.answer("⚠️ خطا در ذخیره کامنت! لطفاً دوباره امتحان کنید.", reply_markup=kb.main_menu_keyboard(user_id))
        return

    sent_notifs = await notify_expense_comment(exp_id, group_id, user_id, comment_text, bot=message.bot)
    notif_note = f"\n📨 به <b>{sent_notifs} نفر</b> از اعضای درگیر اطلاع‌رسانی شد." if sent_notifs > 0 else ""

    confirm_text = (
        f"✅ <b>کامنت شما روی هزینه «{safe(expense['title'])}» ثبت شد!</b> 💬✨\n\n"
        f"🗣️ <b>کامنت شما:</b> «{safe(comment_text)}»"
        f"{notif_note}"
    )
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="💬 کامنت جدید", callback_data=f"exp:cmt:{exp_id}:{group_id}"),
            InlineKeyboardButton(text="🔍 مشاهده جزئیات و کامنت‌ها", callback_data=f"exp:view:{exp_id}:{group_id}"),
        ],
        [InlineKeyboardButton(text="🏠 منوی اصلی", callback_data="nav:main")],
    ])
    sent = await message.answer(confirm_text, parse_mode="HTML", reply_markup=markup)
    await db.record_chat_message(user_id, sent.message_id)


@router.callback_query(F.data.startswith("exp:edit_amt:"))
async def handle_start_edit_expense_amount(callback: CallbackQuery, state: FSMContext):
    parts = callback.data.split(":")
    exp_id = int(parts[2])
    group_id = int(parts[3])
    
    group = await db.get_group_by_id(group_id)
    if not group:
        await callback.answer("گروه یافت نشد!", show_alert=True)
        return
        
    expense = await db.get_expense_by_id(exp_id, group_id)
    if not expense:
        await callback.answer("هزینه یافت نشد عزیز دلم!", show_alert=True)
        return
        
    if expense.get("settled"):
        await callback.answer("⚠️ این هزینه قبلاً تسویه شده و قابل ویرایش نیست عزیز دلم!", show_alert=True)
        return
        
    members = await db.get_group_members(group_id)
    is_authorized = (
        callback.from_user.id == group["created_by"] or 
        expense.get("payer_id") == callback.from_user.id or
        any(m["id"] == callback.from_user.id for m in members)
    )
    if not is_authorized:
        await callback.answer("⚠️ فقط اعضای این گروه مجاز به ویرایش مبلغ هستند جان دلم!", show_alert=True)
        return

    await state.clear()
    await state.set_state(ExpenseEditStates.waiting_for_new_amount)
    await state.update_data(edit_expense_id=exp_id, edit_group_id=group_id)
    
    calling_name = await db.get_user_calling_name(callback.from_user.id) or "جان دلم"
    text = (
        f"✏️ <b>ویرایش مبلغ هزینه «{safe(expense['title'])}»</b> 🌸\n\n"
        f"💰 مبلغ فعلی: <b>{format_amount(expense['amount'])}</b>\n\n"
        f"{safe(calling_name)} قشنگم، لطفاً مبلغ جدید رو به <b>تومان</b> برام بفرست:\n"
        f"<i>(مثلاً: <code>50000</code> یا <code>۵۰ هزار</code> یا <code>50k</code>)</i>"
    )
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ انصراف", callback_data=f"exp:view:{exp_id}:{group_id}")]
    ])
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=markup)
    await callback.answer()


@router.callback_query(F.data.startswith("exp:edit_sh:"))
async def handle_start_edit_expense_shares(callback: CallbackQuery, state: FSMContext):
    parts = callback.data.split(":")
    exp_id = int(parts[2])
    group_id = int(parts[3])

    group = await db.get_group_by_id(group_id)
    if not group:
        await callback.answer("گروه یافت نشد!", show_alert=True)
        return

    expense = await db.get_expense_by_id(exp_id, group_id)
    if not expense:
        await callback.answer("هزینه یافت نشد عزیز دلم!", show_alert=True)
        return

    if expense.get("settled"):
        await callback.answer("⚠️ این هزینه قبلاً تسویه شده و قابل ویرایش نیست عزیز دلم!", show_alert=True)
        return

    members = await db.get_group_members(group_id)
    is_authorized = (
        callback.from_user.id == group["created_by"] or 
        expense.get("payer_id") == callback.from_user.id or
        any(m["id"] == callback.from_user.id for m in members)
    )
    if not is_authorized:
        await callback.answer("⚠️ فقط اعضای این گروه مجاز به ویرایش افراد سهیم هستند جان دلم!", show_alert=True)
        return
    current_shares = expense.get("shares", [])
    selected_uids = [s["user_id"] for s in current_shares]
    if not selected_uids:
        selected_uids = [m["id"] for m in members]

    await state.clear()
    await state.set_state(ExpenseEditStates.waiting_for_shares)
    await state.update_data(
        edit_expense_id=exp_id,
        edit_group_id=group_id,
        selected_shares=selected_uids
    )

    calling_name = await db.get_user_calling_name(callback.from_user.id) or "جان دلم"
    text = (
        f"👥 <b>ویرایش افراد سهیم در هزینه «{safe(expense['title'])}»</b> 🌸\n\n"
        f"💰 مبلغ کل: <b>{format_amount(expense['amount'])}</b>\n\n"
        f"{safe(calling_name)} قشنگم، اعضایی که در این هزینه شریک هستند را انتخاب کن:\n"
        "<i>(با زدن روی نام هر فرد می‌توانید او را از دنگ این هزینه حذف یا اضافه کنید)</i>"
    )
    markup = kb.expense_edit_shares_keyboard(exp_id, group_id, members, set(selected_uids))
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=markup)
    await callback.answer()


@router.callback_query(F.data.startswith("exp:ed_shtg:"))
async def handle_toggle_edit_expense_share(callback: CallbackQuery, state: FSMContext):
    parts = callback.data.split(":")
    exp_id = int(parts[2])
    group_id = int(parts[3])
    member_id = int(parts[4])

    data = await state.get_data()
    selected_list = data.get("selected_shares", [])
    selected_set = set(selected_list)

    if member_id in selected_set:
        selected_set.remove(member_id)
    else:
        selected_set.add(member_id)

    await state.update_data(selected_shares=list(selected_set))
    members = await db.get_group_members(group_id)
    markup = kb.expense_edit_shares_keyboard(exp_id, group_id, members, selected_set)
    await callback.message.edit_reply_markup(reply_markup=markup)
    await callback.answer()


@router.callback_query(F.data.startswith("exp:ed_shall:"))
async def handle_all_edit_expense_share(callback: CallbackQuery, state: FSMContext):
    parts = callback.data.split(":")
    exp_id = int(parts[2])
    group_id = int(parts[3])

    members = await db.get_group_members(group_id)
    all_uids = [m["id"] for m in members]

    data = await state.get_data()
    current_selected = set(data.get("selected_shares", []))
    if len(current_selected) == len(all_uids):
        new_set = set()
    else:
        new_set = set(all_uids)

    await state.update_data(selected_shares=list(new_set))
    markup = kb.expense_edit_shares_keyboard(exp_id, group_id, members, new_set)
    await callback.message.edit_reply_markup(reply_markup=markup)
    await callback.answer()


@router.callback_query(F.data.startswith("exp:ed_shdone:"))
async def handle_done_edit_expense_share(callback: CallbackQuery, state: FSMContext):
    parts = callback.data.split(":")
    exp_id = int(parts[2])
    group_id = int(parts[3])

    data = await state.get_data()
    selected_ids = data.get("selected_shares", [])
    if not selected_ids:
        await callback.answer("⚠️ حداقل یک نفر باید در دنگ سهیم باشد جان دلم!", show_alert=True)
        return

    success, err = await db.update_expense_participants(exp_id, group_id, selected_ids)
    await state.clear()
    if not success:
        await callback.answer(err or "خطا در ویرایش افراد سهیم!", show_alert=True)
        return

    updated_exp = await db.get_expense_by_id(exp_id, group_id)
    if updated_exp:
        sh_map = {s["user_id"]: s["share_amount"] for s in updated_exp.get("shares", [])}
        await notify_expense_event("updated", group_id, callback.from_user.id, updated_exp["title"], updated_exp["amount"], updated_exp["payer_id"], sh_map, bot=callback.bot, expense_id=exp_id)

    await callback.answer("✅ افراد سهیم با موفقیت تغییر کردند و دنگ مجدداً محاسبه شد! 🌸", show_alert=True)
    await handle_view_single_expense(callback, state=None)


@router.callback_query(F.data.startswith("exp:edit_pyr:"))
async def handle_start_edit_expense_payer(callback: CallbackQuery, state: FSMContext):
    parts = callback.data.split(":")
    exp_id = int(parts[2])
    group_id = int(parts[3])

    group = await db.get_group_by_id(group_id)
    if not group:
        await callback.answer("گروه یافت نشد!", show_alert=True)
        return

    expense = await db.get_expense_by_id(exp_id, group_id)
    if not expense:
        await callback.answer("هزینه یافت نشد عزیز دلم!", show_alert=True)
        return

    if expense.get("settled"):
        await callback.answer("⚠️ این هزینه قبلاً تسویه شده و قابل ویرایش نیست عزیز دلم!", show_alert=True)
        return

    members = await db.get_group_members(group_id)
    member_ids = {m["id"] for m in members}
    is_authorized = (
        callback.from_user.id == group["created_by"] or 
        expense.get("payer_id") == callback.from_user.id or
        callback.from_user.id in member_ids
    )
    if not is_authorized:
        await callback.answer("⚠️ فقط اعضای این گروه مجاز به ویرایش این هزینه هستند جان دلم!", show_alert=True)
        return

    await state.clear()
    calling_name = await db.get_user_calling_name(callback.from_user.id) or "جان دلم"
    current_payer_name = expense.get('payer_name', 'نامشخص')
    text = (
        f"💳 <b>ویرایش پرداخت‌کننده هزینه «{safe(expense['title'])}»</b> 🌸\n\n"
        f"💰 مبلغ کل هزینه: <b>{format_amount(expense['amount'])}</b>\n"
        f"👤 پرداخت‌کننده فعلی: <b>{safe(current_payer_name)}</b>\n\n"
        f"{safe(calling_name)} قشنگم، لطفاً پرداخت‌کننده واقعی این هزینه رو از لیست زیر انتخاب کن:"
    )
    markup = kb.expense_edit_payer_keyboard(exp_id, group_id, members, expense.get("payer_id", 0))
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=markup)
    await callback.answer()


@router.callback_query(F.data.startswith("exp:set_pyr:"))
async def handle_set_expense_payer(callback: CallbackQuery, state: FSMContext):
    parts = callback.data.split(":")
    exp_id = int(parts[2])
    group_id = int(parts[3])
    new_payer_id = int(parts[4])

    group = await db.get_group_by_id(group_id)
    if not group:
        await callback.answer("گروه یافت نشد!", show_alert=True)
        return

    expense = await db.get_expense_by_id(exp_id, group_id)
    if not expense:
        await callback.answer("هزینه یافت نشد عزیز دلم!", show_alert=True)
        return

    if expense.get("settled"):
        await callback.answer("⚠️ این هزینه قبلاً تسویه شده و قابل ویرایش نیست عزیز دلم!", show_alert=True)
        return

    if expense.get("payer_id") == new_payer_id:
        await callback.answer("این شخص هم‌اکنون به عنوان پرداخت‌کننده ثبت است عزیز دلم!", show_alert=True)
        return

    success, err = await db.update_expense_payer(exp_id, group_id, new_payer_id)
    if not success:
        await callback.answer(err or "خطا در ویرایش پرداخت‌کننده!", show_alert=True)
        return

    updated_exp = await db.get_expense_by_id(exp_id, group_id)
    if updated_exp:
        sh_map = {s["user_id"]: s["share_amount"] for s in updated_exp.get("shares", [])}
        await notify_expense_event("updated", group_id, callback.from_user.id, updated_exp["title"], updated_exp["amount"], updated_exp["payer_id"], sh_map, bot=callback.bot, expense_id=exp_id)

    await callback.answer("✅ پرداخت‌کننده هزینه با موفقیت تغییر کرد و دنگ‌ها مجدداً محاسبه شدند! 🌸", show_alert=True)
    await handle_view_single_expense(callback, state=None)


@router.message(ExpenseEditStates.waiting_for_new_amount)
async def handle_expense_new_amount_input(message: Message, state: FSMContext):
    user_id = message.from_user.id
    chat_id = message.chat.id
    calling_name = await db.get_user_calling_name(user_id) or "جان دلم"
    
    data = await state.get_data()
    exp_id = data.get("edit_expense_id")
    group_id = data.get("edit_group_id")
    
    if not exp_id or not group_id:
        await state.clear()
        sent = await message.answer("⚠️ اطلاعات هزینه منقضی شده است عزیز دلم.", reply_markup=kb.main_menu_keyboard(chat_id))
        await db.record_chat_message(chat_id, sent.message_id)
        return
        
    amount, _ = parse_amount_or_quantity_expression(message.text or "")
    if not amount or amount <= 0:
        sent = await message.answer(
            f"⚠️ مبلغ یا فرمول نامعتبره {safe(calling_name)} قشنگم! لطفاً مبلغ جدید رو به عدد (مثلاً: <code>250000</code>) یا ضرب فی در تعداد (مثلاً: <code>35000 * 4</code>) بفرست:",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="❌ انصراف", callback_data=f"exp:view:{exp_id}:{group_id}")]
            ])
        )
        await db.record_chat_message(chat_id, sent.message_id)
        try:
            await message.delete()
        except Exception:
            pass
        return
        
    success, err_msg = await db.update_expense_amount(exp_id, group_id, amount)
    await state.clear()
    
    # تمیزکاری تاریخچه چت قبلی
    await db.cleanup_chat_history(message.bot, chat_id)
    
    if not success:
        sent = await message.answer(
            f"⚠️ {safe(err_msg or 'خطایی در به‌روزرسانی هزینه رخ داد عزیز دلم!')}",
            reply_markup=kb.group_dashboard_keyboard(group_id, user_id=chat_id)
        )
        await db.record_chat_message(chat_id, sent.message_id)
        try:
            await message.delete()
        except Exception:
            pass
        return
        
    expense = await db.get_expense_by_id(exp_id, group_id)
    if expense:
        sh_map = {s["user_id"]: s["share_amount"] for s in expense.get("shares", [])}
        await notify_expense_event("updated", group_id, user_id, expense["title"], expense["amount"], expense["payer_id"], sh_map, bot=message.bot, expense_id=exp_id)
    group = await db.get_group_by_id(group_id)
    is_settled = bool(expense.get("settled")) if expense else False
    members = await db.get_group_members(group_id)
    is_member = any(m["id"] == user_id for m in members)
    can_edit = bool(group and (group["created_by"] == user_id or (expense and expense.get("payer_id") == user_id) or is_member) and not is_settled)
    
    status = "تسویه شده ✅" if is_settled else "فعال در دوره جاری ⏳"
    payer_name = expense.get('payer_name', 'نامشخص') if expense else 'نامشخص'
    title = expense.get('title', '') if expense else ''
    
    text = (
        f"✅ <b>مبلغ هزینه با موفقیت به‌روزرسانی و دنگ‌ها مجدداً محاسبه شدند {safe(calling_name)} جانم!</b> 🌸❤️\n\n"
        f"🏷️ بابت: <b>{safe(title)}</b>\n"
        f"💰 مبلغ جدید: <b>{format_amount(amount)}</b>\n"
        f"👤 پرداخت‌کننده: <b>{safe(payer_name)}</b>\n"
        f"📊 وضعیت: <b>{status}</b>\n"
    )
    sent = await message.answer(
        text,
        parse_mode="HTML",
        reply_markup=kb.single_expense_keyboard(exp_id, group_id, can_edit=can_edit)
    )
    await db.record_chat_message(chat_id, sent.message_id)
    try:
        await message.delete()
    except Exception:
        pass


@router.callback_query(F.data.startswith("exp:del:"))
async def handle_delete_expense(callback: CallbackQuery):
    parts = callback.data.split(":")
    exp_id = int(parts[2])
    group_id = int(parts[3])
    
    group = await db.get_group_by_id(group_id)
    if not group:
        await callback.answer("گروه یافت نشد!", show_alert=True)
        return

    all_expenses = await db.get_group_history(group_id, limit=200)
    target_exp = next((e for e in all_expenses if e["id"] == exp_id), None)
    
    # فقط ثبت‌کننده هزینه یا سازنده گروه مجاز به حذف هستند
    is_authorized = (
        callback.from_user.id == group["created_by"] or 
        (target_exp and target_exp.get("payer_id") == callback.from_user.id)
    )
    if not is_authorized:
        await callback.answer("⚠️ فقط ثبت‌کننده این هزینه یا سرگروه مجاز به حذف آن است عزیز دلم!", show_alert=True)
        return
    
    exp_snapshot = await db.get_expense_by_id(exp_id, group_id)
    success = await db.delete_expense(exp_id, group_id)
    if success:
        if exp_snapshot:
            sh_map = {s["user_id"]: s["share_amount"] for s in exp_snapshot.get("shares", [])}
            await notify_expense_event("deleted", group_id, callback.from_user.id, exp_snapshot["title"], exp_snapshot["amount"], exp_snapshot["payer_id"], sh_map, bot=callback.bot)
        await callback.answer("✅ هزینه با موفقیت حذف شد.", show_alert=True)
    else:
        await callback.answer("⚠️ خطا در حذف هزینه!", show_alert=True)
        
    # بازگشت به تاریخچه
    history = await db.get_group_history(group_id, limit=15)
    calling_name = await db.get_user_calling_name(callback.from_user.id) or "رفیق"
    if not history:
        text = f"📜 هنوز هیچ هزینه‌ای برای دورهمی <b>«{safe(group['title'])}»</b> ثبت نشده {safe(calling_name)}."
        markup = kb.InlineKeyboardMarkup(inline_keyboard=[
            [kb.InlineKeyboardButton(text="🔙 بازگشت به گروه", callback_data=f"grp:view:{group_id}")]
        ])
    else:
        text = f"📜 <b>تاریخچه هزینه‌های دورهمی «{safe(group['title'])}»:</b>"
        markup = kb.expense_history_keyboard(history, group_id)
        
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=markup)


# ----------------- تایید و ثبت هزینه هوشمند از پیام متنی آزاد -----------------

@router.callback_query(F.data.startswith("qexp:go:"))
async def handle_quick_expense_confirm_go(callback: CallbackQuery, state: FSMContext):
    group_id = int(callback.data.split(":")[2])
    data = await state.get_data()
    title = data.get("quick_title")
    amount = data.get("quick_amount")
    payer_id = callback.from_user.id

    if not (title and amount):
        await callback.answer("⚠️ اطلاعات ثبت سریع منقضی شده است.", show_alert=True)
        await state.clear()
        return

    members = await db.get_group_members(group_id)
    if not members:
        await callback.answer("گروه عضوی ندارد!", show_alert=True)
        return

    count = len(members)
    base_share = amount // count
    remainder = amount % count
    shares_dict = {m["id"]: base_share + (remainder if i == 0 else 0) for i, m in enumerate(members)}

    exp_id = await db.add_expense(group_id, payer_id, title, amount, shares_dict)
    await state.clear()
    await callback.answer("✅ ثبت شد!")

    await notify_expense_event("added", group_id, payer_id, title, amount, payer_id, shares_dict, bot=callback.bot, expense_id=exp_id)

    tone = await db.get_group_tone(group_id)
    payer = next((m for m in members if m["id"] == payer_id), None)
    payer_name = (payer.get("display_name") or payer["full_name"]) if payer else "شما"
    involved_text = "، ".join(m.get("display_name") or m["full_name"] for m in members)

    text = msg_expense_saved(
        tone=tone,
        title=title,
        amt_str=format_amount(amount),
        payer_name=payer_name,
        count=count,
        base_share_str=format_amount(base_share),
        involved_text=involved_text,
    )
    group = await db.get_group_by_id(group_id)
    is_creator = bool(group and group["created_by"] == callback.from_user.id)
    await callback.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=kb.group_dashboard_keyboard(group_id, is_creator=is_creator, user_id=callback.from_user.id),
    )


@router.callback_query(F.data.startswith("qexp:cust:"))
async def handle_quick_expense_customize(callback: CallbackQuery, state: FSMContext):
    """ورود به شخصی‌سازی پرداخت‌کننده/سهم از کارت ثبت سریع"""
    group_id = int(callback.data.split(":")[2])
    data = await state.get_data()
    title = data.get("quick_title")
    amount = data.get("quick_amount")
    if not (title and amount):
        await callback.answer("⚠️ اطلاعات ثبت سریع منقضی شده است.", show_alert=True)
        await state.clear()
        return

    tone = await db.get_group_tone(group_id)
    members = await db.get_group_members(group_id)
    await state.clear()
    await state.update_data(group_id=group_id, tone=tone, title=title, amount=amount)
    await state.set_state(ExpenseCreationStates.waiting_for_payer)
    await callback.answer()
    text = msg_expense_payer_prompt(tone, title, format_amount(amount))
    await callback.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=kb.payer_select_keyboard(group_id, members, callback.from_user.id),
    )


@router.callback_query(F.data == "qexp:cancel")
async def handle_quick_expense_cancel(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.answer("لغو شد")
    await callback.message.edit_text(
        "❌ ثبت سریع لغو شد. هر وقت خواستی می‌تونی دوباره بفرستی یا از منوی زیر استفاده کنی:",
        reply_markup=kb.main_menu_keyboard(callback.from_user.id),
    )


@fallback_router.message(F.chat.type == "private", default_state, F.text)
async def handle_free_text_smart_expense(message: Message, state: FSMContext):
    """تشخیص خودکار ثبت سریع هزینه از پیام متنی عادی در پی‌وی وقتی ربات در حالت عادی است"""
    user = message.from_user
    if not user:
        return

    raw_text = (message.text or "").strip()
    if raw_text.startswith("/"):
        return

    parsed = parse_quick_expense_text(raw_text)
    if parsed:
        groups = await db.get_user_groups(user.id)
        if not groups:
            await db.cleanup_chat_history(message.bot, user.id)
            sent = await message.answer(
                f"⚡ تشخیص دادم می‌خوای هزینه <b>«{safe(parsed['title'])}»</b> ({format_amount(parsed['amount'])}) رو ثبت کنی، "
                "اما هنوز عضو هیچ گروهی نیستی! اول یه گروه بساز:",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="➕ ساخت گروه جدید", callback_data="nav:new_group")],
                    [InlineKeyboardButton(text="🔙 منوی اصلی", callback_data="nav:main")],
                ]),
            )
            await db.record_chat_message(user.id, sent.message_id)
            try:
                await message.delete()
            except Exception:
                pass
            return

        last_grp = await db.get_last_active_group(user.id) or groups[0]
        await state.set_state(QuickExpenseStates.confirming)
        await state.update_data(quick_title=parsed["title"], quick_amount=parsed["amount"])

        await db.cleanup_chat_history(message.bot, user.id)
        text = (
            f"⚡ <b>تشخیص خودکار هزینه:</b>\n\n"
            f"🏷️ عنوان: <b>{safe(parsed['title'])}</b>\n"
            f"💰 مبلغ: <b>{format_amount(parsed['amount'])}</b>\n"
            f"👤 پرداخت‌کننده: <b>شما</b>\n\n"
            f"کجا ثبتش کنم؟"
        )
        sent = await message.answer(
            text,
            parse_mode="HTML",
            reply_markup=kb.quick_expense_confirm_keyboard(groups, last_grp["id"]),
        )
        await db.record_chat_message(user.id, sent.message_id)
        try:
            await message.delete()
        except Exception:
            pass
        return

    # پیام متنی نامرتبط در حالت آزاد — راهنمای کوتاه و صمیمی به جای سکوت
    await db.cleanup_chat_history(message.bot, user.id)
    sent = await message.answer(
        "متوجه نشدم این پیام چیه 😊\n"
        "💡 اگه می‌خوای سریع خرج ثبت کنی بنویس مثلاً: <code>شام ۳۵۰ هزار</code>\n"
        "یا یکی از دکمه‌های زیر رو انتخاب کن:",
        parse_mode="HTML",
        reply_markup=kb.main_menu_keyboard(user.id),
    )
    await db.record_chat_message(user.id, sent.message_id)
    try:
        await message.delete()
    except Exception:
        pass
