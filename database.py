import aiosqlite
import secrets
from config import DB_PATH
from random_names import get_random_member_nickname, get_random_fun_profile
from cloud_db_sync import restore_from_cloud, schedule_cloud_backup, backup_to_cloud
from name_utils import guess_meaningful_name, is_clean_persian_name, is_valid_user_name

async def init_db():
    """ایجاد جداول دیتابیس در صورت عدم وجود"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("PRAGMA journal_mode = WAL;")
        await db.execute("PRAGMA busy_timeout = 5000;")
        await db.execute("PRAGMA synchronous = NORMAL;")
        await db.execute("PRAGMA foreign_keys = ON;")
        
        # جدول کاربران
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                username TEXT,
                full_name TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # جدول گروه‌ها
        await db.execute("""
            CREATE TABLE IF NOT EXISTS groups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                invite_code TEXT UNIQUE NOT NULL,
                title TEXT NOT NULL,
                created_by INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (created_by) REFERENCES users (id)
            )
        """)

        # اعضای گروه
        await db.execute("""
            CREATE TABLE IF NOT EXISTS group_members (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                group_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                nickname TEXT,
                joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE (group_id, user_id),
                FOREIGN KEY (group_id) REFERENCES groups (id) ON DELETE CASCADE,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            )
        """)

        # مایگریشن برای دیتابیس‌های موجود
        for col_sql in [
            "ALTER TABLE group_members ADD COLUMN nickname TEXT;",
            "ALTER TABLE users ADD COLUMN card_number TEXT;",
            "ALTER TABLE users ADD COLUMN bank_name TEXT;",
            "ALTER TABLE groups ADD COLUMN tone TEXT DEFAULT 'friendly';",
            "ALTER TABLE users ADD COLUMN is_active INTEGER DEFAULT 1;",
            "ALTER TABLE users ADD COLUMN calling_name TEXT;",
            "ALTER TABLE users ADD COLUMN daily_quote_enabled INTEGER DEFAULT 1;",
            "ALTER TABLE users ADD COLUMN notify_expenses INTEGER DEFAULT 1;",
            "ALTER TABLE users ADD COLUMN calling_name_custom INTEGER DEFAULT 0;",
            "ALTER TABLE users ADD COLUMN fun_avatar TEXT;",
            "ALTER TABLE users ADD COLUMN fun_title TEXT;",
            "ALTER TABLE expenses ADD COLUMN is_settlement INTEGER DEFAULT 0;"
        ]:
            try:
                await db.execute(col_sql)
            except Exception:
                pass

        # جدول هزینه‌ها
        await db.execute("""
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                group_id INTEGER NOT NULL,
                payer_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                amount INTEGER NOT NULL,
                settled INTEGER DEFAULT 0,
                is_settlement INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (group_id) REFERENCES groups (id) ON DELETE CASCADE,
                FOREIGN KEY (payer_id) REFERENCES users (id) ON DELETE CASCADE
            )
        """)

        # جدول سهم هر فرد در هر هزینه
        await db.execute("""
            CREATE TABLE IF NOT EXISTS expense_shares (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                expense_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                share_amount INTEGER NOT NULL,
                FOREIGN KEY (expense_id) REFERENCES expenses (id) ON DELETE CASCADE,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            )
        """)

        # جدول ثبت جملات ارسالی جهت عدم تکرار
        await db.execute("""
            CREATE TABLE IF NOT EXISTS daily_quotes_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                quote_index INTEGER NOT NULL,
                sent_date TEXT NOT NULL
            )
        """)

        # جدول کارت‌های بانکی اعضا (پشتیبانی از چندین شماره کارت برای هر فرد)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS user_cards (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                card_number TEXT NOT NULL,
                bank_name TEXT NOT NULL,
                card_title TEXT,
                is_default INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, card_number),
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            )
        """)

        # انتقال خودکار شماره‌کارت‌های تکی قبلی به جدول جدید
        try:
            await db.execute("""
                INSERT OR IGNORE INTO user_cards (user_id, card_number, bank_name, is_default)
                SELECT id, card_number, bank_name, 1
                FROM users
                WHERE card_number IS NOT NULL AND card_number != '';
            """)
        except Exception:
            pass

        # جدول نگهداری شناسه‌های پیام‌های چت جهت پاکسازی مکالمات قبلی
        await db.execute("""
            CREATE TABLE IF NOT EXISTS chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                message_id INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.execute("CREATE INDEX IF NOT EXISTS idx_chat_messages_user ON chat_messages(user_id);")

        # جدول اقلام لیست خرید و فاکتور ساز
        await db.execute("""
            CREATE TABLE IF NOT EXISTS shopping_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                group_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                item_name TEXT NOT NULL,
                unit_price INTEGER NOT NULL DEFAULT 0,
                quantity REAL NOT NULL DEFAULT 1,
                total_price INTEGER NOT NULL DEFAULT 0,
                is_bought INTEGER DEFAULT 0,
                buyer_id INTEGER DEFAULT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (group_id) REFERENCES groups (id) ON DELETE CASCADE,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            )
        """)
        await db.execute("CREATE INDEX IF NOT EXISTS idx_shopping_items_group ON shopping_items(group_id);")

        try:
            await db.execute("ALTER TABLE shopping_items ADD COLUMN is_bought INTEGER DEFAULT 0;")
        except Exception:
            pass
        try:
            await db.execute("ALTER TABLE shopping_items ADD COLUMN buyer_id INTEGER DEFAULT NULL;")
        except Exception:
            pass

        # جدول غذاهای اختصاصی گردونه چی بخوریم
        await db.execute("""
            CREATE TABLE IF NOT EXISTS custom_foods (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                group_id INTEGER,
                user_id INTEGER,
                name TEXT NOT NULL,
                category TEXT DEFAULT 'all',
                emoji TEXT DEFAULT '🍽️',
                description TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (group_id) REFERENCES groups (id) ON DELETE CASCADE,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            )
        """)
        await db.execute("CREATE INDEX IF NOT EXISTS idx_custom_foods_group ON custom_foods(group_id);")

        # جدول کامنت‌ها و نظرات اعضا روی هزینه‌ها
        await db.execute("""
            CREATE TABLE IF NOT EXISTS expense_comments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                expense_id INTEGER NOT NULL,
                group_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                comment_text TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (expense_id) REFERENCES expenses (id) ON DELETE CASCADE,
                FOREIGN KEY (group_id) REFERENCES groups (id) ON DELETE CASCADE,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            )
        """)
        await db.execute("CREATE INDEX IF NOT EXISTS idx_expense_comments_exp ON expense_comments(expense_id);")

        # جدول پایش زمان فعالیت سرور و مصرف ساعات هاست
        await db.execute("""
            CREATE TABLE IF NOT EXISTS server_monitor_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                month_key TEXT NOT NULL UNIQUE,
                active_seconds INTEGER DEFAULT 0,
                last_warning_level INTEGER DEFAULT 0,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # جدول تنظیمات سیستم و حالت‌های بهینه‌سازی
        await db.execute("""
            CREATE TABLE IF NOT EXISTS bot_settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        """)

        await db.commit()
    
    # بازیابی خودکار داده‌ها در سرورهای ابری
    await restore_from_cloud()
    
    # اصلاح و یکپارچه‌سازی خودکار نام تمامی کاربران قدیمی و جدید
    await fix_all_user_names()
    await ensure_all_fun_profiles()


async def ensure_all_fun_profiles():
    """تخصیص پروفایل فان و آواتار رندوم برای کاربرانی که هنوز پروفایل فان ندارند"""
    try:
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute(
                "SELECT id FROM users WHERE fun_avatar IS NULL OR fun_avatar = '' OR fun_title IS NULL OR fun_title = ''"
            ) as cursor:
                rows = await cursor.fetchall()
            if rows:
                for (uid,) in rows:
                    av, ttl = get_random_fun_profile()
                    await db.execute(
                        "UPDATE users SET fun_avatar = COALESCE(NULLIF(fun_avatar, ''), ?), fun_title = COALESCE(NULLIF(fun_title, ''), ?) WHERE id = ?",
                        (av, ttl, uid),
                    )
                await db.commit()
                schedule_cloud_backup()
    except Exception as e:
        print(f"ensure_all_fun_profiles warning: {e}")


