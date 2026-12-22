import os
import re
import json
import asyncio
import logging
from pathlib import Path
from aiohttp import web
import aiosqlite

import database as db
from config import DB_PATH, WEB_APP_URL, BOT_TOKEN
from calculator import calculate_group_balances
from motivational import CAFE_MOTIVATIONAL_QUOTES
from bank_utils import format_card_number, detect_bank_name, clean_card_input
from helpers import format_amount, parse_bulk_shopping_text, safe
from name_utils import clean_input_name, is_valid_user_name
from random_names import get_fun_avatar_url

logger = logging.getLogger(__name__)

# ===========================================================================
# قالب اولترا-مدرن، لوکس و حرفه‌ای مینی‌اپ تلگرام (Single Page Application)
# ===========================================================================
MINI_APP_HTML = r"""<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no, viewport-fit=cover">
    <title>کافه دنگ ☕ | مینی‌اپ اختصاصی</title>
    <!-- تلگرام وب‌اپ SDK رسمی -->
    <script src="https://telegram.org/js/telegram-web-app.js"></script>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Vazirmatn:wght@300;400;500;600;700;800;900&display=swap" rel="stylesheet">
    <style>
        :root {
            --bg-base: #080c14;
            --bg-card: rgba(18, 24, 38, 0.78);
            --bg-card-hover: rgba(26, 35, 54, 0.85);
            --bg-inner: rgba(10, 15, 26, 0.7);
            --border-glass: rgba(255, 255, 255, 0.08);
            --border-glass-active: rgba(245, 158, 11, 0.4);
            
            --text-main: #f8fafc;
            --text-sub: #94a3b8;
            --text-muted: #64748b;
            
            --gold-primary: #f59e0b;
            --gold-secondary: #d97706;
            --gold-glow: rgba(245, 158, 11, 0.28);
            
            --emerald-main: #10b981;
            --emerald-glow: rgba(16, 185, 129, 0.22);
            
            --rose-main: #f43f5e;
            --rose-glow: rgba(244, 63, 94, 0.22);
            
            --sky-main: #38bdf8;
            --radius-sm: 10px;
            --radius-md: 16px;
            --radius-lg: 24px;
            --radius-full: 9999px;
            --font-family: 'Vazirmatn', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            --dock-height: 70px;
        }

        * {
            box-sizing: border-box;
            margin: 0;
            padding: 0;
            -webkit-tap-highlight-color: transparent;
        }

        body {
            font-family: var(--font-family);
            background-color: var(--bg-base);
            background-image: 
                radial-gradient(circle at 15% 15%, rgba(245, 158, 11, 0.09) 0%, transparent 45%),
                radial-gradient(circle at 85% 65%, rgba(16, 185, 129, 0.07) 0%, transparent 45%),
                radial-gradient(circle at 50% 95%, rgba(56, 189, 248, 0.06) 0%, transparent 40%);
            background-attachment: fixed;
            color: var(--text-main);
            line-height: 1.6;
            min-height: 100vh;
            padding-bottom: calc(var(--dock-height) + 40px + env(safe-area-inset-bottom, 0px));
            overflow-x: hidden;
            user-select: none;
        }

        input, textarea, select, code, .selectable {
            user-select: text;
            -webkit-user-select: text;
        }

        /* کانواس جشن و افکت‌های تعاملی */
        #confettiCanvas {
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            pointer-events: none;
            z-index: 999;
        }

        /* هدر اپلیکیشن */
        .app-header {
            position: sticky;
            top: 0;
            z-index: 50;
            background: rgba(8, 12, 20, 0.82);
            backdrop-filter: blur(24px);
            -webkit-backdrop-filter: blur(24px);
            border-bottom: 1px solid var(--border-glass);
            padding: 12px 18px;
            display: flex;
            align-items: center;
            justify-content: space-between;
        }

        .brand-box {
            display: flex;
            align-items: center;
            gap: 12px;
        }

        .brand-icon-box {
            width: 44px;
            height: 44px;
            background: linear-gradient(135deg, #f59e0b 0%, #b45309 100%);
            border-radius: var(--radius-md);
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 1.4rem;
            box-shadow: 0 8px 20px var(--gold-glow);
            position: relative;
            overflow: hidden;
        }

        .brand-icon-box::after {
            content: '';
            position: absolute;
            top: 0; left: 0; right: 0; height: 50%;
            background: linear-gradient(180deg, rgba(255,255,255,0.25) 0%, transparent 100%);
        }

        .brand-title {
            font-size: 1.15rem;
            font-weight: 900;
            letter-spacing: -0.5px;
            background: linear-gradient(135deg, #ffffff 0%, #fef08a 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }

        .brand-subtitle {
            font-size: 0.72rem;
            color: var(--gold-primary);
            font-weight: 600;
        }

        .user-pill {
            display: flex;
            align-items: center;
            gap: 9px;
            background: rgba(22, 30, 49, 0.7);
            border: 1px solid var(--border-glass);
            padding: 7px 14px;
            border-radius: var(--radius-full);
            font-size: 0.86rem;
            font-weight: 700;
            cursor: pointer;
            backdrop-filter: blur(12px);
            transition: all 0.25s cubic-bezier(0.16, 1, 0.3, 1);
        }

        .user-pill:active {
            transform: scale(0.95);
            background: rgba(30, 41, 59, 0.9);
            border-color: var(--gold-primary);
        }

        .avatar-glow-dot {
            width: 9px;
            height: 9px;
            background: var(--emerald-main);
            border-radius: 50%;
            box-shadow: 0 0 10px var(--emerald-main);
            animation: pulse 2s infinite;
        }

        @keyframes pulse {
            0% { transform: scale(0.95); box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.7); }
            70% { transform: scale(1.1); box-shadow: 0 0 0 6px rgba(16, 185, 129, 0); }
            100% { transform: scale(0.95); box-shadow: 0 0 0 0 rgba(16, 185, 129, 0); }
        }

        /* کانتینر اصلی */
        .container {
            max-width: 600px;
            margin: 0 auto;
            padding: 16px;
        }

        /* کارت‌ها و کانتینرهای شیشه‌ای (Glass Cards) */
        .card {
            background: var(--bg-card);
            backdrop-filter: blur(28px);
            -webkit-backdrop-filter: blur(28px);
            border: 1px solid var(--border-glass);
            border-radius: var(--radius-lg);
            padding: 20px;
            margin-bottom: 18px;
            box-shadow: 0 14px 35px rgba(0, 0, 0, 0.35), inset 0 1px 0 rgba(255, 255, 255, 0.08);
            position: relative;
            overflow: hidden;
            transition: transform 0.25s, box-shadow 0.25s;
        }

        .card-header {
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 16px;
        }

        .card-title {
            font-size: 1.05rem;
            font-weight: 800;
            display: flex;
            align-items: center;
            gap: 10px;
        }

        /* مسترکارت / کارت اصلی مالی داشبورد */
        .hero-wallet-card {
            background: linear-gradient(135deg, #1e293b 0%, #111827 50%, #090d16 100%);
            border: 1px solid rgba(245, 158, 11, 0.25);
            border-radius: var(--radius-lg);
            padding: 22px;
            margin-bottom: 20px;
            box-shadow: 0 18px 40px rgba(0, 0, 0, 0.5), inset 0 1px 1px rgba(255, 255, 255, 0.15);
            position: relative;
            overflow: hidden;
        }

        .hero-wallet-card::before {
            content: '';
            position: absolute;
            top: -50px;
            left: -50px;
            width: 130px;
            height: 130px;
            background: radial-gradient(circle, var(--gold-glow) 0%, transparent 70%);
            pointer-events: none;
        }

        .wallet-card-top {
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 16px;
        }

        .card-chip {
            width: 38px;
            height: 28px;
            background: linear-gradient(135deg, #d97706, #fbbf24);
            border-radius: 6px;
            position: relative;
            box-shadow: inset 0 1px 2px rgba(255,255,255,0.4);
        }

        .card-chip::after {
            content: '';
            position: absolute;
            top: 50%; left: 0; right: 0; height: 1px;
            background: rgba(0,0,0,0.3);
        }

        .hero-balance-label {
            font-size: 0.8rem;
            color: var(--text-sub);
            margin-bottom: 4px;
        }

        .hero-balance-amount {
            font-size: 1.95rem;
            font-weight: 900;
            letter-spacing: -0.5px;
            margin-bottom: 16px;
        }

        .balance-split-row {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 12px;
            background: var(--bg-inner);
            border-radius: var(--radius-md);
            padding: 12px 14px;
            border: 1px solid var(--border-glass);
        }

        .split-item {
            display: flex;
            flex-direction: column;
            gap: 2px;
        }

        .split-label {
            font-size: 0.74rem;
            color: var(--text-sub);
        }

        .split-val {
            font-size: 1rem;
            font-weight: 800;
        }

        .split-val.green { color: var(--emerald-main); }
        .split-val.red { color: var(--rose-main); }

        /* کارت بانکی عابربانک مدرن */
        .bank-card {
            background: linear-gradient(135deg, #162032 0%, #0d131f 100%);
            border: 1px solid rgba(255, 255, 255, 0.1);
            border-radius: var(--radius-md);
            padding: 18px;
            margin-bottom: 12px;
            position: relative;
            overflow: hidden;
            box-shadow: 0 10px 24px rgba(0, 0, 0, 0.3);
            transition: transform 0.2s;
        }

        .bank-card:active {
            transform: scale(0.99);
        }

        .bank-card-top {
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 12px;
        }

        .bank-name-badge {
            font-size: 0.88rem;
            font-weight: 800;
            color: var(--gold-primary);
            display: flex;
            align-items: center;
            gap: 6px;
        }

        .card-number-box {
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-top: 10px;
            font-family: monospace, var(--font-family);
            font-size: 1.25rem;
            font-weight: 800;
            letter-spacing: 2.5px;
            direction: ltr;
            color: #ffffff;
            text-shadow: 0 2px 4px rgba(0,0,0,0.5);
        }

        .copy-btn {
            background: rgba(245, 158, 11, 0.16);
            color: var(--gold-primary);
            border: 1px solid var(--gold-primary);
            padding: 6px 14px;
            border-radius: var(--radius-sm);
            font-size: 0.8rem;
            cursor: pointer;
            font-family: var(--font-family);
            font-weight: 700;
            transition: all 0.2s cubic-bezier(0.16, 1, 0.3, 1);
            display: inline-flex;
            align-items: center;
            gap: 6px;
        }

        .copy-btn:active {
            transform: scale(0.92);
            background: var(--gold-primary);
            color: #080c14;
        }

        /* کارت جمله روز کافه‌ای */
        .quote-card {
            background: linear-gradient(135deg, rgba(30, 41, 59, 0.7) 0%, rgba(42, 31, 29, 0.7) 100%);
            border: 1px solid rgba(245, 158, 11, 0.28);
            border-radius: var(--radius-lg);
            padding: 20px;
            margin-bottom: 18px;
            box-shadow: 0 10px 25px rgba(0,0,0,0.25);
            position: relative;
        }

        .quote-header {
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 6px;
            font-size: 0.78rem;
            color: #fef08a;
            font-weight: 700;
            margin-bottom: 10px;
            letter-spacing: 0.5px;
        }

        .quote-text {
            font-size: 0.98rem;
            font-weight: 600;
            color: #fffbeb;
            line-height: 1.9;
            text-align: center;
        }

        /* اسلایدر/چیپ‌های انتخاب گروه */
        .groups-scroll {
            display: flex;
            gap: 10px;
            overflow-x: auto;
            padding-bottom: 10px;
            margin-bottom: 18px;
            scrollbar-width: none;
        }
        .groups-scroll::-webkit-scrollbar { display: none; }

        .group-chip {
            flex: 0 0 auto;
            background: rgba(22, 30, 49, 0.7);
            border: 1px solid var(--border-glass);
            border-radius: var(--radius-full);
            padding: 9px 18px;
            font-size: 0.88rem;
            font-weight: 700;
            color: var(--text-sub);
            cursor: pointer;
            transition: all 0.25s cubic-bezier(0.16, 1, 0.3, 1);
            display: flex;
            align-items: center;
            gap: 8px;
        }

        .group-chip.active {
            background: linear-gradient(135deg, #f59e0b 0%, #d97706 100%);
            color: #080c14;
            border-color: #f59e0b;
            box-shadow: 0 6px 18px var(--gold-glow);
            transform: translateY(-1px);
        }

        /* چیپ‌های فیلتر هزینه‌ها و بدهکار/طلبکار */
        .filter-chip {
            flex: 0 0 auto;
            background: rgba(22, 30, 49, 0.7);
            border: 1px solid var(--border-glass);
            border-radius: var(--radius-full);
            padding: 6px 13px;
            font-size: 0.78rem;
            font-weight: 700;
            color: var(--text-sub);
            cursor: pointer;
            transition: all 0.2s cubic-bezier(0.16, 1, 0.3, 1);
            white-space: nowrap;
            user-select: none;
            display: inline-flex;
            align-items: center;
            gap: 5px;
        }

        .filter-chip:hover {
            border-color: rgba(245, 158, 11, 0.5);
            color: var(--text-main);
        }

        .filter-chip.active {
            background: linear-gradient(135deg, #f59e0b 0%, #d97706 100%);
            color: #080c14;
            border-color: #f59e0b;
            box-shadow: 0 4px 14px var(--gold-glow);
            font-weight: 800;
        }

        .filter-chip.green.active {
            background: linear-gradient(135deg, #10b981 0%, #059669 100%);
            color: #ffffff;
            border-color: #10b981;
            box-shadow: 0 4px 14px rgba(16, 185, 129, 0.3);
        }

        .filter-chip.red.active {
            background: linear-gradient(135deg, #ef4444 0%, #dc2626 100%);
            color: #ffffff;
            border-color: #ef4444;
            box-shadow: 0 4px 14px rgba(239, 68, 68, 0.3);
        }

        /* ردیف‌های تسویه و هزینه‌ها */
        .item-row {
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 14px 16px;
            background: var(--bg-inner);
            border: 1px solid var(--border-glass);
            border-radius: var(--radius-md);
            margin-bottom: 10px;
            transition: border-color 0.2s, background 0.2s;
        }

        .item-row:hover {
            border-color: rgba(255, 255, 255, 0.15);
            background: rgba(14, 21, 35, 0.85);
        }

        .item-price {
            font-size: 1.05rem;
            font-weight: 900;
            color: var(--gold-primary);
            text-align: left;
        }

        /* دکمه‌ها و فرم‌ها */
        .form-group {
            margin-bottom: 18px;
        }

        .form-label {
            display: block;
            font-size: 0.88rem;
            font-weight: 700;
            margin-bottom: 8px;
            color: var(--text-sub);
        }

        .form-control {
            width: 100%;
            background: var(--bg-inner);
            border: 1px solid var(--border-glass);
            border-radius: var(--radius-md);
            padding: 13px 16px;
            font-family: var(--font-family);
            font-size: 0.96rem;
            color: var(--text-main);
            transition: all 0.2s;
        }

        .form-control:focus {
            outline: none;
            border-color: var(--gold-primary);
            box-shadow: 0 0 0 3px var(--gold-glow);
            background: rgba(15, 23, 42, 0.9);
        }

        .segmented-control {
            display: flex;
            background: var(--bg-inner);
            border: 1px solid var(--border-glass);
            border-radius: var(--radius-md);
            padding: 4px;
            margin-bottom: 18px;
        }

        .segment-btn {
            flex: 1;
            padding: 9px 14px;
            border: none;
            background: transparent;
            color: var(--text-sub);
            font-family: var(--font-family);
            font-size: 0.86rem;
            font-weight: 700;
            border-radius: var(--radius-sm);
            cursor: pointer;
            transition: all 0.2s cubic-bezier(0.16, 1, 0.3, 1);
        }

        .segment-btn.active {
            background: rgba(30, 41, 59, 0.95);
            color: #ffffff;
            box-shadow: 0 4px 12px rgba(0,0,0,0.3);
            font-weight: 800;
        }

        .btn-primary {
            width: 100%;
            background: linear-gradient(135deg, #f59e0b 0%, #d97706 100%);
            color: #080c14;
            border: none;
            border-radius: var(--radius-md);
            padding: 15px;
            font-family: var(--font-family);
            font-size: 1.02rem;
            font-weight: 900;
            cursor: pointer;
            box-shadow: 0 6px 20px var(--gold-glow);
            transition: transform 0.15s, opacity 0.2s;
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 10px;
        }

        .btn-primary:active {
            transform: scale(0.98);
            opacity: 0.92;
        }

        .del-btn {
            background: rgba(244, 63, 94, 0.15);
            color: var(--rose-main);
            border: 1px solid var(--rose-main);
            border-radius: var(--radius-sm);
            width: 32px;
            height: 32px;
            display: flex;
            align-items: center;
            justify-content: center;
            cursor: pointer;
            font-size: 0.88rem;
            transition: transform 0.2s;
        }

        .del-btn:active {
            transform: scale(0.9);
        }

        /* چک‌باکس اعضا در فرم ثبت هزینه */
        .members-checklist {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 10px;
            margin-top: 10px;
        }

        .member-checkbox-label {
            display: flex;
            align-items: center;
            gap: 9px;
            background: var(--bg-inner);
            border: 1px solid var(--border-glass);
            padding: 10px 14px;
            border-radius: var(--radius-md);
            font-size: 0.88rem;
            cursor: pointer;
            transition: border-color 0.2s;
        }

        .member-checkbox-label input {
            accent-color: var(--gold-primary);
            width: 16px;
            height: 16px;
        }

        /* گردونه غذا */
        .wheel-container {
            text-align: center;
            padding: 16px 0;
        }

        .food-slot-box {
            background: linear-gradient(135deg, rgba(30, 41, 59, 0.7), rgba(15, 23, 42, 0.9));
            border: 2px dashed rgba(245, 158, 11, 0.5);
            border-radius: var(--radius-lg);
            padding: 32px 20px;
            margin-bottom: 20px;
            min-height: 155px;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            box-shadow: 0 12px 30px var(--gold-glow);
            position: relative;
        }

        .food-emoji {
            font-size: 3.5rem;
            margin-bottom: 10px;
            animation: bounce 1.2s infinite alternate;
        }

        @keyframes bounce {
            from { transform: translateY(0); }
            to { transform: translateY(-10px); }
        }

        .food-name {
            font-size: 1.5rem;
            font-weight: 900;
            color: #fef08a;
            text-shadow: 0 2px 8px rgba(0,0,0,0.5);
        }

        .food-category-pill {
            font-size: 0.82rem;
            color: var(--text-sub);
            margin-top: 6px;
            font-weight: 600;
        }

        /* نوار ناوبری شناور و شیشه‌ای پایین (Floating Glass Dock) */
        .floating-dock-wrapper {
            position: fixed;
            bottom: 14px;
            left: 0;
            right: 0;
            display: flex;
            justify-content: center;
            z-index: 100;
            padding: 0 16px;
            pointer-events: none;
        }

        .bottom-dock {
            pointer-events: auto;
            width: 100%;
            max-width: 520px;
            height: var(--dock-height);
            background: rgba(13, 19, 32, 0.88);
            backdrop-filter: blur(28px);
            -webkit-backdrop-filter: blur(28px);
            border: 1px solid rgba(255, 255, 255, 0.12);
            border-radius: var(--radius-full);
            box-shadow: 0 16px 40px rgba(0, 0, 0, 0.6), inset 0 1px 0 rgba(255, 255, 255, 0.15);
            display: flex;
            align-items: center;
            justify-content: space-around;
            padding: 0 8px;
        }

        .nav-dock-btn {
            background: transparent;
            border: none;
            color: var(--text-muted);
            font-family: var(--font-family);
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            gap: 3px;
            font-size: 0.72rem;
            font-weight: 700;
            cursor: pointer;
            flex: 1;
            height: 100%;
            transition: all 0.25s cubic-bezier(0.16, 1, 0.3, 1);
            position: relative;
        }

        .nav-dock-btn .nav-icon {
            font-size: 1.35rem;
            transition: transform 0.25s cubic-bezier(0.16, 1, 0.3, 1);
        }

        .nav-dock-btn.active {
            color: var(--gold-primary);
        }

        .nav-dock-btn.active .nav-icon {
            transform: translateY(-3px) scale(1.18);
        }

        .nav-dock-btn.active::after {
            content: '';
            position: absolute;
            bottom: 6px;
            width: 14px;
            height: 3px;
            background: var(--gold-primary);
            border-radius: var(--radius-full);
            box-shadow: 0 0 8px var(--gold-primary);
        }

        .nav-dock-btn.fab-center {
            flex: 0 0 64px;
            height: 54px;
            margin-top: -18px;
            border-radius: 18px;
            background: linear-gradient(135deg, #f59e0b 0%, #d97706 100%);
            color: #080c14;
            box-shadow: 0 8px 24px rgba(245, 158, 11, 0.45), inset 0 1px 0 rgba(255,255,255,0.4);
            border: 1px solid rgba(255,255,255,0.25);
        }

        .nav-dock-btn.fab-center .nav-icon {
            font-size: 1.45rem;
            line-height: 1;
        }

        .nav-dock-btn.fab-center.active::after {
            display: none;
        }

        .nav-dock-btn.fab-center:active {
            transform: scale(0.92);
        }

        .quick-action-grid {
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 8px;
            margin-bottom: 18px;
        }

        .quick-action-tile {
            background: var(--bg-card);
            border: 1px solid var(--border-glass);
            border-radius: var(--radius-md);
            padding: 12px 6px;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            gap: 6px;
            cursor: pointer;
            color: var(--text-main);
            font-family: var(--font-family);
            font-size: 0.74rem;
            font-weight: 700;
            transition: transform 0.18s, border-color 0.2s, background 0.2s;
            box-shadow: 0 8px 20px rgba(0, 0, 0, 0.25);
        }

        .quick-action-tile:active {
            transform: scale(0.94);
            border-color: var(--gold-primary);
            background: var(--bg-card-hover);
        }

        .quick-action-icon {
            width: 36px;
            height: 36px;
            border-radius: 12px;
            background: rgba(245, 158, 11, 0.14);
            border: 1px solid rgba(245, 158, 11, 0.28);
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 1.15rem;
        }

        .quick-amt-chips {
            display: flex;
            gap: 6px;
            overflow-x: auto;
            padding-top: 8px;
            scrollbar-width: none;
        }

        .quick-amt-chip {
            background: rgba(255, 255, 255, 0.05);
            border: 1px solid var(--border-glass);
            color: var(--text-sub);
            border-radius: var(--radius-full);
            padding: 5px 11px;
            font-family: var(--font-family);
            font-size: 0.75rem;
            font-weight: 700;
            white-space: nowrap;
            cursor: pointer;
            transition: all 0.18s;
        }

        .quick-amt-chip:active {
            background: rgba(245, 158, 11, 0.2);
            border-color: var(--gold-primary);
            color: var(--gold-primary);
            transform: scale(0.95);
        }

        /* نوتیفیکیشن / Toast شناور لوکس */
        .toast {
            position: fixed;
            top: 75px;
            left: 50%;
            transform: translateX(-50%) translateY(-25px);
            background: rgba(18, 24, 38, 0.95);
            color: var(--text-main);
            border: 1px solid var(--gold-primary);
            padding: 11px 24px;
            border-radius: var(--radius-full);
            font-size: 0.9rem;
            font-weight: 700;
            box-shadow: 0 14px 40px rgba(0, 0, 0, 0.5), 0 0 20px var(--gold-glow);
            z-index: 200;
            opacity: 0;
            pointer-events: none;
            backdrop-filter: blur(20px);
            transition: all 0.35s cubic-bezier(0.16, 1, 0.3, 1);
            display: flex;
            align-items: center;
            gap: 10px;
        }

        .toast.show {
            opacity: 1;
            transform: translateX(-50%) translateY(0);
        }

        /* حالت خالی و لودینگ */
        .empty-state {
            text-align: center;
            padding: 40px 20px;
            color: var(--text-sub);
        }

        .empty-icon {
            font-size: 2.8rem;
            margin-bottom: 12px;
            opacity: 0.8;
        }

        .loading-spinner {
            display: inline-block;
            width: 34px;
            height: 34px;
            border: 3px solid rgba(245, 158, 11, 0.2);
            border-radius: 50%;
            border-top-color: var(--gold-primary);
            animation: spin 0.75s linear infinite;
        }

        @keyframes spin {
            to { transform: rotate(360deg); }
        }

        .tab-content { display: none; }
        .tab-content.active { display: block; animation: fadeIn 0.3s cubic-bezier(0.16, 1, 0.3, 1); }

        @keyframes fadeIn {
            from { opacity: 0; transform: translateY(8px); }
            to { opacity: 1; transform: translateY(0); }
        }

        /* مودال‌های شیشه‌ای لوکس */
        .modal-overlay {
            position: fixed;
            top: 0;
            left: 0;
            right: 0;
            bottom: 0;
            background: rgba(4, 7, 13, 0.82);
            backdrop-filter: blur(20px);
            -webkit-backdrop-filter: blur(20px);
            z-index: 300;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 20px;
            opacity: 0;
            pointer-events: none;
            transition: opacity 0.28s cubic-bezier(0.16, 1, 0.3, 1);
        }

        .modal-overlay.active {
            opacity: 1;
            pointer-events: auto;
        }

        .modal-card {
            background: linear-gradient(145deg, rgba(20, 27, 44, 0.96), rgba(11, 16, 28, 0.98));
            border: 1px solid rgba(255, 255, 255, 0.12);
            border-radius: var(--radius-lg);
            width: 100%;
            max-width: 440px;
            max-height: 88vh;
            overflow-y: auto;
            padding: 24px;
            box-shadow: 0 25px 60px rgba(0, 0, 0, 0.65), inset 0 1px 0 rgba(255, 255, 255, 0.15);
            transform: scale(0.92) translateY(12px);
            transition: transform 0.28s cubic-bezier(0.16, 1, 0.3, 1);
            position: relative;
        }

        .refresh-btn {
            background: rgba(22, 30, 49, 0.7);
            border: 1px solid var(--border-glass);
            color: var(--text-sub);
            width: 36px;
            height: 36px;
            border-radius: 50%;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            cursor: pointer;
            font-size: 1rem;
            transition: all 0.25s;
        }

        .refresh-btn:active {
            transform: scale(0.92);
            border-color: var(--gold-primary);
            color: var(--gold-primary);
        }

        .refresh-btn.spinning {
            animation: spin 0.8s linear infinite;
            color: var(--gold-primary);
            border-color: var(--gold-primary);
        }

        .toman-hint {
            font-size: 0.76rem;
            color: var(--gold-primary);
            margin-top: 5px;
            font-weight: 700;
            min-height: 16px;
        }

        @media (max-width: 380px) {
            .members-checklist {
                grid-template-columns: 1fr;
            }
        }

        .modal-overlay.active .modal-card {
            transform: scale(1) translateY(0);
        }

        .modal-header {
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 18px;
            border-bottom: 1px solid var(--border-glass);
            padding-bottom: 12px;
        }

        .modal-title {
            font-size: 1.08rem;
            font-weight: 800;
            display: flex;
            align-items: center;
            gap: 8px;
        }

        .modal-close-btn {
            background: rgba(255, 255, 255, 0.06);
            border: 1px solid var(--border-glass);
            color: var(--text-sub);
            width: 32px;
            height: 32px;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            cursor: pointer;
            font-size: 1.1rem;
            transition: all 0.2s;
        }

        .modal-close-btn:active {
            transform: scale(0.9);
            color: var(--rose-main);
        }
    </style>
</head>
<body>

    <!-- کانواس آتش‌بازی و انیمیشن جشن -->
    <canvas id="confettiCanvas"></canvas>

    <!-- هدر بالای صفحه -->
    <header class="app-header">
        <div class="brand-box">
            <div class="brand-icon-box">☕</div>
            <div>
                <div class="brand-title">کافه دنگ</div>
                <div class="brand-subtitle">پارتنر حساب و کتاب دورهمی</div>
            </div>
        </div>
        <div style="display:flex; align-items:center; gap:8px;">
            <button type="button" class="refresh-btn" id="refreshBtn" onclick="loadData(true)" title="بروزرسانی اطلاعات">🔄</button>
            <div class="user-pill" id="userPill" onclick="openProfileModal()">
                <img id="userFunAvatarImg" src="" alt="" style="width:24px; height:24px; border-radius:50%; object-fit:cover; display:none; border:1px solid var(--gold-primary);">
                <span class="avatar-glow-dot" id="userStatusDot"></span>
                <span id="userNameHeader">در حال اتصال...</span>
            </div>
        </div>
    </header>

    <!-- کانتینر اصلی محتوا -->
    <main class="container">

        <!-- تب ۱: داشبورد من -->
        <section id="tab-dashboard" class="tab-content active">
            <!-- مسترکارت وضعیت مالی لوکس -->
            <div class="hero-wallet-card">
                <div class="wallet-card-top">
                    <div>
                        <div class="hero-balance-label">تراز خالص حساب شما</div>
                        <div class="hero-balance-amount" id="statNetTotal">۰ تومان</div>
                    </div>
                    <div class="card-chip"></div>
                </div>

                <div class="balance-split-row">
                    <div class="split-item">
                        <span class="split-label">طلبکاری‌های شما 💚</span>
                        <span class="split-val green" id="statCreditor">۰ تومان</span>
                    </div>
                    <div class="split-item" style="border-right: 1px solid var(--border-glass); padding-right: 12px;">
                        <span class="split-label">بدهکاری‌های شما 🔴</span>
                        <span class="split-val red" id="statDebtor">۰ تومان</span>
                    </div>
                </div>
            </div>

            <!-- دسترسی‌های سریع مثل اپ مالی -->
            <div class="quick-action-grid">
                <button type="button" class="quick-action-tile" onclick="switchTab('add-expense')">
                    <span class="quick-action-icon">💸</span>
                    <span>ثبت هزینه</span>
                </button>
                <button type="button" class="quick-action-tile" onclick="switchTab('groups')">
                    <span class="quick-action-icon" style="background:rgba(16,185,129,0.14); border-color:rgba(16,185,129,0.3);">⚖️</span>
                    <span>تسویه و دنگ</span>
                </button>
                <button type="button" class="quick-action-tile" onclick="switchTab('shopping')">
                    <span class="quick-action-icon" style="background:rgba(56,189,248,0.14); border-color:rgba(56,189,248,0.3);">🛒</span>
                    <span>لیست خرید</span>
                </button>
                <button type="button" class="quick-action-tile" onclick="openAddCardModal()">
                    <span class="quick-action-icon" style="background:rgba(244,63,94,0.12); border-color:rgba(244,63,94,0.28);">💳</span>
                    <span>کارت جدید</span>
                </button>
            </div>

            <!-- خلاصه گروه‌های من در یک نگاه -->
            <div class="card" id="dashboardGroupsSummaryCard">
                <div class="card-header">
                    <div class="card-title">👥 وضعیت حساب در گروه‌ها</div>
                    <button class="copy-btn" onclick="switchTab('groups')">همه گروه‌ها</button>
                </div>
                <div id="dashboardGroupsListContainer">
                    <div class="empty-state" style="padding:20px;">
                        <div class="loading-spinner"></div>
                    </div>
                </div>
            </div>

            <!-- کارت‌های بانکی من (Apple Wallet Style) -->
            <div class="card">
                <div class="card-header">
                    <div class="card-title">💳 شماره کارت‌های من</div>
                    <button class="copy-btn" onclick="openAddCardModal()">➕ ثبت کارت جدید</button>
                </div>
                <div id="cardsListContainer">
                    <div class="empty-state">
                        <div class="loading-spinner"></div>
                        <p style="margin-top:12px;">در حال بارگذاری اطلاعات...</p>
                    </div>
                </div>
            </div>

            <!-- کارت جمله روز کافه‌ای -->
            <div class="quote-card">
                <div class="quote-header">☕ جرعه‌ای حس خوب کافه‌ای:</div>
                <div class="quote-text" id="dailyQuoteText">قهوه‌ت رو بنوش، نفس عمیق بکش؛ قشنگ‌ترین اتفاق‌ها همیشه بی‌خبر میان ✨</div>
            </div>
        </section>

        <!-- تب ۲: گروه‌ها و دنگ‌ها -->
        <section id="tab-groups" class="tab-content">
            <!-- چیپ‌های اسکرول گروه‌ها -->
            <div class="groups-scroll" id="groupsChipsContainer">
                <!-- دکمه‌های گروه‌ها -->
            </div>

            <div id="activeGroupDetailCard">
                <!-- اطلاعات تفصیلی گروه انتخاب شده -->
            </div>
        </section>

        <!-- تب ۳: ثبت سریع هزینه -->
        <section id="tab-add-expense" class="tab-content">
            <div class="card">
                <div class="card-title" style="margin-bottom:16px;">💸 ثبت سریع و آنلاین هزینه</div>
                
                <div class="form-group">
                    <label class="form-label">گروه مورد نظر:</label>
                    <select id="expenseGroupSelect" class="form-control" onchange="onExpenseGroupChange()">
                    </select>
                </div>

                <div class="form-group">
                    <label class="form-label">عنوان هزینه (برای چی خرج کردی؟):</label>
                    <input type="text" id="expenseTitleInput" class="form-control" placeholder="مثلاً: پیتزا و نوشابه، بنزین، سوپرمارکت...">
                </div>

                <label class="form-label">روش محاسبه مبلغ:</label>
                <div class="segmented-control">
                    <button class="segment-btn active" id="segSimple" onclick="setExpenseMode('simple')">مبلغ کل</button>
                    <button class="segment-btn" id="segQty" onclick="setExpenseMode('qty')">قیمت واحد × تعداد 🔢</button>
                </div>

                <!-- حالت ۱: مبلغ ساده -->
                <div id="simpleAmountBox" class="form-group">
                    <label class="form-label">مبلغ کل (تومان):</label>
                    <input type="text" inputmode="numeric" id="expenseAmountInput" class="form-control" placeholder="مثلاً: 140000 یا ۱۴۰,۰۰۰" oninput="showLiveTomanHint(this, 'addExpAmountHint'); updateSharePreview();">
                    <div class="quick-amt-chips">
                        <button type="button" class="quick-amt-chip" onclick="setQuickAmount(50000)">۵۰ هزار</button>
                        <button type="button" class="quick-amt-chip" onclick="setQuickAmount(100000)">۱۰۰ هزار</button>
                        <button type="button" class="quick-amt-chip" onclick="setQuickAmount(200000)">۲۰۰ هزار</button>
                        <button type="button" class="quick-amt-chip" onclick="setQuickAmount(500000)">۵۰۰ هزار</button>
                        <button type="button" class="quick-amt-chip" onclick="setQuickAmount(1000000)">۱ میلیون</button>
                    </div>
                    <div id="addExpAmountHint" class="toman-hint"></div>
                </div>

                <!-- حالت ۲: قیمت واحد × تعداد -->
                <div id="qtyAmountBox" style="display:none;">
                    <div style="display:grid; grid-template-columns:1fr 1fr; gap:12px; margin-bottom:14px;">
                        <div>
                            <label class="form-label">قیمت هر واحد (تومان):</label>
                            <input type="text" inputmode="numeric" id="expenseUnitPriceInput" class="form-control" placeholder="35000" oninput="calcQtyTotal()">
                        </div>
                        <div>
                            <label class="form-label">تعداد یا مقدار:</label>
                            <input type="text" inputmode="decimal" id="expenseQuantityInput" class="form-control" placeholder="4" oninput="calcQtyTotal()">
                        </div>
                    </div>
                    <div style="background:var(--bg-inner); border:1px solid var(--border-glass); border-radius:var(--radius-md); padding:12px 16px; display:flex; justify-content:space-between; margin-bottom:16px;">
                        <span style="color:var(--text-sub); font-size:0.88rem;">مبلغ کل محاسبه‌شده:</span>
                        <strong id="qtyCalculatedTotal" style="color:var(--gold-primary); font-size:1.05rem;">۰ تومان</strong>
                    </div>
                </div>

                <div class="form-group">
                    <label class="form-label">پرداخت‌کننده (کی حساب کرده؟):</label>
                    <select id="expensePayerSelect" class="form-control">
                    </select>
                </div>

                <div class="form-group">
                    <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:8px;">
                        <label class="form-label" style="margin:0;">روش تقسیم بین اعضا:</label>
                        <span style="font-size:0.78rem; color:var(--gold-primary); cursor:pointer; font-weight:700;" onclick="toggleAllExpenseMembers()">انتخاب / لغو همه</span>
                    </div>
                    <div class="segmented-control" style="margin-bottom:10px;">
                        <button type="button" class="segment-btn active" id="splitModeEqual" onclick="setExpenseSplitMode('equal')">مساوی</button>
                        <button type="button" class="segment-btn" id="splitModeWeighted" onclick="setExpenseSplitMode('weighted')">ضریبی (۲×)</button>
                        <button type="button" class="segment-btn" id="splitModeCustom" onclick="setExpenseSplitMode('custom')">مبلغ دلخواه</button>
                    </div>
                    <div class="members-checklist" id="expenseMembersChecklist">
                    </div>
                </div>

                <div style="background:var(--bg-inner); border:1px solid var(--border-glass); border-radius:var(--radius-md); padding:14px 16px; display:flex; justify-content:space-between; align-items:center; margin-bottom:18px; gap:10px;">
                    <span id="previewPerShareLabel" style="color:var(--text-sub); font-size:0.9rem;">سهم هر نفر:</span>
                    <strong id="previewPerShare" style="color:var(--emerald-main); font-size:1.05rem;">۰ تومان</strong>
                </div>

                <button class="btn-primary" id="btnSubmitNewExpense" onclick="submitNewExpense(this)">
                    <span>✅ ثبت نهایی هزینه</span>
                </button>
            </div>
        </section>

        <!-- تب ۴: خریدهای خونه و مایحتاج -->
        <section id="tab-shopping" class="tab-content">
            <div class="card">
                <div class="card-header">
                    <div>
                        <div class="card-title">🛒 خریدهای خونه و مایحتاج</div>
                        <div style="font-size:0.76rem; color:var(--text-sub); margin-top:2px;">افزودن نیازها، انتخاب اقلام خریداری‌شده و ثبت دنگ</div>
                    </div>
                    <select id="shoppingGroupSelect" class="form-control" style="width:auto; padding:6px 14px; font-size:0.86rem;" onchange="renderShoppingList()">
                    </select>
                </div>

                <!-- فرم افزودن سریع قلم به لیست خریدهای خونه -->
                <div style="background:var(--bg-inner); border:1px solid var(--border-glass); border-radius:var(--radius-md); padding:16px; margin-bottom:18px;">
                    <div style="font-size:0.92rem; font-weight:800; margin-bottom:12px; color:var(--gold-primary);">➕ افزودن نیاز جدید به لیست خرید:</div>
                    <div class="form-group" style="margin-bottom:10px;">
                        <input type="text" id="shopItemName" class="form-control" placeholder="نام کالا (مثلاً: شیر، روغن، نان، تخم‌مرغ)">
                    </div>
                    <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px; margin-bottom:12px;">
                        <input type="text" inputmode="decimal" id="shopItemQuantity" class="form-control" placeholder="تعداد یا کیلو (پیش‌فرض: ۱)" value="1" oninput="calcShopPreview()">
                        <input type="text" inputmode="numeric" id="shopItemUnitPrice" class="form-control" placeholder="قیمت واحد (اختیاری)" oninput="calcShopPreview()">
                    </div>
                    <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:12px; font-size:0.84rem;">
                        <span style="color:var(--text-sub);">وضعیت قیمت:</span>
                        <strong id="shopItemTotalPreview" style="color:var(--gold-primary); font-size:0.92rem;">بدون قیمت (تعیین موقع خرید)</strong>
                    </div>
                    <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px;">
                        <button class="btn-primary" style="padding:12px;" onclick="submitNewShoppingItem(this)">
                            <span>➕ افزودن تک‌قلم</span>
                        </button>
                        <button class="copy-btn" style="padding:12px; justify-content:center; border-color:var(--gold-primary); color:var(--gold-primary); background:rgba(217,160,82,0.1); font-size:0.86rem;" onclick="openBulkShoppingModal()">
                            <span>📝 افزودن دسته‌ای لیست</span>
                        </button>
                    </div>
                </div>

                <!-- لیست اقلام فاکتور -->
                <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:12px;">
                    <span style="font-size:0.88rem; font-weight:800; color:var(--text-main);">📋 اقلام موجود در لیست:</span>
                    <button class="copy-btn" style="padding:4px 10px; font-size:0.75rem;" onclick="toggleAllShoppingCheckboxes()">انتخاب همه</button>
                </div>
                <div id="shoppingItemsContainer">
                </div>

                <!-- دکمه خرید و تسویه اقلام انتخاب شده -->
                <div style="margin-top:16px;">
                    <button class="btn-primary" id="btnSettleShopping" style="background:linear-gradient(135deg, #10b981 0%, #059669 100%); box-shadow:0 6px 20px rgba(16,185,129,0.3); display:none;" onclick="openSettleShoppingModal()">
                        <span>🛍️ من خریدم / ثبت دنگ اقلام انتخابی (<span id="selectedShopCountBadge">۰</span>)</span>
                    </button>
                </div>

                <!-- جمع کل فاکتور اقلام قیمت‌دار -->
                <div style="background:var(--bg-inner); border:1px solid var(--border-glass); border-radius:var(--radius-md); padding:14px 16px; display:flex; justify-content:space-between; margin-top:16px;">
                    <span style="color:var(--text-sub); font-size:0.88rem;">جمع اقلام قیمت‌دار:</span>
                    <strong id="shoppingGrandTotal" style="color:var(--emerald-main); font-size:1.1rem;">۰ تومان</strong>
                </div>
            </div>
        </section>

        <!-- تب ۵: گردونه غذا -->
        <section id="tab-food" class="tab-content">
            <div class="card wheel-container">
                <div class="card-title" style="justify-content:center; margin-bottom:8px;">🍕 چی بخوریم؟ (گردونه شانس دورهمی)</div>
                <p style="font-size:0.84rem; color:var(--text-sub); margin-bottom:18px;">
                    نمی‌دونید چی سفارش بدید؟ بذارید کافه دنگ رندوم براتون انتخاب کنه! 😋
                </p>

                <div class="segmented-control" style="margin-bottom:18px;">
                    <button class="segment-btn active" onclick="setFoodCategory('all', this)">همه 🎲</button>
                    <button class="segment-btn" onclick="setFoodCategory('fastfood', this)">فست‌فود 🍔</button>
                    <button class="segment-btn" onclick="setFoodCategory('traditional', this)">سنتی 🍢</button>
                    <button class="segment-btn" onclick="setFoodCategory('cafe', this)">کافه ☕</button>
                    <button class="segment-btn" onclick="setFoodCategory('custom', this)">پیشنهادی ✨</button>
                </div>

                <div class="food-slot-box" id="foodSlotBox">
                    <div class="food-emoji" id="foodEmoji">🍕</div>
                    <div class="food-name" id="foodName">روی دکمه بچرخون بزنید!</div>
                    <div class="food-category-pill" id="foodDesc">پیشنهاد خوشمزه برای دورهمی شما</div>
                </div>

                <button class="btn-primary" id="spinFoodBtn" onclick="spinFoodWheel()" style="margin-bottom:16px;">
                    <span>🎲 بچرخون و انتخاب کن!</span>
                </button>

                <!-- فرم افزودن غذای دلخواه جدید به گردونه -->
                <div style="background:var(--bg-inner); border:1px solid var(--border-glass); border-radius:var(--radius-md); padding:18px; margin-top:18px; text-align:right;">
                    <div style="font-size:0.94rem; font-weight:800; margin-bottom:12px; color:var(--gold-primary); display:flex; align-items:center; gap:8px;">
                        <span>➕ افزودن غذای دلخواه به گزینه‌ها:</span>
                    </div>
                    <div class="form-group" style="margin-bottom:12px;">
                        <input type="text" id="customFoodInput" class="form-control" placeholder="نام غذا (مثلاً: پاستا آلفردو، ساندویچ بندری، دیزی...)">
                    </div>
                    <div style="display:grid; grid-template-columns:1fr 1fr; gap:12px; margin-bottom:14px;">
                        <div>
                            <label class="form-label" style="font-size:0.78rem;">دسته‌بندی:</label>
                            <select id="customFoodCatSelect" class="form-control" style="padding:9px 12px; font-size:0.86rem;">
                                <option value="fastfood">فست‌فود 🍔</option>
                                <option value="traditional">سنتی و خوراک 🍢</option>
                                <option value="cafe">کافه و دسر ☕</option>
                                <option value="custom">دست‌ساز و خودمونی 🍳</option>
                            </select>
                        </div>
                        <div>
                            <label class="form-label" style="font-size:0.78rem;">ایموجی یا آیکون:</label>
                            <select id="customFoodEmojiSelect" class="form-control" style="padding:9px 12px; font-size:0.86rem;">
                                <option value="🍕">🍕 پیتزا</option>
                                <option value="🍔">🍔 برگر</option>
                                <option value="🍢">🍢 کباب</option>
                                <option value="🍲">🍲 خورشت / پلو</option>
                                <option value="🥪">🥪 ساندویچ</option>
                                <option value="🍝">🍝 پاستا</option>
                                <option value="🍗">🍗 سوخاری</option>
                                <option value="☕">☕ کافه / دسر</option>
                                <option value="🍳">🍳 خودمونی</option>
                                <option value="🍽️">🍽️ خوراک</option>
                            </select>
                        </div>
                    </div>
                    <button class="btn-primary" style="padding:12px; font-size:0.92rem;" onclick="submitNewCustomFood(this)">
                        <span>➕ ثبت و اضافه به گردونه</span>
                    </button>

                    <!-- لیست غذاهای اضافه شده -->
                    <div style="margin-top:18px;">
                        <div style="font-size:0.84rem; font-weight:800; color:var(--text-sub); margin-bottom:10px;">
                            📋 غذاهای اضافه شده توسط شما و گروه:
                        </div>
                        <div id="customFoodsListContainer">
                        </div>
                    </div>
                </div>
            </div>
        </section>

    </main>

    <!-- نوار ناوبری شناور و شیشه‌ای پایین (Floating Glass Dock) -->
    <div class="floating-dock-wrapper">
        <nav class="bottom-dock">
            <button class="nav-dock-btn active" id="btn-dashboard" onclick="switchTab('dashboard')">
                <span class="nav-icon">🏠</span>
                <span>داشبورد</span>
            </button>
            <button class="nav-dock-btn" id="btn-groups" onclick="switchTab('groups')">
                <span class="nav-icon">👥</span>
                <span>گروه‌ها</span>
            </button>
            <button class="nav-dock-btn fab-center" id="btn-add-expense" onclick="switchTab('add-expense')">
                <span class="nav-icon">＋</span>
                <span>ثبت</span>
            </button>
            <button class="nav-dock-btn" id="btn-shopping" onclick="switchTab('shopping')">
                <span class="nav-icon">🛒</span>
                <span>خرید</span>
            </button>
            <button class="nav-dock-btn" id="btn-food" onclick="switchTab('food')">
                <span class="nav-icon">🍕</span>
                <span>چی بخوریم</span>
            </button>
        </nav>
    </div>

    <!-- توست پیام موقت -->
    <div class="toast" id="toastMessage">
        <span>✨</span>
        <span id="toastText">عملیات با موفقیت انجام شد</span>
    </div>

    <!-- مودال اختصاصی ۱: پروفایل کاربری من -->
    <div class="modal-overlay" id="profileModal" onclick="closeModalOnBg(event, 'profileModal')">
        <div class="modal-card">
            <div class="modal-header">
                <div class="modal-title">
                    <span>👤</span>
                    <span>پروفایل کاربری من</span>
                </div>
                <button class="modal-close-btn" onclick="closeProfileModal()">✕</button>
            </div>
            
            <div style="text-align: center; margin-bottom: 20px;">
                <div style="width: 72px; height: 72px; border-radius: 50%; background: linear-gradient(135deg, #f59e0b, #d97706); margin: 0 auto 12px; display: flex; align-items: center; justify-content: center; font-size: 1.8rem; box-shadow: 0 0 25px var(--gold-glow); border: 2px solid rgba(255,255,255,0.2); overflow: hidden;" id="profileAvatarIcon">
                    <img id="profileAvatarImg" src="" alt="" style="width:100%; height:100%; object-fit:cover; display:none;">
                    <span id="profileAvatarFallback">☕</span>
                </div>
                <div style="font-size: 1.25rem; font-weight: 900; color: #ffffff;" id="profileModalName">کاربر گرامی</div>
                <div style="font-size: 0.82rem; color: var(--gold-primary); font-weight: 700; margin-top: 4px;" id="profileModalUsername">@username</div>
                <div style="display:flex; align-items:center; justify-content:center; gap:8px; flex-wrap:wrap; margin-top:10px;">
                    <span id="profileFunTitle" style="background: rgba(245, 158, 11, 0.14); border: 1px solid rgba(245, 158, 11, 0.35); color: var(--gold-primary); padding: 4px 12px; border-radius: var(--radius-full); font-size: 0.78rem; font-weight: 800;">🎭 عضو باحال کافه دنگ</span>
                    <button type="button" class="copy-btn" style="padding: 4px 10px; font-size: 0.74rem;" onclick="rerollFunProfile(this)">🎲 شانسی عوض کن</button>
                </div>
                <div style="display: inline-flex; align-items: center; gap: 6px; background: rgba(16, 185, 129, 0.12); border: 1px solid var(--emerald-main); color: var(--emerald-main); padding: 4px 12px; border-radius: var(--radius-full); font-size: 0.74rem; font-weight: 700; margin-top: 8px;">
                    <span style="width: 7px; height: 7px; background: var(--emerald-main); border-radius: 50%;"></span>
                    <span>متصل به حساب تلگرام (احراز هویت شده)</span>
                </div>
            </div>

            <div style="background: var(--bg-inner); border: 1px solid var(--border-glass); border-radius: var(--radius-md); padding: 14px; margin-bottom: 16px;">
                <div style="display: flex; justify-content: space-between; align-items: center; padding: 7px 0; border-bottom: 1px solid rgba(255,255,255,0.06); font-size: 0.86rem;">
                    <span style="color: var(--text-sub);">🆔 شناسه کاربری تلگرام:</span>
                    <span style="font-family: monospace; font-weight: 800; color: #ffffff;" id="profileModalId">-</span>
                </div>
                <div style="display: flex; justify-content: space-between; align-items: center; padding: 7px 0; border-bottom: 1px solid rgba(255,255,255,0.06); font-size: 0.86rem;">
                    <span style="color: var(--text-sub);">💳 کارت‌های بانکی ثبت‌شده:</span>
                    <span style="font-weight: 800; color: var(--gold-primary);" id="profileModalCardsCount">۰ کارت</span>
                </div>
                <div style="display: flex; justify-content: space-between; align-items: center; padding: 7px 0; font-size: 0.86rem;">
                    <span style="color: var(--text-sub);">📁 گروه‌های مشترک من:</span>
                    <span style="font-weight: 800; color: #ffffff;" id="profileModalGroupsCount">۰ گروه</span>
                </div>
            </div>

            <div style="background: var(--bg-inner); border: 1px solid var(--border-glass); border-radius: var(--radius-md); padding: 12px 14px; margin-bottom: 14px;">
                <div style="font-size: 0.82rem; font-weight: 800; color: var(--gold-primary); margin-bottom: 8px;">✏️ تغییر نام نمایشی در ربات و گروه‌ها</div>
                <div style="display:flex; gap:8px;">
                    <input type="text" id="editProfileNameInput" class="form-control" style="padding:8px 12px; font-size:0.86rem;" placeholder="نام جدید (فارسی یا انگلیسی)">
                    <button type="button" class="copy-btn" style="white-space:nowrap;" onclick="saveProfileName(this)">ذخیره</button>
                </div>
            </div>

            <div style="background: var(--bg-inner); border: 1px solid var(--border-glass); border-radius: var(--radius-md); padding: 12px 14px; margin-bottom: 16px;">
                <div style="font-size: 0.82rem; font-weight: 800; color: var(--gold-primary); margin-bottom: 10px;">⚙️ تنظیمات اعلان‌ها و پیام صبحگاهی</div>
                <label style="display: flex; justify-content: space-between; align-items: center; padding: 6px 0; cursor: pointer; font-size: 0.84rem;">
                    <span>☀️ پیام انگیزشی ۹ صبح</span>
                    <input type="checkbox" id="prefQuoteToggle" checked onchange="updateUserPreference('daily_quote_enabled', this.checked)" style="width:18px; height:18px; accent-color:var(--gold-primary);">
                </label>
                <label style="display: flex; justify-content: space-between; align-items: center; padding: 6px 0; border-top: 1px solid rgba(255,255,255,0.06); cursor: pointer; font-size: 0.84rem;">
                    <span>🔔 اعلان ثبت و تغییر هزینه توسط بقیه</span>
                    <input type="checkbox" id="prefNotifyToggle" checked onchange="updateUserPreference('notify_expenses', this.checked)" style="width:18px; height:18px; accent-color:var(--emerald-main);">
                </label>
            </div>

            <div style="font-size: 0.76rem; color: var(--text-muted); text-align: center; margin-bottom: 18px; line-height: 1.6;">
                🔒 حساب و اطلاعات مالی شما کاملاً اختصاصی و ایمن است و هیچ کاربر دیگری به پنل شما دسترسی ندارد.
            </div>

            <button class="btn-primary" onclick="closeProfileModal()">
                <span>متوجه شدم ✨</span>
            </button>
        </div>
    </div>

    <!-- مودال اختصاصی ۲: ثبت کارت بانکی جدید -->
    <div class="modal-overlay" id="addCardModal" onclick="closeModalOnBg(event, 'addCardModal')">
        <div class="modal-card">
            <div class="modal-header">
                <div class="modal-title">
                    <span>💳</span>
                    <span>ثبت شماره کارت جدید</span>
                </div>
                <button class="modal-close-btn" onclick="closeAddCardModal()">✕</button>
            </div>
            
            <div class="form-group">
                <label class="form-label">شماره ۱۶ رقمی کارت بانکی:</label>
                <input type="text" inputmode="numeric" id="newCardNumberInput" class="form-control" style="font-family: monospace; direction: ltr; font-size: 1.15rem; letter-spacing: 2px; text-align: center;" placeholder="6037 9911 2233 4455" maxlength="23" oninput="onCardNumberChange(this)">
            </div>

            <div class="form-group">
                <label class="form-label">نام بانک (شناسایی خودکار):</label>
                <div style="position: relative;">
                    <input type="text" id="newCardBankNameInput" class="form-control" placeholder="مثال: بانک ملی یا سامان">
                    <span id="detectedBankBadge" style="position: absolute; left: 12px; top: 50%; transform: translateY(-50%); font-size: 0.76rem; color: var(--gold-primary); font-weight: 800;"></span>
                </div>
            </div>

            <div style="display: flex; gap: 10px; margin-top: 22px;">
                <button class="btn-primary" style="flex: 2;" onclick="submitNewCard(this)">
                    <span>💾 ثبت و ذخیره کارت</span>
                </button>
                <button class="del-btn" style="flex: 1; height: auto; border-radius: var(--radius-md); font-weight: 700; background: rgba(255,255,255,0.06); border-color: var(--border-glass); color: var(--text-sub);" onclick="closeAddCardModal()">
                    <span>انصراف</span>
                </button>
            </div>
        </div>
    </div>

    <!-- مودال اختصاصی ۳: ثبت مبالغ و محاسبه دنگ خریدهای خونه -->
    <div class="modal-overlay" id="settleShoppingModal" onclick="closeModalOnBg(event, 'settleShoppingModal')">
        <div class="modal-card">
            <div class="modal-header">
                <div class="modal-title">
                    <span>🛍️</span>
                    <span>ثبت مبالغ و محاسبه دنگ خرید</span>
                </div>
                <button class="modal-close-btn" onclick="closeSettleShoppingModal()">✕</button>
            </div>
            
            <p style="font-size:0.82rem; color:var(--text-sub); margin-bottom:14px; line-height:1.6;">
                مبلغ پرداختی برای هر قلم خریداری‌شده را به تومان وارد کنید تا دنگ آن بین اعضای گروه تقسیم و ثبت شود:
            </p>

            <div id="settleShoppingItemsList" style="max-height:220px; overflow-y:auto; margin-bottom:16px; display:flex; flex-direction:column; gap:10px;">
            </div>

            <div style="background:var(--bg-inner); border:1px solid var(--border-glass); border-radius:var(--radius-md); padding:12px; margin-bottom:14px; display:flex; justify-content:space-between; align-items:center;">
                <span style="color:var(--text-sub); font-size:0.88rem;">💳 مجموع کل فاکتور:</span>
                <strong id="settleShoppingGrandTotal" style="color:var(--emerald-main); font-size:1.15rem;">۰ تومان</strong>
            </div>

            <div style="background:var(--bg-inner); border:1px solid var(--border-glass); border-radius:var(--radius-md); padding:10px 14px; margin-bottom:14px;">
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
                    <span style="font-size:0.84rem; font-weight:700; color:var(--gold-primary);">👥 افراد سهیم در دنگ این خرید:</span>
                    <button type="button" onclick="toggleAllSettleShoppingMembers()" style="background:transparent; border:none; color:var(--text-sub); font-size:0.75rem; cursor:pointer; text-decoration:underline;">انتخاب / لغو همه</button>
                </div>
                <div id="settleShoppingMembersList" class="members-checklist" style="max-height:110px; overflow-y:auto; display:flex; flex-wrap:wrap; gap:6px;">
                </div>
            </div>

            <div style="background:var(--bg-inner); border:1px solid var(--border-glass); border-radius:var(--radius-md); padding:10px 14px; margin-bottom:16px; display:flex; align-items:center; justify-content:space-between; cursor:pointer;" onclick="toggleSettleNotifyGroup()">
                <div style="display:flex; align-items:center; gap:8px;">
                    <span style="font-size:1.1rem;">📢</span>
                    <span style="font-size:0.84rem; font-weight:700; color:var(--text-main);">اطلاع‌رسانی خرید به اعضای گروه</span>
                </div>
                <input type="checkbox" id="settleNotifyGroupCb" checked style="width:18px; height:18px; accent-color:var(--gold-primary); cursor:pointer;">
            </div>

            <div style="display:flex; gap:10px;">
                <button class="btn-primary" style="flex:2;" onclick="submitSettleShopping(this)">
                    <span>💾 ثبت دنگ در گروه ✨</span>
                </button>
                <button class="del-btn" style="flex:1; height:auto; border-radius:var(--radius-md); font-weight:700; background:rgba(255,255,255,0.06); border-color:var(--border-glass); color:var(--text-sub);" onclick="closeSettleShoppingModal()">
                    <span>انصراف</span>
                </button>
            </div>
        </div>
    </div>

    <!-- مودال اختصاصی ۴: ویرایش قلم لیست خرید -->
    <div class="modal-overlay" id="editShoppingItemModal" onclick="closeModalOnBg(event, 'editShoppingItemModal')">
        <div class="modal-card">
            <div class="modal-header">
                <div class="modal-title">
                    <span>✏️</span>
                    <span>ویرایش قلم خرید</span>
                </div>
                <button class="modal-close-btn" onclick="closeEditShoppingItemModal()">✕</button>
            </div>
            
            <p style="font-size:0.82rem; color:var(--text-sub); margin-bottom:14px; line-height:1.6;">
                اطلاعات قلم انتخابی را ویرایش کرده و ذخیره نمایید:
            </p>

            <input type="hidden" id="editShopItemId">

            <div class="form-group" style="margin-bottom:10px;">
                <label style="font-size:0.78rem; color:var(--text-sub); margin-bottom:4px; display:block;">نام کالا:</label>
                <input type="text" id="editShopItemName" class="form-control" placeholder="نام کالا (مثلاً: شیر، روغن، نان)">
            </div>

            <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px; margin-bottom:12px;">
                <div>
                    <label style="font-size:0.78rem; color:var(--text-sub); margin-bottom:4px; display:block;">تعداد یا مقدار:</label>
                    <input type="text" inputmode="decimal" id="editShopItemQuantity" class="form-control" placeholder="تعداد" value="1">
                </div>
                <div>
                    <label style="font-size:0.78rem; color:var(--text-sub); margin-bottom:4px; display:block;">قیمت واحد (تومان):</label>
                    <input type="text" inputmode="numeric" id="editShopItemUnitPrice" class="form-control" placeholder="اختیاری">
                </div>
            </div>

            <div style="display:flex; gap:10px; margin-top:16px;">
                <button class="btn-primary" style="flex:2;" onclick="submitEditShoppingItem(this)">
                    <span>💾 ذخیره تغییرات ✨</span>
                </button>
                <button class="del-btn" style="flex:1; height:auto; border-radius:var(--radius-md); font-weight:700; background:rgba(255,255,255,0.06); border-color:var(--border-glass); color:var(--text-sub);" onclick="closeEditShoppingItemModal()">
                    <span>انصراف</span>
                </button>
            </div>
        </div>
    </div>

    <!-- مودال اختصاصی ۵: ورود دسته‌ای اقلام لیست خرید -->
    <div class="modal-overlay" id="bulkShoppingModal" onclick="closeModalOnBg(event, 'bulkShoppingModal')">
        <div class="modal-card">
            <div class="modal-header">
                <div class="modal-title">
                    <span>📝</span>
                    <span>ورود دسته‌ای لیست خرید</span>
                </div>
                <button class="modal-close-btn" onclick="closeBulkShoppingModal()">✕</button>
            </div>
            
            <p style="font-size:0.82rem; color:var(--text-sub); margin-bottom:12px; line-height:1.6;">
                اقلام مورد نیاز خانه را بنویسید یا پیست کنید. می‌توانید اقلام را زیر هم بنویسید، شماره‌گذاری کنید یا با ویرگول (،) جدا کنید:
            </p>

            <div class="form-group" style="margin-bottom:14px;">
                <textarea id="bulkShopTextarea" class="form-control" rows="6" style="resize:vertical; min-height:130px; font-family:var(--font-family); font-size:0.88rem; line-height:1.7;" placeholder="شیر ۲ تا&#10;نان سنگک&#10;پنیر صباح&#10;روغن ۴۵۰۰۰ ۲&#10;تخم‌مرغ ۱ شانه"></textarea>
            </div>

            <div style="display:flex; gap:10px;">
                <button class="btn-primary" style="flex:2;" onclick="submitBulkShopping(this)">
                    <span>💾 ثبت و افزودن همه اقلام ✨</span>
                </button>
                <button class="del-btn" style="flex:1; height:auto; border-radius:var(--radius-md); font-weight:700; background:rgba(255,255,255,0.06); border-color:var(--border-glass); color:var(--text-sub);" onclick="closeBulkShoppingModal()">
                    <span>انصراف</span>
                </button>
            </div>
        </div>
    </div>

    <!-- مودال اختصاصی ۶: ویرایش هزینه و افراد سهیم در دنگ -->
    <div class="modal-overlay" id="editExpenseModal" onclick="closeModalOnBg(event, 'editExpenseModal')">
        <div class="modal-card">
            <div class="modal-header">
                <div class="modal-title">
                    <span>✏️</span>
                    <span>ویرایش هزینه و افراد سهیم</span>
                </div>
                <button class="modal-close-btn" onclick="closeEditExpenseModal()">✕</button>
            </div>
            
            <p style="font-size:0.82rem; color:var(--text-sub); margin-bottom:14px; line-height:1.6;">
                مبلغ هزینه یا افراد سهیم در دنگ را ویرایش نمایید تا سهم‌ها مجدداً محاسبه شوند:
            </p>

            <input type="hidden" id="editExpId">
            <input type="hidden" id="editExpGroupId">

            <div class="form-group" style="margin-bottom:12px;">
                <label style="font-size:0.78rem; color:var(--text-sub); margin-bottom:4px; display:block;">عنوان هزینه:</label>
                <input type="text" id="editExpTitleInput" class="form-control" placeholder="عنوان هزینه">
            </div>

            <div class="form-group" style="margin-bottom:14px;">
                <label style="font-size:0.78rem; color:var(--text-sub); margin-bottom:4px; display:block;">مبلغ کل (تومان):</label>
                <input type="text" inputmode="numeric" id="editExpAmountInput" class="form-control" placeholder="مبلغ به تومان" oninput="showLiveTomanHint(this, 'editExpAmountHint'); updateEditSharePreview();">
                <div id="editExpAmountHint" class="toman-hint"></div>
            </div>

            <div class="form-group" style="margin-bottom:14px;">
                <label style="font-size:0.78rem; color:var(--text-sub); margin-bottom:4px; display:block;">💳 پرداخت‌کننده (کی حساب کرده؟):</label>
                <select id="editExpPayerSelect" class="form-control" style="background:var(--bg-inner); color:var(--text-main); font-weight:700;">
                </select>
            </div>

            <div style="background:var(--bg-inner); border:1px solid var(--border-glass); border-radius:var(--radius-md); padding:10px 14px; margin-bottom:16px;">
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
                    <span style="font-size:0.84rem; font-weight:700; color:var(--gold-primary);">👥 افراد و روش تقسیم:</span>
                    <button type="button" onclick="toggleAllEditExpMembers()" style="background:transparent; border:none; color:var(--text-sub); font-size:0.75rem; cursor:pointer; text-decoration:underline;">انتخاب / لغو همه</button>
                </div>
                <div class="segmented-control" style="margin-bottom:10px;">
                    <button type="button" class="segment-btn active" id="editSplitEqual" onclick="setEditSplitMode('equal')">مساوی</button>
                    <button type="button" class="segment-btn" id="editSplitWeighted" onclick="setEditSplitMode('weighted')">ضریبی (۲×)</button>
                    <button type="button" class="segment-btn" id="editSplitCustom" onclick="setEditSplitMode('custom')">مبلغ دلخواه</button>
                </div>
                <div id="editExpMembersList" class="members-checklist" style="max-height:170px; overflow-y:auto; display:flex; flex-wrap:wrap; gap:6px;">
                </div>
                <div id="editShareStatusPreview" style="font-size:0.76rem; color:var(--emerald-main); margin-top:8px; font-weight:700;"></div>
            </div>

            <div style="background:var(--bg-inner); border:1px solid var(--border-glass); border-radius:var(--radius-md); padding:10px 14px; margin-bottom:16px;">
                <div style="font-size:0.84rem; font-weight:700; color:var(--gold-primary); margin-bottom:8px;">💬 کامنت‌ها و یادداشت‌ها:</div>
                <div id="editExpCommentsList" style="max-height:135px; overflow-y:auto; display:flex; flex-direction:column; gap:6px; margin-bottom:10px;">
                </div>
                <div style="display:flex; gap:8px;">
                    <input type="text" id="editExpNewCommentInput" class="form-control" style="padding:7px 10px; font-size:0.82rem;" placeholder="کامنت یا یادداشت جدید بنویس...">
                    <button type="button" class="copy-btn" style="white-space:nowrap;" onclick="submitExpenseComment(this)">ارسال 💬</button>
                </div>
            </div>

            <div style="display:flex; gap:10px;">
                <button class="btn-primary" style="flex:2;" onclick="submitEditExpense(this)">
                    <span>💾 ذخیره و محاسبه مجدد دنگ ✨</span>
                </button>
                <button class="del-btn" style="flex:1; height:auto; border-radius:var(--radius-md); font-weight:700; background:rgba(244,63,94,0.1); border-color:var(--rose-glow); color:var(--rose-main);" onclick="submitDeleteExpense(this)">
                    <span>🗑️ حذف</span>
                </button>
            </div>
        </div>
    </div>

    <!-- مودال اختصاصی ۵: صفر کردن حساب جداگانه افراد -->
    <div class="modal-overlay" id="settleMemberModal" onclick="closeModalOnBg(event, 'settleMemberModal')">
        <div class="modal-card">
            <div class="modal-header">
                <div class="modal-title">
                    <span>👤</span>
                    <span>صفر کردن حساب یک فرد</span>
                </div>
                <button class="modal-close-btn" onclick="closeSettleMemberModal()">✕</button>
            </div>
            
            <p style="font-size:0.82rem; color:var(--text-sub); margin-bottom:14px; line-height:1.6;">
                فردی که می‌خواهی حساب و دنگ‌هایش در این دوره صاف و صفر شود را انتخاب کن:
            </p>

            <div id="settleMembersList" style="max-height:260px; overflow-y:auto; margin-bottom:16px; display:flex; flex-direction:column; gap:8px;">
            </div>

            <button class="del-btn" style="width:100%; border-radius:var(--radius-md); font-weight:700; background:rgba(255,255,255,0.06); border-color:var(--border-glass); color:var(--text-sub);" onclick="closeSettleMemberModal()">
                انصراف
            </button>
        </div>
    </div>

    <!-- مودال تایید اختصاصی (جایگزین confirm پیش‌فرض مرورگر در تلگرام) -->
    <div class="modal-overlay" id="confirmActionModal" style="z-index:400;" onclick="if(event.target===this) resolveConfirmModal(false)">
        <div class="modal-card" style="max-width:380px;">
            <div class="modal-header">
                <div class="modal-title">
                    <span>⚠️</span>
                    <span id="confirmModalTitle">تایید عملیات</span>
                </div>
                <button class="modal-close-btn" onclick="resolveConfirmModal(false)">✕</button>
            </div>
            <p id="confirmModalMessage" style="font-size:0.9rem; color:var(--text-main); line-height:1.7; margin-bottom:20px;"></p>
            <div style="display:flex; gap:10px;">
                <button class="btn-primary" id="confirmModalOkBtn" style="flex:1.4;" onclick="resolveConfirmModal(true)">
                    <span>✅ بله، مطمئنم</span>
                </button>
                <button class="del-btn" style="flex:1; height:auto; border-radius:var(--radius-md); font-weight:700; background:rgba(255,255,255,0.06); border-color:var(--border-glass); color:var(--text-sub);" onclick="resolveConfirmModal(false)">
                    <span>انصراف</span>
                </button>
            </div>
        </div>
    </div>

    <script>
        // اتصال به تلگرام وب‌اپ
        const tg = window.Telegram?.WebApp;
        if (tg) {
            try {
                tg.ready();
                tg.expand();
                if (tg.setHeaderColor) tg.setHeaderColor('#080c14');
                if (tg.setBackgroundColor) tg.setBackgroundColor('#080c14');
            } catch(e) {
                console.log('TG Init note:', e);
            }
        }

        // متغیرهای وضعیت کلاینت
        let appState = {
            userId: null,
            userData: null,
            currentGroupId: null,
            expenseMode: 'simple',
            expenseSplitMode: 'equal',
            expenseWeights: {},
            editSplitMode: 'equal',
            editWeights: {},
            selectedFoodCategory: 'all',
            customFoods: [],
            expenseFilter: 'all',
            expenseMemberFilter: 'all',
            expenseRoleFilter: 'any',
            expenseSearch: '',
            settlementFilter: 'all'
        };

        let _toastTimer = null;
        let _confirmResolver = null;

        function escapeHtml(str) {
            if (str === null || str === undefined) return '';
            return String(str)
                .replace(/&/g, '&amp;')
                .replace(/</g, '&lt;')
                .replace(/>/g, '&gt;')
                .replace(/"/g, '&quot;')
                .replace(/'/g, '&#39;');
        }

        function toEnglishDigits(str) {
            if (str === null || str === undefined) return '';
            const fa = '۰۱۲۳۴۵۶۷۸۹';
            const ar = '٠١٢٣٤٥٦٧٨٩';
            return String(str)
                .replace(/[۰-۹]/g, d => fa.indexOf(d))
                .replace(/[٠-٩]/g, d => ar.indexOf(d));
        }

        function parseNum(val) {
            const clean = toEnglishDigits(val || '').replace(/[^\d]/g, '');
            return clean ? parseInt(clean, 10) : 0;
        }

        function parseFloatNum(val) {
            const clean = toEnglishDigits(val || '').replace(/٫/g, '.').replace(/,/g, '.').replace(/[^\d.]/g, '');
            const num = parseFloat(clean);
            return isNaN(num) ? 0 : num;
        }

        function showLiveTomanHint(inputEl, hintId) {
            const hint = document.getElementById(hintId);
            if (!hint || !inputEl) return;
            const val = parseNum(inputEl.value);
            hint.innerText = val > 0 ? ('معادل: ' + formatToman(val)) : '';
        }

        function setQuickAmount(amount) {
            const inp = document.getElementById('expenseAmountInput');
            if (!inp) return;
            inp.value = String(amount);
            showLiveTomanHint(inp, 'addExpAmountHint');
            updateSharePreview();
            if (tg?.HapticFeedback) tg.HapticFeedback.selectionChanged();
        }

        async function runLocked(btn, asyncFn) {
            if (btn && btn.dataset.busy === '1') return;
            let origHtml = '';
            if (btn) {
                btn.dataset.busy = '1';
                btn.disabled = true;
                btn.style.opacity = '0.7';
                origHtml = btn.innerHTML;
                btn.innerHTML = '<span>⏳ در حال انجام...</span>';
            }
            try {
                await asyncFn();
            } finally {
                if (btn) {
                    btn.dataset.busy = '0';
                    btn.disabled = false;
                    btn.style.opacity = '1';
                    btn.innerHTML = origHtml;
                }
            }
        }

        function askConfirm(title, message) {
            return new Promise((resolve) => {
                _confirmResolver = resolve;
                document.getElementById('confirmModalTitle').innerText = title || 'تایید عملیات';
                document.getElementById('confirmModalMessage').innerText = message || '';
                document.getElementById('confirmActionModal').classList.add('active');
                if (tg?.HapticFeedback) tg.HapticFeedback.impactOccurred('medium');
            });
        }

        function resolveConfirmModal(result) {
            document.getElementById('confirmActionModal').classList.remove('active');
            if (_confirmResolver) {
                const fn = _confirmResolver;
                _confirmResolver = null;
                fn(Boolean(result));
            }
        }

        function onExpenseSearchInput(val) {
            appState.expenseSearch = (val || '').trim();
            renderExpensesListOnly();
        }

        function setExpenseFilter(filterName) {
            appState.expenseFilter = filterName;
            renderGroupsTab();
            if (tg?.HapticFeedback) tg.HapticFeedback.selectionChanged();
        }

        function onExpenseMemberFilterChange(val) {
            appState.expenseMemberFilter = val;
            renderGroupsTab();
            if (tg?.HapticFeedback) tg.HapticFeedback.selectionChanged();
        }

        function onExpenseRoleFilterChange(val) {
            appState.expenseRoleFilter = val;
            renderGroupsTab();
            if (tg?.HapticFeedback) tg.HapticFeedback.selectionChanged();
        }

        function resetExpenseFilters() {
            appState.expenseFilter = 'all';
            appState.expenseMemberFilter = 'all';
            appState.expenseRoleFilter = 'any';
            appState.expenseSearch = '';
            renderGroupsTab();
            if (tg?.HapticFeedback) tg.HapticFeedback.notificationOccurred('success');
        }

        function setSettlementFilter(filterName) {
            appState.settlementFilter = filterName;
            renderGroupsTab();
            if (tg?.HapticFeedback) tg.HapticFeedback.selectionChanged();
        }

        // فهرست پیش‌فرض غذاهای کافه دنگ
        const FOOD_DATABASE = [
            { name: "پیتزا پپرونی تند و کش‌دار", emoji: "🍕", cat: "fastfood", desc: "همیشه اولین گزینه دورهمی‌های پایه‌ست!" },
            { name: "چیزبرگر دوبل با سیب‌زمینی سرخ‌کرده", emoji: "🍔", cat: "fastfood", desc: "آبدار و مشتی، هیچکی دست رد به سینه‌ش نمی‌زنه!" },
            { name: "مرغ سوخاری اسپایسی (استریپس)", emoji: "🍗", cat: "fastfood", desc: "ترد، داغ و سیرکننده برای یه جمع چند نفره." },
            { name: "ساندویچ هات‌داگ پنیری تنوری", emoji: "🌭", cat: "fastfood", desc: "سریع، نوستالژیک و پرملات!" },
            { name: "کباب کوبیده نگین‌دار با نان سنگک و ریحان", emoji: "🍢", cat: "traditional", desc: "اصیل‌ترین مزه ایرانی؛ بوی کباب دیوونه می‌کنه!" },
            { name: "جوجه کباب زعفرانی با برنج کته کره", emoji: "🍗", cat: "traditional", desc: "غذای مطمئن و خوش‌طعم که همه عاشقشن." },
            { name: "قورمه‌سبزی جاافتاده با ته‌دیگ زعفرانی", emoji: "🍲", cat: "traditional", desc: "عطر شنبلیله و لیمو عمانی، نجات‌بخش تمام دورهمی‌ها!" },
            { name: "دیزی سنگی مشتی با ترشی و دوغ محلی", emoji: "🥘", cat: "traditional", desc: "کوبیدنش با بچه‌ها خودش یه تفریح جداگانه‌ست!" },
            { name: "وافل نوتلا و موز با توت‌فرنگی تازه", emoji: "🧇", cat: "cafe", desc: "شیرین، انرژی‌بخش و عالی کنار یک فنجون لاته." },
            { name: "کیک شکلاتی خیس با بستنی وانیلی", emoji: "🍰", cat: "cafe", desc: "بمب شکلات برای بالا بردن دوپامین جمع!" },
            { name: "آیس‌کارامل ماکیاتو خنک", emoji: "☕", cat: "cafe", desc: "قهوه خنک با عطر شیرین کارامل، رفع‌کننده هر خستگی." },
            { name: "املت گوجه‌فرنگی قهوه‌خانه‌ای پرپیاز", emoji: "🍳", cat: "traditional", desc: "ساده، اقتصادی، رفاقتی و از همه‌چی خوشمزه‌تر!" }
        ];

        // عدد فرمت شده به تومان
        function formatToman(num) {
            if (num === null || num === undefined) return "۰ تومان";
            return Number(num).toLocaleString('fa-IR') + " تومان";
        }

        // نمایش Toast شناور (با پاکسازی تایمر قبلی)
        function showToast(text) {
            const toast = document.getElementById('toastMessage');
            document.getElementById('toastText').innerText = text;
            toast.classList.add('show');
            if (tg?.HapticFeedback) {
                tg.HapticFeedback.notificationOccurred('success');
            }
            if (_toastTimer) clearTimeout(_toastTimer);
            _toastTimer = setTimeout(() => {
                toast.classList.remove('show');
            }, 2600);
        }

        // کپی متن با Toast
        function copyText(text, label) {
            navigator.clipboard.writeText(text).then(() => {
                showToast((label || 'متن') + ' کپی شد ✨');
            }).catch(() => {
                const input = document.createElement('input');
                input.value = text;
                document.body.appendChild(input);
                input.select();
                document.execCommand('copy');
                document.body.removeChild(input);
                showToast((label || 'متن') + ' کپی شد ✨');
            });
        }

        // تعویض تب‌ها
        function switchTab(tabId) {
            document.querySelectorAll('.tab-content').forEach(el => el.classList.remove('active'));
            document.querySelectorAll('.nav-dock-btn').forEach(el => el.classList.remove('active'));
            
            const targetTab = document.getElementById('tab-' + tabId);
            const targetBtn = document.getElementById('btn-' + tabId);
            if (targetTab) targetTab.classList.add('active');
            if (targetBtn) targetBtn.classList.add('active');

            window.scrollTo({ top: 0, behavior: 'smooth' });

            if (tg?.HapticFeedback) {
                tg.HapticFeedback.selectionChanged();
            }

            if (tabId === 'groups') renderGroupsTab();
            if (tabId === 'shopping') renderShoppingList();
            if (tabId === 'add-expense') prepareExpenseForm();
            if (tabId === 'food') renderCustomFoodsList();
        }

        function extractTelegramUserId() {
            // ۱. بررسی پارامتر URL (?user_id=...)
            try {
                const urlParams = new URLSearchParams(window.location.search);
                const qUid = urlParams.get('user_id');
                if (qUid && /^\d+$/.test(qUid)) return parseInt(qUid);
            } catch(e) {}

            // ۲. آبجکت تلگرام وب‌اپ (initDataUnsafe)
            if (window.Telegram?.WebApp?.initDataUnsafe?.user?.id) {
                return window.Telegram.WebApp.initDataUnsafe.user.id;
            }

            // ۳. پارس مستقیم رشته خام initData
            if (window.Telegram?.WebApp?.initData) {
                try {
                    const params = new URLSearchParams(window.Telegram.WebApp.initData);
                    const userStr = params.get('user');
                    if (userStr) {
                        const u = JSON.parse(userStr);
                        if (u && u.id) return parseInt(u.id);
                    }
                } catch(e) {}
            }

            // ۴. بررسی هش URL برای تلگرام وب (#tgWebAppData=...)
            if (window.location.hash) {
                try {
                    const hashStr = window.location.hash.replace(/^#/, '');
                    const hParams = new URLSearchParams(hashStr);
                    const tgData = hParams.get('tgWebAppData');
                    if (tgData) {
                        const inner = new URLSearchParams(tgData);
                        const userStr = inner.get('user');
                        if (userStr) {
                            const u = JSON.parse(userStr);
                            if (u && u.id) return parseInt(u.id);
                        }
                    }
                } catch(e) {}
            }

            // ۵. بررسی حافظه مرورگر از سشن قبلی
            try {
                const saved = localStorage.getItem('dong_cafe_user_id');
                if (saved && /^\d+$/.test(saved)) return parseInt(saved);
            } catch(e) {}

            return null;
        }

        // بارگذاری داده‌ها از بک‌اند
        async function loadData(isManual = false) {
            const refreshBtn = document.getElementById('refreshBtn');
            if (refreshBtn) refreshBtn.classList.add('spinning');
            try {
                const foundUid = extractTelegramUserId();
                if (foundUid) {
                    appState.userId = parseInt(foundUid);
                    try { localStorage.setItem('dong_cafe_user_id', foundUid.toString()); } catch(e) {}
                }

                let url = '/api/app/user_data?_t=' + Date.now();
                if (appState.userId) {
                    url += '&user_id=' + appState.userId;
                }

                const urlParams = new URLSearchParams(window.location.search);
                const qGroupId = urlParams.get('group_id');
                if (!appState.currentGroupId && qGroupId) {
                    appState.currentGroupId = parseInt(qGroupId);
                }

                const headers = { 'Content-Type': 'application/json' };
                if (appState.userId) {
                    headers['X-User-Id'] = appState.userId.toString();
                }
                if (window.Telegram?.WebApp?.initData) {
                    headers['X-Telegram-Init-Data'] = window.Telegram.WebApp.initData;
                }

                const res = await fetch(url, { headers, cache: 'no-store' });
                if (!res.ok) throw new Error('خطا در دریافت اطلاعات');
                const data = await res.json();

                if (!data.user) {
                    document.getElementById('userNameHeader').innerText = 'نیاز به ورود';
                    document.getElementById('cardsListContainer').innerHTML = `
                        <div class="empty-state" style="padding:24px;">
                            <div class="empty-icon">🔒</div>
                            <p style="margin-bottom:12px;">${escapeHtml(data.error || 'برای مشاهده حساب‌ها، مینی‌اپ را از داخل ربات تلگرام باز کنید.')}</p>
                            <button class="copy-btn" onclick="loadData(true)">🔄 تلاش مجدد</button>
                        </div>
                    `;
                    document.getElementById('dashboardGroupsListContainer').innerHTML = '';
                    return;
                }

                appState.userData = data;
                appState.customFoods = data.custom_foods || [];
                appState.userId = parseInt(data.user.id);
                try { localStorage.setItem('dong_cafe_user_id', data.user.id.toString()); } catch(e) {}

                document.getElementById('userNameHeader').innerText = data.user.calling_name || data.user.full_name || 'کاربر گرامی';
                const hdrImg = document.getElementById('userFunAvatarImg');
                const hdrDot = document.getElementById('userStatusDot');
                if (hdrImg && data.user.fun_avatar_url) {
                    hdrImg.src = data.user.fun_avatar_url;
                    hdrImg.style.display = 'inline-block';
                    if (hdrDot) hdrDot.style.display = 'none';
                } else if (hdrImg) {
                    hdrImg.style.display = 'none';
                    if (hdrDot) hdrDot.style.display = 'inline-block';
                }

                renderDashboard(data);
                renderCustomFoodsList();

                if (data.groups && data.groups.length > 0) {
                    if (!appState.currentGroupId || !data.groups.some(g => g.id === appState.currentGroupId)) {
                        appState.currentGroupId = data.groups[0].id;
                    }
                }

                // به‌روزرسانی آنی تب باز فعلی با داده‌های جدید
                const activeTabEl = document.querySelector('.tab-content.active');
                if (activeTabEl) {
                    if (activeTabEl.id === 'tab-groups') renderGroupsTab();
                    else if (activeTabEl.id === 'tab-shopping') renderShoppingList();
                    else if (activeTabEl.id === 'tab-food') renderCustomFoodsList();
                }

                if (isManual) showToast('اطلاعات به‌روز شد ☕');
            } catch (err) {
                console.error(err);
                document.getElementById('userNameHeader').innerText = 'خطا در ارتباط';
                document.getElementById('dashboardGroupsListContainer').innerHTML = `
                    <div class="empty-state" style="padding:20px;">
                        <p style="margin-bottom:10px;">⚠️ اتصال به سرور برقرار نشد.</p>
                        <button class="copy-btn" onclick="loadData(true)">🔄 تلاش مجدد</button>
                    </div>
                `;
            } finally {
                if (refreshBtn) refreshBtn.classList.remove('spinning');
            }
        }

        function jumpToGroup(groupId) {
            appState.currentGroupId = groupId;
            switchTab('groups');
        }

        // رندر صفحه داشبورد
        function renderDashboard(data) {
            const stats = data.overall_stats || { total_creditor: 0, total_debtor: 0, net_total: 0 };
            document.getElementById('statCreditor').innerText = formatToman(stats.total_creditor);
            document.getElementById('statDebtor').innerText = formatToman(stats.total_debtor);
            
            const netEl = document.getElementById('statNetTotal');
            if (stats.net_total > 0) {
                netEl.innerText = '+' + formatToman(stats.net_total);
                netEl.style.color = 'var(--emerald-main)';
            } else if (stats.net_total < 0) {
                netEl.innerText = formatToman(stats.net_total);
                netEl.style.color = 'var(--rose-main)';
            } else {
                netEl.innerText = 'بی‌حساب و صاف ✨';
                netEl.style.color = 'var(--gold-primary)';
            }

            if (data.daily_quote) {
                document.getElementById('dailyQuoteText').innerText = data.daily_quote;
            }

            // خلاصه وضعیت کاربر در هر گروه روی داشبورد
            const grpContainer = document.getElementById('dashboardGroupsListContainer');
            const myUid = data.user?.id;
            if (grpContainer) {
                if (!data.groups || data.groups.length === 0) {
                    grpContainer.innerHTML = `
                        <div class="empty-state" style="padding:16px;">
                            <p>هنوز عضو هیچ گروهی نیستی — از ربات یک گروه بساز یا با لینک دعوت عضو شو.</p>
                        </div>
                    `;
                } else {
                    grpContainer.innerHTML = data.groups.map(g => {
                        const myStat = (g.balances?.member_stats || []).find(s => s.user?.id === myUid);
                        const net = myStat ? (myStat.net || 0) : 0;
                        let netBadge = '<span style="color:var(--gold-primary); font-weight:800; font-size:0.84rem;">⚪ صاف</span>';
                        if (net > 0) netBadge = `<span style="color:var(--emerald-main); font-weight:800; font-size:0.86rem;">🟢 +${formatToman(net)}</span>`;
                        else if (net < 0) netBadge = `<span style="color:var(--rose-main); font-weight:800; font-size:0.86rem;">🔴 ${formatToman(Math.abs(net))} بدهی</span>`;
                        return `
                            <div class="item-row" style="cursor:pointer; padding:12px 14px;" onclick="jumpToGroup(${g.id})">
                                <div>
                                    <div style="font-size:0.94rem; font-weight:800;">🏕️ ${escapeHtml(g.title)}</div>
                                    <div style="font-size:0.74rem; color:var(--text-sub); margin-top:2px;">${(g.members || []).length} عضو • ${(g.expenses || []).length} هزینه فعال</div>
                                </div>
                                <div style="display:flex; align-items:center; gap:8px;">
                                    ${netBadge}
                                    <span style="color:var(--text-muted); font-size:0.85rem;">❮</span>
                                </div>
                            </div>
                        `;
                    }).join('');
                }
            }

            // رندر کارت‌های بانکی با امکان کپی، تغییر پیش‌فرض و حذف
            const cardsContainer = document.getElementById('cardsListContainer');
            if (data.cards && data.cards.length > 0) {
                let html = '';
                data.cards.forEach(c => {
                    const cleanNum = String(c.card_number || '').replace(/\D/g, '');
                    const formatted = cleanNum.replace(/(\d{4})/g, '$1 ').trim();
                    html += `
                        <div class="bank-card">
                            <div class="bank-card-top">
                                <div class="bank-name-badge">
                                    <span>🏦</span>
                                    <span>${escapeHtml(c.bank_name || 'بانک')}</span>
                                </div>
                                <div style="display:flex; align-items:center; gap:6px;">
                                    ${c.is_default
                                        ? '<span style="font-size:0.75rem; color:#fef08a; font-weight:700;">★ کارت اصلی</span>'
                                        : `<button type="button" class="copy-btn" style="padding:3px 8px; font-size:0.72rem;" onclick="setDefaultCard(${c.id})">☆ انتخاب اصلی</button>`}
                                    <button type="button" class="del-btn" style="width:26px; height:26px; font-size:0.75rem;" onclick="deleteCard(${c.id})" title="حذف کارت">🗑️</button>
                                </div>
                            </div>
                            <div class="card-number-box">
                                <span class="selectable">${formatted}</span>
                                <button class="copy-btn" onclick="copyText('${cleanNum}', 'شماره کارت')">کپی</button>
                            </div>
                        </div>
                    `;
                });
                cardsContainer.innerHTML = html;
            } else {
                cardsContainer.innerHTML = `
                    <div class="empty-state">
                        <div class="empty-icon">💳</div>
                        <p>هنوز شماره کارتی ثبت نکردی!</p>
                        <button class="copy-btn" style="margin-top:10px;" onclick="openAddCardModal()">➕ ثبت اولین کارت</button>
                    </div>
                `;
            }
        }

        function getActiveFilteredExpenses(currentGroup) {
            const allExpenses = currentGroup.expenses || [];
            const myUid = appState.userId ? parseInt(appState.userId) : null;
            const memberStats = currentGroup.balances?.member_stats || [];
            const netCreditorUids = new Set(memberStats.filter(m => (m.net || 0) > 0.5).map(m => m.user.id));
            const netDebtorUids = new Set(memberStats.filter(m => (m.net || 0) < -0.5).map(m => m.user.id));

            let filtered = allExpenses.filter(e => {
                if (appState.expenseFilter === 'creditor_me') return myUid && e.payer_id === myUid && !e.is_settlement;
                if (appState.expenseFilter === 'debtor_me') return myUid && e.payer_id !== myUid && (e.shares || []).some(s => s.user_id === myUid) && !e.is_settlement;
                if (appState.expenseFilter === 'group_creditors') return netCreditorUids.has(e.payer_id);
                if (appState.expenseFilter === 'group_debtors') return (e.shares || []).some(s => netDebtorUids.has(s.user_id));
                if (appState.expenseFilter === 'settlement') return Boolean(e.is_settlement);
                return true;
            });

            if (appState.expenseMemberFilter && appState.expenseMemberFilter !== 'all') {
                const targetUid = parseInt(appState.expenseMemberFilter);
                const role = appState.expenseRoleFilter || 'any';
                filtered = filtered.filter(e => {
                    const isPayer = (e.payer_id === targetUid);
                    const isDebtor = (e.shares || []).some(s => s.user_id === targetUid) && (!isPayer || (e.shares || []).length > 1);
                    if (role === 'creditor') return isPayer;
                    if (role === 'debtor') return isDebtor && !isPayer;
                    return isPayer || isDebtor;
                });
            }

            if (appState.expenseSearch) {
                const q = appState.expenseSearch.toLowerCase();
                filtered = filtered.filter(e =>
                    String(e.title || '').toLowerCase().includes(q) ||
                    String(e.payer_name || '').toLowerCase().includes(q)
                );
            }
            return filtered;
        }

        function renderExpensesListOnly() {
            const data = appState.userData;
            if (!data || !data.groups) return;
            const currentGroup = data.groups.find(g => g.id === appState.currentGroupId) || data.groups[0];
            if (!currentGroup) return;

            const container = document.getElementById('expensesListContainer');
            const countEl = document.getElementById('expensesFilterCountLabel');
            if (!container) return;

            const allExpenses = currentGroup.expenses || [];
            const filteredExpenses = getActiveFilteredExpenses(currentGroup);
            const myUid = appState.userId ? parseInt(appState.userId) : null;

            if (countEl) {
                countEl.innerText = `نمایش ${filteredExpenses.length} از ${allExpenses.length} هزینه`;
            }

            let html = '';
            if (filteredExpenses.length > 0) {
                filteredExpenses.forEach(e => {
                    const sharesCount = (e.shares && e.shares.length) ? `${e.shares.length} نفر سهیم/بدهکار` : 'سهیم بین اعضا';
                    const isPayer = (e.payer_id === myUid);
                    const myShare = (e.shares || []).find(s => s.user_id === myUid);
                    
                    let userRoleBadge = '';
                    if (!e.is_settlement) {
                        if (isPayer) {
                            userRoleBadge = `<span style="background:rgba(16,185,129,0.14); border:1px solid rgba(16,185,129,0.35); color:var(--emerald-main); font-size:0.7rem; padding:2px 7px; border-radius:6px; font-weight:700;">🟢 شما طلبکارید</span>`;
                        } else if (myShare) {
                            userRoleBadge = `<span style="background:rgba(239,68,68,0.14); border:1px solid rgba(239,68,68,0.35); color:var(--rose-main); font-size:0.7rem; padding:2px 7px; border-radius:6px; font-weight:700;">🔴 دنگ شما: ${formatToman(myShare.share_amount)}</span>`;
                        }
                    }

                    if (e.is_settlement) {
                        html += `
                            <div class="item-row" style="background:rgba(16,185,129,0.06); border-color:rgba(16,185,129,0.25);">
                                <div style="display:flex; flex-direction:column; gap:3px;">
                                    <div style="font-size:0.94rem; font-weight:800; color:var(--emerald-main);">🟢 ${escapeHtml(e.title)}</div>
                                    <div style="font-size:0.78rem; color:var(--text-sub);">واریزکننده: <strong>${escapeHtml(e.payer_name)}</strong> • تسویه حساب بدهی</div>
                                </div>
                                <div style="display:flex; align-items:center; gap:8px;">
                                    <div class="item-price" style="color:var(--emerald-main);">${formatToman(e.amount)}</div>
                                    <span style="font-size:0.72rem; background:rgba(16,185,129,0.15); color:var(--emerald-main); padding:2px 8px; border-radius:10px; font-weight:700;">تسویه شده</span>
                                </div>
                            </div>
                        `;
                    } else {
                        const cmtCount = (e.comments || []).length;
                        const cmtBadge = cmtCount > 0 ? `<span style="background:rgba(245,158,11,0.14); border:1px solid rgba(245,158,11,0.35); color:var(--gold-primary); font-size:0.7rem; padding:2px 7px; border-radius:6px; font-weight:700;">💬 ${cmtCount}</span>` : '';
                        html += `
                            <div class="item-row" style="cursor:pointer;" onclick="openEditExpenseModal(${e.id}, ${currentGroup.id})">
                                <div style="display:flex; flex-direction:column; gap:4px; min-width:0; flex:1;">
                                    <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
                                        <span style="font-size:0.95rem; font-weight:800;">${escapeHtml(e.title)}</span>
                                        ${userRoleBadge}
                                        ${cmtBadge}
                                    </div>
                                    <div style="font-size:0.78rem; color:var(--text-sub);">
                                        پرداخت‌کننده (طلبکار): <strong style="color:#ffffff;">${escapeHtml(e.payer_name)}</strong> • ${sharesCount}
                                    </div>
                                </div>
                                <div style="display:flex; align-items:center; gap:6px; flex-shrink:0;">
                                    <div class="item-price">${formatToman(e.amount)}</div>
                                    <button class="del-btn" onclick="event.stopPropagation(); repeatExpense(${e.id}, ${currentGroup.id})" style="color:var(--emerald-main); border-color:rgba(16,185,129,0.45); background:rgba(16,185,129,0.1); width:28px; height:28px; font-size:0.8rem;" title="تکرار هزینه">🔁</button>
                                    <button class="del-btn" onclick="event.stopPropagation(); openEditExpenseModal(${e.id}, ${currentGroup.id})" style="color:var(--gold-primary); border-color:var(--gold-primary); background:rgba(217,160,82,0.1); width:28px; height:28px; font-size:0.8rem;" title="ویرایش هزینه">✏️</button>
                                </div>
                            </div>
                        `;
                    }
                });
            } else if (allExpenses.length > 0) {
                html += `
                    <div style="background:var(--bg-inner); border:1px dashed var(--border-glass); border-radius:var(--radius-md); padding:22px 14px; text-align:center; color:var(--text-sub); font-size:0.86rem;">
                        🔍 هیچ هزینه‌ای با فیلتر یا جستجوی انتخابی شما یافت نشد!
                        <div style="margin-top:10px;">
                            <button class="copy-btn" onclick="resetExpenseFilters()" style="margin:0 auto; padding:6px 14px;">🔄 پاک کردن فیلترها و مشاهده همه</button>
                        </div>
                    </div>
                `;
            } else {
                html += `
                    <div style="background:var(--bg-inner); border:1px solid var(--border-glass); border-radius:var(--radius-md); padding:18px; text-align:center; color:var(--text-sub); font-size:0.86rem;">
                        هنوز هزینه‌ای در این دوره ثبت نشده است.
                        <div style="margin-top:10px;">
                            <button class="copy-btn" onclick="switchTab('add-expense')" style="margin:0 auto;">💸 ثبت اولین هزینه</button>
                        </div>
                    </div>
                `;
            }
            container.innerHTML = html;
        }

        // رندر تب گروه‌ها
        function renderGroupsTab() {
            const data = appState.userData;
            if (!data || !data.groups || data.groups.length === 0) {
                document.getElementById('groupsChipsContainer').innerHTML = '';
                document.getElementById('activeGroupDetailCard').innerHTML = `
                    <div class="empty-state">
                        <div class="empty-icon">👥</div>
                        <p>شما هنوز عضو هیچ گروهی نیستید!</p>
                    </div>
                `;
                return;
            }

            // چیپ‌های انتخاب گروه
            let chipsHtml = '';
            data.groups.forEach(g => {
                const activeCls = g.id === appState.currentGroupId ? 'active' : '';
                chipsHtml += `
                    <div class="group-chip ${activeCls}" onclick="selectGroup(${g.id})">
                        <span>📁</span>
                        <span>${escapeHtml(g.title)}</span>
                    </div>
                `;
            });
            document.getElementById('groupsChipsContainer').innerHTML = chipsHtml;

            const currentGroup = data.groups.find(g => g.id === appState.currentGroupId) || data.groups[0];
            if (!currentGroup) return;

            let groupHtml = `
                <div class="card">
                    <div class="card-header">
                        <div>
                            <div class="card-title">🏕️ ${escapeHtml(currentGroup.title)}</div>
                            <div style="font-size:0.78rem; color:var(--text-sub); margin-top:3px;">
                                ${currentGroup.members.length} عضو • مجموع هزینه: <strong style="color:var(--gold-primary);">${formatToman(currentGroup.balances?.total_spent || 0)}</strong>
                            </div>
                        </div>
                        <button class="copy-btn" onclick="copyInviteLink('${escapeHtml(currentGroup.invite_code)}')">💌 لینک دعوت</button>
                    </div>
            `;

            // بخش تسویه حساب بدهی‌ها
            const allSettlements = currentGroup.balances?.settlements || [];
            const myUid = appState.userId ? parseInt(appState.userId) : null;
            let meReceiveCount = 0;
            let mePayCount = 0;
            if (myUid) {
                allSettlements.forEach(s => {
                    const toId = s.to_user_id || s.to_user?.id;
                    const fromId = s.from_user_id || s.from_user?.id;
                    if (toId == myUid) meReceiveCount++;
                    if (fromId == myUid) mePayCount++;
                });
            }

            let filteredSettlements = allSettlements.filter(s => {
                const toId = s.to_user_id || s.to_user?.id;
                const fromId = s.from_user_id || s.from_user?.id;
                if (appState.settlementFilter === 'me_receive') return toId == myUid;
                if (appState.settlementFilter === 'me_pay') return fromId == myUid;
                return true;
            });

            groupHtml += `
                    <!-- بخش تسویه حساب بدهی‌ها -->
                    <div style="margin-top:18px;">
                        <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:12px; flex-wrap:wrap; gap:8px;">
                            <div style="font-size:0.94rem; font-weight:800; color:var(--gold-primary);">
                                ⚖️ فرمول تسویه حساب بدهی‌ها:
                            </div>
                            <div style="display:flex; gap:6px;">
                                <button class="copy-btn" style="background:rgba(217,160,82,0.15); color:var(--gold-primary); border-color:var(--gold-primary); padding:4px 8px; font-size:0.75rem;" onclick="openSettleMemberModal(${currentGroup.id})">
                                    👤 صفر کردن حساب یک فرد
                                </button>
                                <button class="copy-btn" style="background:rgba(239,68,68,0.12); color:var(--rose-main); border-color:var(--rose-main); padding:4px 8px; font-size:0.75rem;" onclick="confirmSettleGroup(${currentGroup.id})">
                                    🔄 صفر کردن کلی
                                </button>
                            </div>
                        </div>

                        ${allSettlements.length > 0 ? `
                            <div style="display:flex; gap:6px; overflow-x:auto; padding-bottom:6px; margin-bottom:10px; scrollbar-width:none;">
                                <button class="filter-chip ${appState.settlementFilter === 'all' ? 'active' : ''}" onclick="setSettlementFilter('all')">
                                    همه تسویه‌ها (${allSettlements.length})
                                </button>
                                <button class="filter-chip green ${appState.settlementFilter === 'me_receive' ? 'active' : ''}" onclick="setSettlementFilter('me_receive')">
                                    🟢 طلب‌های من / دریافتی (${meReceiveCount})
                                </button>
                                <button class="filter-chip red ${appState.settlementFilter === 'me_pay' ? 'active' : ''}" onclick="setSettlementFilter('me_pay')">
                                    🔴 بدهی‌های من / پرداختی (${mePayCount})
                                </button>
                            </div>
                        ` : ''}
            `;

            if (filteredSettlements.length > 0) {
                filteredSettlements.forEach((s, sIdx) => {
                    const fromUser = s.from_user || {};
                    const toUser = s.to_user || {};
                    const fromName = s.from_name || fromUser.display_name || fromUser.nickname || fromUser.calling_name || fromUser.full_name || 'عضو';
                    const toName = s.to_name || toUser.display_name || toUser.nickname || toUser.calling_name || toUser.full_name || 'عضو';
                    const toUserCard = s.to_card;
                    const toUserCardFormatted = s.to_card_formatted || (toUserCard ? String(toUserCard).replace(/(\d{4})/g, '$1 ').trim() : '');
                    const fromId = fromUser.id || s.from_user_id;
                    const toId = toUser.id || s.to_user_id;
                    
                    groupHtml += `
                        <div class="item-row" style="flex-direction:column; align-items:stretch; gap:12px; padding:16px; margin-bottom:12px;">
                            <div style="display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:8px;">
                                <div style="font-size:0.98rem; font-weight:800;">
                                    <span style="color:var(--rose-main);">${escapeHtml(fromName)}</span>
                                    <span style="color:var(--text-sub); font-size:0.84rem; margin:0 6px;">بدهد به ➔</span>
                                    <span style="color:var(--emerald-main);">${escapeHtml(toName)}</span>
                                    ${s.is_ex_member ? '<span style="background:rgba(239,68,68,0.12); border:1px solid rgba(239,68,68,0.4); color:var(--rose-main); font-size:0.68rem; padding:2px 6px; border-radius:4px; margin-right:6px; font-weight:700;">🔒 تسویه مستقیم عضو سابق</span>' : ''}
                                </div>
                                <div class="item-price" style="font-size:1.1rem;">${formatToman(s.amount)}</div>
                            </div>
                            ${toUserCard ? `
                                <div style="display:flex; align-items:center; justify-content:space-between; background:rgba(8,12,20,0.7); padding:10px 14px; border-radius:var(--radius-md); border:1px solid var(--border-glass);">
                                    <div style="font-size:0.82rem; color:var(--text-sub); display:flex; align-items:center; gap:8px;">
                                        <span>💳 شماره کارت:</span>
                                        <span class="selectable" style="font-family:monospace; direction:ltr; unicode-bidi:embed; font-size:0.98rem; color:#ffffff; font-weight:800; letter-spacing:1.5px;">${escapeHtml(toUserCardFormatted)}</span>
                                    </div>
                                    <button class="copy-btn" onclick="copyText('${escapeHtml(toUserCard)}', 'شماره کارت')">کپی کارت</button>
                                </div>
                            ` : `
                                <div style="font-size:0.78rem; color:var(--text-muted);">
                                    (شماره کارت طلبکار هنوز ثبت نشده است)
                                </div>
                            `}
                            <div style="display:flex; gap:8px; margin-top:6px;">
                                <button class="btn-primary" style="flex:1; padding:7px 10px; font-size:0.8rem; background:linear-gradient(135deg, #10b981 0%, #059669 100%); box-shadow:0 3px 10px rgba(16,185,129,0.25);" onclick="settleDebtDirect(${currentGroup.id}, ${fromId}, ${toId}, ${s.amount})">
                                    ✅ تایید و تسویه بدهی
                                </button>
                                <button class="btn-secondary" style="flex:1; padding:7px 10px; font-size:0.8rem; border:1px solid var(--border-glass); background:rgba(255,255,255,0.04); color:var(--text-main); border-radius:var(--radius-md); cursor:pointer;" onclick="notifyPaymentDirect(${currentGroup.id}, ${fromId}, ${toId}, ${s.amount})">
                                    💸 اعلام واریز به طلبکار
                                </button>
                            </div>
                        </div>
                    `;
                });
            } else if (allSettlements.length > 0) {
                groupHtml += `
                    <div style="background:var(--bg-inner); border:1px dashed var(--border-glass); border-radius:var(--radius-md); padding:14px; text-align:center; color:var(--text-sub); font-size:0.84rem;">
                        هیچ تسویه‌ای در این دسته‌بندی وجود ندارد ✨
                    </div>
                `;
            } else {
                groupHtml += `
                    <div style="background:var(--bg-inner); border:1px solid var(--border-glass); border-radius:var(--radius-md); padding:14px; text-align:center; color:var(--emerald-main); font-size:0.9rem; font-weight:700;">
                        ✨ تمام حساب‌ها در این گروه صاف و تسویه است!
                    </div>
                `;
            }

            // ۲. بخش هزینه‌ها و فاکتورهای گروه به همراه ابزار جستجو و فیلتر بدهکار / طلبکار
            const allExpenses = currentGroup.expenses || [];
            const memberStats = currentGroup.balances?.member_stats || [];

            let countAll = allExpenses.length;
            let countCreditorMe = 0;
            let countDebtorMe = 0;
            let countSettlements = 0;

            allExpenses.forEach(e => {
                if (e.is_settlement) countSettlements++;
                if (myUid) {
                    if (e.payer_id === myUid && !e.is_settlement) countCreditorMe++;
                    if (e.payer_id !== myUid && (e.shares || []).some(s => s.user_id === myUid) && !e.is_settlement) countDebtorMe++;
                }
            });

            const filteredExpenses = getActiveFilteredExpenses(currentGroup);

            let memberOptionsHtml = '';
            (currentGroup.members || []).forEach(m => {
                const stat = memberStats.find(s => s.user.id === m.id);
                const net = stat ? (stat.net || 0) : 0;
                let statusLabel = '⚪ صاف';
                if (net > 0) statusLabel = '🟢 طلبکار';
                else if (net < 0) statusLabel = '🔴 بدهکار';
                const mName = m.display_name || m.nickname || m.full_name || 'عضو';
                const isSelected = appState.expenseMemberFilter == m.id ? 'selected' : '';
                memberOptionsHtml += `<option value="${m.id}" ${isSelected}>${escapeHtml(mName)} (${statusLabel})</option>`;
            });

            const hasActiveFilters = (appState.expenseFilter !== 'all' || appState.expenseMemberFilter !== 'all' || appState.expenseRoleFilter !== 'any' || appState.expenseSearch !== '');

            groupHtml += `
                    <div style="margin-top:22px;">
                        <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:12px; flex-wrap:wrap; gap:8px;">
                            <div style="font-size:0.94rem; font-weight:800; color:var(--gold-primary);">
                                💸 هزینه‌ها و فاکتورهای گروه:
                            </div>
                            ${hasActiveFilters ? `
                                <button class="copy-btn" style="padding:4px 8px; font-size:0.74rem; background:rgba(239,68,68,0.1); color:var(--rose-main); border-color:rgba(239,68,68,0.3);" onclick="resetExpenseFilters()">
                                    ✕ پاک کردن فیلترها
                                </button>
                            ` : ''}
                        </div>

                        <!-- جعبه ابزار جستجو و فیلتر بدهکار / طلبکار -->
                        <div style="background:var(--bg-inner); border:1px solid var(--border-glass); border-radius:var(--radius-md); padding:12px; margin-bottom:14px;">
                            <div style="margin-bottom:10px;">
                                <input type="text" id="expenseSearchInput" class="form-control" style="padding:8px 12px; font-size:0.84rem;" placeholder="🔍 جستجو در عنوان هزینه یا نام پرداخت‌کننده..." value="${escapeHtml(appState.expenseSearch)}" oninput="onExpenseSearchInput(this.value)">
                            </div>

                            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
                                <div style="font-size:0.78rem; color:var(--text-sub); font-weight:700;">
                                    🎯 فیلتر سریع بدهکار و طلبکار:
                                </div>
                                <div id="expensesFilterCountLabel" style="font-size:0.74rem; color:var(--text-muted);">
                                    نمایش ${filteredExpenses.length} از ${allExpenses.length} هزینه
                                </div>
                            </div>
                            
                            <!-- چیپ‌های فیلتر سریع -->
                            <div style="display:flex; gap:6px; overflow-x:auto; padding-bottom:8px; scrollbar-width:none;">
                                <button class="filter-chip ${appState.expenseFilter === 'all' ? 'active' : ''}" onclick="setExpenseFilter('all')">
                                    همه (${countAll})
                                </button>
                                <button class="filter-chip green ${appState.expenseFilter === 'creditor_me' ? 'active' : ''}" onclick="setExpenseFilter('creditor_me')">
                                    🟢 طلب‌های من (${countCreditorMe})
                                </button>
                                <button class="filter-chip red ${appState.expenseFilter === 'debtor_me' ? 'active' : ''}" onclick="setExpenseFilter('debtor_me')">
                                    🔴 بدهی‌های من (${countDebtorMe})
                                </button>
                                <button class="filter-chip green ${appState.expenseFilter === 'group_creditors' ? 'active' : ''}" onclick="setExpenseFilter('group_creditors')">
                                    👑 خرج‌های طلبکاران
                                </button>
                                <button class="filter-chip red ${appState.expenseFilter === 'group_debtors' ? 'active' : ''}" onclick="setExpenseFilter('group_debtors')">
                                    💸 سهم‌های بدهکاران
                                </button>
                                <button class="filter-chip ${appState.expenseFilter === 'settlement' ? 'active' : ''}" onclick="setExpenseFilter('settlement')">
                                    🤝 تسویه‌ها (${countSettlements})
                                </button>
                            </div>

                            <!-- فیلتر پیشرفته بر اساس شخص و نقش بدهکار/طلبکار -->
                            <div style="display:grid; grid-template-columns:1.3fr 1fr; gap:8px; margin-top:8px; border-top:1px solid rgba(255,255,255,0.06); padding-top:10px;">
                                <div>
                                    <label style="font-size:0.74rem; color:var(--text-muted); display:block; margin-bottom:4px;">👤 فیلتر شخص عضو:</label>
                                    <select id="expenseMemberFilterSelect" class="form-control" style="padding:6px 10px; font-size:0.78rem; height:36px;" onchange="onExpenseMemberFilterChange(this.value)">
                                        <option value="all">همه اعضای گروه</option>
                                        ${memberOptionsHtml}
                                    </select>
                                </div>
                                <div>
                                    <label style="font-size:0.74rem; color:var(--text-muted); display:block; margin-bottom:4px;">⚖️ نقش شخص:</label>
                                    <select id="expenseRoleFilterSelect" class="form-control" style="padding:6px 10px; font-size:0.78rem; height:36px;" onchange="onExpenseRoleFilterChange(this.value)">
                                        <option value="any" ${appState.expenseRoleFilter === 'any' ? 'selected' : ''}>هر دو نقش</option>
                                        <option value="creditor" ${appState.expenseRoleFilter === 'creditor' ? 'selected' : ''}>فقط طلبکار (واریزکننده)</option>
                                        <option value="debtor" ${appState.expenseRoleFilter === 'debtor' ? 'selected' : ''}>فقط بدهکار (سهیم در دنگ)</option>
                                    </select>
                                </div>
                            </div>
                        </div>

                        <div id="expensesListContainer"></div>
            `;

            // لیست اعضا و تراز فردی
            groupHtml += `
                    <div style="margin-top:22px;">
                        <div style="font-size:0.94rem; font-weight:800; margin-bottom:10px; color:var(--gold-primary);">
                            👥 وضعیت اعضا و دنگ‌ها:
                        </div>
            `;

            memberStats.forEach(m => {
                const net = m.net || 0;
                let netText = '۰';
                let netColor = 'var(--gold-primary)';
                if (net > 0) {
                    netText = '+' + formatToman(net);
                    netColor = 'var(--emerald-main)';
                } else if (net < 0) {
                    netText = formatToman(net);
                    netColor = 'var(--rose-main)';
                }

                const uObj = m.user || {};
                const avUrl = uObj.fun_avatar_url || '';
                const avHtml = avUrl
                    ? `<img src="${escapeHtml(avUrl)}" alt="" style="width:36px; height:36px; border-radius:50%; object-fit:cover; border:1px solid rgba(245,158,11,0.4); flex-shrink:0;">`
                    : `<div style="width:36px; height:36px; border-radius:50%; background:rgba(245,158,11,0.15); display:flex; align-items:center; justify-content:center; font-size:1rem; flex-shrink:0;">${escapeHtml(uObj.fun_avatar || '👤')}</div>`;
                const fTitleHtml = uObj.fun_title ? `<div style="font-size:0.72rem; color:var(--gold-primary); font-weight:700;">${escapeHtml(uObj.fun_title)}</div>` : '';
                groupHtml += `
                    <div class="item-row">
                        <div style="display:flex; align-items:center; gap:10px; min-width:0; flex:1;">
                            ${avHtml}
                            <div style="display:flex; flex-direction:column; gap:2px; min-width:0;">
                                <div style="font-size:0.94rem; font-weight:800;">${escapeHtml(uObj.display_name || uObj.full_name || 'عضو')}</div>
                                ${fTitleHtml}
                                <div style="font-size:0.76rem; color:var(--text-sub);">پرداختی: ${formatToman(m.paid)} | سهم: ${formatToman(m.owed)}</div>
                            </div>
                        </div>
                        <div style="font-size:0.98rem; font-weight:800; color:${netColor}; flex-shrink:0;">${netText}</div>
                    </div>
                `;
            });

            groupHtml += `
                    </div>
                </div>
            `;

            document.getElementById('activeGroupDetailCard').innerHTML = groupHtml;
            renderExpensesListOnly();
        }

        function selectGroup(groupId) {
            appState.currentGroupId = groupId;
            appState.expenseSearch = '';
            renderGroupsTab();
        }

        function copyInviteLink(code) {
            const botUsername = appState.userData?.bot_username || 'ddongg107_bot';
            const link = 'https://t.me/' + botUsername + '?start=join_' + code;
            copyText(link, 'لینک دعوت به گروه');
        }

        function computeWeightedSharesJS(amount, weightMap) {
            const entries = Object.entries(weightMap).filter(([_, w]) => Number(w) > 0);
            if (entries.length === 0 || amount <= 0) return {};
            const totalW = entries.reduce((acc, [_, w]) => acc + Number(w), 0);
            const raw = entries.map(([uid, w]) => [uid, (amount * Number(w)) / totalW]);
            const floored = {};
            let sumFloored = 0;
            raw.forEach(([uid, val]) => {
                const fl = Math.floor(val);
                floored[uid] = fl;
                sumFloored += fl;
            });
            let rem = amount - sumFloored;
            if (rem > 0) {
                raw.sort((a, b) => (b[1] - Math.floor(b[1])) - (a[1] - Math.floor(a[1])));
                for (let i = 0; i < rem && i < raw.length; i++) {
                    floored[raw[i][0]] += 1;
                }
            }
            return floored;
        }

        function setExpenseSplitMode(mode) {
            appState.expenseSplitMode = mode;
            document.getElementById('splitModeEqual').classList.toggle('active', mode === 'equal');
            document.getElementById('splitModeWeighted').classList.toggle('active', mode === 'weighted');
            document.getElementById('splitModeCustom').classList.toggle('active', mode === 'custom');
            renderExpenseMembersList();
        }

        function adjAddExpWeight(uid, delta) {
            const cur = Number(appState.expenseWeights[uid] || 0);
            const nxt = Math.max(0, cur + delta);
            appState.expenseWeights[uid] = nxt;
            renderExpenseMembersList();
        }

        function renderExpenseMembersList(customMap = null) {
            const groupId = parseInt(document.getElementById('expenseGroupSelect').value);
            const group = appState.userData?.groups?.find(g => g.id === groupId);
            if (!group) return;

            const checklist = document.getElementById('expenseMembersChecklist');
            const mode = appState.expenseSplitMode || 'equal';

            if (mode === 'equal') {
                checklist.innerHTML = group.members.map(m => {
                    const checked = customMap ? (customMap[m.id] > 0) : ((appState.expenseWeights[m.id] ?? 1) > 0);
                    const mName = escapeHtml(m.display_name || m.nickname || m.calling_name || m.full_name || 'عضو');
                    return `
                        <label class="member-checkbox-label">
                            <input type="checkbox" class="exp-member-cb" value="${m.id}" ${checked ? 'checked' : ''} onchange="appState.expenseWeights[${m.id}] = this.checked ? 1 : 0; updateSharePreview();">
                            <span>${mName}</span>
                        </label>
                    `;
                }).join('');
            } else if (mode === 'weighted') {
                checklist.innerHTML = group.members.map(m => {
                    const w = Number(appState.expenseWeights[m.id] ?? 1);
                    const mName = escapeHtml(m.display_name || m.nickname || m.calling_name || m.full_name || 'عضو');
                    return `
                        <div style="display:flex; align-items:center; justify-content:space-between; width:100%; background:var(--bg-inner); padding:8px 10px; border-radius:8px; border:1px solid var(--border-glass);">
                            <span style="font-size:0.84rem; font-weight:700;">${mName}</span>
                            <div style="display:flex; align-items:center; gap:8px;">
                                <button type="button" class="copy-btn" style="padding:2px 9px;" onclick="adjAddExpWeight(${m.id}, -1)">−</button>
                                <span style="min-width:28px; text-align:center; font-weight:800; color:${w > 0 ? 'var(--gold-primary)' : 'var(--text-muted)'};">${w}×</span>
                                <button type="button" class="copy-btn" style="padding:2px 9px;" onclick="adjAddExpWeight(${m.id}, 1)">+</button>
                            </div>
                        </div>
                    `;
                }).join('');
            } else {
                const count = group.members.length || 1;
                let total = parseNum(document.getElementById('expenseAmountInput').value);
                if (appState.expenseMode === 'qty') {
                    total = Math.round(parseNum(document.getElementById('expenseUnitPriceInput').value) * parseFloatNum(document.getElementById('expenseQuantityInput').value));
                }
                const defVal = total > 0 ? Math.floor(total / count) : 0;
                checklist.innerHTML = group.members.map(m => {
                    const val = customMap && customMap[m.id] !== undefined ? customMap[m.id] : defVal;
                    const mName = escapeHtml(m.display_name || m.nickname || m.calling_name || m.full_name || 'عضو');
                    return `
                        <div style="display:flex; align-items:center; justify-content:space-between; width:100%; background:var(--bg-inner); padding:6px 10px; border-radius:8px; border:1px solid var(--border-glass); gap:8px;">
                            <span style="font-size:0.84rem; font-weight:700;">${mName}</span>
                            <input type="text" inputmode="numeric" class="form-control exp-custom-share-inp" data-uid="${m.id}" value="${val}" style="width:130px; padding:5px 8px; font-size:0.84rem; text-align:left;" oninput="updateSharePreview()">
                        </div>
                    `;
                }).join('');
            }
            updateSharePreview();
        }

        function prepareExpenseForm(preserveCurrent = false) {
            const data = appState.userData;
            const grpSelect = document.getElementById('expenseGroupSelect');
            const payerSelect = document.getElementById('expensePayerSelect');
            const checklist = document.getElementById('expenseMembersChecklist');

            if (!data || !data.groups || data.groups.length === 0) {
                if (grpSelect) grpSelect.innerHTML = '<option value="">گروهی یافت نشد (ابتدا در ربات بسازید)</option>';
                if (payerSelect) payerSelect.innerHTML = '';
                if (checklist) checklist.innerHTML = '<div style="font-size:0.82rem; color:var(--text-muted); padding:8px;">برای ثبت هزینه ابتدا یک گروه دورهمی در ربات بسازید یا عضو شوید.</div>';
                updateSharePreview();
                return;
            }

            grpSelect.innerHTML = data.groups.map(g => `<option value="${g.id}" ${g.id === appState.currentGroupId ? 'selected' : ''}>${escapeHtml(g.title)}</option>`).join('');
            
            if (!preserveCurrent) {
                appState.expenseSplitMode = 'equal';
                document.getElementById('splitModeEqual').classList.add('active');
                document.getElementById('splitModeWeighted').classList.remove('active');
                document.getElementById('splitModeCustom').classList.remove('active');
                onExpenseGroupChange();
            }
        }

        function repeatExpense(expId, groupId) {
            const group = appState.userData?.groups?.find(g => g.id === groupId);
            const exp = group?.expenses?.find(e => e.id === expId);
            if (!group || !exp) return;

            appState.currentGroupId = groupId;
            switchTab('add-expense');

            document.getElementById('expenseGroupSelect').value = groupId;
            onExpenseGroupChange();

            document.getElementById('expenseTitleInput').value = exp.title || '';
            setExpenseMode('simple');
            const amtEl = document.getElementById('expenseAmountInput');
            amtEl.value = exp.amount;
            showLiveTomanHint(amtEl, 'addExpAmountHint');
            document.getElementById('expensePayerSelect').value = exp.payer_id;

            const shMap = {};
            (exp.shares || []).forEach(s => { shMap[s.user_id] = s.share_amount; });
            const shareVals = Object.values(shMap);
            const isUnequal = shareVals.length > 1 && new Set(shareVals).size > 1 && Math.max(...shareVals) - Math.min(...shareVals) > 5;

            if (isUnequal) {
                appState.expenseSplitMode = 'custom';
                document.getElementById('splitModeEqual').classList.remove('active');
                document.getElementById('splitModeWeighted').classList.remove('active');
                document.getElementById('splitModeCustom').classList.add('active');
                renderExpenseMembersList(shMap);
            } else {
                group.members.forEach(m => { appState.expenseWeights[m.id] = (shMap[m.id] > 0 || shareVals.length === 0) ? 1 : 0; });
                setExpenseSplitMode('equal');
                renderExpenseMembersList(shMap);
            }
            showToast('🔁 اطلاعات هزینه قبلی بارگذاری شد — بررسی و ثبت کن!');
        }

        function onExpenseGroupChange() {
            const groupId = parseInt(document.getElementById('expenseGroupSelect').value);
            const group = appState.userData?.groups?.find(g => g.id === groupId);
            if (!group) return;

            const payerSelect = document.getElementById('expensePayerSelect');
            payerSelect.innerHTML = group.members.map(m => {
                const mName = escapeHtml(m.display_name || m.nickname || m.calling_name || m.full_name || 'عضو');
                return `
                    <option value="${m.id}" ${m.id === appState.userId ? 'selected' : ''}>
                        ${mName}
                    </option>
                `;
            }).join('');

            appState.expenseWeights = {};
            group.members.forEach(m => { appState.expenseWeights[m.id] = 1; });
            renderExpenseMembersList();
        }

        function setExpenseMode(mode) {
            appState.expenseMode = mode;
            if (mode === 'simple') {
                document.getElementById('segSimple').classList.add('active');
                document.getElementById('segQty').classList.remove('active');
                document.getElementById('simpleAmountBox').style.display = 'block';
                document.getElementById('qtyAmountBox').style.display = 'none';
            } else {
                document.getElementById('segSimple').classList.remove('active');
                document.getElementById('segQty').classList.add('active');
                document.getElementById('simpleAmountBox').style.display = 'none';
                document.getElementById('qtyAmountBox').style.display = 'block';
            }
            updateSharePreview();
        }

        function calcQtyTotal() {
            const unit = parseNum(document.getElementById('expenseUnitPriceInput').value);
            const qty = parseFloatNum(document.getElementById('expenseQuantityInput').value);
            const total = Math.round(unit * qty);
            document.getElementById('qtyCalculatedTotal').innerText = formatToman(total);
            updateSharePreview();
        }

        function updateSharePreview() {
            let total = 0;
            if (appState.expenseMode === 'simple') {
                total = parseNum(document.getElementById('expenseAmountInput').value);
            } else {
                const unit = parseNum(document.getElementById('expenseUnitPriceInput').value);
                const qty = parseFloatNum(document.getElementById('expenseQuantityInput').value);
                total = Math.round(unit * qty);
            }

            const labelEl = document.getElementById('previewPerShareLabel');
            const valEl = document.getElementById('previewPerShare');
            const mode = appState.expenseSplitMode || 'equal';

            if (mode === 'equal') {
                labelEl.innerText = 'سهم هر نفر:';
                const cbs = document.querySelectorAll('.exp-member-cb:checked');
                const count = cbs.length;
                if (count > 0 && total > 0) {
                    valEl.innerText = formatToman(Math.round(total / count));
                    valEl.style.color = 'var(--emerald-main)';
                } else {
                    valEl.innerText = '۰ تومان';
                    valEl.style.color = 'var(--emerald-main)';
                }
            } else if (mode === 'weighted') {
                labelEl.innerText = 'سهم ۱ ضریب (۱×):';
                const totalW = Object.values(appState.expenseWeights || {}).reduce((a, b) => a + Number(b || 0), 0);
                if (totalW > 0 && total > 0) {
                    valEl.innerText = formatToman(Math.round(total / totalW));
                    valEl.style.color = 'var(--emerald-main)';
                } else {
                    valEl.innerText = '۰ تومان';
                    valEl.style.color = 'var(--emerald-main)';
                }
            } else {
                labelEl.innerText = 'مجموع سهم‌های واردشده:';
                const inputs = Array.from(document.querySelectorAll('.exp-custom-share-inp'));
                const sum = inputs.reduce((a, inp) => a + parseNum(inp.value), 0);
                const diff = total - sum;
                if (Math.abs(diff) <= 5 && sum > 0) {
                    valEl.innerText = formatToman(sum) + ' ✅ (تراز)';
                    valEl.style.color = 'var(--emerald-main)';
                } else {
                    valEl.innerText = formatToman(sum) + (diff > 0 ? ` (${formatToman(diff)} کم)` : ` (${formatToman(-diff)} اضافه)`);
                    valEl.style.color = 'var(--rose-main)';
                }
            }
        }

        function toggleAllExpenseMembers() {
            const mode = appState.expenseSplitMode || 'equal';
            if (mode === 'equal') {
                const cbs = document.querySelectorAll('.exp-member-cb');
                const allChecked = Array.from(cbs).every(cb => cb.checked);
                cbs.forEach(cb => {
                    cb.checked = !allChecked;
                    appState.expenseWeights[parseInt(cb.value)] = cb.checked ? 1 : 0;
                });
                updateSharePreview();
            } else if (mode === 'weighted') {
                Object.keys(appState.expenseWeights).forEach(k => appState.expenseWeights[k] = 1);
                renderExpenseMembersList();
            }
        }

        async function submitNewExpense(btn) {
            const groupId = parseInt(document.getElementById('expenseGroupSelect').value);
            const payerId = parseInt(document.getElementById('expensePayerSelect').value);
            const title = document.getElementById('expenseTitleInput').value.trim();

            if (!groupId || !payerId) {
                showToast('⚠️ لطفاً یک گروه و پرداخت‌کننده معتبر انتخاب کنید');
                return;
            }

            let amount = 0;
            if (appState.expenseMode === 'simple') {
                amount = parseNum(document.getElementById('expenseAmountInput').value);
            } else {
                const unit = parseNum(document.getElementById('expenseUnitPriceInput').value);
                const qty = parseFloatNum(document.getElementById('expenseQuantityInput').value);
                amount = Math.round(unit * qty);
            }

            if (!title) {
                showToast('⚠️ لطفاً عنوان هزینه را بنویسید');
                return;
            }
            if (amount <= 0) {
                showToast('⚠️ مبلغ هزینه باید بیشتر از صفر باشد');
                return;
            }

            let shares = {};
            const mode = appState.expenseSplitMode || 'equal';
            if (mode === 'equal') {
                const selectedMemberIds = Array.from(document.querySelectorAll('.exp-member-cb:checked')).map(cb => parseInt(cb.value));
                if (selectedMemberIds.length === 0) {
                    showToast('⚠️ حداقل یک نفر باید در دنگ سهیم باشد');
                    return;
                }
                const wMap = {};
                selectedMemberIds.forEach(uid => wMap[uid] = 1);
                shares = computeWeightedSharesJS(amount, wMap);
            } else if (mode === 'weighted') {
                shares = computeWeightedSharesJS(amount, appState.expenseWeights || {});
                if (Object.keys(shares).length === 0) {
                    showToast('⚠️ حداقل یک نفر باید ضریب بیشتر از صفر داشته باشد');
                    return;
                }
            } else {
                const inputs = Array.from(document.querySelectorAll('.exp-custom-share-inp'));
                let sum = 0;
                inputs.forEach(inp => {
                    const val = parseNum(inp.value);
                    if (val > 0) shares[parseInt(inp.dataset.uid)] = val;
                    sum += val;
                });
                if (Object.keys(shares).length === 0) {
                    showToast('⚠️ حداقل یک نفر باید سهم داشته باشد');
                    return;
                }
                if (Math.abs(sum - amount) > 5) {
                    showToast('⚠️ جمع مبالغ دلخواه باید با مبلغ کل برابر باشد');
                    return;
                }
            }

            await runLocked(btn, async () => {
                try {
                    const payload = {
                        group_id: groupId,
                        payer_id: payerId,
                        actor_id: appState.userId || payerId,
                        title: title,
                        amount: amount,
                        shares: shares
                    };

                    const res = await fetch('/api/app/add_expense', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify(payload)
                    });
                    const resData = await res.json();
                    if (resData.success) {
                        triggerConfetti();
                        showToast('🎉 هزینه با موفقیت ثبت شد!');
                        document.getElementById('expenseTitleInput').value = '';
                        document.getElementById('expenseAmountInput').value = '';
                        document.getElementById('expenseUnitPriceInput').value = '';
                        document.getElementById('expenseQuantityInput').value = '';
                        const hintEl = document.getElementById('addExpAmountHint');
                        if (hintEl) hintEl.innerText = '';
                        const qtyTotEl = document.getElementById('qtyCalculatedTotal');
                        if (qtyTotEl) qtyTotEl.innerText = '۰ تومان';
                        appState.currentGroupId = groupId;
                        await loadData();
                        switchTab('groups');
                    } else {
                        showToast('خطا: ' + (resData.error || 'ثبت نشد'));
                    }
                } catch (err) {
                    showToast('خطای شبکه در ثبت هزینه');
                }
            });
        }

        function getMemberDisplayName(group, userId, fallback = 'عضو') {
            const m = group?.members?.find(x => x.id === userId);
            if (!m) return fallback;
            return m.display_name || m.nickname || m.calling_name || m.full_name || fallback;
        }

        // فاکتور و لیست خریدهای خونه
        function renderShoppingList() {
            const data = appState.userData;
            const select = document.getElementById('shoppingGroupSelect');
            const container = document.getElementById('shoppingItemsContainer');
            if (!data || !data.groups || data.groups.length === 0) {
                if (select) select.innerHTML = '<option value="">گروهی یافت نشد</option>';
                if (container) {
                    container.innerHTML = `
                        <div class="empty-state">
                            <div class="empty-icon">🛒</div>
                            <p>هنوز عضو هیچ گروهی نیستید.</p>
                        </div>
                    `;
                }
                const gTot = document.getElementById('shoppingGrandTotal');
                if (gTot) gTot.innerText = '۰ تومان';
                const sBtn = document.getElementById('btnSettleShopping');
                if (sBtn) sBtn.style.display = 'none';
                return;
            }

            select.innerHTML = data.groups.map(g => `<option value="${g.id}" ${g.id === appState.currentGroupId ? 'selected' : ''}>${escapeHtml(g.title)}</option>`).join('');

            const currentGroupId = parseInt(select.value) || appState.currentGroupId;
            const group = data.groups.find(g => g.id === currentGroupId);

            if (!group || !group.shopping_items || group.shopping_items.length === 0) {
                let emptyHtml = `
                    <div class="empty-state">
                        <div class="empty-icon">🛒</div>
                        <p>لیست اقلام مورد نیاز فعلاً خالی است.</p>
                    </div>
                `;
                if (group && group.bought_items && group.bought_items.length > 0) {
                    emptyHtml += `
                        <div style="margin-top:20px; border-top:1px dashed var(--border-glass); padding-top:14px;">
                            <div style="font-size:0.86rem; font-weight:800; color:var(--emerald-main); margin-bottom:10px; display:flex; align-items:center; gap:6px;">
                                <span>✅</span>
                                <span>اقلام خریداری‌شده اخیر (نیاز به خرید نیست):</span>
                            </div>
                    `;
                    group.bought_items.forEach(b => {
                        const bName = escapeHtml(b.buyer_calling || b.buyer_name || 'هم‌گروهی');
                        emptyHtml += `
                            <div class="item-row" style="background:rgba(16,185,129,0.06); border-color:rgba(16,185,129,0.2); opacity:0.88; padding:8px 12px; margin-bottom:6px;">
                                <div style="display:flex; align-items:center; gap:8px;">
                                    <span style="color:var(--emerald-main); font-weight:900;">✓</span>
                                    <span style="font-size:0.88rem; text-decoration:line-through; color:var(--text-main);">${escapeHtml(b.item_name)}</span>
                                    <span style="font-size:0.75rem; color:var(--text-sub);">(${b.quantity || 1})</span>
                                </div>
                                <div style="font-size:0.75rem; color:var(--gold-primary);">
                                    خریدار: ${bName}
                                </div>
                            </div>
                        `;
                    });
                    emptyHtml += '</div>';
                }
                container.innerHTML = emptyHtml;
                document.getElementById('shoppingGrandTotal').innerText = '۰ تومان';
                const btn = document.getElementById('btnSettleShopping');
                if (btn) btn.style.display = 'none';
                return;
            }

            let html = '';
            let total = 0;
            group.shopping_items.forEach(item => {
                total += (item.total_price || 0);
                const hasPrice = (item.total_price || 0) > 0;
                const safeItemName = escapeHtml(item.item_name);
                html += `
                    <div class="item-row" style="gap:10px;">
                        <div style="display:flex; align-items:center; gap:12px; flex:1;">
                            <input type="checkbox" class="shop-item-cb" value="${item.id}" data-id="${item.id}" data-name="${safeItemName}" data-price="${item.total_price || 0}" data-qty="${item.quantity || 1}" onchange="onShopItemCheckChange()" style="width:18px; height:18px; accent-color:var(--gold-primary); cursor:pointer;">
                            <div style="display:flex; flex-direction:column; gap:2px;">
                                <div style="font-size:0.94rem; font-weight:800;">${safeItemName}</div>
                                <div style="font-size:0.76rem; color:var(--text-sub);">
                                    مقدار: ${item.quantity || 1} ${hasPrice ? '• فی: ' + formatToman(item.unit_price) : ''}
                                </div>
                            </div>
                        </div>
                        <div style="display:flex; align-items:center; gap:8px;">
                            <div class="item-price" style="font-size:0.92rem;">
                                ${hasPrice ? formatToman(item.total_price) : '<span style="color:var(--gold-primary); font-size:0.75rem; font-weight:700;">📌 نیاز به خرید</span>'}
                            </div>
                            <button class="del-btn" onclick="openEditShoppingItemById(${item.id}, ${currentGroupId})" style="color:var(--gold-primary); border-color:var(--gold-primary); background:rgba(217,160,82,0.1); width:28px; height:28px; font-size:0.8rem;" title="ویرایش قلم">✏️</button>
                            <button class="del-btn" onclick="deleteShoppingItem(${item.id}, ${currentGroupId})">✕</button>
                        </div>
                    </div>
                `;
            });

            if (group.bought_items && group.bought_items.length > 0) {
                let boughtHtml = `
                    <div style="margin-top:20px; border-top:1px dashed var(--border-glass); padding-top:14px;">
                        <div style="font-size:0.86rem; font-weight:800; color:var(--emerald-main); margin-bottom:10px; display:flex; align-items:center; gap:6px;">
                            <span>✅</span>
                            <span>اقلام خریداری‌شده اخیر (نیاز به خرید نیست):</span>
                        </div>
                `;
                group.bought_items.forEach(b => {
                    const bName = escapeHtml(b.buyer_calling || b.buyer_name || 'هم‌گروهی');
                    boughtHtml += `
                        <div class="item-row" style="background:rgba(16,185,129,0.06); border-color:rgba(16,185,129,0.2); opacity:0.88; padding:8px 12px; margin-bottom:6px;">
                            <div style="display:flex; align-items:center; gap:8px;">
                                <span style="color:var(--emerald-main); font-weight:900;">✓</span>
                                <span style="font-size:0.88rem; text-decoration:line-through; color:var(--text-main);">${escapeHtml(b.item_name)}</span>
                                <span style="font-size:0.75rem; color:var(--text-sub);">(${b.quantity || 1})</span>
                            </div>
                            <div style="font-size:0.75rem; color:var(--gold-primary);">
                                خریدار: ${bName}
                            </div>
                        </div>
                    `;
                });
                boughtHtml += '</div>';
                html += boughtHtml;
            }

            container.innerHTML = html;
            document.getElementById('shoppingGrandTotal').innerText = formatToman(total);
            onShopItemCheckChange();
        }

        function onShopItemCheckChange() {
            const checked = document.querySelectorAll('.shop-item-cb:checked');
            const count = checked.length;
            const btn = document.getElementById('btnSettleShopping');
            if (btn) {
                if (count > 0) {
                    btn.style.display = 'flex';
                    const badge = document.getElementById('selectedShopCountBadge');
                    if (badge) badge.innerText = count;
                } else {
                    btn.style.display = 'none';
                }
            }
        }

        function toggleAllShoppingCheckboxes() {
            const cbs = document.querySelectorAll('.shop-item-cb');
            if (cbs.length === 0) return;
            const allChecked = Array.from(cbs).every(cb => cb.checked);
            cbs.forEach(cb => cb.checked = !allChecked);
            onShopItemCheckChange();
        }

        function calcShopPreview() {
            const p = parseNum(document.getElementById('shopItemUnitPrice').value);
            const q = parseFloatNum(document.getElementById('shopItemQuantity').value) || 1;
            if (p > 0) {
                document.getElementById('shopItemTotalPreview').innerText = formatToman(Math.round(p * q));
            } else {
                document.getElementById('shopItemTotalPreview').innerText = 'بدون قیمت (تعیین موقع خرید)';
            }
        }

        async function submitNewShoppingItem(btn) {
            const groupId = parseInt(document.getElementById('shoppingGroupSelect').value);
            const name = document.getElementById('shopItemName').value.trim();
            const unitPrice = parseNum(document.getElementById('shopItemUnitPrice').value);
            const quantity = parseFloatNum(document.getElementById('shopItemQuantity').value) || 1;

            if (!groupId) {
                showToast('⚠️ ابتدا یک گروه انتخاب کنید');
                return;
            }
            if (!name) {
                showToast('لطفاً نام کالا را بنویسید');
                return;
            }

            await runLocked(btn, async () => {
                try {
                    const res = await fetch('/api/app/add_shopping_item', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({
                            group_id: groupId,
                            user_id: appState.userId || 1,
                            item_name: name,
                            unit_price: unitPrice,
                            quantity: quantity
                        })
                    });
                    const resData = await res.json();
                    if (resData.success) {
                        showToast('قلم به لیست خریدهای خونه اضافه شد 🛒✨');
                        document.getElementById('shopItemName').value = '';
                        document.getElementById('shopItemUnitPrice').value = '';
                        document.getElementById('shopItemQuantity').value = '1';
                        calcShopPreview();
                        await loadData();
                        renderShoppingList();
                    } else {
                        showToast(resData.error || 'خطا در ثبت قلم خرید');
                    }
                } catch (e) {
                    showToast('خطا در ثبت قلم خرید');
                }
            });
        }

        // مودال تسویه اقلام خریداری‌شده
        function openSettleShoppingModal() {
            const checked = Array.from(document.querySelectorAll('.shop-item-cb:checked'));
            if (checked.length === 0) return;

            let html = '';
            checked.forEach((cb) => {
                const id = cb.value;
                const rawName = cb.dataset.name || '';
                const safeName = escapeHtml(rawName);
                const initialPrice = parseNum(cb.dataset.price) || '';
                html += `
                    <div style="background:var(--bg-card); border:1px solid var(--border-glass); border-radius:var(--radius-md); padding:10px 14px; display:flex; align-items:center; justify-content:space-between; gap:10px;">
                        <span style="font-size:0.9rem; font-weight:800; flex:1;">${safeName}</span>
                        <input type="text" inputmode="numeric" class="form-control settle-item-price-input" data-id="${id}" data-name="${safeName}" data-qty="${escapeHtml(cb.dataset.qty || '1')}" placeholder="مبلغ خرید (تومان)" value="${initialPrice}" style="width:140px; padding:8px 12px; font-size:0.88rem;" oninput="calcSettleModalTotal()">
                    </div>
                `;
            });

            document.getElementById('settleShoppingItemsList').innerHTML = html;
            calcSettleModalTotal();

            // پر کردن لیست اعضای سهیم در این خرید
            const groupId = parseInt(document.getElementById('shoppingGroupSelect').value);
            const group = appState.userData?.groups?.find(g => g.id === groupId);
            const members = group?.members || [{ id: appState.userId || 1 }];
            let mHtml = '';
            members.forEach(m => {
                const mName = escapeHtml(m.display_name || m.nickname || m.calling_name || m.full_name || 'عضو');
                mHtml += `
                    <label class="member-checkbox-label" style="font-size:0.8rem; padding:6px 10px;">
                        <input type="checkbox" class="settle-shop-member-cb" value="${m.id}" checked>
                        <span>${mName}</span>
                    </label>
                `;
            });
            const mListEl = document.getElementById('settleShoppingMembersList');
            if (mListEl) mListEl.innerHTML = mHtml;

            document.getElementById('settleShoppingModal').classList.add('active');
            if (tg?.HapticFeedback) tg.HapticFeedback.impactOccurred('light');
        }

        function closeSettleShoppingModal() {
            document.getElementById('settleShoppingModal').classList.remove('active');
        }

        function toggleAllSettleShoppingMembers() {
            const cbs = document.querySelectorAll('.settle-shop-member-cb');
            const allChecked = Array.from(cbs).every(cb => cb.checked);
            cbs.forEach(cb => cb.checked = !allChecked);
        }

        function calcSettleModalTotal() {
            const inputs = document.querySelectorAll('.settle-item-price-input');
            let total = 0;
            inputs.forEach(inp => {
                total += parseNum(inp.value);
            });
            document.getElementById('settleShoppingGrandTotal').innerText = formatToman(total);
            return total;
        }

        function toggleSettleNotifyGroup() {
            if (window.event && window.event.target && window.event.target.id === 'settleNotifyGroupCb') return;
            const cb = document.getElementById('settleNotifyGroupCb');
            if (cb) cb.checked = !cb.checked;
        }

        async function submitSettleShopping(btn) {
            const total = calcSettleModalTotal();
            if (total <= 0) {
                showToast('⚠️ لطفاً مبلغ اقلام خریداری‌شده را وارد کنید');
                return;
            }

            const checkedMembers = Array.from(document.querySelectorAll('.settle-shop-member-cb:checked'));
            if (checkedMembers.length === 0) {
                showToast('⚠️ حداقل باید یک نفر در دنگ این خرید سهیم باشد');
                return;
            }
            const memberIds = checkedMembers.map(cb => parseInt(cb.value));

            const inputs = Array.from(document.querySelectorAll('.settle-item-price-input'));
            const itemNames = inputs.map(i => i.dataset.name).join('، ');
            const title = 'خرید خونه (' + itemNames.substring(0, 36) + ')';
            const groupId = parseInt(document.getElementById('shoppingGroupSelect').value);

            // تقسیم دنگ مساوی فقط بین اعضای انتخاب‌شده
            const baseShare = Math.floor(total / memberIds.length);
            let rem = total - (baseShare * memberIds.length);
            const shares = {};
            memberIds.forEach((uid, idx) => {
                shares[uid] = baseShare + (idx < rem ? 1 : 0);
            });

            await runLocked(btn, async () => {
                try {
                    const uid = appState.userId || 1;
                    // ثبت به عنوان هزینه گروه
                    const expRes = await fetch('/api/app/add_expense', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({
                            group_id: groupId,
                            payer_id: uid,
                            actor_id: uid,
                            title: title,
                            amount: total,
                            shares: shares
                        })
                    });
                    const expData = await expRes.json();
                    if (!expData.success) {
                        showToast(expData.error || 'خطا در ثبت دنگ خرید');
                        return;
                    }

                    // علامت‌گذاری اقلام به عنوان خریداری‌شده
                    const itemIds = inputs.map(inp => parseInt(inp.dataset.id));
                    await fetch('/api/app/mark_shopping_items_bought', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({
                            item_ids: itemIds,
                            group_id: groupId,
                            buyer_id: uid
                        })
                    });

                    // ارسال پیام اطلاع‌رسانی به گروه در صورت انتخاب خریدار
                    const shouldNotify = document.getElementById('settleNotifyGroupCb')?.checked;
                    if (shouldNotify) {
                        try {
                            await fetch('/api/app/notify_shopping_purchase', {
                                method: 'POST',
                                headers: { 'Content-Type': 'application/json' },
                                body: JSON.stringify({
                                    group_id: groupId,
                                    buyer_id: uid,
                                    total_amount: total,
                                    items: inputs.map(i => ({ name: i.dataset.name, qty: i.dataset.qty || 1 }))
                                })
                            });
                        } catch(e) {
                            console.log('Notification error:', e);
                        }
                    }

                    closeSettleShoppingModal();
                    triggerConfetti();
                    showToast('🎉 خرید با موفقیت ثبت شد و دنگ آن حساب گردید!');
                    await loadData();
                    renderShoppingList();
                } catch (err) {
                    showToast('خطای شبکه در تسویه خرید');
                }
            });
        }

        async function deleteShoppingItem(itemId, groupId) {
            const ok = await askConfirm('حذف از لیست خرید', 'آیا این قلم از لیست خرید حذف شود؟');
            if (!ok) return;
            try {
                const res = await fetch('/api/app/delete_shopping_item', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ item_id: itemId, group_id: groupId })
                });
                const resData = await res.json();
                if (resData.success) {
                    showToast('قلم از لیست خرید حذف شد');
                    await loadData();
                    renderShoppingList();
                } else {
                    showToast(resData.error || 'خطا در حذف قلم');
                }
            } catch (e) {
                showToast('خطا در حذف قلم');
            }
        }

        // تسویه مستقیم یک بدهی بین دو فرد
        async function settleDebtDirect(groupId, fromId, toId, amount) {
            const group = appState.userData?.groups?.find(g => g.id === groupId);
            const fromName = getMemberDisplayName(group, fromId, 'بدهکار');
            const toName = getMemberDisplayName(group, toId, 'طلبکار');
            const ok = await askConfirm('تسویه بدهی', `آیا مطمئن هستید که بدهی «${fromName}» به «${toName}» به مبلغ ${formatToman(amount)} تسویه و صفر شود؟`);
            if (!ok) return;

            try {
                const res = await fetch('/api/app/settle_debt', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        group_id: groupId,
                        debtor_id: fromId,
                        creditor_id: toId,
                        amount: amount
                    })
                });
                const data = await res.json();
                if (data.success) {
                    triggerConfetti();
                    showToast(`✅ بدهی ${fromName} به ${toName} با موفقیت تسویه و صفر شد!`);
                    await loadData();
                    renderGroupsTab();
                } else {
                    showToast(data.error || 'خطا در ثبت تسویه بدهی');
                }
            } catch (err) {
                showToast('خطای شبکه در تسویه بدهی');
            }
        }

        // ارسال پیام اعلام واریزی به طلبکار در تلگرام
        async function notifyPaymentDirect(groupId, fromId, toId, amount) {
            const group = appState.userData?.groups?.find(g => g.id === groupId);
            const toName = getMemberDisplayName(group, toId, 'طلبکار');
            try {
                showToast('در حال ارسال پیام اعلام واریزی به طلبکار...');
                const res = await fetch('/api/app/notify_payment', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        group_id: groupId,
                        debtor_id: fromId,
                        creditor_id: toId,
                        amount: amount
                    })
                });
                const data = await res.json();
                if (data.success) {
                    showToast(`📨 پیام اعلام واریزی با دکمه تایید برای «${toName}» در تلگرام ارسال شد!`);
                } else {
                    showToast(data.error || 'خطا در ارسال پیام');
                }
            } catch (err) {
                showToast('خطای شبکه در ارسال پیام');
            }
        }

        // باز کردن مودال صفر کردن حساب یک فرد
        function openSettleMemberModal(groupId) {
            const currentGroup = appState.userData?.groups?.find(g => g.id === groupId);
            if (!currentGroup) return;

            const memberStats = currentGroup.balances?.member_stats || [];
            const activeStats = memberStats.filter(s => Math.abs(s.net) > 0.5);

            const listEl = document.getElementById('settleMembersList');
            if (activeStats.length === 0) {
                listEl.innerHTML = `
                    <div style="background:var(--bg-inner); border:1px solid var(--border-glass); border-radius:var(--radius-md); padding:14px; text-align:center; color:var(--emerald-main); font-size:0.88rem; font-weight:700;">
                        ✨ تمام حساب‌ها در این گروه در حال حاضر صاف و صفر هستند!
                    </div>
                `;
            } else {
                listEl.innerHTML = activeStats.map(s => {
                    const u = s.user || {};
                    const name = escapeHtml(u.display_name || u.nickname || u.calling_name || u.full_name || 'عضو');
                    const isDebtor = s.net < 0;
                    const badgeColor = isDebtor ? 'var(--rose-main)' : 'var(--emerald-main)';
                    const badgeText = isDebtor ? `بدهکار: ${formatToman(Math.abs(s.net))}` : `طلبکار: ${formatToman(s.net)}`;
                    return `
                        <div class="item-row" style="align-items:center; justify-content:space-between; padding:12px 14px;">
                            <div>
                                <div style="font-size:0.92rem; font-weight:800; color:var(--text-main);">${name}</div>
                                <div style="font-size:0.78rem; color:${badgeColor}; font-weight:700; margin-top:2px;">${badgeText}</div>
                            </div>
                            <button class="btn-primary" style="padding:6px 12px; font-size:0.78rem; background:linear-gradient(135deg, #10b981 0%, #059669 100%);" onclick="settleMemberDirect(${groupId}, ${u.id})">
                                0️⃣ صفر کردن
                            </button>
                        </div>
                    `;
                }).join('');
            }

            document.getElementById('settleMemberModal').classList.add('active');
            if (tg?.HapticFeedback) tg.HapticFeedback.impactOccurred('light');
        }

        function closeSettleMemberModal() {
            document.getElementById('settleMemberModal').classList.remove('active');
        }

        // تسویه و صفر کردن حساب یک فرد مشخص
        async function settleMemberDirect(groupId, memberId) {
            const group = appState.userData?.groups?.find(g => g.id === groupId);
            const memberName = getMemberDisplayName(group, memberId, 'عضو');
            const ok = await askConfirm('صفر کردن حساب فرد', `آیا مطمئن هستید که می‌خواهید تمام حساب‌ها و دنگ‌های «${memberName}» در این دورهمی صفر شود؟`);
            if (!ok) return;

            try {
                const res = await fetch('/api/app/settle_member', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        group_id: groupId,
                        user_id: memberId
                    })
                });
                const data = await res.json();
                if (data.success) {
                    closeSettleMemberModal();
                    triggerConfetti();
                    showToast(`🎉 حساب «${memberName}» با موفقیت صفر و تسویه شد!`);
                    await loadData();
                    renderGroupsTab();
                } else {
                    showToast(data.error || 'خطا در صفر کردن حساب فرد');
                }
            } catch (err) {
                showToast('خطای شبکه در صفر کردن حساب فرد');
            }
        }

        // صفر کردن کلی گروه با تایید
        async function confirmSettleGroup(groupId) {
            const ok = await askConfirm('صفر کردن کل گروه', 'آیا از صفر کردن کلی تمام حساب‌های این دوره مطمئن هستید؟ تمام هزینه‌های جاری بسته خواهند شد.');
            if (!ok) return;

            try {
                const res = await fetch('/api/app/settle_group', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ group_id: groupId })
                });
                const data = await res.json();
                if (data.success) {
                    triggerConfetti();
                    showToast('🎉 تمام حساب‌های گروه با موفقیت صفر شدند!');
                    await loadData();
                    renderGroupsTab();
                } else {
                    showToast(data.error || 'خطا در صفر کردن گروه');
                }
            } catch (err) {
                showToast('خطای شبکه در صفر کردن گروه');
            }
        }

        function openEditShoppingItemById(id, groupId) {
            const group = appState.userData?.groups?.find(g => g.id === groupId);
            const item = group?.shopping_items?.find(i => i.id === id);
            if (!item) return;
            openEditShoppingItemModal(item.id, item.item_name, item.quantity || 1, item.unit_price || 0);
        }

        function openEditShoppingItemModal(id, name, qty, unitPrice) {
            document.getElementById('editShopItemId').value = id;
            document.getElementById('editShopItemName').value = name || '';
            document.getElementById('editShopItemQuantity').value = qty || 1;
            document.getElementById('editShopItemUnitPrice').value = (unitPrice && unitPrice > 0) ? unitPrice : '';
            document.getElementById('editShoppingItemModal').classList.add('active');
            if (tg?.HapticFeedback) tg.HapticFeedback.impactOccurred('light');
        }

        function closeEditShoppingItemModal() {
            document.getElementById('editShoppingItemModal').classList.remove('active');
        }

        async function submitEditShoppingItem(btn) {
            const itemId = parseInt(document.getElementById('editShopItemId').value);
            const groupId = parseInt(document.getElementById('shoppingGroupSelect').value) || appState.currentGroupId;
            const name = document.getElementById('editShopItemName').value.trim();
            const qty = parseFloatNum(document.getElementById('editShopItemQuantity').value) || 1;
            const unitPrice = parseNum(document.getElementById('editShopItemUnitPrice').value);

            if (!name) {
                showToast('لطفاً نام کالا را بنویسید');
                return;
            }

            await runLocked(btn, async () => {
                try {
                    const res = await fetch('/api/app/edit_shopping_item', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({
                            item_id: itemId,
                            group_id: groupId,
                            item_name: name,
                            quantity: qty,
                            unit_price: unitPrice
                        })
                    });
                    const resData = await res.json();
                    if (resData.success) {
                        showToast('قلم با موفقیت ویرایش شد ✏️✨');
                        closeEditShoppingItemModal();
                        await loadData();
                        renderShoppingList();
                    } else {
                        showToast(resData.error || 'خطا در ویرایش قلم');
                    }
                } catch (e) {
                    showToast('خطای شبکه در ویرایش قلم');
                }
            });
        }

        function openBulkShoppingModal() {
            document.getElementById('bulkShopTextarea').value = '';
            document.getElementById('bulkShoppingModal').classList.add('active');
            if (tg?.HapticFeedback) tg.HapticFeedback.impactOccurred('light');
        }

        function closeBulkShoppingModal() {
            document.getElementById('bulkShoppingModal').classList.remove('active');
        }

        async function submitBulkShopping(btn) {
            const text = document.getElementById('bulkShopTextarea').value.trim();
            const groupId = parseInt(document.getElementById('shoppingGroupSelect').value) || appState.currentGroupId;

            if (!text) {
                showToast('لطفاً لیست خرید را وارد کنید');
                return;
            }

            await runLocked(btn, async () => {
                try {
                    const res = await fetch('/api/app/add_shopping_items_bulk', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({
                            group_id: groupId,
                            user_id: appState.userId || 1,
                            text: text
                        })
                    });
                    const resData = await res.json();
                    if (resData.success) {
                        showToast(`${resData.count || 'اقلام'} به لیست خرید اضافه شد 📝✨`);
                        closeBulkShoppingModal();
                        await loadData();
                        renderShoppingList();
                    } else {
                        showToast(resData.error || 'خطا در ثبت لیست خرید');
                    }
                } catch (e) {
                    showToast('خطای شبکه در ثبت لیست خرید');
                }
            });
        }

        // گردونه غذا و غذاهای اختصاصی
        function setFoodCategory(cat, btn) {
            appState.selectedFoodCategory = cat;
            document.querySelectorAll('#tab-food .segment-btn').forEach(b => b.classList.remove('active'));
            if (btn) btn.classList.add('active');
        }

        function renderCustomFoodsList() {
            const container = document.getElementById('customFoodsListContainer');
            if (!container) return;
            const list = appState.customFoods || [];
            if (list.length === 0) {
                container.innerHTML = '<div style="font-size:0.78rem; color:var(--text-muted); text-align:center; padding:10px;">هنوز غذای دلخواهی اضافه نشده است.</div>';
                return;
            }
            let html = '<div style="display:flex; flex-direction:column; gap:8px;">';
            list.forEach(f => {
                html += `
                    <div class="item-row" style="padding:10px 14px; margin-bottom:0; justify-content:space-between;">
                        <div style="display:flex; align-items:center; gap:10px;">
                            <span style="font-size:1.35rem;">${escapeHtml(f.emoji || '🍽️')}</span>
                            <div style="text-align:right;">
                                <div style="font-size:0.92rem; font-weight:800;">${escapeHtml(f.name)}</div>
                                <div style="font-size:0.74rem; color:var(--text-sub);">${escapeHtml(f.description || 'پیشنهاد اختصاصی شما ✨')}</div>
                            </div>
                        </div>
                        <button class="del-btn" style="width:28px; height:28px; font-size:0.8rem;" onclick="deleteCustomFood(${f.id})">✕</button>
                    </div>
                `;
            });
            html += '</div>';
            container.innerHTML = html;
        }

        async function submitNewCustomFood(btn) {
            const name = document.getElementById('customFoodInput').value.trim();
            const cat = document.getElementById('customFoodCatSelect').value;
            const emoji = document.getElementById('customFoodEmojiSelect').value;

            if (!name) {
                showToast('لطفاً نام غذا را بنویسید');
                return;
            }

            await runLocked(btn, async () => {
                try {
                    const res = await fetch('/api/app/add_food', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({
                            group_id: appState.currentGroupId,
                            user_id: appState.userId,
                            name: name,
                            category: cat,
                            emoji: emoji,
                            description: 'پیشنهاد دلخواه دورهمی شما ✨'
                        })
                    });
                    const resData = await res.json();
                    if (resData.success) {
                        triggerConfetti();
                        showToast('غذای جدید به گردونه اضافه شد 😋✨');
                        document.getElementById('customFoodInput').value = '';
                        await loadData();
                        renderCustomFoodsList();
                    } else {
                        showToast(resData.error || 'خطا در ثبت غذا');
                    }
                } catch(e) {
                    showToast('خطا در ارتباط با سرور');
                }
            });
        }

        async function deleteCustomFood(id) {
            const ok = await askConfirm('حذف غذای سفارشی', 'آیا این غذا از گردونه شانس حذف شود؟');
            if (!ok) return;
            try {
                const res = await fetch('/api/app/delete_food', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ food_id: id })
                });
                const resData = await res.json();
                if (resData.success) {
                    showToast('غذا از گردونه حذف شد');
                    await loadData();
                    renderCustomFoodsList();
                } else {
                    showToast(resData.error || 'خطا در حذف غذا');
                }
            } catch (e) {
                showToast('خطا در حذف غذا');
            }
        }

        function spinFoodWheel() {
            let customPool = (appState.customFoods || []).map(f => ({
                name: f.name,
                emoji: f.emoji || '🍽️',
                cat: f.category || 'all',
                desc: f.description || 'پیشنهاد اختصاصی شما ✨'
            }));

            let pool = [...FOOD_DATABASE, ...customPool];
            if (appState.selectedFoodCategory !== 'all') {
                if (appState.selectedFoodCategory === 'custom') {
                    pool = customPool.length > 0 ? customPool : pool;
                } else {
                    pool = pool.filter(f => f.cat === appState.selectedFoodCategory || (f.cat === 'custom' && appState.selectedFoodCategory === 'custom'));
                }
            }
            if (pool.length === 0) pool = [...FOOD_DATABASE, ...customPool];
            if (pool.length === 0) pool = FOOD_DATABASE;

            const btn = document.getElementById('spinFoodBtn');
            btn.disabled = true;
            let counter = 0;
            const interval = setInterval(() => {
                const rand = pool[Math.floor(Math.random() * pool.length)];
                document.getElementById('foodEmoji').innerText = rand.emoji;
                document.getElementById('foodName').innerText = rand.name;
                document.getElementById('foodDesc').innerText = rand.desc;
                counter++;
                if (tg?.HapticFeedback) tg.HapticFeedback.selectionChanged();

                if (counter > 15) {
                    clearInterval(interval);
                    btn.disabled = false;
                    const finalChoice = pool[Math.floor(Math.random() * pool.length)];
                    document.getElementById('foodEmoji').innerText = finalChoice.emoji;
                    document.getElementById('foodName').innerText = finalChoice.name;
                    document.getElementById('foodDesc').innerText = '🎉 برنده انتخاب شد: ' + finalChoice.desc;
                    triggerConfetti();
                    if (tg?.HapticFeedback) tg.HapticFeedback.notificationOccurred('success');
                }
            }, 80);
        }

        // افکت آتش‌بازی و کانواس جشن (Confetti)
        function triggerConfetti() {
            const canvas = document.getElementById('confettiCanvas');
            if (!canvas) return;
            const ctx = canvas.getContext('2d');
            canvas.width = window.innerWidth;
            canvas.height = window.innerHeight;

            const particles = [];
            const colors = ['#f59e0b', '#10b981', '#38bdf8', '#f43f5e', '#fef08a'];

            for (let i = 0; i < 70; i++) {
                particles.push({
                    x: canvas.width / 2,
                    y: canvas.height / 2,
                    vx: (Math.random() - 0.5) * 14,
                    vy: (Math.random() - 0.5) * 14 - 3,
                    size: Math.random() * 7 + 4,
                    color: colors[Math.floor(Math.random() * colors.length)],
                    alpha: 1,
                    rotation: Math.random() * 360,
                    vRot: (Math.random() - 0.5) * 10
                });
            }

            let animationFrame;
            function render() {
                ctx.clearRect(0, 0, canvas.width, canvas.height);
                let alive = false;
                particles.forEach(p => {
                    p.x += p.vx;
                    p.y += p.vy;
                    p.vy += 0.35; // گرانش
                    p.alpha -= 0.018;
                    p.rotation += p.vRot;

                    if (p.alpha > 0) {
                        alive = true;
                        ctx.save();
                        ctx.globalAlpha = p.alpha;
                        ctx.translate(p.x, p.y);
                        ctx.rotate(p.rotation * Math.PI / 180);
                        ctx.fillStyle = p.color;
                        ctx.fillRect(-p.size / 2, -p.size / 2, p.size, p.size);
                        ctx.restore();
                    }
                });

                if (alive) {
                    animationFrame = requestAnimationFrame(render);
                } else {
                    ctx.clearRect(0, 0, canvas.width, canvas.height);
                    cancelAnimationFrame(animationFrame);
                }
            }
            render();
        }

        // مدیریت مودال پروفایل اختصاصی کاربر
        function openProfileModal() {
            const data = appState.userData;
            const user = data?.user || {};
            const prefs = data?.preferences || { daily_quote_enabled: true, notify_expenses: true };
            const tgUser = window.Telegram?.WebApp?.initDataUnsafe?.user;
            
            const displayName = user.calling_name || user.full_name || tgUser?.first_name || 'کاربر گرامی';
            const username = user.username ? ('@' + user.username) : (tgUser?.username ? ('@' + tgUser.username) : 'بدون یوزرنیم');
            const uid = user.id || appState.userId || tgUser?.id || '-';
            const cardsCount = (data?.cards || []).length;
            const groupsCount = (data?.groups || []).length;

            document.getElementById('profileModalName').innerText = displayName;
            document.getElementById('profileModalUsername').innerText = username;
            document.getElementById('profileModalId').innerText = uid;
            document.getElementById('profileModalCardsCount').innerText = cardsCount + ' کارت فعال';
            document.getElementById('profileModalGroupsCount').innerText = groupsCount + ' گروه دورهمی';
            document.getElementById('prefQuoteToggle').checked = prefs.daily_quote_enabled !== false;
            document.getElementById('prefNotifyToggle').checked = prefs.notify_expenses !== false;

            const nameInp = document.getElementById('editProfileNameInput');
            if (nameInp) nameInp.value = user.calling_name || user.full_name || '';

            const firstLetter = displayName.trim().charAt(0) || '☕';
            const avImg = document.getElementById('profileAvatarImg');
            const avFallback = document.getElementById('profileAvatarFallback');
            if (avImg && user.fun_avatar_url) {
                avImg.src = user.fun_avatar_url;
                avImg.style.display = 'block';
                if (avFallback) avFallback.style.display = 'none';
            } else {
                if (avImg) avImg.style.display = 'none';
                if (avFallback) {
                    avFallback.innerText = user.fun_avatar || firstLetter;
                    avFallback.style.display = 'inline';
                }
            }
            const funTitleEl = document.getElementById('profileFunTitle');
            if (funTitleEl) funTitleEl.innerText = '🎭 ' + (user.fun_title || 'عضو باحال کافه دنگ ☕');

            document.getElementById('profileModal').classList.add('active');
            if (tg?.HapticFeedback) tg.HapticFeedback.impactOccurred('light');
        }

        async function rerollFunProfile(btn) {
            const uid = appState.userId || appState.userData?.user?.id;
            if (!uid) return;
            await runLocked(btn, async () => {
                try {
                    const res = await fetch('/api/app/reroll_profile', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ user_id: uid })
                    });
                    const resData = await res.json();
                    if (resData.success) {
                        triggerConfetti();
                        showToast(`🎲 پروفایل جدیدت: ${resData.fun_avatar} ${resData.fun_title}`);
                        await loadData();
                        openProfileModal();
                    } else {
                        showToast(resData.error || 'خطا در تغییر پروفایل');
                    }
                } catch (e) {
                    showToast('خطای شبکه در تغییر پروفایل');
                }
            });
        }

        async function saveProfileName(btn) {
            const uid = appState.userId || appState.userData?.user?.id;
            const inp = document.getElementById('editProfileNameInput');
            const newName = inp ? inp.value.trim() : '';
            if (!uid) return;
            if (!newName) {
                showToast('⚠️ لطفاً نام جدید را وارد کنید');
                return;
            }
            await runLocked(btn, async () => {
                try {
                    const res = await fetch('/api/app/update_profile', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ user_id: uid, calling_name: newName })
                    });
                    const resData = await res.json();
                    if (resData.success) {
                        showToast('✅ نام نمایشی با موفقیت تغییر کرد');
                        await loadData();
                        openProfileModal();
                    } else {
                        showToast(resData.error || 'نام واردشده معتبر نیست');
                    }
                } catch (e) {
                    showToast('خطای شبکه در تغییر نام');
                }
            });
        }

        async function updateUserPreference(field, enabled) {
            const uid = appState.userId || appState.userData?.user?.id;
            if (!uid) return;
            try {
                const res = await fetch('/api/app/update_preferences', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ user_id: uid, [field]: enabled })
                });
                const resData = await res.json();
                if (resData.success) {
                    if (appState.userData) {
                        appState.userData.preferences = resData.preferences;
                    }
                    showToast('✅ تنظیمات ذخیره شد');
                } else {
                    showToast('خطا در ذخیره تنظیمات');
                }
            } catch (e) {
                showToast('خطای شبکه در ذخیره تنظیمات');
            }
        }

        function closeProfileModal() {
            document.getElementById('profileModal').classList.remove('active');
        }

        function closeModalOnBg(e, modalId) {
            if (e.target && e.target.id === modalId) {
                if (modalId === 'confirmActionModal') {
                    resolveConfirmModal(false);
                    return;
                }
                document.getElementById(modalId).classList.remove('active');
            }
        }

        // مدیریت مودال ویرایش هزینه و افراد سهیم (با پشتیبانی از تقسیم مساوی، ضریبی و دلخواه)
        function setEditSplitMode(mode) {
            appState.editSplitMode = mode;
            document.getElementById('editSplitEqual').classList.toggle('active', mode === 'equal');
            document.getElementById('editSplitWeighted').classList.toggle('active', mode === 'weighted');
            document.getElementById('editSplitCustom').classList.toggle('active', mode === 'custom');
            renderEditMembersList();
        }

        function adjEditWeight(uid, delta) {
            const cur = Number(appState.editWeights[uid] || 0);
            appState.editWeights[uid] = Math.max(0, cur + delta);
            renderEditMembersList();
        }

        function renderEditMembersList(customMap = null) {
            const expId = parseInt(document.getElementById('editExpId').value);
            const groupId = parseInt(document.getElementById('editExpGroupId').value);
            const group = appState.userData?.groups?.find(g => g.id === groupId);
            const exp = group?.expenses?.find(e => e.id === expId);
            if (!group) return;

            const container = document.getElementById('editExpMembersList');
            const mode = appState.editSplitMode || 'equal';
            const shMap = {};
            (exp?.shares || []).forEach(s => { shMap[s.user_id] = s.share_amount; });

            if (mode === 'equal') {
                container.innerHTML = (group.members || []).map(m => {
                    const isChecked = (appState.editWeights[m.id] ?? 0) > 0;
                    const mName = escapeHtml(m.display_name || m.nickname || m.calling_name || m.full_name || 'عضو');
                    return `
                        <label class="member-checkbox-label" style="font-size:0.8rem; padding:6px 10px;">
                            <input type="checkbox" class="edit-exp-member-cb" value="${m.id}" ${isChecked ? 'checked' : ''} onchange="appState.editWeights[${m.id}] = this.checked ? 1 : 0; updateEditSharePreview();">
                            <span>${mName}</span>
                        </label>
                    `;
                }).join('');
            } else if (mode === 'weighted') {
                container.innerHTML = (group.members || []).map(m => {
                    const w = Number(appState.editWeights[m.id] ?? 0);
                    const mName = escapeHtml(m.display_name || m.nickname || m.calling_name || m.full_name || 'عضو');
                    return `
                        <div style="display:flex; align-items:center; justify-content:space-between; width:100%; background:rgba(255,255,255,0.03); padding:6px 8px; border-radius:6px; border:1px solid var(--border-glass);">
                            <span style="font-size:0.8rem; font-weight:700;">${mName}</span>
                            <div style="display:flex; align-items:center; gap:6px;">
                                <button type="button" class="copy-btn" style="padding:1px 8px;" onclick="adjEditWeight(${m.id}, -1)">−</button>
                                <span style="min-width:24px; text-align:center; font-weight:800; color:${w > 0 ? 'var(--gold-primary)' : 'var(--text-muted)'};">${w}×</span>
                                <button type="button" class="copy-btn" style="padding:1px 8px;" onclick="adjEditWeight(${m.id}, 1)">+</button>
                            </div>
                        </div>
                    `;
                }).join('');
            } else {
                const amt = parseNum(document.getElementById('editExpAmountInput').value);
                const activeCnt = (group.members || []).length || 1;
                container.innerHTML = (group.members || []).map(m => {
                    const mName = escapeHtml(m.display_name || m.nickname || m.calling_name || m.full_name || 'عضو');
                    const val = (customMap && customMap[m.id] !== undefined) ? customMap[m.id] : (shMap[m.id] !== undefined ? shMap[m.id] : Math.floor(amt / activeCnt));
                    return `
                        <div style="display:flex; align-items:center; justify-content:space-between; width:100%; background:rgba(255,255,255,0.03); padding:5px 8px; border-radius:6px; border:1px solid var(--border-glass); gap:6px;">
                            <span style="font-size:0.8rem; font-weight:700;">${mName}</span>
                            <input type="text" inputmode="numeric" class="form-control edit-custom-share-inp" data-uid="${m.id}" value="${val}" style="width:120px; padding:4px 8px; font-size:0.8rem; text-align:left;" oninput="updateEditSharePreview()">
                        </div>
                    `;
                }).join('');
            }
            updateEditSharePreview();
        }

        function updateEditSharePreview() {
            const statusEl = document.getElementById('editShareStatusPreview');
            if (!statusEl) return;
            const amt = parseNum(document.getElementById('editExpAmountInput').value);
            const mode = appState.editSplitMode || 'equal';
            if (mode === 'equal') {
                const cnt = document.querySelectorAll('.edit-exp-member-cb:checked').length;
                statusEl.innerText = (cnt > 0 && amt > 0) ? `سهم هر نفر: ${formatToman(Math.round(amt / cnt))}` : '';
                statusEl.style.color = 'var(--emerald-main)';
            } else if (mode === 'weighted') {
                const totW = Object.values(appState.editWeights || {}).reduce((a, b) => a + Number(b || 0), 0);
                statusEl.innerText = (totW > 0 && amt > 0) ? `سهم ۱ ضریب: ${formatToman(Math.round(amt / totW))}` : 'ضریب اعضا را مشخص کنید';
                statusEl.style.color = 'var(--emerald-main)';
            } else {
                const inputs = Array.from(document.querySelectorAll('.edit-custom-share-inp'));
                const sum = inputs.reduce((a, i) => a + parseNum(i.value), 0);
                const diff = amt - sum;
                if (Math.abs(diff) <= 5 && sum > 0) {
                    statusEl.innerText = `مجموع سهم‌ها: ${formatToman(sum)} ✅ (تراز)`;
                    statusEl.style.color = 'var(--emerald-main)';
                } else {
                    statusEl.innerText = `مجموع: ${formatToman(sum)} ` + (diff > 0 ? `(${formatToman(diff)} کم)` : `(${formatToman(-diff)} اضافه)`);
                    statusEl.style.color = 'var(--rose-main)';
                }
            }
        }

        function openEditExpenseModal(expId, groupId) {
            const group = appState.userData?.groups?.find(g => g.id === groupId);
            const exp = group?.expenses?.find(e => e.id === expId);
            if (!group || !exp) return;

            document.getElementById('editExpId').value = expId;
            document.getElementById('editExpGroupId').value = groupId;
            document.getElementById('editExpTitleInput').value = exp.title;
            const editAmtInp = document.getElementById('editExpAmountInput');
            editAmtInp.value = exp.amount;
            showLiveTomanHint(editAmtInp, 'editExpAmountHint');

            // تنظیم لیست پرداخت‌کننده‌ها
            let pyrHtml = '';
            (group.members || []).forEach(m => {
                const isCurrentPayer = (m.id === exp.payer_id);
                const mName = escapeHtml(m.display_name || m.nickname || m.calling_name || m.full_name || 'عضو');
                pyrHtml += `<option value="${m.id}" ${isCurrentPayer ? 'selected' : ''}>${mName}${isCurrentPayer ? ' (پرداخت‌کننده فعلی)' : ''}</option>`;
            });
            document.getElementById('editExpPayerSelect').innerHTML = pyrHtml;

            const shMap = {};
            (exp.shares || []).forEach(s => { shMap[s.user_id] = s.share_amount; });
            const shareVals = Object.values(shMap);
            const isUnequal = shareVals.length > 1 && new Set(shareVals).size > 1 && Math.max(...shareVals) - Math.min(...shareVals) > 5;

            appState.editWeights = {};
            (group.members || []).forEach(m => {
                appState.editWeights[m.id] = (shMap[m.id] > 0 || shareVals.length === 0) ? 1 : 0;
            });

            if (isUnequal) {
                appState.editSplitMode = 'custom';
                document.getElementById('editSplitEqual').classList.remove('active');
                document.getElementById('editSplitWeighted').classList.remove('active');
                document.getElementById('editSplitCustom').classList.add('active');
                renderEditMembersList(shMap);
            } else {
                appState.editSplitMode = 'equal';
                document.getElementById('editSplitEqual').classList.add('active');
                document.getElementById('editSplitWeighted').classList.remove('active');
                document.getElementById('editSplitCustom').classList.remove('active');
                renderEditMembersList();
            }

            const cmtInp = document.getElementById('editExpNewCommentInput');
            if (cmtInp) cmtInp.value = '';
            renderEditExpenseComments(exp);

            document.getElementById('editExpenseModal').classList.add('active');
            if (tg?.HapticFeedback) tg.HapticFeedback.impactOccurred('light');
        }

        function renderEditExpenseComments(exp) {
            const listEl = document.getElementById('editExpCommentsList');
            if (!listEl) return;
            const comments = exp?.comments || [];
            if (comments.length === 0) {
                listEl.innerHTML = '<div style="font-size:0.76rem; color:var(--text-muted); text-align:center; padding:6px;">هنوز کامنتی روی این هزینه ثبت نشده است.</div>';
                return;
            }
            const myUid = appState.userId;
            listEl.innerHTML = comments.map(c => {
                const canDel = myUid && Number(c.user_id) === Number(myUid);
                return `
                    <div style="background:rgba(255,255,255,0.03); border:1px solid var(--border-glass); border-radius:8px; padding:7px 10px; display:flex; align-items:flex-start; justify-content:space-between; gap:8px;">
                        <div style="min-width:0; flex:1;">
                            <div style="font-size:0.75rem; font-weight:800; color:var(--gold-primary);">${escapeHtml(c.author_name || 'عضو')}</div>
                            <div style="font-size:0.82rem; color:var(--text-main); line-height:1.5; word-break:break-word;">${escapeHtml(c.comment_text)}</div>
                        </div>
                        ${canDel ? `<button type="button" class="del-btn" style="width:24px; height:24px; font-size:0.72rem; flex-shrink:0;" onclick="deleteExpenseComment(${c.id})">✕</button>` : ''}
                    </div>
                `;
            }).join('');
        }

        async function submitExpenseComment(btn) {
            const expId = parseInt(document.getElementById('editExpId').value);
            const groupId = parseInt(document.getElementById('editExpGroupId').value);
            const inp = document.getElementById('editExpNewCommentInput');
            const text = inp ? inp.value.trim() : '';
            if (!text) {
                showToast('⚠️ لطفاً متن کامنت را بنویسید');
                return;
            }
            await runLocked(btn, async () => {
                try {
                    const res = await fetch('/api/app/add_comment', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({
                            expense_id: expId,
                            group_id: groupId,
                            user_id: appState.userId || 1,
                            comment_text: text
                        })
                    });
                    const resData = await res.json();
                    if (resData.success) {
                        if (inp) inp.value = '';
                        showToast('💬 کامنت ثبت و به بقیه اطلاع داده شد');
                        await loadData(true);
                        const grp = appState.userData?.groups?.find(g => g.id === groupId);
                        const updatedExp = grp?.expenses?.find(e => e.id === expId);
                        if (updatedExp) renderEditExpenseComments(updatedExp);
                        renderExpensesListOnly();
                    } else {
                        showToast(resData.error || 'خطا در ثبت کامنت');
                    }
                } catch (e) {
                    showToast('خطای شبکه در ثبت کامنت');
                }
            });
        }

        async function deleteExpenseComment(commentId) {
            const expId = parseInt(document.getElementById('editExpId').value);
            const groupId = parseInt(document.getElementById('editExpGroupId').value);
            const ok = await askConfirm('حذف کامنت', 'آیا این کامنت حذف شود؟');
            if (!ok) return;
            try {
                const res = await fetch('/api/app/delete_comment', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        comment_id: commentId,
                        user_id: appState.userId || 1
                    })
                });
                const resData = await res.json();
                if (resData.success) {
                    showToast('کامنت حذف شد');
                    await loadData(true);
                    const grp = appState.userData?.groups?.find(g => g.id === groupId);
                    const updatedExp = grp?.expenses?.find(e => e.id === expId);
                    if (updatedExp) renderEditExpenseComments(updatedExp);
                    renderExpensesListOnly();
                } else {
                    showToast(resData.error || 'خطا در حذف کامنت');
                }
            } catch (e) {
                showToast('خطای شبکه در حذف کامنت');
            }
        }

        function closeEditExpenseModal() {
            document.getElementById('editExpenseModal').classList.remove('active');
        }

        function toggleAllEditExpMembers() {
            const mode = appState.editSplitMode || 'equal';
            if (mode === 'equal') {
                const cbs = document.querySelectorAll('.edit-exp-member-cb');
                const allChecked = Array.from(cbs).every(cb => cb.checked);
                cbs.forEach(cb => {
                    cb.checked = !allChecked;
                    appState.editWeights[parseInt(cb.value)] = cb.checked ? 1 : 0;
                });
                updateEditSharePreview();
            } else if (mode === 'weighted') {
                Object.keys(appState.editWeights).forEach(k => appState.editWeights[k] = 1);
                renderEditMembersList();
            }
        }

        async function submitEditExpense(btn) {
            const expId = parseInt(document.getElementById('editExpId').value);
            const groupId = parseInt(document.getElementById('editExpGroupId').value);
            const title = document.getElementById('editExpTitleInput').value.trim();
            const amount = parseNum(document.getElementById('editExpAmountInput').value);
            const payerId = parseInt(document.getElementById('editExpPayerSelect').value) || null;

            if (!title) {
                showToast('⚠️ عنوان هزینه نمی‌تواند خالی باشد');
                return;
            }
            if (amount <= 0) {
                showToast('⚠️ مبلغ هزینه باید بیشتر از صفر باشد');
                return;
            }

            const mode = appState.editSplitMode || 'equal';
            let payload = {
                expense_id: expId,
                group_id: groupId,
                title: title,
                amount: amount,
                payer_id: payerId,
                actor_id: appState.userId || payerId
            };

            if (mode === 'equal') {
                const checked = Array.from(document.querySelectorAll('.edit-exp-member-cb:checked'));
                if (checked.length === 0) {
                    showToast('⚠️ حداقل باید یک نفر در این هزینه سهیم باشد');
                    return;
                }
                payload.participant_ids = checked.map(cb => parseInt(cb.value));
            } else if (mode === 'weighted') {
                const shares = computeWeightedSharesJS(amount, appState.editWeights || {});
                if (Object.keys(shares).length === 0) {
                    showToast('⚠️ حداقل یک نفر باید ضریب داشته باشد');
                    return;
                }
                payload.shares = shares;
            } else {
                const inputs = Array.from(document.querySelectorAll('.edit-custom-share-inp'));
                const shares = {};
                let sum = 0;
                inputs.forEach(i => {
                    const val = parseNum(i.value);
                    if (val > 0) shares[parseInt(i.dataset.uid)] = val;
                    sum += val;
                });
                if (Object.keys(shares).length === 0) {
                    showToast('⚠️ حداقل یک نفر باید سهم داشته باشد');
                    return;
                }
                if (Math.abs(sum - amount) > 5) {
                    showToast('⚠️ جمع مبالغ دلخواه باید با مبلغ کل برابر باشد');
                    return;
                }
                payload.shares = shares;
            }

            await runLocked(btn, async () => {
                try {
                    const res = await fetch('/api/app/edit_expense', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify(payload)
                    });
                    const resData = await res.json();
                    if (resData.success) {
                        showToast('✅ هزینه با موفقیت به‌روزرسانی شد 🌸');
                        closeEditExpenseModal();
                        await loadData();
                        renderGroupsTab();
                    } else {
                        showToast(resData.error || 'خطا در ویرایش هزینه');
                    }
                } catch(e) {
                    showToast('خطای شبکه در ویرایش هزینه');
                }
            });
        }

        async function submitDeleteExpense(btn) {
            const expId = parseInt(document.getElementById('editExpId').value);
            const groupId = parseInt(document.getElementById('editExpGroupId').value);
            const ok = await askConfirm('حذف هزینه', 'آیا از حذف دائمی این هزینه مطمئن هستید؟');
            if (!ok) return;

            await runLocked(btn, async () => {
                try {
                    const res = await fetch('/api/app/delete_expense', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ expense_id: expId, group_id: groupId, actor_id: appState.userId || 0 })
                    });
                    const resData = await res.json();
                    if (resData.success) {
                        showToast('هزینه با موفقیت حذف شد');
                        closeEditExpenseModal();
                        await loadData();
                        renderGroupsTab();
                    } else {
                        showToast(resData.error || 'خطا در حذف هزینه');
                    }
                } catch(e) {
                    showToast('خطای شبکه در حذف هزینه');
                }
            });
        }

        // دیکشنری پیش‌شماره‌های بانکی ایران برای شناسایی خودکار کارت
        const IRAN_BANK_BINS = {
            "603799": "بانک ملی",
            "589210": "بانک سپه",
            "627648": "بانک صادرات",
            "627961": "بانک صنعت و معدن",
            "603770": "بانک کشاورزی",
            "628023": "بانک مسکن",
            "627760": "پست بانک",
            "502908": "بانک توسعه تعاون",
            "627412": "بانک اقتصاد نوین",
            "622106": "بانک پارسیان",
            "502229": "بانک پاسارگاد",
            "639607": "بانک سرمایه",
            "636214": "بانک آینده",
            "627381": "بانک انصار",
            "610433": "بانک ملت",
            "627353": "بانک تجارت",
            "505416": "بانک گردشگری",
            "505785": "بانک ایران زمین",
            "639346": "بانک سینا",
            "585983": "بانک تجارت",
            "863588": "بانک سامان",
            "621986": "بانک سامان",
            "505801": "بانک کوثر",
            "504706": "بانک شهر",
            "606373": "بلو بانک (Blu) / مهر ایران",
            "502938": "بانک دی",
            "504172": "بانک رسالت",
            "639599": "بانک قوامین",
            "636949": "بانک حکمت"
        };

        // باز و بسته کردن مودال ثبت کارت بانکی
        function openAddCardModal() {
            document.getElementById('newCardNumberInput').value = '';
            document.getElementById('newCardBankNameInput').value = '';
            document.getElementById('detectedBankBadge').innerText = '';
            document.getElementById('addCardModal').classList.add('active');
            if (tg?.HapticFeedback) tg.HapticFeedback.impactOccurred('light');
        }

        function closeAddCardModal() {
            document.getElementById('addCardModal').classList.remove('active');
        }

        function onCardNumberChange(input) {
            let digits = toEnglishDigits(input.value).replace(/\D/g, '');
            if (digits.length > 16) digits = digits.substring(0, 16);
            
            // قالب‌بندی ۴ رقم ۴ رقم با فاصله
            const formatted = digits.replace(/(\d{4})/g, '$1 ').trim();
            input.value = formatted;

            // تشخیص هوشمند نام بانک
            if (digits.length >= 6) {
                const bin = digits.substring(0, 6);
                const bank = IRAN_BANK_BINS[bin];
                if (bank) {
                    const bankInput = document.getElementById('newCardBankNameInput');
                    bankInput.value = bank;
                    document.getElementById('detectedBankBadge').innerText = '✓ ' + bank;
                } else {
                    document.getElementById('detectedBankBadge').innerText = '';
                }
            } else {
                document.getElementById('detectedBankBadge').innerText = '';
            }
        }

        async function submitNewCard(btn) {
            const raw = document.getElementById('newCardNumberInput').value;
            const digits = toEnglishDigits(raw).replace(/\D/g, '');
            const bankName = document.getElementById('newCardBankNameInput').value.trim() || 'بانک';

            if (digits.length !== 16) {
                showToast('⚠️ شماره کارت باید ۱۶ رقم باشد');
                return;
            }

            await runLocked(btn, async () => {
                try {
                    const res = await fetch('/api/app/add_card', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({
                            user_id: appState.userId || 1,
                            card_number: digits,
                            bank_name: bankName
                        })
                    });
                    const resData = await res.json();
                    if (resData.success) {
                        closeAddCardModal();
                        triggerConfetti();
                        showToast('کارت بانکی با موفقیت ثبت شد 💳✨');
                        await loadData();
                    } else {
                        showToast('خطا: ' + (resData.error || 'شماره کارت نامعتبر است'));
                    }
                } catch (e) {
                    showToast('خطا در ارتباط با سرور');
                }
            });
        }

        async function setDefaultCard(cardId) {
            const uid = appState.userId || appState.userData?.user?.id;
            if (!uid) return;
            try {
                const res = await fetch('/api/app/set_default_card', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ user_id: uid, card_id: cardId })
                });
                const resData = await res.json();
                if (resData.success) {
                    showToast('⭐ کارت اصلی با موفقیت تغییر کرد');
                    await loadData();
                } else {
                    showToast(resData.error || 'خطا در انتخاب کارت اصلی');
                }
            } catch (e) {
                showToast('خطای شبکه');
            }
        }

        async function deleteCard(cardId) {
            const uid = appState.userId || appState.userData?.user?.id;
            if (!uid) return;
            const ok = await askConfirm('حذف کارت بانکی', 'آیا از حذف این کارت بانکی مطمئن هستید؟');
            if (!ok) return;
            try {
                const res = await fetch('/api/app/delete_card', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ user_id: uid, card_id: cardId })
                });
                const resData = await res.json();
                if (resData.success) {
                    showToast('🗑️ کارت بانکی حذف شد');
                    await loadData();
                } else {
                    showToast(resData.error || 'خطا در حذف کارت');
                }
            } catch (e) {
                showToast('خطای شبکه');
            }
        }

        // اجرای شروع اولیه
        window.addEventListener('DOMContentLoaded', () => {
            loadData();
        });
    </script>
</body>
</html>"""


