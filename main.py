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

HSMAIL_API_KEY = os.getenv("HSMAIL_API_KEY", "")

bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher(storage=MemoryStorage())
DB_NAME = "bot.db"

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

def get_main_menu():
    kb = [
        [KeyboardButton(text="📤 Send Files / Coins"), KeyboardButton(text="💰 Balance")],
        [KeyboardButton(text="🛒 Buy Mail"), KeyboardButton(text="➕ Deposit")],
        [KeyboardButton(text="📁 My Files"), KeyboardButton(text="📊 My Stats")],
        [KeyboardButton(text="⚙️ Settings")]
    ]
    return ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True)

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    async with await get_db() as db:
        await db.execute("INSERT OR IGNORE INTO users (id, username) VALUES (?, ?)", (message.from_user.id, message.from_user.username))
        await db.commit()
    await message.answer("🌟 Welcome! Earn by sharing files 💰", reply_markup=get_main_menu())

# --- Admin Section ---
@dp.message(Command("admin"))
async def admin_menu(message: types.Message):
    if message.from_user.id not in ADMIN_IDS: return
    await message.answer(
        "🛠 <b>Admin Panel</b>\n\n"
        "/setrate [cat_id] [on/off]\n"
        "/deduct [user_id] [amount]\n"
        "/addbal [user_id] [amount]\n"
        "/setcoinuser [username]\n"
        "/broadcast\n"
        "/stats"
    )

@dp.message(Command("setrate"))
async def admin_setrate(message: types.Message):
    if message.from_user.id not in ADMIN_IDS: return
    args = message.text.split()
    if len(args) < 3: return await message.answer("Usage: /setrate [id] [on/off]")
    async with await get_db() as db:
        await db.execute("UPDATE categories SET status = ? WHERE id = ?", (args[2].lower(), args[1]))
        await db.commit()
    await message.answer(f"✅ Category {args[1]} set to {args[2]}")

@dp.message(Command("addbal"))
async def admin_add_bal(message: types.Message):
    if message.from_user.id not in ADMIN_IDS: return
    args = message.text.split()
    if len(args) < 3: return await message.answer("Usage: /addbal [user_id] [amount]")
    async with await get_db() as db:
        await db.execute("UPDATE users SET balance = balance + ? WHERE id = ?", (float(args[2]), args[1]))
        await db.commit()
    await message.answer(f"✅ Added {args[2]} to User {args[1]}")

@dp.message(Command("stats"))
async def admin_stats(message: types.Message):
    if message.from_user.id not in ADMIN_IDS: return
    async with await get_db() as db:
        cursor = await db.execute("SELECT COUNT(*) FROM users")
        u_count = (await cursor.fetchone())[0]
        cursor = await db.execute("SELECT SUM(balance) FROM users")
        total_bal = (await cursor.fetchone())[0] or 0
    await message.answer(f"📊 <b>Bot Stats</b>\n\nUsers: {u_count}\nTotal Main Balance: {total_bal} ৳")

@dp.message(Command("broadcast"))
async def admin_broadcast(message: types.Message, state: FSMContext):
    if message.from_user.id not in ADMIN_IDS: return
    await state.set_state(States.waiting_broadcast)
    await message.answer("Enter broadcast message:")

@dp.message(States.waiting_broadcast)
async def process_broadcast(message: types.Message, state: FSMContext):
    async with await get_db() as db:
        cursor = await db.execute("SELECT id FROM users")
        users = await cursor.fetchall()
    for u in users:
        try: await bot.send_message(u[0], f"📢 <b>ADMIN NOTICE</b>\n\n{message.text}")
        except: continue
    await message.answer("✅ Broadcast complete.")
    await state.clear()

# --- User: Submission Flow ---
@dp.message(F.text == "📤 Send Files / Coins")
async def show_cats(message: types.Message):
    async with await get_db() as db:
        cursor = await db.execute("SELECT id, name, status FROM categories")
        cats = await cursor.fetchall()
    builder = InlineKeyboardMarkup(inline_keyboard=[])
    for cid, name, status in cats:
        text = f"{name} {'(OFF)' if status == 'off' else ''}"
        builder.inline_keyboard.append([InlineKeyboardButton(text=text, callback_data=f"cat_{cid}")])
    await message.answer("📂 Select Category:", reply_markup=builder)

@dp.callback_query(F.data.startswith("cat_"))
async def handle_cat(callback: types.CallbackQuery):
    cid = int(callback.data.split("_")[1])
    async with await get_db() as db:
        cursor = await db.execute("SELECT name, status FROM categories WHERE id = ?", (cid,))
        cat = await cursor.fetchone()
        if cat[1] == 'off': return await callback.answer("❌ Category is OFF.", show_alert=True)
        cursor = await db.execute("SELECT id, name, status FROM subcategories WHERE category_id = ?", (cid,))
        subs = await cursor.fetchall()
    builder = InlineKeyboardMarkup(inline_keyboard=[])
    for sid, name, status in subs:
        builder.inline_keyboard.append([InlineKeyboardButton(text=f"{name} {'(OFF)' if status == 'off' else ''}", callback_data=f"sub_{sid}")])
    builder.inline_keyboard.append([InlineKeyboardButton(text="🔙 Back", callback_data="back_cats")])
    await callback.message.edit_text(f"Select sub-category for {cat[0]}:", reply_markup=builder)