async def fix_all_user_names():
    """
    بررسی و اصلاح یکپارچه نام تمام کاربران (قدیمی و جدید) در دیتابیس.
    اگر نام کاربری لاتین، ناقص یا غیرفارسی باشد، به معادل فارسی معنادار تبدیل می‌شود.
    """
    try:
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT id, username, full_name, calling_name FROM users") as cursor:
                rows = await cursor.fetchall()
                
            updated = False
            for r in rows:
                uid, un, fn, cn = r[0], r[1], r[2], r[3]
                if not is_clean_persian_name(cn):
                    guessed = (
                        guess_meaningful_name(cn) or 
                        guess_meaningful_name(fn, None, un)
                    )
                    if guessed and is_clean_persian_name(guessed):
                        await db.execute("UPDATE users SET calling_name = ? WHERE id = ?", (guessed, uid))
                        await db.execute("""
                            UPDATE group_members 
                            SET nickname = ? 
                            WHERE user_id = ? AND (nickname = ? OR nickname = ? OR nickname IS NULL)
                        """, (guessed, uid, fn, cn))
                        updated = True
                        
            if updated:
                await db.commit()
                schedule_cloud_backup()
    except Exception as e:
        print(f"fix_all_user_names warning: {e}")


async def get_user_calling_name(user_id: int) -> str | None:
    """دریافت نام صدا زدن معنادار و تمیز کاربر با اصلاح خودکار نام‌های قدیمی"""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT calling_name, full_name, username, calling_name_custom FROM users WHERE id = ?", (user_id,)) as cursor:
            row = await cursor.fetchone()
            if not row:
                return None
            
            cn, fn, un, is_custom = row[0], row[1], row[2], bool(row[3])
            if is_clean_persian_name(cn) or (is_custom and is_valid_user_name(cn)):
                return cn
                
            # در صورتی که نام لاتین (مثل poriA Eazi) یا خالی باشد، تلاش برای حدس فارسی
            guessed = (
                guess_meaningful_name(cn) or 
                guess_meaningful_name(fn, None, un)
            )
            if guessed and is_clean_persian_name(guessed):
                await db.execute("UPDATE users SET calling_name = ? WHERE id = ?", (guessed, user_id))
                await db.execute("""
                    UPDATE group_members 
                    SET nickname = ? 
                    WHERE user_id = ? AND (nickname = ? OR nickname = ? OR nickname IS NULL)
                """, (guessed, user_id, fn, cn))
                await db.commit()
                schedule_cloud_backup()
                return guessed
            return None


async def set_user_calling_name(user_id: int, name: str):
    """تنظیم و ذخیره نام صدا زدن کاربر و به‌روزرسانی در تمام گروه‌ها"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO users (id, full_name, calling_name, calling_name_custom, is_active)
            VALUES (?, ?, ?, 1, 1)
            ON CONFLICT(id) DO UPDATE SET
                calling_name = excluded.calling_name,
                calling_name_custom = 1,
                is_active = 1
        """, (user_id, name, name))
        await db.execute("UPDATE group_members SET nickname = ? WHERE user_id = ?", (name, user_id))
        await db.commit()
        schedule_cloud_backup()


async def upsert_user(user_id: int, username: str | None, full_name: str, calling_name: str | None = None):
    """ثبت یا به‌روزرسانی اطلاعات کاربر به همراه نام معنادار"""
    if not calling_name or not is_clean_persian_name(calling_name):
        guessed = guess_meaningful_name(full_name, None, username)
        if guessed and is_clean_persian_name(guessed):
            calling_name = guessed
        else:
            calling_name = None

    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT calling_name, calling_name_custom FROM users WHERE id = ?", (user_id,)) as cursor:
            existing = await cursor.fetchone()
            
        existing_cn = existing[0] if existing else None
        existing_custom = bool(existing[1]) if existing else False
        final_cn = calling_name
        if existing_cn and (is_clean_persian_name(existing_cn) or (existing_custom and is_valid_user_name(existing_cn))):
            final_cn = existing_cn
        elif not final_cn and existing_cn:
            guessed_old = guess_meaningful_name(existing_cn)
            if guessed_old and is_clean_persian_name(guessed_old):
                final_cn = guessed_old

        av, ttl = get_random_fun_profile()
        await db.execute("""
            INSERT INTO users (id, username, full_name, calling_name, fun_avatar, fun_title, is_active)
            VALUES (?, ?, ?, ?, ?, ?, 1)
            ON CONFLICT(id) DO UPDATE SET
                username = excluded.username,
                full_name = excluded.full_name,
                calling_name = COALESCE(?, users.calling_name),
                fun_avatar = COALESCE(NULLIF(users.fun_avatar, ''), excluded.fun_avatar),
                fun_title = COALESCE(NULLIF(users.fun_title, ''), excluded.fun_title),
                is_active = 1
        """, (user_id, username, full_name, final_cn, av, ttl, final_cn))
        await db.commit()
        schedule_cloud_backup()


async def get_user_fun_profile(user_id: int) -> dict:
    """دریافت آواتار و لقب فان کاربر (در صورت نبودن، به‌صورت خودکار یکی ساخته می‌شود)"""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT fun_avatar, fun_title FROM users WHERE id = ?", (user_id,)) as cursor:
            row = await cursor.fetchone()
        if row and row[0] and row[1]:
            return {"fun_avatar": row[0], "fun_title": row[1]}
        av, ttl = get_random_fun_profile()
        if row:
            await db.execute(
                "UPDATE users SET fun_avatar = COALESCE(NULLIF(fun_avatar, ''), ?), fun_title = COALESCE(NULLIF(fun_title, ''), ?) WHERE id = ?",
                (av, ttl, user_id),
            )
            await db.commit()
            schedule_cloud_backup()
        return {"fun_avatar": av, "fun_title": ttl}


async def reroll_user_fun_profile(user_id: int) -> dict:
    """تولید پروفایل فان و آواتار رندوم جدید برای کاربر"""
    await ensure_user_exists(user_id)
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT fun_title FROM users WHERE id = ?", (user_id,)) as cursor:
            row = await cursor.fetchone()
        cur_title = row[0] if row else None
        av, ttl = get_random_fun_profile(exclude_title=cur_title)
        await db.execute("UPDATE users SET fun_avatar = ?, fun_title = ? WHERE id = ?", (av, ttl, user_id))
        await db.commit()
        schedule_cloud_backup()
        return {"fun_avatar": av, "fun_title": ttl}


async def create_group(title: str, created_by: int) -> tuple[int, str]:
    """ساخت گروه دنگ جدید و عضویت سازنده در آن همراه با نام معنادار"""
    invite_code = secrets.token_hex(4)  # کد ۸ کاراکتری یکتا
    creator_nick = await get_user_calling_name(created_by) or "رئیس"
    
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("""
            INSERT INTO groups (invite_code, title, created_by)
            VALUES (?, ?, ?)
        """, (invite_code, title, created_by))
        group_id = cursor.lastrowid

        # افزودن خود سازنده به گروه همراه با نام معنادار
        await db.execute("""
            INSERT OR IGNORE INTO group_members (group_id, user_id, nickname)
            VALUES (?, ?, ?)
        """, (group_id, created_by, creator_nick))

        await db.commit()
        schedule_cloud_backup()
        return group_id, invite_code


async def regenerate_invite_code(group_id: int, creator_id: int) -> str | None:
    """تولید مجدد کد دعوت برای باطل کردن لینک قبلی توسط سازنده گروه"""
    new_code = secrets.token_hex(4)
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT id FROM groups WHERE id = ? AND created_by = ?", (group_id, creator_id)) as cursor:
            if not await cursor.fetchone():
                return None
        await db.execute("UPDATE groups SET invite_code = ? WHERE id = ?", (new_code, group_id))
        await db.commit()
        schedule_cloud_backup()
        return new_code


async def get_group_by_code(invite_code: str) -> dict | None:
    """دریافت مشخصات گروه با استفاده از کد دعوت"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM groups WHERE invite_code = ?", (invite_code,)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None


async def get_group_by_id(group_id: int) -> dict | None:
    """دریافت مشخصات گروه با شناسه"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM groups WHERE id = ?", (group_id,)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None


