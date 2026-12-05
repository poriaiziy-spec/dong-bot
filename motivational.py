import asyncio
import random
import logging
from datetime import datetime, timezone, timedelta
from aiogram import Bot
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
import database as db

logger = logging.getLogger(__name__)

# منطقه زمانی رسمی ایران (تهران: UTC+03:30)
TEHRAN_TZ = timezone(timedelta(hours=3, minutes=30))

# گلچین جملات انگیزشی، دلی، الهام‌بخش و حس خوب کافه‌ای
# (مشابه متن‌های روی لیوان‌های قهوه بیرون‌بر، تابلوهای گچی کافه، یادداشت‌های چسبیده به آینه یا دستمال‌های کافه)
CAFE_MOTIVATIONAL_QUOTES = [
    "قهوه‌ت رو بنوش، نفس عمیق بکش؛ قشنگ‌ترین اتفاق‌ها همیشه بی‌خبر میان ☕✨",
    "امروز به خودت یادآوری کن که چقدر راه اومدی و چقدر قوی‌تر شدی... روزت قشنگ رفیق 🌿",
    "جهان به لبخند امروز تو احتیاج داره؛ ازش دریغ نکن 🌸",
    "امروز قراره یکی از اون روزایی باشه که شبش بگی: چقدر بهم خوش گذشت! 🎈",
    "گاهی تنها چیزی که لازم داری، یه فنجون قهوه گرمه و یه باور محکم به خودت ☕",
    "خورشید طلوع کرده تا بهت بگه یه شانس دیگه برای درخشیدن داری ☀️",
    "آدم‌های قوی منتظر معجزه نمی‌مونن؛ خودشون دلیل لبخند امروزشون میشن 🪴",
    "امروز یه گل به خودت هدیه بده؛ تو لایق تمام قشنگی‌های این دنیایی 🌷",
    "به رویاهات اعتماد کن، اونا راه رو بلدن... صبحت پر از بو و طعم زندگی ☕✨",
    "امروز با خودت مهربون‌تر باش؛ تو تنها نسخه‌ای از خودت هستی که این جهان داره 🪞",
    "هر فنجون قهوه، شروع یه داستان تازه‌ست؛ امروز داستانت رو قشنگ بنویس 📖☕",
    "نگران مسیر نباش، وقتی با دل خوش و امید راه بیفتی، مقصد خودش میاد استقبالت 🍃",
    "شاید نتونی گذشته رو تغییر بدی، ولی می‌تونی امروز رو خوشمزه‌ترین روز هفته کنی 🍰☕",
    "نور همیشه از لابلای ترک‌ها میاد تو؛ به روزهای قشنگِ در راه ایمان داشته باش 🌤️",
    "امروز زندگی کن؛ دیروز که گذشت و فردا هم هنوز نیومده... همین لحظه رو جشن بگیر ☕✨",
    "تو زیباتر از اونی هستی که نگران قضاوت‌ها باشی؛ شونه‌هاتو بده بالا و پرقدرت برو جلو 💫",
    "یادت نره امروز یه نفر تو این شهر هست که لبخند تو حالش رو خوب می‌کنه ☕🌸",
    "مثل عطر قهوه اول صبح باش؛ گرم، آرامش‌بخش و موندگار ☕💛",
    "امروز هر چی که دلت رو سنگین کرده پشت در کافه جا بذار و با دل سبک برو جلو 🚪🍃",
    "به خودت بگو: امروز نوبت منه که بدرخشم! صبحت پرتقالی و روزت دلپذیر 🍊☕",
    "زندگی کوتاه‌تر از اونه که قهوه بد بنوشی یا با آدم‌های تلخ وقت بگذرونی؛ روزت شیرین! 🥐☕",
    "امروز اجازه بده چیزهای کوچیک خوشحالت کنن؛ یه نسیم خنک، یه آهنگ قشنگ، یه فنجون چای گرم ☕🍂",
    "به تیک‌تاک ساعت گوش کن؛ داره میگه همین الان وقت شروع کردنه! ⏰✨",
    "امروز اون لباسی رو بپوش که دوستش داری و اون لبخندی رو بزن که قایمش کردی 👔🌸",
    "دنیا با آدم‌هایی مثل تو قشنگ‌تره؛ مرسی که هستی و دنیارو جای بهتری می‌کنی 🌻☕",
    "گاهی فقط باید آروم باشی و بسپاری به جریان آب... همه چیز سر جاش قرار می‌گیره 🌊",
    "امروز پر از فرصت‌های کشف‌نشده‌ست؛ برو و پیداشون کن! 🧭☕",
    "یه فنجون آرامش، دو پیمانه امید، و یک قاشق چای‌خوری عشق... دستور پخت امروزت اینه ☕💖",
    "حتی ابری‌ترین روزها هم پشت ابرهاشون یه خورشید منتظر دارن؛ صبحت روشن 🌤️",
    "به دلت بگو آروم بگیره، قشنگیا تو راهن... روزت سرشار از حس خوب کافه‌ای ☕✨",
    "عجله نکن، زیباترین گل‌ها هم برای شکفتن به زمان نیاز دارن؛ صبحت پر از صبوری و امید 🌸",
    "امروز یه فنجون قهوه مهمونِ خودت باش و به چیزهایی فکر کن که قلبت رو گرم می‌کنن ☕🤎",
    "تو نقاش روز خودتی؛ قلم‌مو دست خودته، از رنگ‌های شاد استفاده کن 🎨",
    "شادی یه انتخابه، نه یه اتفاق؛ امروز شادی رو انتخاب کن رفیق 🎈",
    "هر روز یه فرصت طلاییه برای اینکه کسی باشی که دیروز آرزوشو داشتی ✨",
    "رویاهات تاریخ انقضا ندارن؛ نفس عمیق بکش و از نو شروع کن 🌿",
    "امروز به خودت بگو: من معجزه‌ی زندگی خودمم! و با قدرت قدم بردار 💫",
    "چیزهای خوب زمان می‌برن، به مسیرت ادامه بده و خسته نشو ☕🛤️",
    "هوای دلت رو بهاری نگه دار، حتی اگه بیرون پاییز و زمستون باشه 🌸🍂",
    "قهوه بهونه‌ست؛ اصل ماجرا اینه که امروز به خودت یادآوری کنی چقدر باارزشی ☕💛",
    "به اندازه آرزوهات تلاش کن و به اندازه دلت لبخند بزن؛ امروز مال توئه! 🌟",
    "امروز رو بدون حسرت دیروز و ترس از فردا شروع کن؛ همین فنجون رو بچش ☕",
    "تو قوی‌تر از تمام روزهای سختی هستی که پشت سر گذاشتی؛ صبحت پر از افتخار 🌿",
    "یه شروع تازه همیشه قشنگه؛ امروز رو مثل صفحه اول یه کتاب جذاب ورق بزن 📖✨",
    "گاهی معجزه یعنی همین که صبح بیدار شدی و می‌تونی دوباره تلاش کنی ☀️",
    "بذار امروز لبخندت مسری‌ترین چیز دنیا باشه! صبحت به‌کام 🌻",
    "هیچ آرزویی بزرگ‌تر از توانایی‌های تو نیست؛ باور داشته باش و قدم بردار 🚀",
    "امروز با تمام وجود زندگی کن؛ روزت پر از عطر قهوه و نون گرم و آرامش 🥐☕"
]

