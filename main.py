import os
import asyncio
import aiosqlite
import random
import string
import json
import aiohttp
from datetime import datetime
from aiogram import Bot, Dispatcher, types, F
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton, BufferedInputFile
from aiogram.filters import Command
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_IDS = [int(id.strip()) for id in os.getenv("ADMIN_IDS", "0").split(",") if id.strip()]
FILE_ADMIN = ADMIN_IDS[0] if len(ADMIN_IDS) > 0 else 0
WITHDRAW_ADMIN = ADMIN_IDS[1] if len(ADMIN_IDS) > 1 else FILE_ADMIN
GENERAL_ADMIN = ADMIN_IDS[2] if len(ADMIN_IDS) > 2 else ADMIN_IDS[0]

bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher(storage=MemoryStorage())
DB_NAME = "bot.db"

# --- Translations & Currencies ---
LANGUAGES = {
    'bn': '🇧🇩 বাংলা',
    'en': '🇺🇸 English',
    'ur': '🇵🇰 اردو',
    'vi': '🇻🇳 Tiếng Việt'
}

CURRENCIES = {
    'bn': '৳',
    'en': '$',
    'ur': '₨',
    'vi': '₫'
}

TEXTS = {
    "welcome": {
        "bn": "🌟 স্বাগতম! ফাইল শেয়ার করে আয় করুন 💰",
        "en": "🌟 Welcome! Earn by sharing files 💰",
        "ur": "🌟 خوش آمدید! فائل شیئر کرکے کمائیں 💰",
        "vi": "🌟 Chào mừng! Kiếm tiền bằng cách chia sẻ file 💰"
    },
    "main_menu": {
        "send": {"bn": "📤 ফাইল / কয়েন পাঠান", "en": "📤 Send Files / Coins", "ur": "📤 فائلز / کوائنز بھیجیں", "vi": "📤 Gửi File / Coin"},
        "balance": {"bn": "💰 ব্যালেন্স", "en": "💰 Balance", "ur": "💰 بیلنس", "vi": "💰 Số dư"},
        "buy": {"bn": "🛒 মেইল কিনুন", "en": "🛒 Buy Mail", "ur": "🛒 میل خریدیں", "vi": "🛒 Mua Mail"},
        "deposit": {"bn": "➕ ডিপোজিট", "en": "➕ Deposit", "ur": "➕ ڈپازٹ", "vi": "➕ Nạp tiền"},
        "files": {"bn": "📁 আমার ফাইলসমূহ", "en": "📁 My Files", "ur": "📁 میری فائلیں", "vi": "📁 File của tôi"},
        "rules": {"bn": "📜 রুলস", "en": "📜 Rules", "ur": "📜 اصول", "vi": "📜 Quy tắc"},
        "settings": {"bn": "⚙️ সেটিংস", "en": "⚙️ Settings", "ur": "⚙️ ترتیب", "vi": "⚙️ Cài đặt"}
    },
    "back": {"bn": "🔙 ব্যাক", "en": "🔙 Back", "ur": "🔙 واپس", "vi": "🔙 Quay lại"},
    "select_cat": {"bn": "📂 ক্যাটাগরি নির্বাচন করুন:", "en": "📂 Select Category:", "ur": "📂 زمرہ منتخب کریں:", "vi": "📂 Chọn danh mục:"},
    "select_sub": {"bn": "সাব-ক্যাটাগরি নির্বাচন করুন:", "en": "Select sub-category:", "ur": "سب زمرہ منتخب کریں:", "vi": "Chọn danh mục con:"},
    "insufficient": {"bn": "❌ পর্যাপ্ত ব্যালেন্স নেই!", "en": "❌ Insufficient balance!", "ur": "❌ ناکافی بیلنس!", "vi": "❌ Không đủ số dư!"},
    "off_msg": {"bn": "❌ দুঃখিত, এটি আজ বন্ধ।", "en": "❌ Sorry, it's OFF today.", "ur": "❌ معذرت، آج یہ بند ہے۔", "vi": "❌ Xin lỗi, hôm nay nó đang TẮT."}
}

class States(StatesGroup):
    waiting_file = State()
    waiting_withdraw_number = State()
    waiting_withdraw_amount = State()
    waiting_deposit_screenshot = State()
    waiting_buy_mail_qty = State()
    waiting_coins_custom = State()
    waiting_coins_screenshot = State()
    waiting_coins_username = State()
    waiting_sheet_paste = State()
    waiting_broadcast = State()

def generate_order_id(prefix):
    return f"{prefix}-{''.join(random.choices(string.ascii_uppercase + string.digits, k=8))}"

async def get_db():
    return await aiosqlite.connect(DB_NAME)

async def get_user_data(user_id):
    async with await get_db() as db:
        cursor = await db.execute("SELECT language, balance, isAdmin FROM users WHERE id = ?", (user_id,))
        res = await cursor.fetchone()
        if not res:
            await db.execute("INSERT INTO users (id, language, balance, pending_balance, rejected_balance) VALUES (?, 'bn', 0.0, 0.0, 0.0)", (user_id,))
            await db.commit()
            return 'bn', 0.0, user_id in ADMIN_IDS
        return res[0], res[1], (res[2] == 1 or user_id in ADMIN_IDS)