async def add_group_member(group_id: int, user_id: int, custom_name: str | None = None) -> tuple[bool, str]:
    """
    افزودن کاربر به گروه همراه با نام معنادار.
    خروجی: (آیا تازه عضو شده؟ , نام کاربر)
    """
    async with aiosqlite.connect(DB_PATH) as db:
        # بررسی عضویت قبلی
        async with db.execute("SELECT nickname FROM group_members WHERE group_id = ? AND user_id = ?", (group_id, user_id)) as cursor:
            row = await cursor.fetchone()
            if row:
                existing_nick = row[0]
                if custom_name and custom_name != existing_nick:
                    await db.execute("UPDATE group_members SET nickname = ? WHERE group_id = ? AND user_id = ?", (custom_name, group_id, user_id))
                    await db.commit()
                    schedule_cloud_backup()
                    return False, custom_name
                return False, existing_nick

        # عضو جدید
        nickname = custom_name or await get_user_calling_name(user_id) or "همراه"
        await db.execute("""
            INSERT INTO group_members (group_id, user_id, nickname)
            VALUES (?, ?, ?)
        """, (group_id, user_id, nickname))
        await db.commit()
        schedule_cloud_backup()
        return True, nickname


async def remove_group_member(group_id: int, user_id: int) -> bool:
    """حذف یک عضو از گروه توسط سرگروه"""
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("""
            DELETE FROM group_members
            WHERE group_id = ? AND user_id = ?
        """, (group_id, user_id))
        await db.commit()
        schedule_cloud_backup()
        return cursor.rowcount > 0


async def delete_group(group_id: int, creator_id: int) -> bool:
    """حذف کامل یک گروه دنگ توسط سازنده آن"""
    async with aiosqlite.connect(DB_PATH) as db:
        # بررسی اینکه آیا کاربر واقعاً سازنده گروه است
        async with db.execute("SELECT id FROM groups WHERE id = ? AND created_by = ?", (group_id, creator_id)) as cursor:
            row = await cursor.fetchone()
            if not row:
                return False

        await db.execute("PRAGMA foreign_keys = ON;")
        await db.execute("DELETE FROM expense_shares WHERE expense_id IN (SELECT id FROM expenses WHERE group_id = ?)", (group_id,))
        await db.execute("DELETE FROM expenses WHERE group_id = ?", (group_id,))
        await db.execute("DELETE FROM group_members WHERE group_id = ?", (group_id,))
        await db.execute("DELETE FROM shopping_items WHERE group_id = ?", (group_id,))
        await db.execute("DELETE FROM custom_foods WHERE group_id = ?", (group_id,))
        cursor = await db.execute("DELETE FROM groups WHERE id = ? AND created_by = ?", (group_id, creator_id))
        await db.commit()
        schedule_cloud_backup()
        return cursor.rowcount > 0


async def get_all_user_ids() -> list[int]:
    """دریافت شناسه‌های تمام کاربران فعال ربات"""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT id FROM users WHERE is_active != 0 OR is_active IS NULL") as cursor:
            rows = await cursor.fetchall()
            return [r[0] for r in rows]


async def get_daily_quote_user_ids() -> list[int]:
    """دریافت شناسه‌های کاربرانی که پیام صبحگاهی ۹ صبح برایشان فعال است"""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("""
            SELECT id FROM users
            WHERE (is_active != 0 OR is_active IS NULL)
              AND (daily_quote_enabled != 0 OR daily_quote_enabled IS NULL)
        """) as cursor:
            rows = await cursor.fetchall()
            return [r[0] for r in rows]


async def get_user_preferences(user_id: int) -> dict:
    """دریافت تنظیمات اعلان و پیام صبحگاهی کاربر"""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT daily_quote_enabled, notify_expenses FROM users WHERE id = ?",
            (user_id,)
        ) as cursor:
            row = await cursor.fetchone()
            if not row:
                return {"daily_quote_enabled": True, "notify_expenses": True}
            return {
                "daily_quote_enabled": bool(row[0] if row[0] is not None else 1),
                "notify_expenses": bool(row[1] if row[1] is not None else 1),
            }


async def set_user_preference(user_id: int, field: str, enabled: bool) -> bool:
    """تغییر وضعیت تنظیمات کاربر (daily_quote_enabled یا notify_expenses)"""
    if field not in ("daily_quote_enabled", "notify_expenses"):
        return False
    val = 1 if enabled else 0
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(f"UPDATE users SET {field} = ? WHERE id = ?", (val, user_id))
        await db.commit()
    schedule_cloud_backup()
    return True


async def get_user_overall_balance(user_id: int) -> dict:
    """محاسبه تراز کلی (طلب، بدهی، خالص و تعداد گروه‌ها) برای نمایش سریع در منو و /balance"""
    from calculator import calculate_group_balances
    groups = await get_user_groups(user_id)
    total_creditor = 0
    total_debtor = 0
    per_group = []

    for g in groups:
        gid = g["id"]
        members = await get_group_members(gid)
        active_expenses = await get_active_expenses(gid)
        balances = calculate_group_balances(members, active_expenses)
        user_stat = next((m for m in balances.get("member_stats", []) if m["user"]["id"] == user_id), None)
        net = user_stat["net"] if user_stat else 0
        if net > 0:
            total_creditor += net
        elif net < 0:
            total_debtor += abs(net)
        per_group.append({
            "group_id": gid,
            "title": g["title"],
            "net": net,
            "total_spent": balances.get("total_spent", 0),
        })

    return {
        "total_creditor": total_creditor,
        "total_debtor": total_debtor,
        "net_total": total_creditor - total_debtor,
        "groups_count": len(groups),
        "per_group": per_group,
    }


async def get_last_active_group(user_id: int) -> dict | None:
    """دریافت آخرین گروهی که کاربر در آن فعالیت داشته یا جدیدترین گروهش"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT g.*, MAX(e.created_at) AS last_exp_at
            FROM groups g
            JOIN group_members gm ON g.id = gm.group_id
            LEFT JOIN expenses e ON g.id = e.group_id
            WHERE gm.user_id = ?
            GROUP BY g.id
            ORDER BY COALESCE(last_exp_at, g.created_at) DESC
            LIMIT 1
        """, (user_id,)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None


async def mark_user_inactive(user_id: int):
    """غیرفعال کردن کاربری که ربات را بلاک کرده"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET is_active = 0 WHERE id = ?", (user_id,))
        await db.commit()


async def mark_user_active(user_id: int):
    """فعال کردن مجدد کاربر هنگام استفاده از ربات"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET is_active = 1 WHERE id = ?", (user_id,))
        await db.commit()


async def get_recent_quote_indices(limit: int = 35) -> list[int]:
    """دریافت لیست شناسه‌های جملات اخیراً ارسال شده جهت عدم تکرار"""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT quote_index FROM daily_quotes_log ORDER BY id DESC LIMIT ?", (limit,)) as cursor:
            rows = await cursor.fetchall()
            return [r[0] for r in rows]


async def has_sent_quote_today(sent_date: str) -> bool:
    """بررسی اینکه آیا پیام صبحگاهی امروز قبلاً ارسال شده است یا خیر"""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT 1 FROM daily_quotes_log WHERE sent_date = ? LIMIT 1", (sent_date,)) as cursor:
            return (await cursor.fetchone()) is not None