# ---------------------------------------------------------------------------
# روت‌ها و API های وب‌سرور برای مینی‌اپ تلگرام
# ---------------------------------------------------------------------------

async def miniapp_page_handler(request: web.Request) -> web.Response:
    """صفحه اختصاصی مینی‌اپ تلگرام"""
    return web.Response(text=MINI_APP_HTML, content_type="text/html", charset="utf-8")


async def api_users_handler(request: web.Request) -> web.Response:
    """دریافت لیست کاربران فعال جهت سوئیچ پروفایل یا تست"""
    try:
        async with aiosqlite.connect(db.DB_PATH) as conn:
            conn.row_factory = aiosqlite.Row
            async with conn.execute("SELECT id, full_name, calling_name, username FROM users WHERE is_active = 1 LIMIT 50") as cur:
                rows = [dict(r) for r in await cur.fetchall()]
        return web.json_response(rows, headers={"Access-Control-Allow-Origin": "*"})
    except Exception as e:
        return web.json_response({"error": str(e)}, status=500, headers={"Access-Control-Allow-Origin": "*"})


async def api_user_data_handler(request: web.Request) -> web.Response:
    """دریافت بسته کامل اطلاعات کاربر برای مینی‌اپ (پروفایل، گروه‌ها، ترازها، کارت‌ها، غذاها)"""
    try:
        user_id_param = request.query.get("user_id")
        user_id = int(user_id_param) if user_id_param and user_id_param.isdigit() else None

        # بررسی هدر سفارشی
        if not user_id:
            hdr_uid = request.headers.get("X-User-Id")
            if hdr_uid and hdr_uid.isdigit():
                user_id = int(hdr_uid)

        # بررسی داده‌های احراز هویت تلگرام
        if not user_id:
            init_data = request.headers.get("X-Telegram-Init-Data") or request.query.get("init_data")
            if init_data:
                try:
                    import urllib.parse, json
                    parsed_qs = urllib.parse.parse_qs(init_data)
                    if "user" in parsed_qs:
                        u_data = json.loads(parsed_qs["user"][0])
                        if "id" in u_data:
                            user_id = int(u_data["id"])
                except Exception:
                    pass

        if not user_id:
            # در صورتی که هیچ شناسه‌ای ارسال نشده باشد، نباید اکانت کاربر دیگری تصادفی لود شود!
            return web.json_response({
                "user": None,
                "error": "شناسه کاربر نامشخص است. لطفاً مینی‌اپ را از طریق ربات تلگرام باز کنید.",
                "cards": [],
                "groups": [],
                "overall_stats": {"total_creditor": 0, "total_debtor": 0, "net_total": 0},
                "custom_foods": []
            }, headers={"Access-Control-Allow-Origin": "*"})

        try:
            from cloud_db_sync import sync_from_cloud_if_updated
            await asyncio.wait_for(sync_from_cloud_if_updated(min_interval_seconds=12), timeout=3.0)
        except Exception:
            pass

        await db.ensure_user_exists(user_id)

        async with aiosqlite.connect(db.DB_PATH) as conn:
            conn.row_factory = aiosqlite.Row
            # اطلاعات پروفایل کاربر
            async with conn.execute("SELECT id, full_name, calling_name, username, card_number, bank_name, fun_avatar, fun_title FROM users WHERE id = ?", (user_id,)) as cur:
                user_row = await cur.fetchone()
                user = dict(user_row) if user_row else {"id": user_id, "full_name": "کاربر گرامی", "calling_name": "کاربر گرامی"}

        if not user.get("fun_avatar") or not user.get("fun_title"):
            fp = await db.get_user_fun_profile(user_id)
            user["fun_avatar"] = fp["fun_avatar"]
            user["fun_title"] = fp["fun_title"]
        user["fun_avatar_url"] = get_fun_avatar_url(user.get("fun_title"), user_id)

        # کارت‌های بانکی کاربر
        cards = await db.get_user_cards(user_id)

        # گروه‌های کاربر
        groups = await db.get_user_groups(user_id)
        
        total_creditor = 0
        total_debtor = 0
        groups_payload = []

        for g in groups:
            gid = g["id"]
            members = await db.get_group_members(gid)
            for m in members:
                m["fun_avatar_url"] = get_fun_avatar_url(m.get("fun_title"), m.get("id"))
            active_expenses = await db.get_active_expenses(gid)
            balances = calculate_group_balances(members, active_expenses)
            shopping_items = await db.get_group_shopping_items(gid)
            bought_items = await db.get_bought_shopping_items(gid, limit=10)

            # افزودن کارت طلبکار به فرمول تسویه و تضمین نام‌های خوانا
            for s in balances.get("settlements", []):
                from_u = s.get("from_user") or {}
                to_u = s.get("to_user") or {}
                if not s.get("from_name"):
                    s["from_name"] = from_u.get("display_name") or from_u.get("nickname") or from_u.get("calling_name") or from_u.get("full_name") or "عضو"
                if not s.get("to_name"):
                    s["to_name"] = to_u.get("display_name") or to_u.get("nickname") or to_u.get("calling_name") or to_u.get("full_name") or "عضو"

                to_uid = to_u.get("id") or s.get("to_id")
                if to_uid:
                    s_card = await db.get_user_card(to_uid)
                    raw_card = s_card.get("card_number") if s_card else None
                    s["to_card"] = raw_card
                    if raw_card:
                        digits = "".join(filter(str.isdigit, str(raw_card)))
                        if len(digits) == 16:
                            s["to_card_formatted"] = f"{digits[:4]} {digits[4:8]} {digits[8:12]} {digits[12:]}"
                        else:
                            s["to_card_formatted"] = raw_card
                    else:
                        s["to_card_formatted"] = None

            # استخراج تراز این کاربر در گروه
            user_stat = next((m for m in balances.get("member_stats", []) if m["user"]["id"] == user_id), None)
            user_net = user_stat["net"] if user_stat else 0
            if user_net > 0:
                total_creditor += user_net
            elif user_net < 0:
                total_debtor += abs(user_net)

            groups_payload.append({
                "id": gid,
                "title": g["title"],
                "invite_code": g["invite_code"],
                "tone": g.get("tone", "friendly"),
                "members": members,
                "expenses": active_expenses,
                "balances": balances,
                "shopping_items": shopping_items,
                "bought_items": bought_items
            })

        import random
        daily_quote = random.choice(CAFE_MOTIVATIONAL_QUOTES)
        custom_foods = await db.get_custom_foods()
        preferences = await db.get_user_preferences(user_id)

        data = {
            "user": user,
            "preferences": preferences,
            "cards": cards,
            "groups": groups_payload,
            "custom_foods": custom_foods,
            "overall_stats": {
                "total_creditor": total_creditor,
                "total_debtor": total_debtor,
                "net_total": total_creditor - total_debtor
            },
            "daily_quote": daily_quote,
            "bot_username": request.app.get("bot_username") or os.getenv("BOT_USERNAME", "ddongg107_bot")
        }
        resp_headers = {
            "Access-Control-Allow-Origin": "*",
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "Expires": "0"
        }
        return web.json_response(data, headers=resp_headers)
    except Exception as e:
        logger.error(f"api_user_data_handler error: {e}", exc_info=True)
        return web.json_response({"error": str(e)}, status=500, headers={"Access-Control-Allow-Origin": "*"})