async def get_daily_quote_unique() -> tuple[int, str]:
    """
    انتخاب جمله کافه‌ای بدون تکرار نسبت به روزهای اخیر.
    تاریخچه جملات بررسی شده و اطمینان حاصل می‌شود که جملات متوالی کاملاً متمایز هستند.
    """
    total_quotes = len(CAFE_MOTIVATIONAL_QUOTES)
    recent_indices = set(await db.get_recent_quote_indices(limit=total_quotes - 5))
    available_indices = [i for i in range(total_quotes) if i not in recent_indices]
    
    if not available_indices:
        # اگر تقریباً تمام جملات یک دور کامل نمایش داده شدند، چرخه از نو مجاز می‌شود
        available_indices = list(range(total_quotes))
        
    chosen_idx = random.choice(available_indices)
    return chosen_idx, CAFE_MOTIVATIONAL_QUOTES[chosen_idx]

def quote_dismiss_keyboard() -> InlineKeyboardMarkup:
    """دکمه تایید خواندن و حذف پیام صبحگاهی یا خاموش کردن آن جهت احترام به انتخاب کاربر"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="☕ مرسی، خوندم ✨ (حذف پیام)", callback_data="quote:dismiss")],
        [InlineKeyboardButton(text="🔕 دیگه پیام صبحگاهی نفرست", callback_data="quote:mute")]
    ])

def format_cafe_quote_message(quote: str) -> str:
    return (
        "☕ <b>یادداشت صبحگاهی کافه دنگ</b> 🥐\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "☀️ <b>صبح بخیر رفیق!</b>\n\n"
        f"✨ <i>«{quote}»</i>\n\n"
        "امیدوارم فنجون امروزت پر از آرامش، لبخند و اتفاق‌های قشنگ و ناب باشه 🌸☕"
    )

async def broadcast_daily_quote(bot: Bot) -> int:
    """ارسال پیام صبحگاهی کافه‌ای به تمام کاربران فعال ربات بدون تکرار با دکمه حذف"""
    from aiogram.exceptions import TelegramForbiddenError, TelegramBadRequest, TelegramRetryAfter

    today_str = datetime.now(TEHRAN_TZ).strftime("%Y-%m-%d")
    if await db.has_sent_quote_today(today_str):
        logger.info(f"⏭️ پیام صبحگاهی امروز ({today_str}) قبلاً ارسال شده است؛ از ارسال مجدد جلوگیری شد.")
        return 0

    user_ids = await db.get_daily_quote_user_ids()
    if not user_ids:
        return 0

    from cloud_db_sync import claim_daily_quote_slot
    if not await claim_daily_quote_slot(today_str):
        return 0

    quote_idx, quote = await get_daily_quote_unique()
    text = format_cafe_quote_message(quote)
    markup = quote_dismiss_keyboard()
    sent_count = 0

    await db.log_sent_quote(quote_idx, today_str)

    for uid in user_ids:
        try:
            sent_msg = await bot.send_message(uid, text, parse_mode="HTML", reply_markup=markup)
            await db.record_chat_message(uid, sent_msg.message_id)
            sent_count += 1
            await asyncio.sleep(0.05)  # جلوگیری از محدودیت Flood تلگرام
        except TelegramForbiddenError:
            # کاربر ربات را بلاک کرده - از لیست ارسال حذف می‌شود
            logger.info(f"کاربر {uid} ربات را بلاک کرده، غیرفعال می‌شود.")
            await db.mark_user_inactive(uid)
        except TelegramRetryAfter as e:
            # Flood control - wait and retry
            logger.warning(f"Flood control: waiting {e.retry_after}s")
            await asyncio.sleep(e.retry_after + 1)
            try:
                sent_msg = await bot.send_message(uid, text, parse_mode="HTML", reply_markup=markup)
                await db.record_chat_message(uid, sent_msg.message_id)
                sent_count += 1
            except Exception:
                pass
        except TelegramBadRequest as e:
            logger.warning(f"Bad request for user {uid}: {e}")
        except Exception as e:
            logger.warning(f"خطا در ارسال پیام به {uid}: {e}")

    logger.info(f"💌 یادداشت کافه‌ای ۹ صبح (شماره {quote_idx}) برای {sent_count} کاربر با موفقیت ارسال شد.")
    return sent_count

async def start_daily_quote_scheduler(bot: Bot):
    """حلقه زمان‌بندی روزانه جهت ارسال خودکار پیام در ساعت ۹:۰۰ صبح به وقت تهران"""
    logger.info("⏰ سرویس زمان‌بندی یادداشت‌های کافه‌ای ساعت ۹ صبح فعال شد.")
    while True:
        try:
            now = datetime.now(TEHRAN_TZ)
            target = now.replace(hour=9, minute=0, second=0, microsecond=0)
            if now >= target:
                target += timedelta(days=1)

            sleep_seconds = (target - now).total_seconds()
            logger.info(f"⏳ یادداشت کافه‌ای بعدی در ساعت ۰۹:۰۰ صبح ({sleep_seconds / 3600:.2f} ساعت دیگر) ارسال خواهد شد.")
            await asyncio.sleep(sleep_seconds)

            # ارسال پیام ساعت ۹ صبح
            await broadcast_daily_quote(bot)

            # ۶۰ ثانیه خواب جهت عبور از دقیقه ۰۰
            await asyncio.sleep(60)
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.error(f"خطا در زمان‌بندی یادداشت کافه‌ای: {e}")
            await asyncio.sleep(60)