async def log_sent_quote(quote_index: int, sent_date: str):
    """ثبت لاگ ارسال جمله انگیزشی امروز"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT INTO daily_quotes_log (quote_index, sent_date) VALUES (?, ?)", (quote_index, sent_date))
        await db.commit()
        schedule_cloud_backup()




async def get_user_groups(user_id: int) -> list[dict]:
    """لیست گروه‌هایی که کاربر در آن‌ها عضو است"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT g.*, 
                   (SELECT COUNT(*) FROM group_members gm2 WHERE gm2.group_id = g.id) AS member_count
            FROM groups g
            JOIN group_members gm ON g.id = gm.group_id
            WHERE gm.user_id = ?
            ORDER BY g.created_at DESC
        """, (user_id,)) as cursor:
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]


async def get_group_members(group_id: int) -> list[dict]:
    """لیست اعضای یک گروه همراه با نام، یوزرنیم، شماره کارت و نام صدا زدن معنادار"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT u.id, u.full_name, u.username, 
                   COALESCE(uc.card_number, u.card_number) AS card_number, 
                   COALESCE(uc.bank_name, u.bank_name) AS bank_name, 
                   u.calling_name, u.calling_name_custom, u.fun_avatar, u.fun_title, gm.nickname, gm.joined_at
            FROM group_members gm
            JOIN users u ON gm.user_id = u.id
            LEFT JOIN user_cards uc ON uc.user_id = u.id AND uc.is_default = 1
            WHERE gm.group_id = ?
            ORDER BY gm.joined_at ASC
        """, (group_id,)) as cursor:
            rows = await cursor.fetchall()
            members = []
            for r in rows:
                item = dict(r)
                is_custom = bool(item.get("calling_name_custom"))
                name = item.get("calling_name") or item.get("nickname")
                if not name or (not is_clean_persian_name(name) and not (is_custom and is_valid_user_name(name))):
                    guessed = guess_meaningful_name(item["full_name"], None, item.get("username"))
                    if guessed and is_clean_persian_name(guessed):
                        name = guessed
                    else:
                        name = item.get("nickname") or item["full_name"]
                item["nickname"] = name
                item["display_name"] = name
                members.append(item)
            return members


async def add_expense(group_id: int, payer_id: int, title: str, amount: int, shares: dict[int, int], is_settlement: int = 0) -> int:
    """
    ثبت هزینه جدید و تسهیم آن بین اعضا
    shares: {user_id: share_amount}
    is_settlement: 1 برای تراکنش‌های تسویه مستقیم بدهی
    """
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("""
            INSERT INTO expenses (group_id, payer_id, title, amount, settled, is_settlement)
            VALUES (?, ?, ?, ?, 0, ?)
        """, (group_id, payer_id, title, amount, is_settlement))
        expense_id = cursor.lastrowid

        for user_id, share_amt in shares.items():
            await db.execute("""
                INSERT INTO expense_shares (expense_id, user_id, share_amount)
                VALUES (?, ?, ?)
            """, (expense_id, user_id, share_amt))

        await db.commit()
        schedule_cloud_backup()
        return expense_id


async def get_active_expenses(group_id: int) -> list[dict]:
    """دریافت هزینه‌های تسویه نشده یک گروه به همراه جزئیات تسهیم"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT e.*, 
                   COALESCE(u.calling_name, u.full_name) AS payer_name, 
                   u.username AS payer_username
            FROM expenses e
            JOIN users u ON e.payer_id = u.id
            WHERE e.group_id = ? AND e.settled = 0
            ORDER BY e.created_at DESC
        """, (group_id,)) as cursor:
            expenses = [dict(r) for r in await cursor.fetchall()]

        # دریافت سهم‌ها برای هر هزینه
        for exp in expenses:
            async with db.execute("""
                SELECT es.user_id, es.share_amount, 
                       COALESCE(u.calling_name, u.full_name) AS full_name, 
                       u.username
                FROM expense_shares es
                JOIN users u ON es.user_id = u.id
                WHERE es.expense_id = ?
            """, (exp["id"],)) as cursor_s:
                exp["shares"] = [dict(r) for r in await cursor_s.fetchall()]

        comments_map = await _fetch_comments_map(db, [exp["id"] for exp in expenses])
        for exp in expenses:
            exp["comments"] = comments_map.get(exp["id"], [])

        return expenses


async def _fetch_comments_map(conn: aiosqlite.Connection, expense_ids: list[int]) -> dict[int, list[dict]]:
    """دریافت دسته‌ای کامنت‌های فهرست هزینه‌ها روی یک اتصال فعال دیتابیس"""
    if not expense_ids:
        return {}
    placeholders = ",".join("?" for _ in expense_ids)
    result: dict[int, list[dict]] = {int(eid): [] for eid in expense_ids}
    try:
        async with conn.execute(f"""
            SELECT ec.id, ec.expense_id, ec.group_id, ec.user_id, ec.comment_text, ec.created_at,
                   COALESCE(gm.nickname, u.calling_name, u.full_name, 'عضو') AS author_name
            FROM expense_comments ec
            LEFT JOIN users u ON ec.user_id = u.id
            LEFT JOIN group_members gm ON gm.group_id = ec.group_id AND gm.user_id = ec.user_id
            WHERE ec.expense_id IN ({placeholders})
            ORDER BY ec.id ASC
        """, tuple(int(eid) for eid in expense_ids)) as cursor:
            for r in await cursor.fetchall():
                d = dict(r)
                result.setdefault(d["expense_id"], []).append(d)
    except Exception:
        pass
    return result


async def add_expense_comment(expense_id: int, group_id: int, user_id: int, comment_text: str) -> int | None:
    """ثبت کامنت یا یادداشت جدید روی یک هزینه و همگام‌سازی ابری"""
    clean_text = (comment_text or "").strip()
    if not clean_text:
        return None
    clean_text = clean_text[:500]
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT id FROM expenses WHERE id = ? AND group_id = ?", (expense_id, group_id)) as cur:
            if not await cur.fetchone():
                return None
        cursor = await db.execute("""
            INSERT INTO expense_comments (expense_id, group_id, user_id, comment_text)
            VALUES (?, ?, ?, ?)
        """, (expense_id, group_id, user_id, clean_text))
        comment_id = cursor.lastrowid
        await db.commit()
        schedule_cloud_backup()
        return comment_id


async def get_expense_comments(expense_id: int, limit: int = 30) -> list[dict]:
    """دریافت لیست کامنت‌های یک هزینه به ترتیب زمان ثبت"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        comments = (await _fetch_comments_map(db, [expense_id])).get(int(expense_id), [])
        return comments[-limit:] if limit and len(comments) > limit else comments


async def delete_expense_comment(comment_id: int, user_id: int | None = None) -> bool:
    """حذف کامنت هزینه (توسط نویسنده کامنت یا مدیریت)"""
    async with aiosqlite.connect(DB_PATH) as db:
        if user_id is not None:
            cursor = await db.execute("DELETE FROM expense_comments WHERE id = ? AND user_id = ?", (comment_id, user_id))
        else:
            cursor = await db.execute("DELETE FROM expense_comments WHERE id = ?", (comment_id,))
        await db.commit()
        schedule_cloud_backup()
        return cursor.rowcount > 0


async def get_group_history(group_id: int, limit: int = 20) -> list[dict]:
    """دریافت تاریخچه تمام هزینه‌ها (شامل تسویه شده و فعال)"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT e.*, u.full_name AS payer_name, u.username AS payer_username
            FROM expenses e
            JOIN users u ON e.payer_id = u.id
            WHERE e.group_id = ?
            ORDER BY e.created_at DESC
            LIMIT ?
        """, (group_id, limit)) as cursor:
            return [dict(r) for r in await cursor.fetchall()]


async def get_expense_by_id(expense_id: int, group_id: int) -> dict | None:
    """دریافت اطلاعات یک هزینه به همراه پرداخت‌کننده، سهم‌ها و کامنت‌ها"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT e.*, 
                   COALESCE(gm.nickname, u.calling_name, u.full_name) AS payer_name, 
                   u.username AS payer_username
            FROM expenses e
            JOIN users u ON e.payer_id = u.id
            LEFT JOIN group_members gm ON gm.group_id = e.group_id AND gm.user_id = u.id
            WHERE e.id = ? AND e.group_id = ?
        """, (expense_id, group_id)) as cursor:
            row = await cursor.fetchone()
            if not row:
                return None
            expense = dict(row)

        async with db.execute("""
            SELECT es.user_id, es.share_amount, u.full_name, u.username, u.calling_name, gm.nickname
            FROM expense_shares es
            JOIN users u ON es.user_id = u.id
            LEFT JOIN group_members gm ON gm.group_id = ? AND gm.user_id = u.id
            WHERE es.expense_id = ?
        """, (group_id, expense_id)) as cursor_s:
            shares = []
            for r in await cursor_s.fetchall():
                d = dict(r)
                d["display_name"] = d.get("nickname") or d.get("calling_name") or d.get("full_name") or "عضو"
                shares.append(d)
            expense["shares"] = shares

        expense["comments"] = (await _fetch_comments_map(db, [expense_id])).get(int(expense_id), [])
        return expense