async def api_add_expense_handler(request: web.Request) -> web.Response:
    """ثبت مستقیم هزینه از طریق مینی‌اپ همراه با اعلان زنده به اعضای درگیر"""
    try:
        body = await request.json()
        group_id = int(body["group_id"])
        payer_id = int(body["payer_id"])
        actor_id = int(body.get("actor_id") or payer_id)
        title = str(body["title"]).strip()
        amount = int(body["amount"])
        raw_shares = body["shares"]
        if not isinstance(raw_shares, dict):
            return web.json_response({"success": False, "error": "ساختار سهم‌ها نامعتبر است"}, status=400, headers={"Access-Control-Allow-Origin": "*"})

        parsed_shares = {int(k): int(v) for k, v in raw_shares.items()}
        if any(v < 0 for v in parsed_shares.values()):
            return web.json_response({"success": False, "error": "سهم منفی مجاز نیست"}, status=400, headers={"Access-Control-Allow-Origin": "*"})

        shares = {k: v for k, v in parsed_shares.items() if v > 0}
        if amount <= 0 or not title or not shares:
            return web.json_response({"success": False, "error": "ورودی نامعتبر"}, status=400, headers={"Access-Control-Allow-Origin": "*"})

        if abs(sum(shares.values()) - amount) > 5:
            return web.json_response({"success": False, "error": "جمع سهم‌ها با مبلغ کل هزینه برابر نیست"}, status=400, headers={"Access-Control-Allow-Origin": "*"})

        group = await db.get_group_by_id(group_id)
        if not group:
            return web.json_response({"success": False, "error": "گروه یافت نشد"}, status=404, headers={"Access-Control-Allow-Origin": "*"})

        exp_id = await db.add_expense(group_id, payer_id, title, amount, shares)
        from notifications import notify_expense_event
        await notify_expense_event("added", group_id, actor_id, title, amount, payer_id, shares, expense_id=exp_id)
        return web.json_response({"success": True, "expense_id": exp_id}, headers={"Access-Control-Allow-Origin": "*"})
    except (ValueError, TypeError, KeyError) as e:
        return web.json_response({"success": False, "error": f"ورودی نامعتبر: {e}"}, status=400, headers={"Access-Control-Allow-Origin": "*"})
    except Exception as e:
        logger.error(f"api_add_expense_handler error: {e}", exc_info=True)
        return web.json_response({"success": False, "error": str(e)}, status=500, headers={"Access-Control-Allow-Origin": "*"})