def get_main_kb(lang):
    m = TEXTS["main_menu"]
    kb = [
        [KeyboardButton(text=m["send"][lang]), KeyboardButton(text=m["balance"][lang])],
        [KeyboardButton(text=m["buy"][lang]), KeyboardButton(text=m["deposit"][lang])],
        [KeyboardButton(text=m["files"][lang]), KeyboardButton(text=m["rules"][lang])],
        [KeyboardButton(text=m["settings"][lang])]
    ]
    return ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True)

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    lang, _, _ = await get_user_data(message.from_user.id)
    if message.from_user.id in ADMIN_IDS:
        lang = 'bn'
        async with await get_db() as db:
            await db.execute("UPDATE users SET language = 'bn', isAdmin = 1 WHERE id = ?", (message.from_user.id,))
            await db.commit()
    await message.answer(TEXTS["welcome"][lang], reply_markup=get_main_kb(lang))

@dp.message(F.text.in_([TEXTS["main_menu"]["settings"][l] for l in LANGUAGES]))
async def settings_menu(message: types.Message):
    builder = InlineKeyboardMarkup(inline_keyboard=[])
    for l_code, l_name in LANGUAGES.items():
        builder.inline_keyboard.append([InlineKeyboardButton(text=l_name, callback_data=f"setlang_{l_code}")])
    await message.answer("🌐 Select Language / ভাষা নির্বাচন করুন:", reply_markup=builder)

@dp.callback_query(F.data.startswith("setlang_"))
async def set_language(callback: types.CallbackQuery):
    l_code = callback.data.split("_")[1]
    async with await get_db() as db:
        await db.execute("UPDATE users SET language = ? WHERE id = ?", (l_code, callback.from_user.id))
        await db.commit()
    await callback.message.answer(f"✅ Language set to: {LANGUAGES[l_code]}", reply_markup=get_main_kb(l_code))
    await callback.answer()

@dp.message(F.text.in_([TEXTS["main_menu"]["send"][l] for l in LANGUAGES]))
async def show_cats(message: types.Message):
    lang, _, _ = await get_user_data(message.from_user.id)
    async with await get_db() as db:
        cursor = await db.execute("SELECT id, name, status FROM categories")
        cats = await cursor.fetchall()
    builder = InlineKeyboardMarkup(inline_keyboard=[])
    for cid, name, status in cats:
        text = f"{name} {'(OFF)' if status == 'off' else ''}"
        builder.inline_keyboard.append([InlineKeyboardButton(text=text, callback_data=f"cat_{cid}")])
    await message.answer(TEXTS["select_cat"][lang], reply_markup=builder)

@dp.callback_query(F.data.startswith("cat_"))
async def handle_cat(callback: types.CallbackQuery):
    lang, _, _ = await get_user_data(callback.from_user.id)
    cid = int(callback.data.split("_")[1])
    async with await get_db() as db:
        cursor = await db.execute("SELECT name, status FROM categories WHERE id = ?", (cid,))
        cat = await cursor.fetchone()
        if cat[1] == 'off': return await callback.answer(TEXTS["off_msg"][lang], show_alert=True)
        cursor = await db.execute("SELECT id, name, status FROM subcategories WHERE category_id = ?", (cid,))
        subs = await cursor.fetchall()
    builder = InlineKeyboardMarkup(inline_keyboard=[])
    for sid, name, status in subs:
        builder.inline_keyboard.append([InlineKeyboardButton(text=f"{name} {'(OFF)' if status == 'off' else ''}", callback_data=f"sub_{sid}")])
    builder.inline_keyboard.append([InlineKeyboardButton(text=TEXTS["back"][lang], callback_data="back_cats")])
    await callback.message.edit_text(TEXTS["select_sub"][lang], reply_markup=builder)

@dp.message(F.text.in_([TEXTS["main_menu"]["balance"][l] for l in LANGUAGES]))
async def show_balance(message: types.Message):
    lang, bal, _ = await get_user_data(message.from_user.id)
    curr = CURRENCIES.get(lang, '৳')
    async with await get_db() as db:
        cursor = await db.execute("SELECT pending_balance, rejected_balance FROM users WHERE id = ?", (message.from_user.id,))
        p_bal, r_bal = await cursor.fetchone()
    text = (f"💰 <b>Balance Summary</b>\n\n"
            f"💵 Main: {bal} {curr}\n"
            f"⏳ Pending: {p_bal} {curr}\n"
            f"❌ Rejected: {r_bal} {curr}")
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="💸 Withdraw", callback_data="start_w")]])
    await message.answer(text, reply_markup=kb)

# --- Admin Section (Bangla) ---
@dp.message(Command("admin"))
async def admin_panel(message: types.Message):
    if message.from_user.id not in ADMIN_IDS: return
    await message.answer(
        "🛠 <b>এডমিন কন্ট্রোল প্যানেল</b>\n\n"
        "/setrate [cat_id] [on/off] - ক্যাটাগরি চালু/বন্ধ করুন\n"
        "/addbal [user_id] [amount] - ব্যালেন্স যোগ করুন\n"
        "/deduct [user_id] [amount] - ব্যালেন্স কাটুন\n"
        "/stats - বর্তমান রিপোর্ট\n"
        "/broadcast - সবার কাছে মেসেজ পাঠান"
    )

@dp.message(Command("termux"))
async def termux_guide(message: types.Message):
    guide = (
        "📲 <b>Termux Setup Guide:</b>\n\n"
        "1. Install Termux.\n"
        "2. <code>pkg update && pkg upgrade</code>\n"
        "3. <code>pkg install python nodejs git</code>\n"
        "4. <code>git clone [repo_url] && cd [repo]</code>\n"
        "5. <code>pip install aiogram aiosqlite pandas python-dotenv aiohttp aiofiles</code>\n"
        "6. <code>python main.py</code>\n\n"
        "Your bot is now mobile-ready! 🚀"
    )
    await message.answer(guide)

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