async def update_expense_amount(expense_id: int, group_id: int, new_amount: int) -> tuple[bool, str | None]:
    """
    ویرایش مبلغ هزینه و محاسبه مجدد سهم اعضا به صورت مساوی
    """
    if new_amount <= 0:
        return False, "مبلغ وارد شده نامعتبر است."

    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        # بررسی وجود هزینه و عدم تسویه
        async with db.execute("SELECT id, settled FROM expenses WHERE id = ? AND group_id = ?", (expense_id, group_id)) as cursor:
            exp_row = await cursor.fetchone()
            if not exp_row:
                return False, "هزینه یافت نشد."
            if exp_row["settled"]:
                return False, "این هزینه قبلاً تسویه شده و قابل ویرایش نیست."

        # دریافت سهم‌های فعلی برای این هزینه
        async with db.execute("SELECT user_id FROM expense_shares WHERE expense_id = ? ORDER BY id ASC", (expense_id,)) as cursor:
            share_rows = await cursor.fetchall()
            user_ids = [r["user_id"] for r in share_rows]

        # حذف شناسه‌های تکراری جهت جلوگیری از خرابی جدول سهم‌ها
        user_ids = list(dict.fromkeys(user_ids))

        if not user_ids:
            return False, "سهمی برای این هزینه ثبت نشده است."

        count = len(user_ids)
        base_share = new_amount // count
        remainder = new_amount % count

        # به‌روزرسانی مبلغ هزینه
        await db.execute("UPDATE expenses SET amount = ? WHERE id = ? AND group_id = ?", (new_amount, expense_id, group_id))

        # حذف سهم‌های قبلی و ثبت مجدد سهم‌های تمیز و بدون تکرار
        await db.execute("DELETE FROM expense_shares WHERE expense_id = ?", (expense_id,))
        for i, uid in enumerate(user_ids):
            share_amt = base_share + (remainder if i == 0 else 0)
            await db.execute("""
                INSERT INTO expense_shares (expense_id, user_id, share_amount)
                VALUES (?, ?, ?)
            """, (expense_id, uid, share_amt))

        await db.commit()
        schedule_cloud_backup()
        return True, None


async def update_expense_shares(expense_id: int, group_id: int, new_shares: dict[int, int]) -> tuple[bool, str | None]:
    """
    ویرایش مستقیم افراد سهیم در هزینه و به‌روزرسانی سهم‌ها
    """
    if not new_shares:
        return False, "حداقل باید یک نفر در این هزینه سهیم باشد."

    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        # بررسی وجود هزینه و عدم تسویه
        async with db.execute("SELECT id, amount, settled FROM expenses WHERE id = ? AND group_id = ?", (expense_id, group_id)) as cursor:
            exp_row = await cursor.fetchone()
            if not exp_row:
                return False, "هزینه یافت نشد."
            if exp_row["settled"]:
                return False, "این هزینه قبلاً تسویه شده و قابل ویرایش نیست."

        # پاک کردن سهم‌های قبلی
        await db.execute("DELETE FROM expense_shares WHERE expense_id = ?", (expense_id,))

        # درج سهم‌های جدید
        for uid, s_amt in new_shares.items():
            await db.execute("""
                INSERT INTO expense_shares (expense_id, user_id, share_amount)
                VALUES (?, ?, ?)
            """, (expense_id, int(uid), int(s_amt)))

        await db.commit()
        schedule_cloud_backup()
        return True, None


async def update_expense_payer(expense_id: int, group_id: int, new_payer_id: int) -> tuple[bool, str | None]:
    """
    ویرایش پرداخت‌کننده یک هزینه ثبت‌شده
    """
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        # بررسی وجود هزینه و عدم تسویه
        async with db.execute("SELECT id, settled FROM expenses WHERE id = ? AND group_id = ?", (expense_id, group_id)) as cursor:
            exp_row = await cursor.fetchone()
            if not exp_row:
                return False, "هزینه یافت نشد."
            if exp_row["settled"]:
                return False, "این هزینه قبلاً تسویه شده و قابل ویرایش نیست."

        # بررسی عضویت پرداخت‌کننده جدید در گروه
        async with db.execute("SELECT user_id FROM group_members WHERE group_id = ? AND user_id = ?", (group_id, new_payer_id)) as cursor:
            member_row = await cursor.fetchone()
            if not member_row:
                return False, "کاربر انتخاب‌شده عضو این گروه نیست."

        await db.execute("UPDATE expenses SET payer_id = ? WHERE id = ? AND group_id = ?", (new_payer_id, expense_id, group_id))
        await db.commit()
        schedule_cloud_backup()
        return True, None


async def update_expense_participants(
    expense_id: int, 
    group_id: int, 
    participant_ids: list[int], 
    new_amount: int | None = None,
    new_payer_id: int | None = None
) -> tuple[bool, str | None]:
    """
    تغییر افراد سهیم، مبلغ و پرداخت‌کننده در یک هزینه و تقسیم مجدد مبلغ بین آن‌ها به صورت مساوی
    """
    if not participant_ids:
        return False, "حداقل باید یک نفر در دنگ سهیم باشد."

    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT id, amount, settled FROM expenses WHERE id = ? AND group_id = ?", (expense_id, group_id)) as cursor:
            exp_row = await cursor.fetchone()
            if not exp_row:
                return False, "هزینه یافت نشد."
            if exp_row["settled"]:
                return False, "این هزینه قبلاً تسویه شده و قابل ویرایش نیست."

            current_amount = exp_row["amount"]

        amount = new_amount if (new_amount and new_amount > 0) else current_amount
        
        # به‌روزرسانی پرداخت‌کننده و مبلغ در صورت تغییر
        if new_payer_id:
            async with db.execute("SELECT user_id FROM group_members WHERE group_id = ? AND user_id = ?", (group_id, new_payer_id)) as cursor:
                if not await cursor.fetchone():
                    return False, "کاربر پرداخت‌کننده عضو گروه نیست."
            await db.execute("UPDATE expenses SET amount = ?, payer_id = ? WHERE id = ? AND group_id = ?", (amount, new_payer_id, expense_id, group_id))
        elif new_amount and new_amount > 0 and new_amount != current_amount:
            await db.execute("UPDATE expenses SET amount = ? WHERE id = ? AND group_id = ?", (amount, expense_id, group_id))

        count = len(participant_ids)
        base_share = amount // count
        remainder = amount % count

        # حذف سهم‌های قبلی
        await db.execute("DELETE FROM expense_shares WHERE expense_id = ?", (expense_id,))

        for i, uid in enumerate(participant_ids):
            share_amt = base_share + (remainder if i == 0 else 0)
            await db.execute("""
                INSERT INTO expense_shares (expense_id, user_id, share_amount)
                VALUES (?, ?, ?)
            """, (expense_id, int(uid), int(share_amt)))

        await db.commit()
        schedule_cloud_backup()
        return True, None