async def api_add_shopping_item_handler(request: web.Request) -> web.Response:
    """ثبت قلم جدید در فاکتور یا خریدهای خونه از طریق مینی‌اپ"""
    try:
        body = await request.json()
        group_id = int(body["group_id"])
        user_id = int(body["user_id"])
        item_name = str(body["item_name"]).strip()
        unit_price = int(body.get("unit_price", 0) or 0)
        quantity = float(body.get("quantity", 1) or 1)

        if not item_name or unit_price < 0:
            return web.json_response({"success": False, "error": "ورودی نامعتبر"}, status=400, headers={"Access-Control-Allow-Origin": "*"})

        it_id = await db.add_shopping_item(group_id, user_id, item_name, unit_price, quantity)
        return web.json_response({"success": True, "item_id": it_id}, headers={"Access-Control-Allow-Origin": "*"})
    except Exception as e:
        logger.error(f"api_add_shopping_item_handler error: {e}", exc_info=True)
        return web.json_response({"success": False, "error": str(e)}, status=500, headers={"Access-Control-Allow-Origin": "*"})


async def api_add_shopping_items_bulk_handler(request: web.Request) -> web.Response:
    """افزودن دسته‌ای اقلام به لیست خرید از طریق مینی‌اپ"""
    try:
        body = await request.json()
        group_id = int(body["group_id"])
        user_id = int(body["user_id"])
        text = str(body.get("text", "")).strip()

        items = parse_bulk_shopping_text(text)
        if not items:
            return web.json_response({"success": False, "error": "هیچ قلم معتبری در متن لیست خرید یافت نشد"}, status=400, headers={"Access-Control-Allow-Origin": "*"})

        inserted_ids = await db.add_shopping_items_bulk(group_id, user_id, items)
        return web.json_response({"success": True, "count": len(inserted_ids), "item_ids": inserted_ids}, headers={"Access-Control-Allow-Origin": "*"})
    except Exception as e:
        logger.error(f"api_add_shopping_items_bulk_handler error: {e}", exc_info=True)
        return web.json_response({"success": False, "error": str(e)}, status=500, headers={"Access-Control-Allow-Origin": "*"})


