import asyncio
import logging
import os
import sys

# تنظیم خروجی کنسول روی UTF-8 در ویندوز
if sys.platform.startswith("win"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

import aiohttp
from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode
from aiogram.types import BotCommand, BotCommandScopeDefault, BotCommandScopeChat

from config import BOT_TOKEN, PROXY_URL, ADMIN_IDS
from database import init_db
from handlers import setup_routers
from motivational import start_daily_quote_scheduler
from cloud_db_sync import start_periodic_cloud_backup, backup_to_cloud
from webapp import setup_webapp_routes

# تنظیم لاگ‌ها
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

_STATUS_HTML = """<!DOCTYPE html>
<html dir="rtl" lang="fa">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>کافه دنگ ☕ | وضعیت آنلاین</title>
    <style>
        body { font-family: system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif; background: #0f172a; color: #f8fafc; display: flex; align-items: center; justify-content: center; min-height: 100vh; margin: 0; padding: 1rem; box-sizing: border-box; }
        .card { background: #1e293b; padding: 2.5rem 2rem; border-radius: 1.25rem; box-shadow: 0 20px 35px rgba(0,0,0,0.4); text-align: center; border: 1px solid #334155; max-width: 460px; width: 100%; }
        .badge { display: inline-flex; align-items: center; gap: 0.5rem; background: rgba(16, 185, 129, 0.15); color: #10b981; border: 1px solid #10b981; padding: 0.4rem 1.2rem; border-radius: 9999px; font-weight: bold; margin-bottom: 1.2rem; font-size: 0.95rem; }
        .dot { width: 10px; height: 10px; background: #10b981; border-radius: 50%; box-shadow: 0 0 8px #10b981; }
        h1 { margin: 0 0 0.75rem; font-size: 1.75rem; color: #f1f5f9; }
        p { color: #94a3b8; font-size: 0.95rem; line-height: 1.7; margin: 0.6rem 0; }
        .feature-box { background: #0f172a; border-radius: 0.75rem; padding: 1rem; margin: 1.5rem 0 0.5rem; text-align: right; border: 1px solid #334155; font-size: 0.9rem; }
        .feature-item { margin: 0.4rem 0; color: #cbd5e1; }
        .info { margin-top: 1.5rem; padding-top: 1rem; border-top: 1px solid #334155; font-size: 0.8rem; color: #64748b; }
    </style>
</head>
<body>
    <div class="card">
        <div class="badge"><span class="dot"></span> ۲۴/۷ آنلاین و فعال</div>
        <h1>ربات کافه دنگ ☕</h1>
        <p>سرور ابری فعال است و ربات تلگرام به صورت زنده و بلادرنگ در حال پردازش پیام‌ها و دنگ‌ها می‌باشد.</p>
        <div class="feature-box">
            <div class="feature-item">🔒 رمزنگاری نظامی AES-256 داده‌ها</div>
            <div class="feature-item">💓 مکانیزم زنده نگه‌داشتن مداوم (Keep-Alive)</div>
            <div class="feature-item">☁️ پشتیبان‌گیری خودکار در دیتابیس ابری</div>
        </div>
        <div class="info">Render Cloud Web Service • Anti-Sleep Guard Active</div>
    </div>
</body>
</html>"""

async def start_health_check_server():
    """راه‌اندازی سرور وب سبک برای سازگاری با هاست‌های ابری رایگان مانند Render و HuggingFace"""
    port = int(os.getenv("PORT", "8080"))
    app = web.Application()
    async def status_api_handler(req):
        try:
            import aiosqlite
            from config import DB_PATH
            from cloud_db_sync import _last_backup_status, GITHUB_TOKEN
            counts = {}
            async with aiosqlite.connect(DB_PATH) as db:
                for t in ["users", "groups", "group_members", "expenses", "user_cards"]:
                    async with db.execute(f"SELECT COUNT(*) FROM {t}") as cur:
                        counts[t] = (await cur.fetchone())[0]
            tok_preview = f"{GITHUB_TOKEN[:4]}...{GITHUB_TOKEN[-4:]}" if GITHUB_TOKEN else None
            return web.json_response({"status": "online", "database": counts, "last_cloud_backup": _last_backup_status, "token_preview": tok_preview})
        except Exception as e:
            return web.json_response({"status": "error", "error": str(e)}, status=500)

    async def restore_api_handler(req):
        try:
            import traceback
            import aiosqlite
            from config import DB_PATH
            from cloud_db_sync import restore_from_cloud, _github_api_request, BACKUP_FILE_PATH, BACKUP_BRANCH, GITHUB_TOKEN, _get_fernet
            res_debug = {}
            res_debug["has_github_token"] = bool(GITHUB_TOKEN)
            res_debug["token_len"] = len(GITHUB_TOKEN) if GITHUB_TOKEN else 0
            
            raw_gh = await _github_api_request(f"/contents/{BACKUP_FILE_PATH}?ref={BACKUP_BRANCH}")
            res_debug["github_response_type"] = type(raw_gh).__name__
            if isinstance(raw_gh, dict):
                res_debug["has_content"] = "content" in raw_gh
                res_debug["error_code"] = raw_gh.get("_error_code")
                res_debug["error_msg"] = raw_gh.get("_error_msg")
            
            await restore_from_cloud()
            
            counts = {}
            async with aiosqlite.connect(DB_PATH) as db:
                for t in ["users", "groups", "group_members", "expenses", "user_cards"]:
                    async with db.execute(f"SELECT COUNT(*) FROM {t}") as cur:
                        counts[t] = (await cur.fetchone())[0]
            res_debug["database_counts_after"] = counts
            return web.json_response({"success": True, "debug": res_debug})
        except Exception as e:
            import traceback
            return web.json_response({"success": False, "error": str(e), "trace": traceback.format_exc()}, status=500)

    app.router.add_get("/", lambda req: web.Response(text=_STATUS_HTML, content_type="text/html", charset="utf-8"))
    app.router.add_get("/health", lambda req: web.Response(text="OK"))
    app.router.add_get("/api/status", status_api_handler)
    app.router.add_get("/api/restore", restore_api_handler)
    # اتصال مسیرها و API های مینی‌اپ تلگرام
    setup_webapp_routes(app)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    logger.info(f"🌐 سرور پایش وضعیت (Health Check) روی پورت {port} فعال شد.")
    return runner, app

async def start_keep_alive_task():
    """
    پایش هوشمند و بهینه زنده نگه‌داشتن سرور رندر:
    - در ساعات روز (۰۸:۰۰ تا ۰۱:۳۰): پینگ منظم هر ۸ دقیقه برای بیداری کامل و پاسخگویی آنی مینی‌اپ
    - در ساعات شبانه (۰۱:۳۰ تا ۰۸:۰۰): در صورت فعال بودن حالت اکو، پینگ متوقف می‌شود تا رندر بخوابد و ساعات هاست رایگان ذخیره شود!
    """
    from server_monitor import is_eco_mode_enabled, is_night_sleep_hours, get_iran_time
    service_url = os.getenv("RENDER_EXTERNAL_URL") or os.getenv("WEB_APP_URL") or "https://dong-bot-1.onrender.com"
    health_url = f"{service_url.rstrip('/')}/health"
    
    # تاخیر اولیه ۲۰ ثانیه‌ای برای اطمینان از استارت کامل سرور وب
    await asyncio.sleep(20)
    logger.info(f"🔄 تسک زنده نگه‌داشتن بهینه سرور فعال شد (هدف: {health_url})")
    
    while True:
        try:
            eco_on = await is_eco_mode_enabled()
            in_night = is_night_sleep_hours()
            
            if eco_on and in_night:
                iran_now = get_iran_time().strftime("%H:%M")
                logger.info(f"🌙 حالت خواب شبانه فعال است ({iran_now}). پینگ متوقف شده تا سهمیه هاست رایگان رندر ذخیره گردد.")
                # در ساعات شب هر ۱۰ دقیقه بررسی می‌کنیم تا به محض فرارسیدن ساعت ۸ پینگ‌ها از سر گرفته شوند
                await asyncio.sleep(600)
                continue

            async with aiohttp.ClientSession() as session:
                async with session.get(health_url, timeout=aiohttp.ClientTimeout(total=25)) as resp:
                    if resp.status == 200:
                        logger.debug("💓 پینگ زنده نگه‌داشتن سرور با موفقیت انجام شد.")
        except Exception as e:
            logger.debug(f"Keep-alive ping notice: {e}")
        
        # پینگ بهینه هر ۸ دقیقه (۴۸۰ ثانیه) - کاملاً کافی برای جلوگیری از خوابیدن رندر در ساعات بیداری
        await asyncio.sleep(480)

async def set_bot_commands(bot: Bot):
    """تنظیم منوی دستورات ربات: تفکیک دستورات کاربردی کاربران از دستورات مدیریتی ادمین"""
    user_commands = [
        BotCommand(command="start", description="🏠 منوی اصلی و وضعیت حساب"),
        BotCommand(command="add", description="⚡ ثبت سریع هزینه"),
        BotCommand(command="balance", description="💰 تراز طلب و بدهی‌های من"),
        BotCommand(command="app", description="📱 باز کردن مینی‌اپ کافه دنگ"),
        BotCommand(command="groups", description="👥 گروه‌های من"),
        BotCommand(command="newgroup", description="➕ ساخت گروه دنگ جدید"),
        BotCommand(command="settings", description="⚙️ تنظیمات پیام صبحگاهی و اعلان‌ها"),
        BotCommand(command="myname", description="👤 تغییر نام من در ربات"),
        BotCommand(command="cancel", description="❌ لغو عملیات جاری"),
        BotCommand(command="help", description="💡 راهنمای کار با ربات"),
    ]
    await bot.set_my_commands(user_commands, scope=BotCommandScopeDefault())

    admin_commands = user_commands + [
        BotCommand(command="server", description="📊 وضعیت سرور و ساعات رایگان (ادمین)"),
        BotCommand(command="reset_all_data", description="🧹 ریست دیتابیس (ادمین)"),
    ]
    for admin_id in ADMIN_IDS:
        try:
            await bot.set_my_commands(admin_commands, scope=BotCommandScopeChat(chat_id=admin_id))
        except Exception as e:
            logger.debug(f"Admin command scope skip for {admin_id}: {e}")


def is_duplicate_cloud_instance() -> bool:
    """در صورت تنظیم متغیر محیطی PRIMARY_HOST یا FORCE_STANDBY، سرور غیرمتناظر را در حالت سکوت نگه می‌دارد"""
    if os.getenv("FORCE_STANDBY", "").strip() == "1":
        return True
    primary_host = os.getenv("PRIMARY_HOST", "").strip().lower()
    if primary_host:
        current_url = (os.getenv("RENDER_EXTERNAL_URL") or os.getenv("SPACE_HOST") or os.getenv("WEB_APP_URL") or "").strip().lower()
        if current_url and primary_host not in current_url:
            return True
    return False


async def main():
    if not BOT_TOKEN or BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
        logger.error(
            "❌ توکن ربات تنظیم نشده است! لطفاً فایل .env را باز کرده و مقدار BOT_TOKEN را وارد کنید."
        )
        sys.exit(1)

    # مقداردهی اولیه دیتابیس SQLite
    await init_db()
    logger.info("✅ دیتابیس با موفقیت آماده‌سازی شد.")

    # سرور سبک وب برای زنده نگه داشتن در هاست‌های ابری
    web_runner, web_app = await start_health_check_server()

    if is_duplicate_cloud_instance():
        logger.warning(
            f"💤 این سرور به‌عنوان نمونه تکراری شناسایی شد "
            f"(RENDER_EXTERNAL_URL={os.getenv('RENDER_EXTERNAL_URL')}, SPACE_ID={os.getenv('SPACE_ID')}). "
            "پولینگ ربات، بکاپ خودکار و پیام صبحگاهی روی این سرور غیرفعال شد تا فقط dong-bot-1 فعال باشد."
        )
        try:
            await asyncio.Event().wait()
        finally:
            await web_runner.cleanup()
        return

    # پشتیبانی از پروکسی در صورت نیاز
    session = None
    if PROXY_URL:
        logger.info(f"🌐 استفاده از پروکسی: {PROXY_URL}")
        session = AiohttpSession(proxy=PROXY_URL)

    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
        session=session
    )
    
    dp = Dispatcher()

    # مدیریت خطاهای پیش‌بینی‌نشده جهت جلوگیری از توقف ربات
    @dp.error()
    async def global_error_handler(event):
        logger.error(f"خطای مدیریت‌نشده: {event.exception}", exc_info=True)
        try:
            if hasattr(event, "update") and event.update:
                if event.update.callback_query:
                    await event.update.callback_query.answer("⚠️ خطایی رخ داد. لطفاً مجدداً تلاش کنید.", show_alert=True)
                elif event.update.message:
                    await event.update.message.answer("⚠️ متأسفانه در پردازش این دستور خطایی رخ داد. لطفاً با /start مجدداً امتحان کنید.")
        except Exception:
            pass

    # اتصال روت‌ها و هندلرهای ربات
    main_router = setup_routers()
    dp.include_router(main_router)

    # تنظیم دکمه‌های منو و نام و مشخصات ربات
    try:
        me = await bot.me()
        if me and me.username:
            web_app["bot_username"] = me.username
        await set_bot_commands(bot)
        await bot.set_my_name(name="کافه دنگ ☕")
        await bot.set_my_description(description="☕ به کافه دنگ خوش اومدی!\nهمراه سریع و دقیق شما برای ثبت دنگ‌ها، تسهیم هوشمند هزینه‌ها، یادآوری و تسویه حساب دورهمی‌ها.")
        await bot.set_my_short_description(short_description="کافه دنگ ☕ | مدیریت سریع دنگ و دورهمی‌ها")
        # تنظیم دکمه منوی چت برای باز کردن مستقیم مینی‌اپ
        from aiogram.types import MenuButtonWebApp, WebAppInfo
        from config import WEB_APP_URL
        await bot.set_chat_menu_button(
            menu_button=MenuButtonWebApp(
                text="📱 کافه دنگ",
                web_app=WebAppInfo(url=f"{WEB_APP_URL}/app")
            )
        )
    except Exception as e:
        logger.warning(f"عدم امکان تنظیم دستورات یا منوی وب‌اپ: {e}")

    logger.info("🚀 ربات کافه دنگ آماده به کار است و شروع به کار کرد...")
    
    # راه‌اندازی تسک پس‌زمینه ارسال جملات انگیزشی روزانه ساعت ۹ صبح
    scheduler_task = asyncio.create_task(start_daily_quote_scheduler(bot))
    # راه‌اندازی تسک بکاپ‌گیری دوره‌ای هر ۵ دقیقه در پس‌زمینه
    periodic_sync_task = asyncio.create_task(start_periodic_cloud_backup(300))
    # راه‌اندازی تسک زنده نگه‌داشتن سرور رندر هر ۴ دقیقه (Keep-Alive ضد خوابیدن سرور)
    keep_alive_task = asyncio.create_task(start_keep_alive_task())
    # راه‌اندازی تسک هوشمند پایش سلامت سرور و هشدار سهمیه ساعات رایگان رندر
    from server_monitor import start_server_monitor_task
    server_monitor_task = asyncio.create_task(start_server_monitor_task(bot))

    try:
        # عدم حذف پیام‌های دریافتی تا پیام‌های ارسالی کاربر هنگام خواب موقت پردازش شوند
        await bot.delete_webhook(drop_pending_updates=False)
        await dp.start_polling(bot)
    finally:
        logger.info("💾 در حال ذخیره نسخه پشتیبان نهایی دیتابیس در فضای ابری قبل از خاموش شدن...")
        try:
            await backup_to_cloud()
        except Exception as e:
            logger.error(f"خطا در بکاپ نهایی: {e}")
        server_monitor_task.cancel()
        keep_alive_task.cancel()
        periodic_sync_task.cancel()
        scheduler_task.cancel()
        await web_runner.cleanup()
        await bot.session.close()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("ربات متوقف شد.")