async def update_expense_full(
    expense_id: int,
    group_id: int,
    new_title: str | None = None,
    new_amount: int | None = None,
    new_payer_id: int | None = None,
    new_shares: dict[int, int] | None = None
) -> tuple[bool, str | None]:
    """
    ویرایش کامل هزینه (عنوان، مبلغ، پرداخت‌کننده و سهم‌های دلخواه/ضریبی یا مساوی).
    """
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT id, title, amount, payer_id, settled FROM expenses WHERE id = ? AND group_id = ?", (expense_id, group_id)) as cursor:
            exp_row = await cursor.fetchone()
            if not exp_row:
                return False, "هزینه یافت نشد."
            if exp_row["settled"]:
                return False, "این هزینه قبلاً تسویه شده و قابل ویرایش نیست."

        final_title = new_title.strip() if (new_title and new_title.strip()) else exp_row["title"]
        final_amount = int(new_amount) if (new_amount and int(new_amount) > 0) else exp_row["amount"]
        final_payer = int(new_payer_id) if new_payer_id else exp_row["payer_id"]

        if new_payer_id:
            async with db.execute("SELECT user_id FROM group_members WHERE group_id = ? AND user_id = ?", (group_id, final_payer)) as cursor:
                if not await cursor.fetchone():
                    return False, "کاربر پرداخت‌کننده عضو گروه نیست."

        if new_shares is not None:
            clean_shares = {int(k): int(v) for k, v in new_shares.items() if int(v) > 0}
            if not clean_shares:
                return False, "حداقل باید یک نفر در دنگ سهیم باشد."
            shares_sum = sum(clean_shares.values())
            if abs(shares_sum - final_amount) > 5:
                return False, "مجموع سهم اعضا باید با مبلغ کل هزینه برابر باشد."
            # تطبیق دقیق رندینگ ۱-۵ تومانی با آخرین سهم
            if shares_sum != final_amount:
                last_uid = list(clean_shares.keys())[-1]
                clean_shares[last_uid] += (final_amount - shares_sum)
        else:
            clean_shares = None

        await db.execute(
            "UPDATE expenses SET title = ?, amount = ?, payer_id = ? WHERE id = ? AND group_id = ?",
            (final_title, final_amount, final_payer, expense_id, group_id)
        )

        if clean_shares is not None:
            await db.execute("DELETE FROM expense_shares WHERE expense_id = ?", (expense_id,))
            for uid, s_amt in clean_shares.items():
                await db.execute(
                    "INSERT INTO expense_shares (expense_id, user_id, share_amount) VALUES (?, ?, ?)",
                    (expense_id, uid, s_amt)
                )

        await db.commit()
        schedule_cloud_backup()
        return True, None


async def delete_expense(expense_id: int, group_id: int) -> bool:
    """حذف یک هزینه"""
    async with aiosqlite.connect(DB_PATH) as db:
        # حذف کامنت‌ها و سهم‌ها
        try:
            await db.execute("DELETE FROM expense_comments WHERE expense_id = ?", (expense_id,))
        except Exception:
            pass
        await db.execute("DELETE FROM expense_shares WHERE expense_id = ?", (expense_id,))
        cursor = await db.execute("DELETE FROM expenses WHERE id = ? AND group_id = ?", (expense_id, group_id))
        await db.commit()
        schedule_cloud_backup()
        return cursor.rowcount > 0


async def settle_group(group_id: int) -> int:
    """
    صفر کردن حساب‌های گروه:
    تمام هزینه‌های فعال به وضعیت settled = 1 تغییر می‌کنند.
    تعداد هزینه‌های تسویه شده بازگردانده می‌شود.
    """
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("""
            UPDATE expenses
            SET settled = 1
            WHERE group_id = ? AND settled = 0
        """, (group_id,))
        await db.commit()
        schedule_cloud_backup()
        return cursor.rowcount


async def record_debt_settlement(group_id: int, debtor_id: int, creditor_id: int, amount: int) -> int:
    """
    ثبت تسویه حساب واریزی دنگ بین دو عضو:
    بدهکار (debtor_id) به طلبکار (creditor_id) مبلغ (amount) را پرداخت می‌کند.
    یک رکورد تسویه با is_settlement=1 ثبت می‌شود تا بدهی بین این دو شخص در محاسبات تراز و فرمول تسویه کاملاً صفر شود.
    """
    creditor_name = await get_user_calling_name(creditor_id) or "طلبکار"
    title = f"تسویه دنگ با {creditor_name}"
    return await add_expense(
        group_id=group_id,
        payer_id=debtor_id,
        title=title,
        amount=amount,
        shares={creditor_id: amount},
        is_settlement=1
    )


async def settle_member_balance(group_id: int, user_id: int) -> int:
    """
    صفر کردن حساب‌های یک فرد به طور جداگانه در یک گروه:
    تمام بدهی‌ها و طلب‌های فرد در این گروه تسویه و صفر می‌شوند بدون اینکه حساب بقیه اعضا دست بخورد.
    تعداد تراکنش‌های تسویه ثبت‌شده بازگردانده می‌شود.
    """
    from calculator import calculate_group_balances
    members = await get_group_members(group_id)
    active_expenses = await get_active_expenses(group_id)
    balances = calculate_group_balances(members, active_expenses)

    settled_count = 0
    for s in balances.get("settlements", []):
        from_id = s.get("from_user_id") or s["from_user"]["id"]
        to_id = s.get("to_user_id") or s["to_user"]["id"]
        amt = s["amount"]

        if from_id == user_id:
            await record_debt_settlement(group_id, from_id, to_id, amt)
            settled_count += 1
        elif to_id == user_id:
            await record_debt_settlement(group_id, from_id, to_id, amt)
            settled_count += 1

    return settled_count


async def ensure_user_exists(user_id: int, full_name: str = "کاربر", username: str | None = None):
    """اطمینان از وجود داشتن رکورد کاربر در جدول users برای جلوگیری از خطای عدم ذخیره‌سازی یا کلید خارجی"""
    av, ttl = get_random_fun_profile()
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO users (id, username, full_name, fun_avatar, fun_title, is_active)
            VALUES (?, ?, ?, ?, ?, 1)
            ON CONFLICT(id) DO UPDATE SET
                is_active = 1,
                fun_avatar = COALESCE(NULLIF(users.fun_avatar, ''), excluded.fun_avatar),
                fun_title = COALESCE(NULLIF(users.fun_title, ''), excluded.fun_title)
        """, (user_id, username, full_name, av, ttl))
        await db.commit()


async def add_user_card(user_id: int, card_number: str, bank_name: str, card_title: str | None = None) -> tuple[int, bool]:
    """
    افزودن کارت بانکی جدید برای کاربر.
    اگر اولین کارت کاربر باشد، به صورت خودکار به عنوان پیش‌فرض تنظیم می‌شود.
    خروجی: (card_id, is_new)
    """
    await ensure_user_exists(user_id)
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT COUNT(*) FROM user_cards WHERE user_id = ?", (user_id,)) as cursor:
            count = (await cursor.fetchone())[0]
            
        is_default = 1 if count == 0 else 0
        
        try:
            cursor_ins = await db.execute("""
                INSERT INTO user_cards (user_id, card_number, bank_name, card_title, is_default)
                VALUES (?, ?, ?, ?, ?)
            """, (user_id, card_number, bank_name, card_title, is_default))
            card_id = cursor_ins.lastrowid
            
            # اگر کارت پیش‌فرض بود، اطلاعات در جدول users هم ثبت شود
            if is_default:
                await db.execute("UPDATE users SET card_number = ?, bank_name = ? WHERE id = ?", (card_number, bank_name, user_id))
                
            await db.commit()
            await backup_to_cloud()
            return card_id, True
        except aiosqlite.IntegrityError:
            # کارت قبلاً برای این کاربر ثبت شده
            async with db.execute("SELECT id FROM user_cards WHERE user_id = ? AND card_number = ?", (user_id, card_number)) as cursor_sel:
                row = await cursor_sel.fetchone()
                return (row[0], False) if row else (0, False)


async def get_user_cards(user_id: int) -> list[dict]:
    """دریافت تمام کارت‌های بانکی ثبت‌شده کاربر (کارت پیش‌فرض در ابتدا)"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT * FROM user_cards 
            WHERE user_id = ? 
            ORDER BY is_default DESC, id DESC
        """, (user_id,)) as cursor:
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]


async def get_user_card_by_id(user_id: int, card_id: int) -> dict | None:
    """دریافت مشخصات یک کارت با شناسه"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM user_cards WHERE id = ? AND user_id = ?", (card_id, user_id)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None


async def set_default_card(user_id: int, card_id: int) -> bool:
    """انتخاب یک کارت به عنوان کارت اصلی و پیش‌فرض جهت نمایش در تسویه‌حساب‌ها"""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT card_number, bank_name FROM user_cards WHERE id = ? AND user_id = ?", (card_id, user_id)) as cursor:
            card = await cursor.fetchone()
            if not card:
                return False
            card_num, bank = card[0], card[1]

        await db.execute("UPDATE user_cards SET is_default = 0 WHERE user_id = ?", (user_id,))
        await db.execute("UPDATE user_cards SET is_default = 1 WHERE id = ? AND user_id = ?", (card_id, user_id))
        await db.execute("UPDATE users SET card_number = ?, bank_name = ? WHERE id = ?", (card_num, bank, user_id))
        await db.commit()
        await backup_to_cloud()
        return True