async def api_delete_shopping_item_handler(request: web.Request) -> web.Response:
    """حذف قلم فاکتور از طریق مینی‌اپ"""
    try:
        body = await request.json()
        item_id = int(body["item_id"])
        group_id = int(body["group_id"])
        res = await db.delete_shopping_item(item_id, group_id)
        return web.json_response({"success": bool(res)}, headers={"Access-Control-Allow-Origin": "*"})
    except Exception as e:
        return web.json_response({"success": False, "error": str(e)}, status=500, headers={"Access-Control-Allow-Origin": "*"})


async def api_edit_shopping_item_handler(request: web.Request) -> web.Response:
    """ویرایش قلم خرید از طریق مینی‌اپ"""
    try:
        body = await request.json()
        item_id = int(body["item_id"])
        group_id = int(body["group_id"])
        item_name = body.get("item_name")
        unit_price = body.get("unit_price")
        quantity = body.get("quantity")

        if item_name is not None:
            item_name = str(item_name).strip()
            if not item_name:
                return web.json_response({"success": False, "error": "نام کالا نمی‌تواند خالی باشد"}, status=400, headers={"Access-Control-Allow-Origin": "*"})

        if unit_price is not None:
            unit_price = int(unit_price)
            if unit_price < 0:
                return web.json_response({"success": False, "error": "قیمت نمی‌تواند منفی باشد"}, status=400, headers={"Access-Control-Allow-Origin": "*"})

        if quantity is not None:
            quantity = float(quantity)
            if quantity <= 0:
                return web.json_response({"success": False, "error": "تعداد باید بیشتر از صفر باشد"}, status=400, headers={"Access-Control-Allow-Origin": "*"})

        res = await db.update_shopping_item(item_id, group_id, item_name=item_name, quantity=quantity, unit_price=unit_price)
        return web.json_response({"success": bool(res)}, headers={"Access-Control-Allow-Origin": "*"})
    except Exception as e:
        logger.error(f"api_edit_shopping_item_handler error: {e}", exc_info=True)
        return web.json_response({"success": False, "error": str(e)}, status=500, headers={"Access-Control-Allow-Origin": "*"})