@dp.callback_query(F.data.startswith("sub_"))
async def handle_sub(callback: types.CallbackQuery, state: FSMContext):
    sid = int(callback.data.split("_")[1])
    async with await get_db() as db:
        cursor = await db.execute("SELECT s.name, s.status, c.name FROM subcategories s JOIN categories c ON s.category_id = c.id WHERE s.id = ?", (sid,))
        sname, status, cname = await cursor.fetchone()
        if status == 'off': return await callback.answer("❌ OFF today.", show_alert=True)
    await state.update_data(mcat=cname, scat=sname)
    if cname == 'Coins':
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="1K", callback_data="cq_1000"), InlineKeyboardButton(text="10K", callback_data="cq_10000")],
            [InlineKeyboardButton(text="100K", callback_data="cq_100000"), InlineKeyboardButton(text="1M", callback_data="cq_1000000")],
            [InlineKeyboardButton(text="Custom", callback_data="cq_custom")]
        ])
        await callback.message.edit_text("💰 Select Quantity (Careful with numbers!):", reply_markup=kb)
    else:
        await state.set_state(States.waiting_file)
        await callback.message.edit_text(f"📤 Selected: {sname}\n\nPaste data or upload file:")

@dp.message(States.waiting_file)
async def process_file(message: types.Message, state: FSMContext):
    data = await state.get_data()
    oid = generate_order_id("FILE")
    content = message.text if message.text else "File Attachment"
    async with await get_db() as db:
        await db.execute("INSERT INTO file_orders (id, user_id, main_cat, sub_cat, content) VALUES (?, ?, ?, ?, ?)", (oid, message.from_user.id, data['mcat'], data['scat'], content))
        await db.commit()
    await state.clear()
    await message.answer(f"✅ Submitted! ID: <code>{oid}</code>")
    admin_kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Approve", callback_data=f"fapr_{oid}"), InlineKeyboardButton(text="Reject", callback_data=f"frej_{oid}")]])
    await bot.send_message(FILE_ADMIN, f"🆕 FILE: {oid}\nUser: {message.from_user.id}\nCat: {data['mcat']} > {data['scat']}\n\n{content}", reply_markup=admin_kb)

# --- User: Balance & Withdraw ---
@dp.message(F.text == "💰 Balance")
async def show_balance(message: types.Message):
    async with await get_db() as db:
        cursor = await db.execute("SELECT balance, pending_balance, rejected_balance FROM users WHERE id = ?", (message.from_user.id,))
        res = await cursor.fetchone()
    text = (f"💰 <b>Balance Summary</b>\n\n"
            f"💵 Main: {res[0]} ৳\n"
            f"⏳ Pending: {res[1]} ৳\n"
            f"❌ Rejected: {res[2]} ৳")
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="💸 Withdraw", callback_data="start_w")]])
    await message.answer(text, reply_markup=kb)

@dp.callback_query(F.data == "start_w")
async def w_start(callback: types.CallbackQuery, state: FSMContext):
    await state.set_state(States.waiting_withdraw_number)
    await callback.message.answer("Enter withdrawal number:")

@dp.message(States.waiting_withdraw_number)
async def w_num(message: types.Message, state: FSMContext):
    await state.update_data(num=message.text)
    await state.set_state(States.waiting_withdraw_amount)
    await message.answer("Enter amount (Min 50 ৳):")

@dp.message(States.waiting_withdraw_amount)
async def w_amt(message: types.Message, state: FSMContext):
    try:
        amt = float(message.text)
        if amt < 50: return await message.answer("❌ Min 50 ৳")
        data = await state.get_data()
        async with await get_db() as db:
            cursor = await db.execute("SELECT balance FROM users WHERE id = ?", (message.from_user.id,))
            bal = (await cursor.fetchone())[0]
            if bal < amt: return await message.answer("❌ Insufficient balance!")
            oid = generate_order_id("WDR")
            await db.execute("UPDATE users SET balance = balance - ? WHERE id = ?", (amt, message.from_user.id))
            await db.execute("INSERT INTO withdraw_orders (id, user_id, number, amount) VALUES (?, ?, ?, ?)", (oid, message.from_user.id, data['num'], amt))
            await db.commit()
        await message.answer(f"✅ Request Sent! ID: {oid}")
        admin_kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Approve", callback_data=f"wapr_{oid}"), InlineKeyboardButton(text="Reject", callback_data=f"wrej_{oid}")]])
        await bot.send_message(WITHDRAW_ADMIN, f"💸 WITHDRAW: {oid}\nUser: {message.from_user.id}\nAmt: {amt}\nNum: {data['num']}", reply_markup=admin_kb)
        await state.clear()
    except: await message.answer("❌ Invalid amount.")

@dp.callback_query(F.data.startswith("wapr_"))
async def w_approve(callback: types.CallbackQuery):
    oid = callback.data.split("_")[1]
    async with await get_db() as db:
        cursor = await db.execute("SELECT user_id, amount FROM withdraw_orders WHERE id = ?", (oid,))
        row = await cursor.fetchone()
        if row:
            await db.execute("UPDATE withdraw_orders SET status = 'approved' WHERE id = ?", (oid,))
            await db.commit()
            await bot.send_message(row[0], f"✅ Withdrawal {oid} Approved!")
    await callback.message.edit_text(f"✅ Approved {oid}")

# --- User: My Files ---
@dp.message(F.text == "📁 My Files")
async def my_files(message: types.Message):
    async with await get_db() as db:
        cursor = await db.execute("SELECT id, status, scat FROM (SELECT id, status, sub_cat as scat, created_at FROM file_orders WHERE user_id = ? ORDER BY created_at DESC LIMIT 5)", (message.from_user.id,))
        orders = await cursor.fetchall()
    builder = InlineKeyboardMarkup(inline_keyboard=[])
    for oid, status, scat in orders:
        builder.inline_keyboard.append([InlineKeyboardButton(text=f"{oid} | {status.upper()} | {scat}", callback_data=f"view_{oid}")])
    await message.answer("📁 <b>Recent File Submissions:</b>", reply_markup=builder)

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