async def delete_user_card(user_id: int, card_id: int) -> bool:
    """حذف یک کارت بانکی"""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT is_default FROM user_cards WHERE id = ? AND user_id = ?", (card_id, user_id)) as cursor:
            row = await cursor.fetchone()
            if not row:
                return False
            was_default = row[0]

        await db.execute("DELETE FROM user_cards WHERE id = ? AND user_id = ?", (card_id, user_id))
        
        # اگر کارت پیش‌فرض حذف شد، کارت دیگری را پیش‌فرض کن
        if was_default:
            async with db.execute("SELECT id, card_number, bank_name FROM user_cards WHERE user_id = ? ORDER BY id DESC LIMIT 1", (user_id,)) as cursor_next:
                next_card = await cursor_next.fetchone()
                if next_card:
                    await db.execute("UPDATE user_cards SET is_default = 1 WHERE id = ?", (next_card[0],))
                    await db.execute("UPDATE users SET card_number = ?, bank_name = ? WHERE id = ?", (next_card[1], next_card[2], user_id))
                else:
                    await db.execute("UPDATE users SET card_number = NULL, bank_name = NULL WHERE id = ?", (user_id,))

        await db.commit()
        await backup_to_cloud()
        return True


async def get_user_card(user_id: int) -> dict:
    """دریافت کارت اصلی کاربر (سازگاری با کدهای موجود)"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT card_number, bank_name FROM user_cards WHERE user_id = ? ORDER BY is_default DESC, id DESC LIMIT 1", (user_id,)) as cursor:
            row = await cursor.fetchone()
            if row:
                return dict(row)
        async with db.execute("SELECT card_number, bank_name FROM users WHERE id = ?", (user_id,)) as cursor_u:
            row_u = await cursor_u.fetchone()
            if row_u and row_u["card_number"]:
                return dict(row_u)
            return {"card_number": None, "bank_name": None}


async def update_user_card(user_id: int, card_number: str | None, bank_name: str | None):
    """ذخیره یا ویرایش شماره کارت (جهت سازگاری با سایر بخش‌ها)"""
    if card_number and bank_name:
        await add_user_card(user_id, card_number, bank_name)
    else:
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("UPDATE users SET card_number = NULL, bank_name = NULL WHERE id = ?", (user_id,))
            await db.execute("DELETE FROM user_cards WHERE user_id = ?", (user_id,))
            await db.commit()
            schedule_cloud_backup()


async def set_group_tone(group_id: int, tone: str):
    """تنظیم لحن مکالمه گروه (formal, friendly, toxic)"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE groups SET tone = ? WHERE id = ?", (tone, group_id))
        await db.commit()
        schedule_cloud_backup()


async def get_group_tone(group_id: int) -> str:
    """دریافت لحن مکالمه گروه (پیش‌فرض: friendly)"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT tone FROM groups WHERE id = ?", (group_id,)) as cursor:
            row = await cursor.fetchone()
            if row and row["tone"]:
                return row["tone"]
            return "friendly"


async def reset_all_database():
    """پاکسازی کامل و ریست تمام اطلاعات دیتابیس (جداول، گروه‌ها، اعضا و هزینه‌ها)"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("PRAGMA foreign_keys = OFF;")
        await db.execute("DELETE FROM expense_comments;")
        await db.execute("DELETE FROM expense_shares;")
        await db.execute("DELETE FROM expenses;")
        await db.execute("DELETE FROM group_members;")
        await db.execute("DELETE FROM groups;")
        await db.execute("DELETE FROM user_cards;")
        await db.execute("DELETE FROM users;")
        await db.execute("DELETE FROM shopping_items;")
        await db.execute("DELETE FROM custom_foods;")
        await db.execute("DELETE FROM chat_messages;")
        await db.execute("PRAGMA foreign_keys = ON;")
        await db.commit()
        await backup_to_cloud(is_reset=True)


async def record_chat_message(user_id: int, message_id: int):
    """ثبت شناسه پیام در چت جهت پاکسازی خودکار در مکالمات بعدی"""
    try:
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("INSERT INTO chat_messages (user_id, message_id) VALUES (?, ?)", (user_id, message_id))
            # نگهداری حداکثر ۳۰ پیام اخیر هر کاربر جهت بهینه‌سازی
            await db.execute("""
                DELETE FROM chat_messages 
                WHERE user_id = ? AND id NOT IN (
                    SELECT id FROM chat_messages WHERE user_id = ? ORDER BY id DESC LIMIT 30
                )
            """, (user_id, user_id))
            await db.commit()
    except Exception:
        pass


async def get_and_clear_chat_messages(user_id: int) -> list[int]:
    """دریافت و پاکسازی تمام شناسه‌های پیام‌های ثبت‌شده کاربر"""
    try:
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT message_id FROM chat_messages WHERE user_id = ?", (user_id,)) as cursor:
                rows = await cursor.fetchall()
                msg_ids = [r[0] for r in rows]
            await db.execute("DELETE FROM chat_messages WHERE user_id = ?", (user_id,))
            await db.commit()
            return msg_ids
    except Exception:
        return []


async def cleanup_chat_history(bot, user_id: int, current_message_id: int | None = None, keep_message_id: int | None = None):
    """
    پاکسازی پیام‌های قبلی چت برای جلوگیری از شلوغی و شروع مکالمه جدید در یک صفحه تمیز
    """
    # حذف پیام فعلی کاربر اگر درخواست شده باشد
    if current_message_id and current_message_id != keep_message_id:
        try:
            await bot.delete_message(chat_id=user_id, message_id=current_message_id)
        except Exception:
            pass

    # حذف پیام‌های قبلی ثبت‌شده ربات در دیتابیس
    prev_ids = await get_and_clear_chat_messages(user_id)
    for mid in prev_ids:
        if mid != current_message_id and mid != keep_message_id:
            try:
                await bot.delete_message(chat_id=user_id, message_id=mid)
            except Exception:
                pass

    if keep_message_id:
        await record_chat_message(user_id, keep_message_id)


async def add_shopping_item(group_id: int, user_id: int, item_name: str, unit_price: int = 0, quantity: float = 1.0) -> int:
    """افزودن قلم به لیست خرید گروه با محاسبه خودکار قیمت کل"""
    unit_price = int(unit_price or 0)
    quantity = float(quantity or 1.0)
    total_price = int(round(unit_price * quantity))
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("""
            INSERT INTO shopping_items (group_id, user_id, item_name, unit_price, quantity, total_price, is_bought)
            VALUES (?, ?, ?, ?, ?, ?, 0)
        """, (group_id, user_id, item_name.strip(), unit_price, quantity, total_price))
        item_id = cursor.lastrowid
        await db.commit()
        schedule_cloud_backup()
        return item_id


async def add_shopping_items_bulk(group_id: int, user_id: int, items: list[dict]) -> list[int]:
    """افزودن دسته‌ای اقلام به لیست خرید گروه با یک تراکنش دیتابیس"""
    if not items:
        return []
    inserted_ids = []
    async with aiosqlite.connect(DB_PATH) as db:
        for it in items:
            name = str(it.get("item_name") or "").strip()
            if not name:
                continue
            unit = int(it.get("unit_price") or 0)
            qty = float(it.get("quantity") or 1.0)
            tot = int(round(unit * qty))
            cursor = await db.execute("""
                INSERT INTO shopping_items (group_id, user_id, item_name, unit_price, quantity, total_price, is_bought)
                VALUES (?, ?, ?, ?, ?, ?, 0)
            """, (group_id, user_id, name, unit, qty, tot))
            inserted_ids.append(cursor.lastrowid)
        await db.commit()
    schedule_cloud_backup()
    return inserted_ids