async def api_add_card_handler(request: web.Request) -> web.Response:
    """افزودن کارت بانکی از طریق مینی‌اپ"""
    try:
        body = await request.json()
        user_id = int(body["user_id"])
        card_number = str(body["card_number"]).strip()
        bank_name = str(body.get("bank_name") or "").strip()

        clean = clean_card_input(card_number)
        if not clean:
            return web.json_response({"success": False, "error": "شماره کارت ۱۶ رقمی معتبر نیست"}, status=400, headers={"Access-Control-Allow-Origin": "*"})

        if not bank_name:
            bank_name = detect_bank_name(clean) or "بانک"

        card_id, _ = await db.add_user_card(user_id, clean, bank_name)
        return web.json_response({"success": True, "card_id": card_id}, headers={"Access-Control-Allow-Origin": "*"})
    except Exception as e:
        return web.json_response({"success": False, "error": str(e)}, status=500, headers={"Access-Control-Allow-Origin": "*"})


async def api_add_food_handler(request: web.Request) -> web.Response:
    """افزودن غذای دلخواه جدید به گردونه از طریق مینی‌اپ"""
    try:
        body = await request.json()
        group_id = int(body["group_id"]) if body.get("group_id") else None
        user_id = int(body["user_id"]) if body.get("user_id") else None
        name = str(body["name"]).strip()
        category = str(body.get("category") or "all")
        emoji = str(body.get("emoji") or "🍽️")
        description = str(body.get("description") or "پیشنهاد دلخواه دورهمی شما ✨")

        if not name:
            return web.json_response({"success": False, "error": "نام غذا نمی‌تواند خالی باشد"}, status=400, headers={"Access-Control-Allow-Origin": "*"})

        food_id = await db.add_custom_food(group_id, user_id, name, category, emoji, description)
        return web.json_response({"success": True, "food_id": food_id}, headers={"Access-Control-Allow-Origin": "*"})
    except Exception as e:
        logger.error(f"api_add_food_handler error: {e}", exc_info=True)
        return web.json_response({"success": False, "error": str(e)}, status=500, headers={"Access-Control-Allow-Origin": "*"})


