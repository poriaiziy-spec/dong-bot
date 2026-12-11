# -*- coding: utf-8 -*-
"""
جامع‌ترین تست شرایط خاص، محاسبات ریاضی، دیتابیس و امنیت ربات کافه دنگ
پوشش ۱۰۰٪ تمام سناریوهای بحرانی و شرایط غیرعادی
"""
import asyncio
import os
import sys

if sys.platform.startswith("win"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

import database as db
import keyboards as kb
from calculator import calculate_group_balances
from helpers import clean_amount_input, format_amount, safe, mention_user, parse_quantity, format_quantity, parse_amount_or_quantity_expression, parse_bulk_shopping_text, parse_single_shopping_line
from bank_utils import clean_card_input, format_card_number, detect_bank_name
import tones
from random_names import FUNNY_GROUP_NAMES, get_random_group_name, get_random_member_nickname

async def test_all_scenarios():
    print("=" * 60)
    print("🚀 شروع اجرای آزمون جامع شرایط مختلف (Exhaustive Bot Test Suite)")
    print("=" * 60)

    # -------------------------------------------------------------
    # سناریو ۱: تست مبالغ و ورودی‌های نامعتبر / خاص
    # -------------------------------------------------------------
    print("\n--- [بخش ۱] آزمون جامع پاکسازی و اعتبارسنجی ورودی مبالغ ---")
    # مبالغ منفی یا صفر باید بلافاصله رد شوند
    assert clean_amount_input("-1000") is None, "Negative amount should be None"
    assert clean_amount_input("-50k") is None, "Negative k-amount should be None"
    assert clean_amount_input("0") is None, "Zero amount should be None"
    assert clean_amount_input("0 تومان") is None, "Zero with currency should be None"
    assert clean_amount_input(None) is None, "None input should be None"
    assert clean_amount_input("") is None, "Empty string should be None"
    assert clean_amount_input("سلام خوبی") is None, "Pure text should be None"
    assert clean_amount_input("!@#$%^&*") is None, "Symbols should be None"

    # مبالغ اعشاری با ضریب
    assert clean_amount_input("2.5k") == 2500, "2.5k should be 2500"
    assert clean_amount_input("1.5m") == 1500000, "1.5m should be 1500000"
    assert clean_amount_input("۲.۵ میلیون") == 2500000, "Persian 2.5 million should be 2500000"
    assert clean_amount_input("۰.۵ میلیون") == 500000, "Persian 0.5 million should be 500000"
    assert clean_amount_input("۱.۲ هزار تومان") == 1200, "Persian 1.2 thousand should be 1200"

    # فرمت‌های استاندارد
    assert clean_amount_input("1,250,000 تومان") == 1250000
    assert clean_amount_input("۵۰۰ هزار") == 500000
    assert clean_amount_input("500k") == 500000

    # تست اعتبارسنجی تعداد و مقادیر اقلام فاکتور خرید
    assert parse_quantity("4") == 4.0
    assert parse_quantity("۴ عدد") == 4.0
    assert parse_quantity("1.5 کیلو") == 1.5
    assert parse_quantity("۱.۵") == 1.5
    assert parse_quantity("۲٫۵") == 2.5
    assert parse_quantity("۰") is None
    assert parse_quantity("-3") is None
    assert parse_quantity("سلام") is None
    assert format_quantity(4.0) == "4 عدد"
    assert format_quantity(1.5) == "1.5"

    # تست فرمول ترکیبی ضرب قیمت واحد در تعداد برای ثبت سریع هزینه
    exp1_tot, exp1_dt = parse_amount_or_quantity_expression("35000 * 4")
    assert exp1_tot == 140000 and exp1_dt["unit_price"] == 35000 and exp1_dt["quantity"] == 4.0
    exp2_tot, _ = parse_amount_or_quantity_expression("۳۵۰۰۰ × ۴")
    assert exp2_tot == 140000
    exp3_tot, _ = parse_amount_or_quantity_expression("35k * 4")
    assert exp3_tot == 140000
    exp4_tot, _ = parse_amount_or_quantity_expression("۴ تا ۳۵ هزار")
    assert exp4_tot == 140000
    exp5_tot, _ = parse_amount_or_quantity_expression("500000 ضربدر 2")
    assert exp5_tot == 1000000
    exp6_tot, _ = parse_amount_or_quantity_expression("35000 4")
    assert exp6_tot == 140000
    exp7_tot, exp7_dt = parse_amount_or_quantity_expression("140000")
    assert exp7_tot == 140000 and exp7_dt is None
    assert parse_amount_or_quantity_expression("-5000")[0] is None
    assert parse_amount_or_quantity_expression(None)[0] is None

    # تست تفکیک و پارس هوشمند لیست خرید تکی و دسته‌ای
    line1 = parse_single_shopping_line("1. شیر ۲ تا")
    assert line1["item_name"] == "شیر" and line1["quantity"] == 2.0 and line1["unit_price"] == 0
    line2 = parse_single_shopping_line("2- پنیر صباح 45000 2")
    assert line2["item_name"] == "پنیر صباح" and line2["quantity"] == 2.0 and line2["unit_price"] == 45000 and line2["total_price"] == 90000
    line3 = parse_single_shopping_line("- نان سنگک")
    assert line3["item_name"] == "نان سنگک" and line3["quantity"] == 1.0 and line3["unit_price"] == 0
    line4 = parse_single_shopping_line("روغن مایع ۴۵۰۰۰ ۲ تا")
    assert line4["item_name"] == "روغن مایع" and line4["quantity"] == 2.0 and line4["unit_price"] == 45000

    bulk_res = parse_bulk_shopping_text("شیر ۲ تا\nنان سنگک\nپنیر صباح 45000 2\nماست، تخم‌مرغ ۱ شانه")
    assert len(bulk_res) == 5
    assert bulk_res[0]["item_name"] == "شیر" and bulk_res[0]["quantity"] == 2.0
    assert bulk_res[1]["item_name"] == "نان سنگک"
    assert bulk_res[2]["item_name"] == "پنیر صباح" and bulk_res[2]["total_price"] == 90000
    assert bulk_res[3]["item_name"] == "ماست"
    assert bulk_res[4]["item_name"] == "تخم‌مرغ" and bulk_res[4]["quantity"] == 1.0
    assert len(parse_bulk_shopping_text("")) == 0
    assert len(parse_bulk_shopping_text(None)) == 0
    print("✅ تمامی تست‌های ورودی مبلغ، تعداد و فرمول‌های ضرب فی در تعداد پاس شدند.")

    # -------------------------------------------------------------
    # سناریو ۲: تست شماره کارت بانکی در شرایط غیرعادی
    # -------------------------------------------------------------
    print("\n--- [بخش ۲] آزمون جامع کارت‌های بانکی و پیش‌شماره‌ها ---")
    assert clean_card_input(None) is None
    assert clean_card_input("") is None
    assert clean_card_input("123456") is None  # کمتر از ۱۶ رقم
    assert clean_card_input("603799112233445566") is None  # بیشتر از ۱۶ رقم
    assert clean_card_input("abcd-efgh-ijkl-mnop") is None
    
    # تست تبدیل ارقام فارسی و جداکننده‌ها
    raw_persian = "۶۰۳۷ ۹۹۷۵ ۱۲۳۴ ۵۶۷۸"
    assert clean_card_input(raw_persian) == "6037997512345678"
    assert format_card_number(None) == "ثبت نشده"
    assert format_card_number("6037997512345678") == "6037-9975-1234-5678"
    
    # تست تشخیص بانک
    assert detect_bank_name("6037991122334455") == "بانک ملی"
    assert detect_bank_name("6219861122334455") == "بانک سامان"
    assert detect_bank_name("6063731122334455") == "بلو بانک (Blu) / مهر ایران"
    assert detect_bank_name("9999991122334455") is None  # بانک ناشناخته
    assert detect_bank_name(None) is None
    print("✅ تمامی تست‌های اعتبارسنجی و تشخیص شماره کارت بانکی پاس شدند.")

    # -------------------------------------------------------------
    # سناریو ۳: تست ایمنی HTML و کاراکترهای خطرناک
    # -------------------------------------------------------------
    print("\n--- [بخش ۳] آزمون ایمنی HTML و عدم تداخل قالب تلگرام ---")
    dangerous_text = "<script>alert('xss')</script> & <b>bold</b>"
    escaped = safe(dangerous_text)
    assert "<script>" not in escaped
    assert "&lt;script&gt;" in escaped
    assert "&amp;" in escaped

    # منشن تلگرام با کاراکتر & و علائم ریاضی
    m_html = mention_user(123456, "Ali & Sara <3>", "ali_user")
    assert "&amp;" in m_html
    assert "&lt;3&gt;" in m_html
    assert '<a href="https://t.me/ali_user">' in m_html
    print("✅ تمامی آزمون‌های فیلتر و ضدتزریق HTML با موفقیت پاس شدند.")

    # -------------------------------------------------------------
    # سناریو ۴: الگوریتم ریاضی محاسبه دنگ در شرایط خاص
    # -------------------------------------------------------------
    print("\n--- [بخش ۴] آزمون ریاضیات، تسهیم نابرابر و تسویه بدهی ---")
    
    # ۱. حالت بدون هیچ هزینه‌ای
    members_3 = [
        {"id": 1, "full_name": "علی"},
        {"id": 2, "full_name": "رضا"},
        {"id": 3, "full_name": "سارا"}
    ]
    res_empty = calculate_group_balances(members_3, [])
    assert res_empty["total_spent"] == 0
    assert len(res_empty["settlements"]) == 0
    for s in res_empty["member_stats"]:
        assert s["net"] == 0

    # ۲. تقسیم نابرابر ۱۰۰,۰۰۰ تومان بین ۳ نفر (باقیمانده به نفر اول اضافه می‌شود)
    # ۱۰۰,۰۰۰ // ۳ = ۳۳,۳۳۳ و باقیمانده ۱ => ۳۳,۳۳۴ + ۳۳,۳۳۳ + ۳۳,۳۳۳ = ۱۰۰,۰۰۰
    exp_uneven = [{
        "payer_id": 1,
        "amount": 100000,
        "shares": [
            {"user_id": 1, "share_amount": 33334},
            {"user_id": 2, "share_amount": 33333},
            {"user_id": 3, "share_amount": 33333}
        ]
    }]
    res_uneven = calculate_group_balances(members_3, exp_uneven)
    assert res_uneven["total_spent"] == 100000
    stats_map = {s["user"]["id"]: s["net"] for s in res_uneven["member_stats"]}
    assert stats_map[1] == 66666   # طلبکار
    assert stats_map[2] == -33333  # بدهکار
    assert stats_map[3] == -33333  # بدهکار
    settle_sum = sum(st["amount"] for st in res_uneven["settlements"])
    assert settle_sum == 66666
    assert len(res_uneven["settlements"]) == 2

    # ۳. تسویه دوری (Circular Debt):
    # علی ۶۰ هزار برای رضا داد، رضا ۶۰ هزار برای سارا داد، سارا ۶۰ هزار برای علی داد
    # نتیجه نهایی: همه باید بی‌حساب (۰) باشند و هیچ تراکنشی نباید لازم باشد!
    exp_circular = [
        {"payer_id": 1, "amount": 60000, "shares": [{"user_id": 2, "share_amount": 60000}]},
        {"payer_id": 2, "amount": 60000, "shares": [{"user_id": 3, "share_amount": 60000}]},
        {"payer_id": 3, "amount": 60000, "shares": [{"user_id": 1, "share_amount": 60000}]}
    ]
    res_circular = calculate_group_balances(members_3, exp_circular)
    assert res_circular["total_spent"] == 180000
    for s in res_circular["member_stats"]:
        assert s["net"] == 0, f"User {s['user']['id']} net balance should be 0, got {s['net']}"
    assert len(res_circular["settlements"]) == 0, "Circular debts should yield 0 settlement transactions!"

    # ۴. عضو سابق (کاربری که از گروه رفته اما در خرج قبلی سهم داشته):
    exp_former = [
        {"payer_id": 1, "amount": 50000, "shares": [{"user_id": 999, "share_amount": 50000}]},
        {"payer_id": 2, "amount": 100000, "shares": [{"user_id": 1, "share_amount": 50000}, {"user_id": 2, "share_amount": 50000}]}
    ]
    res_former = calculate_group_balances(members_3, exp_former)
    uids_in_stats = [s["user"]["id"] for s in res_former["member_stats"]]
    assert 999 in uids_in_stats
    assert len(uids_in_stats) == len(set(uids_in_stats)), "Duplicate user ID in stats!"
    former_stat = next(s for s in res_former["member_stats"] if s["user"]["id"] == 999)
    assert former_stat["net"] == -50000
    # تضمین عدم جابه‌جایی بدهی عضو اخراج‌شده در جریان محاسبات بعدی:
    s_999 = next(s for s in res_former["settlements"] if s["from_user_id"] == 999)
    assert s_999["to_user_id"] == 1, "Debt of kicked member should remain strictly with the original payer!"
    assert s_999["amount"] == 50000
    assert s_999.get("is_ex_member") is True
    print("✅ آزمون‌های ریاضیات تسویه، دنگ‌های اعشاری، بدهی دورانی و تفکیک قطعی بدهی اعضای سابق ۱۰۰٪ پاس شدند.")

    # -------------------------------------------------------------
    # سناریو ۵: تست دیتابیس، چند کارتی، ارتقای خودکار و حذف
    # -------------------------------------------------------------
    print("\n--- [بخش ۵] آزمون یکپارچگی دیتابیس، مدیریت کارت‌ها و ارتقای پیش‌فرض ---")
    import cloud_db_sync
    orig_backup_fn = cloud_db_sync.backup_to_cloud
    orig_restore_fn = cloud_db_sync.restore_from_cloud
    # غیرفعال‌سازی موقت ارتباط اینترنتی برای تست داخلی
    async def mock_coro(*args, **kwargs): return True
    cloud_db_sync.backup_to_cloud = mock_coro
    cloud_db_sync.restore_from_cloud = mock_coro
    db.backup_to_cloud = mock_coro
    db.restore_from_cloud = mock_coro

    test_db_file = "test_exhaustive.db"
    if os.path.exists(test_db_file):
        os.remove(test_db_file)
    db.DB_PATH = test_db_file
    
    await db.init_db()

    # ۱. ثبت کاربر
    user_id = 777001
    await db.upsert_user(user_id, "puriya_test", "پوریا ایزی", "پوریا")
    calling = await db.get_user_calling_name(user_id)
    assert calling == "پوریا"

    # ۲. ثبت کارت اول (باید به طور خودکار پیش‌فرض شود)
    c1_id, is_new1 = await db.add_user_card(user_id, "6037997511112222", "بانک ملی")
    assert is_new1 is True
    card_info1 = await db.get_user_card(user_id)
    assert card_info1["card_number"] == "6037997511112222"
    assert card_info1["bank_name"] == "بانک ملی"

    # ۳. ثبت کارت دوم (نباید پیش‌فرض شود)
    c2_id, is_new2 = await db.add_user_card(user_id, "6219861233334444", "بانک سامان")
    assert is_new2 is True
    cards_list = await db.get_user_cards(user_id)
    assert len(cards_list) == 2
    assert cards_list[0]["id"] == c1_id  # کارت اول پیش‌فرض در صدر لیست
    assert cards_list[0]["is_default"] == 1
    assert cards_list[1]["is_default"] == 0

    # ۴. تلاش برای ثبت مجدد همان کارت اول (باید جلوگیری کند و False بدهد)
    c1_dup_id, is_new_dup = await db.add_user_card(user_id, "6037997511112222", "بانک ملی")
    assert is_new_dup is False
    assert c1_dup_id == c1_id
    assert len(await db.get_user_cards(user_id)) == 2

    # ۵. تغییر کارت پیش‌فرض به کارت دوم
    set_def_res = await db.set_default_card(user_id, c2_id)
    assert set_def_res is True
    cards_after_def = await db.get_user_cards(user_id)
    assert cards_after_def[0]["id"] == c2_id
    assert cards_after_def[0]["is_default"] == 1

    # ۶. حذف کارت پیش‌فرض (کارت دوم) -> کارت اول باید خودکار ارتقا یافته و پیش‌فرض شود
    del_res = await db.delete_user_card(user_id, c2_id)
    assert del_res is True
    cards_after_del = await db.get_user_cards(user_id)
    assert len(cards_after_del) == 1
    assert cards_after_del[0]["id"] == c1_id
    assert cards_after_del[0]["is_default"] == 1
    cur_card = await db.get_user_card(user_id)
    assert cur_card["card_number"] == "6037997511112222"

    # ۷. حذف آخرین کارت باقی‌مانده
    del_last = await db.delete_user_card(user_id, c1_id)
    assert del_last is True
    assert len(await db.get_user_cards(user_id)) == 0
    empty_card = await db.get_user_card(user_id)
    assert empty_card["card_number"] is None
    print("✅ تست چرخه حیات چند کارتی و ارتقای خودکار کارت پیش‌فرض پاس شد.")

    # -------------------------------------------------------------
    # سناریو ۶: تست فرآیند گروه، لینک دعوت، و صفر کردن حساب
    # -------------------------------------------------------------
    print("\n--- [بخش ۶] آزمون چرخه حیات گروه، عضویت و تسویه کامل ---")
    creator_id = 1000
    member_b_id = 2000
    member_c_id = 3000
    await db.upsert_user(creator_id, "creator", "مدیر گروه", "مدیر")
    await db.upsert_user(member_b_id, "b_user", "رضا رضایی", "رضا")
    await db.upsert_user(member_c_id, "c_user", "سارا کریمی", "سارا")

    grp_id, inv_code = await db.create_group("دورهمی تعطیلات 🏕️", creator_id)
    assert grp_id > 0
    assert len(inv_code) == 8

    # عضویت اعضا
    is_new_b, nick_b = await db.add_group_member(grp_id, member_b_id)
    assert is_new_b is True
    # تلاش برای عضویت مجدد کاربر B (نباید تکراری شود)
    is_new_b_dup, _ = await db.add_group_member(grp_id, member_b_id)
    assert is_new_b_dup is False
    assert len(await db.get_group_members(grp_id)) == 2

    # افزودن کاربر C
    await db.add_group_member(grp_id, member_c_id)
    assert len(await db.get_group_members(grp_id)) == 3

    # ثبت هزینه اول: مدیر ۳۰۰ هزار برای هر ۳ نفر پرداخت می‌کند
    e1 = await db.add_expense(grp_id, creator_id, "ویلا", 300000, {
        creator_id: 100000,
        member_b_id: 100000,
        member_c_id: 100000
    })
    assert e1 > 0

    # بررسی فعال بودن هزینه
    active_before = await db.get_active_expenses(grp_id)
    assert len(active_before) == 1

    # تست ویرایش مبلغ هزینه فعال (افزایش از ۳۰۰ هزار به ۴۵۰ هزار)
    e1_data = await db.get_expense_by_id(e1, grp_id)
    assert e1_data is not None and e1_data["amount"] == 300000
    upd_res, _ = await db.update_expense_amount(e1, grp_id, 450000)
    assert upd_res is True
    e1_updated = await db.get_expense_by_id(e1, grp_id)
    assert e1_updated["amount"] == 450000
    assert all(s["share_amount"] == 150000 for s in e1_updated["shares"])

    # تست ویرایش افراد سهیم در هزینه (تغییر از ۳ نفر به ۲ نفر)
    upd_sh_res, _ = await db.update_expense_participants(e1, grp_id, [creator_id, member_b_id])
    assert upd_sh_res is True
    e1_sh_updated = await db.get_expense_by_id(e1, grp_id)
    assert len(e1_sh_updated["shares"]) == 2
    assert set(s["user_id"] for s in e1_sh_updated["shares"]) == {creator_id, member_b_id}
    assert e1_sh_updated["shares"][0]["share_amount"] == 225000  # ۴۵۰ هزار تقسیم بر ۲

    # صفر کردن حساب‌های گروه
    settled_cnt = await db.settle_group(grp_id)
    assert settled_cnt == 1

    # تست جلوگیری از ویرایش هزینه بعد از تسویه کامل حساب
    upd_after_settle, settle_err = await db.update_expense_amount(e1, grp_id, 600000)
    assert upd_after_settle is False
    assert "تسویه شده" in settle_err

    # بررسی خالی شدن هزینه‌های فعال
    active_after = await db.get_active_expenses(grp_id)
    assert len(active_after) == 0

    # بررسی موجود بودن در تاریخچه
    history = await db.get_group_history(grp_id)
    assert len(history) == 1
    assert history[0]["settled"] == 1

    # حذف گروه توسط کاربر غیرسازنده (باید ریجکت شود)
    del_unauth = await db.delete_group(grp_id, member_b_id)
    assert del_unauth is False

    # حذف گروه توسط سازنده (باید با موفقیت تمام رکوردها را پاک کند)
    del_auth = await db.delete_group(grp_id, creator_id)
    assert del_auth is True
    assert (await db.get_group_by_id(grp_id)) is None

    # آزمون اقلام فاکتور و لیست خرید با محاسبه خودکار قیمت کل
    s_grp, _ = await db.create_group("تست فاکتور خرید 🛒", creator_id)
    it1_id = await db.add_shopping_item(s_grp, creator_id, "چیپس", 35000, 4)
    it2_id = await db.add_shopping_item(s_grp, creator_id, "گوشت", 500000, 1.5)
    it3_id = await db.add_shopping_item(s_grp, creator_id, "شیر", 0, 2)  # قلم لیست مایحتاج بدون قیمت
    items_list = await db.get_group_shopping_items(s_grp)
    assert len(items_list) == 3
    assert items_list[0]["unit_price"] == 35000
    assert items_list[0]["quantity"] == 4.0
    assert items_list[0]["total_price"] == 140000  # ۳۵ هزار ضرب در ۴
    assert items_list[1]["unit_price"] == 500000
    assert items_list[1]["quantity"] == 1.5
    assert items_list[1]["total_price"] == 750000  # ۵۰۰ هزار ضرب در ۱.۵
    assert items_list[2]["unit_price"] == 0
    assert items_list[2]["total_price"] == 0

    # تست ویرایش قلم فاکتور و دریافت مشخصات آن
    single_it = await db.get_shopping_item_by_id(it1_id, s_grp)
    assert single_it is not None
    assert single_it["item_name"] == "چیپس"

    # به‌روزرسانی نام و تعداد و قیمت
    upd_res = await db.update_shopping_item(it1_id, s_grp, item_name="چیپس فلفلی", quantity=5, unit_price=40000)
    assert upd_res is True
    updated_it = await db.get_shopping_item_by_id(it1_id, s_grp)
    assert updated_it["item_name"] == "چیپس فلفلی"
    assert updated_it["quantity"] == 5.0
    assert updated_it["unit_price"] == 40000
    assert updated_it["total_price"] == 200000  # ۴۰ هزار ضرب در ۵

    # ویرایش قلم ناموجود باید False برگرداند
    assert (await db.update_shopping_item(999999, s_grp, item_name="نامعتبر")) is False
    assert (await db.get_shopping_item_by_id(999999, s_grp)) is None
    
    # تست علامت‌گذاری یا حذف چندتایی
    del_multi = await db.delete_shopping_items([it3_id], s_grp)
    assert del_multi == 1
    assert len(await db.get_group_shopping_items(s_grp)) == 2

    # حذف یک قلم از لیست
    del_it_res = await db.delete_shopping_item(it1_id, s_grp)
    assert del_it_res is True
    assert len(await db.get_group_shopping_items(s_grp)) == 1

    # خالی کردن کل فاکتور
    clr_res = await db.clear_group_shopping_items(s_grp)
    assert clr_res == 1
    assert len(await db.get_group_shopping_items(s_grp)) == 0

    # تست افزودن دسته‌ای اقلام به لیست خرید در دیتابیس
    bulk_input = [
        {"item_name": "چای لاهیجان", "quantity": 1.0, "unit_price": 95000},
        {"item_name": "قند", "quantity": 2.0, "unit_price": 30000},
        {"item_name": "بیسکویت", "quantity": 3.0, "unit_price": 0}
    ]
    bulk_ids = await db.add_shopping_items_bulk(s_grp, creator_id, bulk_input)
    assert len(bulk_ids) == 3
    grp_items_after_bulk = await db.get_group_shopping_items(s_grp)
    assert len(grp_items_after_bulk) == 3

    # تست علامت‌گذاری اقلام به عنوان خریداری‌شده و دریافت اقلام خریداری‌شده
    await db.mark_shopping_items_bought([bulk_ids[0], bulk_ids[1]], buyer_id=creator_id)
    pending_after_bought = await db.get_group_shopping_items(s_grp)
    assert len(pending_after_bought) == 1
    assert pending_after_bought[0]["item_name"] == "بیسکویت"

    bought_list = await db.get_bought_shopping_items(s_grp)
    assert len(bought_list) == 2
    assert bought_list[0]["is_bought"] == 1
    assert bought_list[0]["buyer_id"] == creator_id

    await db.clear_group_shopping_items(s_grp)

    await db.delete_group(s_grp, creator_id)
    print("✅ آزمون چرخه گروه، تسویه حساب‌ها و فاکتور ساز اقلام خرید پاس شد.")

    # -------------------------------------------------------------
    # سناریو ۷: ممیزی دقیق طول تمام دکمه‌های اینلاین تلگرام (سقف ۶۴ بایت)
    # -------------------------------------------------------------
    print("\n--- [بخش ۷] ممیزی محدودیت ۶۴ بایتی تمام کلیدهای اینلاین تلگرام ---")
    # شبیه‌سازی بزرگترین شناسه‌های تلگرام و دیتابیس (بدترین حالت ممکن)
    BIG_GRP = 999999
    BIG_USER = 9999999999
    BIG_EXP = 999999
    BIG_AMT = 999999999
    BIG_CARD = 999999

    keyboards_to_test = [
        kb.main_menu_keyboard(),
        kb.groups_list_keyboard([{"id": BIG_GRP, "title": "تست", "member_count": 5}]),
        kb.group_dashboard_keyboard(BIG_GRP, is_creator=True),
        kb.group_dashboard_keyboard(BIG_GRP, is_creator=False),
        kb.group_expenses_section_keyboard(BIG_GRP),
        kb.group_settle_section_keyboard(BIG_GRP),
        kb.group_settings_section_keyboard(BIG_GRP, is_creator=True),
        kb.group_settings_section_keyboard(BIG_GRP, is_creator=False),
        kb.group_delete_confirm_keyboard(BIG_GRP),
        kb.members_kick_keyboard(BIG_GRP, [{"id": BIG_USER, "full_name": "تست"}], creator_id=1),
        kb.kick_confirm_keyboard(BIG_GRP, BIG_USER),
        kb.tone_selection_keyboard(BIG_GRP, "friendly"),
        kb.cards_list_keyboard([{"id": BIG_CARD, "card_number": "6037991122334455", "bank_name": "ملی", "is_default": 1}]),
        kb.card_detail_keyboard(BIG_CARD, is_default=False),
        kb.card_delete_confirm_keyboard(BIG_CARD),
        kb.group_naming_choice_keyboard(),
        kb.group_naming_confirm_keyboard(),
        kb.payer_select_keyboard(BIG_GRP, [{"id": BIG_USER, "full_name": "تست"}], BIG_USER),
        kb.shares_select_keyboard(BIG_GRP, [{"id": BIG_USER, "full_name": "تست"}], {BIG_USER}),
        kb.zero_confirm_keyboard(BIG_GRP),
        kb.expense_history_keyboard([{"id": BIG_EXP, "title": "خرید", "amount": BIG_AMT, "settled": 0}], BIG_GRP),
        kb.single_expense_keyboard(BIG_EXP, BIG_GRP, can_edit=False),
        kb.single_expense_keyboard(BIG_EXP, BIG_GRP, can_edit=True, comment_count=5),
        kb.cancel_keyboard(BIG_GRP),
        kb.food_picker_keyboard(BIG_GRP, 3),
        kb.food_result_keyboard(BIG_GRP),
        kb.shopping_list_keyboard(BIG_GRP, has_items=False),
        kb.shopping_list_keyboard(BIG_GRP, has_items=True),
        kb.shopping_buy_items_keyboard([{"id": BIG_EXP, "item_name": "شیر ۲ تا"}], BIG_GRP, {BIG_EXP}),
        kb.shopping_del_items_keyboard([{"id": BIG_EXP, "item_name": "چیپس مخصوص", "total_price": BIG_AMT}], BIG_GRP),
        kb.shopping_clear_confirm_keyboard(BIG_GRP),
        kb.shopping_edit_items_keyboard([{"id": BIG_EXP, "item_name": "چیپس مخصوص", "total_price": BIG_AMT}], BIG_GRP),
        kb.shopping_edit_options_keyboard(BIG_EXP, BIG_GRP),
        kb.expense_amount_choice_keyboard(BIG_GRP),
        kb.expense_edit_shares_keyboard(BIG_EXP, BIG_GRP, [{"id": BIG_USER, "full_name": "تست"}], {BIG_USER}),
        kb.expense_edit_payer_keyboard(BIG_EXP, BIG_GRP, [{"id": BIG_USER, "full_name": "تست"}], BIG_USER),
        kb.shopping_shares_keyboard(BIG_GRP, [{"id": BIG_USER, "full_name": "تست"}], {BIG_USER}),
        kb.miniapp_keyboard(),
        kb.miniapp_keyboard(BIG_GRP),
        kb.user_settings_keyboard({"daily_quote_enabled": True, "notify_expenses": False}),
        kb.quick_expense_confirm_keyboard([{"id": BIG_GRP, "title": "تست"}], BIG_GRP),
        kb.shares_select_keyboard(BIG_GRP, [{"id": BIG_USER, "full_name": "تست"}], {BIG_USER}, weights={BIG_USER: 2}, weight_mode=True),
    ]

    # همچنین کلیدهای داینامیک درون reports.py و motivational.py
    from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
    from motivational import quote_dismiss_keyboard
    reports_dynamic_kb = [
        InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="تست اعلام", callback_data=f"pay:notify:{BIG_GRP}:{BIG_USER}:{BIG_USER}:{BIG_AMT}"),
            InlineKeyboardButton(text="تست یادآوری", callback_data=f"pay:remind:{BIG_GRP}:{BIG_USER}:{BIG_USER}:{BIG_AMT}")
        ]]),
        InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="تایید", callback_data=f"grp:zero_appr:{BIG_GRP}:{BIG_USER}"),
            InlineKeyboardButton(text="رد", callback_data=f"grp:zero_rej:{BIG_GRP}:{BIG_USER}")
        ]]),
        InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="تایید واریز", callback_data=f"pay:ack:{BIG_GRP}:{BIG_USER}:{BIG_USER}:{BIG_AMT}"),
            InlineKeyboardButton(text="عدم واریز", callback_data=f"pay:nack:{BIG_GRP}:{BIG_USER}:{BIG_USER}"),
            InlineKeyboardButton(text="تسویه مستقیم", callback_data=f"pay:dir:{BIG_GRP}:{BIG_USER}:{BIG_USER}:{BIG_AMT}")
        ]]),
        InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="منوی صفر فرد", callback_data=f"grp:zero_mem_menu:{BIG_GRP}"),
            InlineKeyboardButton(text="پرسش صفر فرد", callback_data=f"grp:zero_mem_ask:{BIG_GRP}:{BIG_USER}"),
            InlineKeyboardButton(text="اجرای صفر فرد", callback_data=f"grp:zero_mem_do:{BIG_GRP}:{BIG_USER}")
        ]]),
        InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="اطلاع‌رسانی خرید", callback_data=f"shop:bnotif:{BIG_EXP}:{BIG_GRP}"),
            InlineKeyboardButton(text="اطلاع‌رسانی شد", callback_data="shop:bnotif_done")
        ]]),
        InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="ویرایش متنی لیست", callback_data=f"shop:ed_bulk:{BIG_GRP}"),
            InlineKeyboardButton(text="ویرایش افراد سهیم", callback_data=f"exp:edit_sh:{BIG_EXP}:{BIG_GRP}"),
            InlineKeyboardButton(text="ویرایش پرداخت‌کننده", callback_data=f"exp:edit_pyr:{BIG_EXP}:{BIG_GRP}"),
            InlineKeyboardButton(text="تنظیم پرداخت‌کننده", callback_data=f"exp:set_pyr:{BIG_EXP}:{BIG_GRP}:{BIG_USER}"),
            InlineKeyboardButton(text="ثبت کامنت", callback_data=f"exp:cmt:{BIG_EXP}:{BIG_GRP}"),
            InlineKeyboardButton(text="لغو کامنت", callback_data=f"exp:cmt_cancel:{BIG_EXP}:{BIG_GRP}"),
            InlineKeyboardButton(text="به‌روزرسانی سرور", callback_data="admin:server:refresh"),
            InlineKeyboardButton(text="تغییر اکو", callback_data="admin:server:toggle_eco")
        ]]),
        quote_dismiss_keyboard()
    ]
    keyboards_to_test.extend(reports_dynamic_kb)

    # تست سیستم ثبت و پاکسازی پیام‌های قبلی چت
    test_uid = 888111
    await db.record_chat_message(test_uid, 101)
    await db.record_chat_message(test_uid, 102)
    await db.record_chat_message(test_uid, 103)
    cleared_ids = await db.get_and_clear_chat_messages(test_uid)
    assert cleared_ids == [101, 102, 103], f"Expected [101, 102, 103], got {cleared_ids}"
    assert len(await db.get_and_clear_chat_messages(test_uid)) == 0

    total_buttons_tested = 0
    for kb_obj in keyboards_to_test:
        for row in kb_obj.inline_keyboard:
            for btn in row:
                if btn.callback_data:
                    total_buttons_tested += 1
                    data_bytes = btn.callback_data.encode("utf-8")
                    byte_len = len(data_bytes)
                    assert byte_len <= 64, f"❌ خطای تلگرام! طول callback_data بیشتر از ۶۴ بایت است: '{btn.callback_data}' ({byte_len} بایت)"

    print(f"✅ تمام {total_buttons_tested} دکمه اینلاین تست شدند و همگی کمتر از ۶۴ بایت بودند.")

    # -------------------------------------------------------------
    # سناریو ۸: آزمون وب‌سرور مینی‌اپ و اندپوئینت‌های API
    # -------------------------------------------------------------
    print("\n--- [بخش ۸] آزمون روت‌ها و API های مینی‌اپ تلگرام ---")
    import webapp
    from aiohttp.test_utils import TestClient, TestServer
    from aiohttp import web
    
    app_test = web.Application()
    webapp.setup_webapp_routes(app_test)
    
    client = TestClient(TestServer(app_test))
    await client.start_server()
    
    try:
        # ۱. آزمون رندر صفحه وب‌اپ
        resp_page = await client.get("/app")
        assert resp_page.status == 200
        html_text = await resp_page.text()
        assert "کافه دنگ" in html_text
        assert "telegram-web-app.js" in html_text
        assert "Vazirmatn" in html_text
        
        # ۲. آزمون لیست کاربران
        resp_users = await client.get("/api/app/users")
        assert resp_users.status == 200
        users_json = await resp_users.json()
        assert isinstance(users_json, list)
        
        # ۳. آزمون دریافت اطلاعات کاربر و داشبورد
        resp_data = await client.get(f"/api/app/user_data?user_id={user_id}")
        assert resp_data.status == 200
        data_json = await resp_data.json()
        assert "user" in data_json
        assert "cards" in data_json
        assert "groups" in data_json
        assert "overall_stats" in data_json
        assert "daily_quote" in data_json
        assert "bot_username" in data_json
        assert data_json["user"].get("fun_avatar") and data_json["user"].get("fun_title")
        assert data_json["user"].get("fun_avatar_url", "").startswith("/static/avatars/")
        av_resp = await client.get(data_json["user"]["fun_avatar_url"])
        assert av_resp.status == 200
        
        # ۴. آزمون ثبت هزینه از طریق مینی‌اپ
        t_grp_id, _ = await db.create_group("گروه وب‌اپ ☕", user_id)
        u2_id = 777002
        await db.upsert_user(u2_id, "ali_test", "علی علوی", "علی")
        await db.add_group_member(t_grp_id, u2_id)
        
        exp_post = await client.post("/api/app/add_expense", json={
            "group_id": t_grp_id,
            "payer_id": user_id,
            "title": "پیتزا و نوشابه دورهمی",
            "amount": 200000,
            "shares": {str(user_id): 100000, str(u2_id): 100000}
        })
        assert exp_post.status == 200
        exp_json = await exp_post.json()
        assert exp_json["success"] is True
        assert exp_json["expense_id"] > 0
        t_exp_id = exp_json["expense_id"]

        # آزمون رد ثبت هزینه با جمع سهم نامتوازن یا منفی
        exp_mismatch = await client.post("/api/app/add_expense", json={
            "group_id": t_grp_id,
            "payer_id": user_id,
            "title": "هزینه نامتوازن",
            "amount": 200000,
            "shares": {str(user_id): 50000, str(u2_id): 50000}
        })
        assert exp_mismatch.status == 400

        exp_negative = await client.post("/api/app/add_expense", json={
            "group_id": t_grp_id,
            "payer_id": user_id,
            "title": "هزینه منفی",
            "amount": 100000,
            "shares": {str(user_id): -10000, str(u2_id): 110000}
        })
        assert exp_negative.status == 400

        # آزمون ویرایش هزینه، افراد سهیم و پرداخت‌کننده از طریق مینی‌اپ
        exp_edit_post = await client.post("/api/app/edit_expense", json={
            "expense_id": t_exp_id,
            "group_id": t_grp_id,
            "amount": 240000,
            "payer_id": u2_id,
            "participant_ids": [user_id]
        })
        assert exp_edit_post.status == 200
        assert (await exp_edit_post.json())["success"] is True

        exp_check = await db.get_expense_by_id(t_exp_id, t_grp_id)
        assert exp_check["payer_id"] == u2_id

        # آزمون ویرایش با سهم دلخواه/ضریبی و عنوان جدید + تنظیمات شخصی در مینی‌اپ
        exp_custom_edit = await client.post("/api/app/edit_expense", json={
            "expense_id": t_exp_id,
            "group_id": t_grp_id,
            "title": "پیتزا مخصوص دو نفره",
            "amount": 300000,
            "payer_id": user_id,
            "shares": {str(user_id): 200000, str(u2_id): 100000}
        })
        assert exp_custom_edit.status == 200
        assert (await exp_custom_edit.json())["success"] is True
        exp_custom_chk = await db.get_expense_by_id(t_exp_id, t_grp_id)
        assert exp_custom_chk["title"] == "پیتزا مخصوص دو نفره"
        assert exp_custom_chk["amount"] == 300000

        # آزمون ثبت، نمایش و حذف کامنت روی هزینه از مینی‌اپ
        cmt_bad = await client.post("/api/app/add_comment", json={
            "expense_id": t_exp_id,
            "group_id": t_grp_id,
            "user_id": u2_id,
            "comment_text": "   "
        })
        assert cmt_bad.status == 400

        cmt_ok = await client.post("/api/app/add_comment", json={
            "expense_id": t_exp_id,
            "group_id": t_grp_id,
            "user_id": u2_id,
            "comment_text": "خیلی عالی بود دمت گرم"
        })
        assert cmt_ok.status == 200
        cmt_id = (await cmt_ok.json())["comment_id"]

        data_with_cmt = await (await client.get(f"/api/app/user_data?user_id={user_id}")).json()
        target_exp_ui = next(e for e in data_with_cmt["groups"][0]["expenses"] if e["id"] == t_exp_id)
        assert len(target_exp_ui["comments"]) == 1 and target_exp_ui["comments"][0]["comment_text"] == "خیلی عالی بود دمت گرم"

        cmt_del_wrong = await client.post("/api/app/delete_comment", json={"comment_id": cmt_id, "user_id": user_id})
        assert cmt_del_wrong.status == 404
        cmt_del_ok = await client.post("/api/app/delete_comment", json={"comment_id": cmt_id, "user_id": u2_id})
        assert cmt_del_ok.status == 200
        assert len(await db.get_expense_comments(t_exp_id)) == 0

        pref_res = await client.post("/api/app/update_preferences", json={
            "user_id": user_id,
            "daily_quote_enabled": False,
            "notify_expenses": True
        })
        assert pref_res.status == 200
        pref_json = await pref_res.json()
        assert pref_json["success"] is True
        assert pref_json["preferences"]["daily_quote_enabled"] is False
        assert "preferences" in (await (await client.get(f"/api/app/user_data?user_id={user_id}")).json())

        # ۵. آزمون فاکتور و قلم خرید مینی‌اپ
        shop_post = await client.post("/api/app/add_shopping_item", json={
            "group_id": t_grp_id,
            "user_id": user_id,
            "item_name": "سیب‌زمینی سرخ‌کرده",
            "unit_price": 45000,
            "quantity": 2
        })
        assert shop_post.status == 200
        shop_json = await shop_post.json()
        assert shop_json["success"] is True
        shop_it_id = shop_json["item_id"]
        
        # ویرایش قلم خرید از مینی‌اپ
        shop_edit = await client.post("/api/app/edit_shopping_item", json={
            "item_id": shop_it_id,
            "group_id": t_grp_id,
            "item_name": "سیب‌زمینی ویژه پنیردار",
            "quantity": 3,
            "unit_price": 60000
        })
        assert shop_edit.status == 200
        assert (await shop_edit.json())["success"] is True

        # تست اعتبارسنجی ورودی‌های نامعتبر در ویرایش
        bad_name = await client.post("/api/app/edit_shopping_item", json={
            "item_id": shop_it_id,
            "group_id": t_grp_id,
            "item_name": "   "
        })
        assert bad_name.status == 400

        bad_qty = await client.post("/api/app/edit_shopping_item", json={
            "item_id": shop_it_id,
            "group_id": t_grp_id,
            "quantity": 0
        })
        assert bad_qty.status == 400

        bad_price = await client.post("/api/app/edit_shopping_item", json={
            "item_id": shop_it_id,
            "group_id": t_grp_id,
            "unit_price": -500
        })
        assert bad_price.status == 400

        # حذف قلم خرید از مینی‌اپ
        shop_del = await client.post("/api/app/delete_shopping_item", json={
            "item_id": shop_it_id,
            "group_id": t_grp_id
        })
        assert shop_del.status == 200
        assert (await shop_del.json())["success"] is True

        # آزمون افزودن دسته‌ای اقلام خرید از مینی‌اپ
        bulk_post = await client.post("/api/app/add_shopping_items_bulk", json={
            "group_id": t_grp_id,
            "user_id": user_id,
            "text": "شیر ۲ تا\nنان سنگک\nپنیر صباح 45000 2"
        })
        assert bulk_post.status == 200
        bulk_json = await bulk_post.json()
        assert bulk_json["success"] is True
        assert bulk_json["count"] == 3

        # تست ورودی نامعتبر در افزودن دسته‌ای
        bulk_bad = await client.post("/api/app/add_shopping_items_bulk", json={
            "group_id": t_grp_id,
            "user_id": user_id,
            "text": "   "
        })
        assert bulk_bad.status == 400

        # آزمون علامت‌گذاری اقلام خرید به عنوان خریداری‌شده از مینی‌اپ
        mark_bought_res = await client.post("/api/app/mark_shopping_items_bought", json={
            "item_ids": bulk_json["item_ids"][:2],
            "group_id": t_grp_id,
            "buyer_id": user_id
        })
        assert mark_bought_res.status == 200
        mark_bought_json = await mark_bought_res.json()
        assert mark_bought_json["success"] is True
        assert mark_bought_json["count"] == 2

        # تست ارسال اطلاع‌رسانی خرید اقلام به اعضای گروه از مینی‌اپ
        notify_res = await client.post("/api/app/notify_shopping_purchase", json={
            "group_id": t_grp_id,
            "buyer_id": user_id,
            "total_amount": 120000,
            "items": [{"name": "شیر ۲ تا", "qty": 2}]
        })
        assert notify_res.status == 200
        notify_json = await notify_res.json()
        assert notify_json["success"] is True
        
        # ۶. آزمون ثبت کارت، انتخاب کارت اصلی و حذف کارت از مینی‌اپ
        card_post = await client.post("/api/app/add_card", json={
            "user_id": user_id,
            "card_number": "5022291012345678",
            "bank_name": "پاسارگاد"
        })
        assert card_post.status == 200
        card_1_res = await card_post.json()
        assert card_1_res["success"] is True

        card2_post = await client.post("/api/app/add_card", json={
            "user_id": user_id,
            "card_number": "6219861012345678",
            "bank_name": "سامان"
        })
        assert card2_post.status == 200
        card2_id = (await card2_post.json())["card_id"]

        def_res = await client.post("/api/app/set_default_card", json={
            "user_id": user_id,
            "card_id": card2_id
        })
        assert def_res.status == 200
        assert (await def_res.json())["success"] is True
        cards_after_def = (await (await client.get(f"/api/app/user_data?user_id={user_id}")).json())["cards"]
        assert any(c["id"] == card2_id and c["is_default"] == 1 for c in cards_after_def)

        del_card_res = await client.post("/api/app/delete_card", json={
            "user_id": user_id,
            "card_id": card2_id
        })
        assert del_card_res.status == 200
        assert (await del_card_res.json())["success"] is True
        del_card_missing = await client.post("/api/app/delete_card", json={
            "user_id": user_id,
            "card_id": card2_id
        })
        assert del_card_missing.status == 404

        # ۶.۵. آزمون تغییر نام نمایشی پروفایل از مینی‌اپ
        prof_bad = await client.post("/api/app/update_profile", json={
            "user_id": user_id,
            "calling_name": "1234"
        })
        assert prof_bad.status == 400

        prof_ok = await client.post("/api/app/update_profile", json={
            "user_id": user_id,
            "calling_name": "پوریا جدید"
        })
        assert prof_ok.status == 200
        assert (await prof_ok.json())["calling_name"] == "پوریا جدید"

        old_title = data_json["user"]["fun_title"]
        reroll_res = await client.post("/api/app/reroll_profile", json={"user_id": user_id})
        assert reroll_res.status == 200
        reroll_json = await reroll_res.json()
        assert reroll_json["success"] is True and reroll_json["fun_title"] != old_title
        assert reroll_json.get("fun_avatar_url", "").startswith("/static/avatars/")

        # ۷. آزمون ثبت غذای دلخواه در گردونه چی بخوریم
        food_post = await client.post("/api/app/add_food", json={
            "group_id": t_grp_id,
            "user_id": user_id,
            "name": "پاستا پنه آلفردو با فیله مرغ",
            "category": "cafe",
            "emoji": "🍝",
            "description": "پیشنهاد پاستای دورهمی"
        })
        assert food_post.status == 200
        food_json = await food_post.json()
        assert food_json["success"] is True
        f_id = food_json["food_id"]

        # حذف غذای دلخواه
        food_del = await client.post("/api/app/delete_food", json={
            "food_id": f_id
        })
        assert food_del.status == 200
        assert (await food_del.json())["success"] is True

        # ۸. آزمون تسویه مستقیم یک بدهی از مینی‌اپ
        settle_res = await client.post("/api/app/settle_debt", json={
            "group_id": t_grp_id,
            "debtor_id": user_id,
            "creditor_id": u2_id,
            "amount": 25000
        })
        assert settle_res.status == 200
        assert (await settle_res.json())["success"] is True

        # ۹. آزمون صفر کردن حساب جداگانه یک فرد مشخص در گروه
        settle_mem_res = await client.post("/api/app/settle_member", json={
            "group_id": t_grp_id,
            "user_id": user_id
        })
        assert settle_mem_res.status == 200
        assert (await settle_mem_res.json())["success"] is True

        # ۱۰. آزمون ارسال اعلام واریزی به طلبکار با دکمه‌های تایید
        notify_pay_res = await client.post("/api/app/notify_payment", json={
            "group_id": t_grp_id,
            "debtor_id": user_id,
            "creditor_id": u2_id,
            "amount": 30000
        })
        assert notify_pay_res.status == 200
        assert (await notify_pay_res.json())["success"] is True

        # ۱۱. آزمون صفر کردن کلی گروه از مینی‌اپ
        settle_grp_res = await client.post("/api/app/settle_group", json={
            "group_id": t_grp_id
        })
        assert settle_grp_res.status == 200
        assert (await settle_grp_res.json())["success"] is True
        
        print("✅ تمامی روت‌ها و متدهای API مینی‌اپ (شامل تسویه بدهی و صفر کردن حساب فرد) با موفقیت ۱۰۰٪ پاس شدند.")
    finally:
        await client.close()

    # پاکسازی فایل موقت تست
    if os.path.exists(test_db_file):
        os.remove(test_db_file)

    # -------------------------------------------------------------
    # سناریو ۱۰: آزمون جامع بکاپ و بازیابی ابری اقلام خرید و غذاها
    # -------------------------------------------------------------
    print("\n--- [بخش ۱۰] آزمون جامع بکاپ و بازیابی ابری اقلام لیست خرید و غذاهای سفارشی ---")
    import cloud_db_sync
    import json
    import base64

    sync_test_db = "test_sync_vault.db"
    sync_test_db_2 = "test_sync_vault_2.db"
    for f in [sync_test_db, sync_test_db_2]:
        if os.path.exists(f):
            try:
                os.remove(f)
            except Exception:
                pass

    old_db_path = db.DB_PATH
    old_sync_db_path = cloud_db_sync.DB_PATH
    old_gh_token = cloud_db_sync.GITHUB_TOKEN
    orig_req = cloud_db_sync._github_api_request

    try:
        cloud_db_sync.backup_to_cloud = orig_backup_fn
        cloud_db_sync.restore_from_cloud = orig_restore_fn
        db.restore_from_cloud = orig_restore_fn
        db.backup_to_cloud = orig_backup_fn
        cloud_db_sync.GITHUB_TOKEN = "ghp_mock_token_for_test_123456"
        cloud_storage = {}

        async def mock_github_api_request(endpoint, payload=None, method="GET"):
            if method == "GET":
                if "contents" in endpoint and cloud_storage.get("content"):
                    return cloud_storage
                return None
            elif method == "PUT":
                cloud_storage["content"] = payload["content"]
                cloud_storage["sha"] = "test_sha_123"
                return {"commit": {"sha": "new_sha_456"}}
            return None

        cloud_db_sync._github_api_request = mock_github_api_request

        db.DB_PATH = sync_test_db
        cloud_db_sync.DB_PATH = sync_test_db

        await db.init_db()
        await db.upsert_user(8888, "test_shopper", "خریدار تستی")
        sync_grp_id, _ = await db.create_group("گروه تست خرید", 8888)

        # درج اقلام لیست خرید
        item_id1 = await db.add_shopping_item(sync_grp_id, 8888, "پنیر خامه‌ای", 45000, 2)
        item_id2 = await db.add_shopping_item(sync_grp_id, 8888, "نان بربری", 10000, 3)
        await db.mark_shopping_items_bought([item_id1], 8888)

        # درج غذای سفارشی
        food_id1 = await db.add_custom_food(sync_grp_id, 8888, "میرزا قاسمی", "traditional", "🍆", "شمالی اصیل")

        # درج هزینه و کامنت روی آن برای بررسی بکاپ و بازیابی ابری
        sync_exp_id = await db.add_expense(sync_grp_id, 8888, "ناهار", 120000, {8888: 120000})
        await db.add_expense_comment(sync_exp_id, sync_grp_id, 8888, "تست همگام‌سازی کامنت")

        # اجرای پشتیبان‌گیری در کلاد
        backup_res = await cloud_db_sync.backup_to_cloud()
        assert backup_res is True, "Backup to cloud should succeed"
        assert "content" in cloud_storage, "Cloud storage should have content"

        # بررسی و رمزگشایی انولوپ ابری
        env = json.loads(base64.b64decode(cloud_storage["content"]).decode("utf-8"))
        fernet = cloud_db_sync._get_fernet()
        decrypted = json.loads(fernet.decrypt(env["data"].encode("ascii")).decode("utf-8"))

        assert "shopping_items" in decrypted, "Shopping items should be in cloud dump"
        assert len(decrypted["shopping_items"]) == 2, "Should have 2 shopping items in dump"
        assert "custom_foods" in decrypted, "Custom foods should be in cloud dump"
        assert len(decrypted["custom_foods"]) == 1, "Should have 1 custom food in dump"

        # شبیه‌سازی ریستارت کامل سرور با کانتینر جدید و دیتابیس خالی
        db.DB_PATH = sync_test_db_2
        cloud_db_sync.DB_PATH = sync_test_db_2

        # با اجرای init_db دیتابیس نو ساخته شده و خودکار restore_from_cloud فراخوانی می‌شود
        await db.init_db()

        # بررسی اینکه آیا اقلام لیست خرید با تمام فیلدها بازیابی شدند
        restored_items = await db.get_group_shopping_items(sync_grp_id, include_bought=True)
        assert len(restored_items) == 2, f"Expected 2 restored shopping items, got {len(restored_items)}"

        # بررسی قلم خریداری شده
        bought_items = await db.get_bought_shopping_items(sync_grp_id)
        assert len(bought_items) == 1
        assert bought_items[0]["item_name"] == "پنیر خامه‌ای"
        assert bought_items[0]["unit_price"] == 45000
        assert bought_items[0]["quantity"] == 2
        assert bought_items[0]["total_price"] == 90000
        assert bought_items[0]["buyer_id"] == 8888

        # بررسی قلم خریداری نشده
        unbought_items = await db.get_group_shopping_items(sync_grp_id, include_bought=False)
        assert len(unbought_items) == 1
        assert unbought_items[0]["item_name"] == "نان بربری"

        # بررسی غذای سفارشی بازیابی شده
        restored_foods = await db.get_custom_foods(sync_grp_id)
        assert len(restored_foods) == 1
        assert restored_foods[0]["name"] == "میرزا قاسمی"
        assert restored_foods[0]["category"] == "traditional"

        restored_comments = await db.get_expense_comments(sync_exp_id)
        assert len(restored_comments) == 1 and restored_comments[0]["comment_text"] == "تست همگام‌سازی کامنت"

        # تست همگام‌سازی خودکار از کلاد هنگام تغییر کامیت بکاپ
        cloud_db_sync._last_known_cloud_commit_sha = "old_sha_000"
        async def mock_commits_and_content(endpoint, payload=None, method="GET"):
            if endpoint.startswith("/commits"):
                return [{"sha": "new_sha_456"}]
            if "contents" in endpoint and cloud_storage.get("content"):
                return cloud_storage
            return None
        cloud_db_sync._github_api_request = mock_commits_and_content
        assert (await cloud_db_sync.sync_from_cloud_if_updated(min_interval_seconds=0)) is True
        assert (await cloud_db_sync.sync_from_cloud_if_updated(min_interval_seconds=0)) is False

        # تست قفل توزیع‌شده پیام صبحگاهی بین دو سرور
        assert (await cloud_db_sync.claim_daily_quote_slot("2026-12-05")) is True
        async def mock_lock_conflict(endpoint, payload=None, method="GET"):
            if method == "GET":
                return {"content": base64.b64encode(json.dumps({"date": "2026-12-05"}).encode()).decode(), "sha": "s1"}
            return {"_error_code": 409, "_error_msg": "conflict"}
        cloud_db_sync._github_api_request = mock_lock_conflict
        assert (await cloud_db_sync.claim_daily_quote_slot("2026-12-05")) is False
        assert (await cloud_db_sync.claim_daily_quote_slot("2026-12-06")) is False

        print("✅ آزمون جامع بکاپ و بازیابی ابری اقلام لیست خرید و غذاهای سفارشی با موفقیت ۱۰۰٪ پاس شد.")
    finally:
        cloud_db_sync._github_api_request = orig_req
        cloud_db_sync.GITHUB_TOKEN = old_gh_token
        db.DB_PATH = old_db_path
        cloud_db_sync.DB_PATH = old_sync_db_path
        for f in [sync_test_db, sync_test_db_2]:
            if os.path.exists(f):
                try:
                    os.remove(f)
                except Exception:
                    pass

    # -------------------------------------------------------------
    # سناریو ۱۱: آزمون ثبت متنی سریع، تسهیم ضریبی، تنظیمات کاربر و نام لاتین
    # -------------------------------------------------------------
    print("\n--- [بخش ۱۱] آزمون ثبت سریع متنی، تسهیم ضریبی، تنظیمات و نام‌های جدید ---")
    from helpers import parse_quick_expense_text, compute_weighted_shares
    from name_utils import is_valid_user_name
    from notifications import notify_expense_event, notify_expense_comment

    p1 = parse_quick_expense_text("شام ۳۵۰ هزار")
    assert p1 and p1["title"] == "شام" and p1["amount"] == 350000
    p2 = parse_quick_expense_text("بنزین 250k")
    assert p2 and p2["title"] == "بنزین" and p2["amount"] == 250000
    p3 = parse_quick_expense_text("4 تا نوشابه 35 هزار")
    assert p3 and p3["title"] == "نوشابه" and p3["amount"] == 140000
    p4 = parse_quick_expense_text("350 هزار پیتزا")
    assert p4 and p4["title"] == "پیتزا" and p4["amount"] == 350000
    assert parse_quick_expense_text("6037997512345678") is None
    assert parse_quick_expense_text("/start") is None
    assert parse_quick_expense_text("لغو") is None

    w_sh = compute_weighted_shares(100000, {1: 2, 2: 1})
    assert sum(w_sh.values()) == 100000 and w_sh[1] == 66667 and w_sh[2] == 33333

    assert is_valid_user_name("Poriya") is True
    assert is_valid_user_name("پوریا") is True
    assert is_valid_user_name("user") is False
    assert is_valid_user_name("ali123") is False

    old_db = db.DB_PATH
    ux_db = "test_ux_features.db"
    if os.path.exists(ux_db):
        os.remove(ux_db)
    db.DB_PATH = ux_db
    try:
        await db.init_db()
        await db.upsert_user(501, "alex_u", "Alex Mercer")
        await db.set_user_calling_name(501, "Alex")
        assert (await db.get_user_calling_name(501)) == "Alex"
        # بررسی حفظ نام دلخواه بعد از upsert مجدد
        await db.upsert_user(501, "alex_u", "Alex Mercer")
        assert (await db.get_user_calling_name(501)) == "Alex"

        await db.upsert_user(502, "sara_u", "سارا", "سارا")
        await db.set_user_preference(501, "daily_quote_enabled", False)
        quote_targets = await db.get_daily_quote_user_ids()
        assert 501 not in quote_targets and 502 in quote_targets

        ux_gid, _ = await db.create_group("تست فرندلی", 501)
        await db.add_group_member(ux_gid, 502)
        ux_exp_id = await db.add_expense(ux_gid, 501, "شام", 100000, {501: 50000, 502: 50000})

        class MockBot:
            def __init__(self):
                self.sent = []
            async def send_message(self, chat_id, text, **kwargs):
                self.sent.append((chat_id, text, kwargs.get("reply_markup")))

        mb = MockBot()
        cnt = await notify_expense_event("added", ux_gid, 501, "شام", 100000, 501, {501: 50000, 502: 50000}, bot=mb, expense_id=ux_exp_id)
        assert cnt == 1 and len(mb.sent) == 1 and mb.sent[0][0] == 502
        notif_cbs = [btn.callback_data for row in mb.sent[0][2].inline_keyboard for btn in row]
        assert f"exp:cmt:{ux_exp_id}:{ux_gid}" in notif_cbs

        # آزمون ثبت کامنت و ارسال نوتیفیکیشن کامنت به پرداخت‌کننده / اعضای درگیر
        cmt_text = "چرا نوشابه دو تا حساب شده؟"
        c_id = await db.add_expense_comment(ux_exp_id, ux_gid, 502, cmt_text)
        assert c_id is not None
        mb_cmt = MockBot()
        cnt_cmt = await notify_expense_comment(ux_exp_id, ux_gid, 502, cmt_text, bot=mb_cmt)
        assert cnt_cmt == 1 and len(mb_cmt.sent) == 1 and mb_cmt.sent[0][0] == 501
        assert cmt_text in mb_cmt.sent[0][1]
        cmt_cbs = [btn.callback_data for row in mb_cmt.sent[0][2].inline_keyboard for btn in row]
        assert f"exp:cmt:{ux_exp_id}:{ux_gid}" in cmt_cbs

        await db.set_user_preference(502, "notify_expenses", False)
        mb2 = MockBot()
        cnt2 = await notify_expense_event("added", ux_gid, 501, "شام ۲", 80000, 501, {501: 40000, 502: 40000}, bot=mb2, expense_id=ux_exp_id)
        assert cnt2 == 0 and len(mb2.sent) == 0

        await db.set_user_preference(501, "notify_expenses", False)
        mb_cmt2 = MockBot()
        assert (await notify_expense_comment(ux_exp_id, ux_gid, 502, "کامنت بی‌صدا", bot=mb_cmt2)) == 0

        bal = await db.get_user_overall_balance(501)
        assert bal["net_total"] == 50000 and bal["groups_count"] == 1
        print("✅ آزمون ثبت متنی سریع، تسهیم ضریبی، تنظیمات کاربر، نام دلخواه و اعلان زنده با موفقیت ۱۰۰٪ پاس شد.")
    finally:
        db.DB_PATH = old_db
        if os.path.exists(ux_db):
            try:
                os.remove(ux_db)
            except Exception:
                pass

    print("\n" + "=" * 60)
    print("🎉 تمامی تست‌های جامع در تمام سناریوهای مرزی با موفقیت ۱۰۰٪ پاس شدند!")
    print("=" * 60)

if __name__ == "__main__":
    asyncio.run(test_all_scenarios())