async def get_group_shopping_items(group_id: int, include_bought: bool = False) -> list[dict]:
    """دریافت تمام اقلام لیست خرید گروه به همراه نام ثبت‌کننده"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        sql = """
            SELECT s.*, u.full_name, u.username, u.calling_name
            FROM shopping_items s
            JOIN users u ON s.user_id = u.id
            WHERE s.group_id = ?
        """
        if not include_bought:
            sql += " AND (s.is_bought = 0 OR s.is_bought IS NULL)"
        sql += " ORDER BY s.id ASC"
        async with db.execute(sql, (group_id,)) as cursor:
            return [dict(r) for r in await cursor.fetchall()]


async def delete_shopping_item(item_id: int, group_id: int) -> bool:
    """حذف یک قلم از لیست خرید"""
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("DELETE FROM shopping_items WHERE id = ? AND group_id = ?", (item_id, group_id))
        await db.commit()
        schedule_cloud_backup()
        return cursor.rowcount > 0


async def delete_shopping_items(item_ids: list[int], group_id: int) -> int:
    """حذف چندین قلم از لیست خرید"""
    if not item_ids:
        return 0
    async with aiosqlite.connect(DB_PATH) as db:
        placeholders = ",".join("?" for _ in item_ids)
        cursor = await db.execute(f"DELETE FROM shopping_items WHERE group_id = ? AND id IN ({placeholders})", [group_id] + list(item_ids))
        await db.commit()
        schedule_cloud_backup()
        return cursor.rowcount


async def mark_shopping_items_bought(item_ids: list[int], buyer_id: int) -> int:
    """علامت‌گذاری اقلام به عنوان خریداری شده"""
    if not item_ids:
        return 0
    async with aiosqlite.connect(DB_PATH) as db:
        placeholders = ",".join("?" for _ in item_ids)
        cursor = await db.execute(f"""
            UPDATE shopping_items 
            SET is_bought = 1, buyer_id = ?
            WHERE id IN ({placeholders})
        """, [buyer_id] + list(item_ids))
        await db.commit()
        schedule_cloud_backup()
        return cursor.rowcount


async def get_bought_shopping_items(group_id: int, limit: int = 20) -> list[dict]:
    """دریافت اقلام خریداری‌شده همراه با اطلاعات خریدار"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        sql = """
            SELECT s.*, u.full_name AS buyer_name, u.calling_name AS buyer_calling
            FROM shopping_items s
            LEFT JOIN users u ON s.buyer_id = u.id
            WHERE s.group_id = ? AND s.is_bought = 1
            ORDER BY s.id DESC
            LIMIT ?
        """
        async with db.execute(sql, (group_id, limit)) as cursor:
            return [dict(r) for r in await cursor.fetchall()]


async def clear_group_shopping_items(group_id: int) -> int:
    """پاک کردن تمام اقلام لیست خرید یک گروه"""
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("DELETE FROM shopping_items WHERE group_id = ?", (group_id,))
        await db.commit()
        schedule_cloud_backup()
        return cursor.rowcount


async def get_shopping_item_by_id(item_id: int, group_id: int) -> dict | None:
    """دریافت اطلاعات یک قلم مشخص از لیست خرید"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT s.*, u.full_name, u.username, u.calling_name
            FROM shopping_items s
            JOIN users u ON s.user_id = u.id
            WHERE s.id = ? AND s.group_id = ?
        """, (item_id, group_id)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None


async def update_shopping_item(item_id: int, group_id: int, item_name: str | None = None, quantity: float | None = None, unit_price: int | None = None) -> bool:
    """ویرایش نام، تعداد یا قیمت یک قلم در لیست خرید"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM shopping_items WHERE id = ? AND group_id = ?", (item_id, group_id)) as cur:
            row = await cur.fetchone()
            if not row:
                return False
            curr = dict(row)

        new_name = item_name.strip() if item_name is not None and item_name.strip() else curr["item_name"]
        new_qty = float(quantity) if quantity is not None and quantity > 0 else curr["quantity"]
        new_unit = int(unit_price) if unit_price is not None and unit_price >= 0 else curr["unit_price"]
        new_total = int(round(new_unit * new_qty))

        cursor = await db.execute("""
            UPDATE shopping_items
            SET item_name = ?, quantity = ?, unit_price = ?, total_price = ?
            WHERE id = ? AND group_id = ?
        """, (new_name, new_qty, new_unit, new_total, item_id, group_id))
        await db.commit()
        schedule_cloud_backup()
        return cursor.rowcount > 0


async def add_custom_food(group_id: int | None, user_id: int | None, name: str, category: str = "all", emoji: str = "🍽️", description: str = "") -> int:
    """افزودن غذای دلخواه جدید به گردونه چی بخوریم"""
    clean_name = str(name).strip()
    clean_desc = str(description).strip()
    clean_cat = category if category in ["fastfood", "traditional", "cafe", "all"] else "all"
    clean_emoji = emoji or "🍽️"
    
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("""
            INSERT INTO custom_foods (group_id, user_id, name, category, emoji, description)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (group_id, user_id, clean_name, clean_cat, clean_emoji, clean_desc))
        food_id = cursor.lastrowid
        await db.commit()
        schedule_cloud_backup()
        return food_id


async def get_custom_foods(group_id: int | None = None) -> list[dict]:
    """دریافت غذاهای سفارشی ثبت‌شده (برای یک گروه خاص یا سراسری)"""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        if group_id:
            query = "SELECT * FROM custom_foods WHERE group_id = ? OR group_id IS NULL ORDER BY id DESC"
            params = (group_id,)
        else:
            query = "SELECT * FROM custom_foods ORDER BY id DESC"
            params = ()
        async with db.execute(query, params) as cursor:
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]


async def delete_custom_food(food_id: int) -> bool:
    """حذف یک غذای سفارشی از گردونه"""
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("DELETE FROM custom_foods WHERE id = ?", (food_id,))
        await db.commit()
        schedule_cloud_backup()
        return cursor.rowcount > 0


async def record_server_uptime_minute(month_key: str, seconds: int = 60) -> tuple[float, int]:
    """
    ثبت زمان فعالیت سرور در ماه جاری و بازگرداندن (ساعات فعال، آخرین سطح هشدار)
    """
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO server_monitor_logs (month_key, active_seconds, last_warning_level, updated_at)
            VALUES (?, ?, 0, CURRENT_TIMESTAMP)
            ON CONFLICT(month_key) DO UPDATE SET 
                active_seconds = active_seconds + ?,
                updated_at = CURRENT_TIMESTAMP
        """, (month_key, seconds, seconds))
        await db.commit()
        
        async with db.execute("SELECT active_seconds, last_warning_level FROM server_monitor_logs WHERE month_key = ?", (month_key,)) as cursor:
            row = await cursor.fetchone()
            if row:
                active_hours = row[0] / 3600.0
                return active_hours, row[1]
            return 0.0, 0


async def update_server_warning_level(month_key: str, level: int):
    """به‌روزرسانی آخرین سطح هشدار مصرف ساعات هاست برای ماه جاری"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE server_monitor_logs SET last_warning_level = ?, updated_at = CURRENT_TIMESTAMP WHERE month_key = ?", (level, month_key))
        await db.commit()


async def get_server_uptime_stats(month_key: str) -> dict:
    """دریافت آمار ساعات فعالیت سرور در ماه جاری"""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT active_seconds, last_warning_level, updated_at FROM server_monitor_logs WHERE month_key = ?", (month_key,)) as cursor:
            row = await cursor.fetchone()
            if row:
                return {
                    "active_seconds": row[0],
                    "active_hours": row[0] / 3600.0,
                    "last_warning_level": row[1],
                    "updated_at": row[2]
                }
            return {
                "active_seconds": 0,
                "active_hours": 0.0,
                "last_warning_level": 0,
                "updated_at": None
            }


async def get_bot_setting(key: str, default: str = "") -> str:
    """دریافت یک مقدار تنظیمات از دیتابیس"""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT value FROM bot_settings WHERE key = ?", (key,)) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else default


async def set_bot_setting(key: str, value: str):
    """ذخیره یا به‌روزرسانی یک مقدار تنظیمات در دیتابیس"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO bot_settings (key, value) VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value = ?
        """, (key, value, value))
        await db.commit()