async def api_delete_food_handler(request: web.Request) -> web.Response:
    """حذف غذای سفارشی از طریق مینی‌اپ"""
    try:
        body = await request.json()
        food_id = int(body["food_id"])
        res = await db.delete_custom_food(food_id)
        return web.json_response({"success": bool(res)}, headers={"Access-Control-Allow-Origin": "*"})
    except Exception as e:
        return web.json_response({"success": False, "error": str(e)}, status=500, headers={"Access-Control-Allow-Origin": "*"})


async def api_mark_shopping_items_bought_handler(request: web.Request) -> web.Response:
    """علامت‌گذاری اقلام به عنوان خریداری‌شده از طریق مینی‌اپ"""
    try:
        body = await request.json()
        raw_ids = body.get("item_ids", [])
        buyer_id = int(body.get("buyer_id", 0)) or None
        item_ids = [int(x) for x in raw_ids if str(x).isdigit()]
        if not item_ids:
            return web.json_response({"success": False, "error": "اقلام مشخص نشده‌اند"}, status=400, headers={"Access-Control-Allow-Origin": "*"})

        await db.mark_shopping_items_bought(item_ids, buyer_id=buyer_id)
        return web.json_response({"success": True, "count": len(item_ids)}, headers={"Access-Control-Allow-Origin": "*"})
    except Exception as e:
        logger.error(f"api_mark_shopping_items_bought_handler error: {e}", exc_info=True)
        return web.json_response({"success": False, "error": str(e)}, status=500, headers={"Access-Control-Allow-Origin": "*"})


async def api_notify_shopping_purchase_handler(request: web.Request) -> web.Response:
    """ارسال اعلان خرید اقلام به سایر اعضای گروه از طریق مینی‌اپ"""
    try:
        body = await request.json()
        group_id = int(body.get("group_id", 0))
        buyer_id = int(body.get("buyer_id", 0))
        total_amount = int(body.get("total_amount", 0))
        raw_items = body.get("items", [])

        if not group_id:
            return web.json_response({"success": False, "error": "شناسه گروه الزامی است"}, status=400, headers={"Access-Control-Allow-Origin": "*"})

        group = await db.get_group_by_id(group_id)
        if not group:
            return web.json_response({"success": False, "error": "گروه یافت نشد"}, status=404, headers={"Access-Control-Allow-Origin": "*"})

        members = await db.get_group_members(group_id)
        buyer = next((m for m in members if m["id"] == buyer_id), None)
        buyer_name = (buyer.get("display_name") or buyer.get("nickname") or buyer.get("calling_name") or buyer.get("full_name")) if buyer else "هم‌گروهی"

        if raw_items:
            items_lines = "\n".join(
                f"• <b>{safe(it.get('name', 'کالا'))}</b> ({safe(it.get('qty', 1))})"
                for it in raw_items
            )
        else:
            bought_items = await db.get_bought_shopping_items(group_id, limit=15)
            bought_by_user = [it for it in bought_items if it.get("buyer_id") == buyer_id]
            if bought_by_user:
                items_lines = "\n".join(
                    f"• <b>{safe(it['item_name'])}</b> ({safe(it['quantity'])})"
                    for it in bought_by_user[:10]
                )
            else:
                items_lines = "• اقلام ثبت‌شده در فاکتور خرید اخیر"

        amount_str = format_amount(total_amount) if total_amount > 0 else ""
        amount_line = f"\n💰 <b>مجموع کل فاکتور: {amount_str}</b>\n<i>(دنگ آن در حساب گروه محاسبه و ثبت شد)</i>\n" if amount_str else ""

        notice_text = (
            f"🛍️ <b>خریدهای خونه انجام شد!</b> 🧺✨\n\n"
            f"گروه: <b>«{safe(group['title'])}»</b>\n"
            f"👤 <b>خریدار:</b> {safe(buyer_name)}\n\n"
            f"✅ <b>اقلام زیر خریداری شدند و دیگر نیازی به خرید ندارند:</b>\n"
            f"{items_lines}\n"
            f"{amount_line}\n"
            f"🌸 <i>دست خریدار پر برکت و دلش شاد!</i> ❤️"
        )

        sent_count = 0
        if BOT_TOKEN:
            import aiohttp
            telegram_api_url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
            async with aiohttp.ClientSession() as session:
                for m in members:
                    if m["id"] != buyer_id:
                        prefs = await db.get_user_preferences(m["id"])
                        if not prefs.get("notify_expenses", True):
                            continue
                        try:
                            payload = {
                                "chat_id": m["id"],
                                "text": notice_text,
                                "parse_mode": "HTML"
                            }
                            async with session.post(telegram_api_url, json=payload, timeout=aiohttp.ClientTimeout(total=5)) as resp:
                                if resp.status == 200:
                                    sent_count += 1
                        except Exception as e:
                            logger.warning(f"Failed to notify member {m['id']}: {e}")

        return web.json_response({"success": True, "sent_count": sent_count}, headers={"Access-Control-Allow-Origin": "*"})
    except Exception as e:
        logger.error(f"api_notify_shopping_purchase_handler error: {e}", exc_info=True)
        return web.json_response({"success": False, "error": str(e)}, status=500, headers={"Access-Control-Allow-Origin": "*"})


async def api_edit_expense_handler(request: web.Request) -> web.Response:
    """ویرایش کامل هزینه (عنوان، مبلغ، پرداخت‌کننده و سهم‌های مساوی/ضریبی/دلخواه) از طریق مینی‌اپ"""
    try:
        body = await request.json()
        expense_id = int(body["expense_id"])
        group_id = int(body["group_id"])
        title = str(body["title"]).strip() if body.get("title") else None
        amount = int(body.get("amount", 0)) if body.get("amount") else None
        payer_id = int(body["payer_id"]) if body.get("payer_id") else None
        raw_shares = body.get("shares")
        participant_ids = [int(x) for x in body.get("participant_ids", []) if str(x).isdigit()]

        if raw_shares and isinstance(raw_shares, dict):
            shares_dict = {int(k): int(v) for k, v in raw_shares.items()}
            success, err = await db.update_expense_full(
                expense_id,
                group_id,
                new_title=title,
                new_amount=amount,
                new_payer_id=payer_id,
                new_shares=shares_dict,
            )
        elif participant_ids:
            success, err = await db.update_expense_participants(
                expense_id,
                group_id,
                participant_ids,
                new_amount=amount,
                new_payer_id=payer_id,
            )
            if success and title:
                await db.update_expense_full(expense_id, group_id, new_title=title)
        else:
            return web.json_response({"success": False, "error": "حداقل یک نفر باید در دنگ سهیم باشد"}, status=400, headers={"Access-Control-Allow-Origin": "*"})

        if not success:
            return web.json_response({"success": False, "error": err or "خطا در ویرایش هزینه"}, status=400, headers={"Access-Control-Allow-Origin": "*"})

        updated_exp = await db.get_expense_by_id(expense_id, group_id)
        if updated_exp:
            actor_id = int(body.get("actor_id") or payer_id or updated_exp["payer_id"])
            sh_map = {s["user_id"]: s["share_amount"] for s in updated_exp.get("shares", [])}
            from notifications import notify_expense_event
            await notify_expense_event("updated", group_id, actor_id, updated_exp["title"], updated_exp["amount"], updated_exp["payer_id"], sh_map, expense_id=expense_id)

        return web.json_response({"success": True}, headers={"Access-Control-Allow-Origin": "*"})
    except Exception as e:
        logger.error(f"api_edit_expense_handler error: {e}", exc_info=True)
        return web.json_response({"success": False, "error": str(e)}, status=500, headers={"Access-Control-Allow-Origin": "*"})


async def api_delete_expense_handler(request: web.Request) -> web.Response:
    """حذف هزینه از طریق مینی‌اپ همراه با اعلان به اعضا"""
    try:
        body = await request.json()
        expense_id = int(body["expense_id"])
        group_id = int(body["group_id"])
        actor_id = int(body.get("actor_id") or 0)

        exp_snapshot = await db.get_expense_by_id(expense_id, group_id)
        success = await db.delete_expense(expense_id, group_id)
        if success and exp_snapshot:
            sh_map = {s["user_id"]: s["share_amount"] for s in exp_snapshot.get("shares", [])}
            from notifications import notify_expense_event
            await notify_expense_event("deleted", group_id, actor_id, exp_snapshot["title"], exp_snapshot["amount"], exp_snapshot["payer_id"], sh_map)
        return web.json_response({"success": bool(success)}, headers={"Access-Control-Allow-Origin": "*"})
    except Exception as e:
        logger.error(f"api_delete_expense_handler error: {e}", exc_info=True)
        return web.json_response({"success": False, "error": str(e)}, status=500, headers={"Access-Control-Allow-Origin": "*"})


async def api_update_preferences_handler(request: web.Request) -> web.Response:
    """به‌روزرسانی تنظیمات شخصی کاربر (پیام صبحگاهی و اعلان هزینه) از مینی‌اپ"""
    try:
        body = await request.json()
        user_id = int(body["user_id"])
        try:
            from cloud_db_sync import sync_from_cloud_if_updated
            await asyncio.wait_for(sync_from_cloud_if_updated(min_interval_seconds=12), timeout=3.0)
        except Exception:
            pass

        await db.ensure_user_exists(user_id)
        if "daily_quote_enabled" in body:
            await db.set_user_preference(user_id, "daily_quote_enabled", bool(body["daily_quote_enabled"]))
        if "notify_expenses" in body:
            await db.set_user_preference(user_id, "notify_expenses", bool(body["notify_expenses"]))
        prefs = await db.get_user_preferences(user_id)
        return web.json_response({"success": True, "preferences": prefs}, headers={"Access-Control-Allow-Origin": "*"})
    except (ValueError, TypeError, KeyError) as e:
        return web.json_response({"success": False, "error": f"ورودی نامعتبر: {e}"}, status=400, headers={"Access-Control-Allow-Origin": "*"})
    except Exception as e:
        logger.error(f"api_update_preferences_handler error: {e}", exc_info=True)
        return web.json_response({"success": False, "error": str(e)}, status=500, headers={"Access-Control-Allow-Origin": "*"})


async def api_update_profile_handler(request: web.Request) -> web.Response:
    """تغییر نام نمایشی کاربر از طریق مینی‌اپ"""
    try:
        body = await request.json()
        user_id = int(body["user_id"])
        raw_name = str(body.get("calling_name") or "").strip()
        clean = clean_input_name(raw_name)
        if not clean or not is_valid_user_name(clean):
            return web.json_response(
                {"success": False, "error": "نام باید بین ۲ تا ۳۰ حرف فارسی یا انگلیسی بدون عدد باشد"},
                status=400,
                headers={"Access-Control-Allow-Origin": "*"},
            )
        try:
            from cloud_db_sync import sync_from_cloud_if_updated
            await asyncio.wait_for(sync_from_cloud_if_updated(min_interval_seconds=12), timeout=3.0)
        except Exception:
            pass

        await db.ensure_user_exists(user_id)
        await db.set_user_calling_name(user_id, clean)
        return web.json_response({"success": True, "calling_name": clean}, headers={"Access-Control-Allow-Origin": "*"})
    except (ValueError, TypeError, KeyError) as e:
        return web.json_response({"success": False, "error": f"ورودی نامعتبر: {e}"}, status=400, headers={"Access-Control-Allow-Origin": "*"})
    except Exception as e:
        logger.error(f"api_update_profile_handler error: {e}", exc_info=True)
        return web.json_response({"success": False, "error": str(e)}, status=500, headers={"Access-Control-Allow-Origin": "*"})


async def api_set_default_card_handler(request: web.Request) -> web.Response:
    """انتخاب کارت بانکی اصلی کاربر از طریق مینی‌اپ"""
    try:
        body = await request.json()
        user_id = int(body["user_id"])
        card_id = int(body["card_id"])
        ok = await db.set_default_card(user_id, card_id)
        if not ok:
            return web.json_response({"success": False, "error": "کارت یافت نشد"}, status=404, headers={"Access-Control-Allow-Origin": "*"})
        return web.json_response({"success": True}, headers={"Access-Control-Allow-Origin": "*"})
    except (ValueError, TypeError, KeyError) as e:
        return web.json_response({"success": False, "error": f"ورودی نامعتبر: {e}"}, status=400, headers={"Access-Control-Allow-Origin": "*"})
    except Exception as e:
        logger.error(f"api_set_default_card_handler error: {e}", exc_info=True)
        return web.json_response({"success": False, "error": str(e)}, status=500, headers={"Access-Control-Allow-Origin": "*"})


async def api_delete_card_handler(request: web.Request) -> web.Response:
    """حذف کارت بانکی کاربر از طریق مینی‌اپ"""
    try:
        body = await request.json()
        user_id = int(body["user_id"])
        card_id = int(body["card_id"])
        ok = await db.delete_user_card(user_id, card_id)
        if not ok:
            return web.json_response({"success": False, "error": "کارت یافت نشد"}, status=404, headers={"Access-Control-Allow-Origin": "*"})
        return web.json_response({"success": True}, headers={"Access-Control-Allow-Origin": "*"})
    except (ValueError, TypeError, KeyError) as e:
        return web.json_response({"success": False, "error": f"ورودی نامعتبر: {e}"}, status=400, headers={"Access-Control-Allow-Origin": "*"})
    except Exception as e:
        logger.error(f"api_delete_card_handler error: {e}", exc_info=True)
        return web.json_response({"success": False, "error": str(e)}, status=500, headers={"Access-Control-Allow-Origin": "*"})


async def api_settle_debt_handler(request: web.Request) -> web.Response:
    """تسویه مستقیم یک بدهی مشخص از طریق مینی‌اپ"""
    try:
        body = await request.json()
        group_id = int(body["group_id"])
        debtor_id = int(body["debtor_id"])
        creditor_id = int(body["creditor_id"])
        amount = int(body["amount"])
        if amount <= 0:
            return web.json_response({"success": False, "error": "مبلغ تسویه باید بیشتر از صفر باشد"}, status=400, headers={"Access-Control-Allow-Origin": "*"})

        exp_id = await db.record_debt_settlement(group_id, debtor_id, creditor_id, amount)
        return web.json_response({"success": True, "expense_id": exp_id}, headers={"Access-Control-Allow-Origin": "*"})
    except (ValueError, TypeError, KeyError) as e:
        return web.json_response({"success": False, "error": f"ورودی نامعتبر: {e}"}, status=400, headers={"Access-Control-Allow-Origin": "*"})
    except Exception as e:
        logger.error(f"api_settle_debt_handler error: {e}", exc_info=True)
        return web.json_response({"success": False, "error": str(e)}, status=500, headers={"Access-Control-Allow-Origin": "*"})


async def api_settle_member_handler(request: web.Request) -> web.Response:
    """صفر کردن حساب یک فرد مشخص در گروه از طریق مینی‌اپ"""
    try:
        body = await request.json()
        group_id = int(body["group_id"])
        user_id = int(body["user_id"])

        count = await db.settle_member_balance(group_id, user_id)
        return web.json_response({"success": True, "count": count}, headers={"Access-Control-Allow-Origin": "*"})
    except Exception as e:
        logger.error(f"api_settle_member_handler error: {e}", exc_info=True)
        return web.json_response({"success": False, "error": str(e)}, status=500, headers={"Access-Control-Allow-Origin": "*"})


async def api_settle_group_handler(request: web.Request) -> web.Response:
    """صفر کردن کلی تمام حساب‌های گروه از طریق مینی‌اپ"""
    try:
        body = await request.json()
        group_id = int(body["group_id"])

        count = await db.settle_group(group_id)
        return web.json_response({"success": True, "count": count}, headers={"Access-Control-Allow-Origin": "*"})
    except Exception as e:
        logger.error(f"api_settle_group_handler error: {e}", exc_info=True)
        return web.json_response({"success": False, "error": str(e)}, status=500, headers={"Access-Control-Allow-Origin": "*"})


async def api_notify_payment_handler(request: web.Request) -> web.Response:
    """ارسال پیام اعلام واریزی به طلبکار در تلگرام با دکمه تایید دریافت وجه"""
    try:
        body = await request.json()
        group_id = int(body["group_id"])
        debtor_id = int(body["debtor_id"])
        creditor_id = int(body["creditor_id"])
        amount = int(body["amount"])
        if amount <= 0:
            return web.json_response({"success": False, "error": "مبلغ نامعتبر است"}, status=400, headers={"Access-Control-Allow-Origin": "*"})

        group = await db.get_group_by_id(group_id)
        group_title = group["title"] if group else "دورهمی"
        group_tone = await db.get_group_tone(group_id) if group else "friendly"

        creditor_calling = await db.get_user_calling_name(creditor_id) or "عزیز دلم"
        debtor_calling = await db.get_user_calling_name(debtor_id) or "هم‌گروهی"

        from tones import render_payment_notice
        notice_text = render_payment_notice(
            tone=group_tone,
            debtor_name=debtor_calling,
            creditor_name=creditor_calling,
            amount=amount
        )
        notice_text += f"\n\n👥 <b>دورهمی:</b> {safe(group_title)}"

        sent = False
        if BOT_TOKEN:
            import aiohttp
            telegram_api_url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
            confirm_markup = {
                "inline_keyboard": [
                    [
                        {"text": "✅ تایید دریافت وجه", "callback_data": f"pay:ack:{group_id}:{debtor_id}:{creditor_id}:{amount}"},
                        {"text": "❌ هنوز نیامده", "callback_data": f"pay:nack:{group_id}:{debtor_id}:{creditor_id}"}
                    ]
                ]
            }
            payload = {
                "chat_id": creditor_id,
                "text": notice_text,
                "parse_mode": "HTML",
                "reply_markup": confirm_markup
            }
            async with aiohttp.ClientSession() as session:
                async with session.post(telegram_api_url, json=payload, timeout=aiohttp.ClientTimeout(total=5)) as resp:
                    if resp.status == 200:
                        sent = True

        return web.json_response({"success": True, "sent": sent}, headers={"Access-Control-Allow-Origin": "*"})
    except (ValueError, TypeError, KeyError) as e:
        return web.json_response({"success": False, "error": f"ورودی نامعتبر: {e}"}, status=400, headers={"Access-Control-Allow-Origin": "*"})
    except Exception as e:
        logger.error(f"api_notify_payment_handler error: {e}", exc_info=True)
        return web.json_response({"success": False, "error": str(e)}, status=500, headers={"Access-Control-Allow-Origin": "*"})


async def api_add_comment_handler(request: web.Request) -> web.Response:
    """ثبت کامنت جدید روی هزینه از طریق مینی‌اپ همراه با اعلان زنده به اعضا"""
    try:
        body = await request.json()
        expense_id = int(body["expense_id"])
        group_id = int(body["group_id"])
        user_id = int(body["user_id"])
        comment_text = str(body.get("comment_text") or "").strip()

        if not comment_text:
            return web.json_response({"success": False, "error": "متن کامنت نمی‌تواند خالی باشد"}, status=400, headers={"Access-Control-Allow-Origin": "*"})

        group = await db.get_group_by_id(group_id)
        if not group:
            return web.json_response({"success": False, "error": "گروه یافت نشد"}, status=404, headers={"Access-Control-Allow-Origin": "*"})

        members = await db.get_group_members(group_id)
        if group["created_by"] != user_id and not any(m["id"] == user_id for m in members):
            return web.json_response({"success": False, "error": "فقط اعضای گروه مجاز به ثبت کامنت هستند"}, status=403, headers={"Access-Control-Allow-Origin": "*"})

        comment_id = await db.add_expense_comment(expense_id, group_id, user_id, comment_text)
        if not comment_id:
            return web.json_response({"success": False, "error": "هزینه یافت نشد"}, status=404, headers={"Access-Control-Allow-Origin": "*"})

        from notifications import notify_expense_comment
        await notify_expense_comment(expense_id, group_id, user_id, comment_text[:500])
        return web.json_response({"success": True, "comment_id": comment_id}, headers={"Access-Control-Allow-Origin": "*"})
    except (ValueError, TypeError, KeyError) as e:
        return web.json_response({"success": False, "error": f"ورودی نامعتبر: {e}"}, status=400, headers={"Access-Control-Allow-Origin": "*"})
    except Exception as e:
        logger.error(f"api_add_comment_handler error: {e}", exc_info=True)
        return web.json_response({"success": False, "error": str(e)}, status=500, headers={"Access-Control-Allow-Origin": "*"})


async def api_delete_comment_handler(request: web.Request) -> web.Response:
    """حذف کامنت ثبت‌شده روی هزینه از طریق مینی‌اپ"""
    try:
        body = await request.json()
        comment_id = int(body["comment_id"])
        user_id = int(body["user_id"])
        ok = await db.delete_expense_comment(comment_id, user_id=user_id)
        if not ok:
            return web.json_response({"success": False, "error": "کامنت یافت نشد یا مجاز نیستید"}, status=404, headers={"Access-Control-Allow-Origin": "*"})
        return web.json_response({"success": True}, headers={"Access-Control-Allow-Origin": "*"})
    except (ValueError, TypeError, KeyError) as e:
        return web.json_response({"success": False, "error": f"ورودی نامعتبر: {e}"}, status=400, headers={"Access-Control-Allow-Origin": "*"})
    except Exception as e:
        logger.error(f"api_delete_comment_handler error: {e}", exc_info=True)
        return web.json_response({"success": False, "error": str(e)}, status=500, headers={"Access-Control-Allow-Origin": "*"})


async def api_reroll_profile_handler(request: web.Request) -> web.Response:
    """تولید پروفایل فان و آواتار رندوم جدید برای کاربر از مینی‌اپ"""
    try:
        body = await request.json()
        user_id = int(body["user_id"])
        fp = await db.reroll_user_fun_profile(user_id)
        fp["fun_avatar_url"] = get_fun_avatar_url(fp.get("fun_title"), user_id)
        return web.json_response({"success": True, **fp}, headers={"Access-Control-Allow-Origin": "*"})
    except (ValueError, TypeError, KeyError) as e:
        return web.json_response({"success": False, "error": f"ورودی نامعتبر: {e}"}, status=400, headers={"Access-Control-Allow-Origin": "*"})
    except Exception as e:
        logger.error(f"api_reroll_profile_handler error: {e}", exc_info=True)
        return web.json_response({"success": False, "error": str(e)}, status=500, headers={"Access-Control-Allow-Origin": "*"})


_AVATAR_DIR = Path(__file__).resolve().parent / "static" / "avatars"


async def static_avatar_handler(request: web.Request) -> web.StreamResponse:
    """سرو ایمن تصاویر آواتار پروفایل کاربران"""
    filename = request.match_info.get("filename", "")
    if not re.match(r"^[a-zA-Z0-9_\-]+\.(jpg|jpeg|png|webp)$", filename):
        return web.Response(status=404, text="Not Found")
    target = (_AVATAR_DIR / filename).resolve()
    if not str(target).startswith(str(_AVATAR_DIR.resolve())) or not target.is_file():
        return web.Response(status=404, text="Not Found")
    return web.FileResponse(target, headers={"Cache-Control": "public, max-age=86400"})


def setup_webapp_routes(app: web.Application):
    """ثبت تمام مسیرهای مربوط به مینی‌اپ در اپلیکیشن aiohttp"""
    app.router.add_get("/app", miniapp_page_handler)
    app.router.add_get("/static/avatars/{filename}", static_avatar_handler)
    app.router.add_get("/api/app/users", api_users_handler)
    app.router.add_get("/api/app/user_data", api_user_data_handler)
    app.router.add_post("/api/app/add_expense", api_add_expense_handler)
    app.router.add_post("/api/app/edit_expense", api_edit_expense_handler)
    app.router.add_post("/api/app/delete_expense", api_delete_expense_handler)
    app.router.add_post("/api/app/add_comment", api_add_comment_handler)
    app.router.add_post("/api/app/delete_comment", api_delete_comment_handler)
    app.router.add_post("/api/app/add_shopping_item", api_add_shopping_item_handler)
    app.router.add_post("/api/app/add_shopping_items_bulk", api_add_shopping_items_bulk_handler)
    app.router.add_post("/api/app/edit_shopping_item", api_edit_shopping_item_handler)
    app.router.add_post("/api/app/delete_shopping_item", api_delete_shopping_item_handler)
    app.router.add_post("/api/app/mark_shopping_items_bought", api_mark_shopping_items_bought_handler)
    app.router.add_post("/api/app/notify_shopping_purchase", api_notify_shopping_purchase_handler)
    app.router.add_post("/api/app/add_card", api_add_card_handler)
    app.router.add_post("/api/app/set_default_card", api_set_default_card_handler)
    app.router.add_post("/api/app/delete_card", api_delete_card_handler)
    app.router.add_post("/api/app/add_food", api_add_food_handler)
    app.router.add_post("/api/app/delete_food", api_delete_food_handler)
    app.router.add_post("/api/app/settle_debt", api_settle_debt_handler)
    app.router.add_post("/api/app/settle_member", api_settle_member_handler)
    app.router.add_post("/api/app/settle_group", api_settle_group_handler)
    app.router.add_post("/api/app/notify_payment", api_notify_payment_handler)
    app.router.add_post("/api/app/update_preferences", api_update_preferences_handler)
    app.router.add_post("/api/app/update_profile", api_update_profile_handler)
    app.router.add_post("/api/app/reroll_profile", api_reroll_profile_handler)
