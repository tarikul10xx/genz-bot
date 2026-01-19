import os
import asyncio
import aiosqlite
import random
import string
from datetime import datetime
from aiogram import Bot, Dispatcher, types, F
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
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
# Admin routing: ID 1 for files, ID 2 for withdrawals, others for general
FILE_ADMIN = ADMIN_IDS[0] if len(ADMIN_IDS) > 0 else 0
WITHDRAW_ADMIN = ADMIN_IDS[1] if len(ADMIN_IDS) > 1 else FILE_ADMIN

bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher(storage=MemoryStorage())
DB_NAME = "bot.db"

class States(StatesGroup):
    waiting_file = State()
    waiting_withdraw_number = State()
    waiting_deposit_amount = State()

def generate_order_id(prefix="ORD"):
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
        await db.execute("INSERT OR IGNORE INTO users (id, username, balance) VALUES (?, ?, 0)", (message.from_user.id, message.from_user.username))
        await db.commit()
    await message.answer("🌟 Welcome! Earn by sharing files 💰", reply_markup=get_main_menu())

@dp.message(F.text == "📤 Send Files / Coins")
async def show_categories(message: types.Message):
    async with await get_db() as db:
        cursor = await db.execute("SELECT id, name, status FROM categories")
        categories = await cursor.fetchall()
    
    if not categories:
        await message.answer("No categories available yet.")
        return

    builder = InlineKeyboardMarkup(inline_keyboard=[])
    for cat_id, name, status in categories:
        text = f"{name} {'(OFF)' if status == 'off' else ''}"
        builder.inline_keyboard.append([InlineKeyboardButton(text=text, callback_data=f"cat_{cat_id}")])
    
    await message.answer("📂 Select Category:", reply_markup=builder)

@dp.callback_query(F.data.startswith("cat_"))
async def handle_category(callback: types.CallbackQuery, state: FSMContext):
    cat_id = int(callback.data.split("_")[1])
    async with await get_db() as db:
        cursor = await db.execute("SELECT name, status FROM categories WHERE id = ?", (cat_id,))
        cat = await cursor.fetchone()
        
        if cat[1] == 'off':
            await callback.answer(f"Sorry, {cat[0]} is currently OFF today.", show_alert=True)
            return
            
        cursor = await db.execute("SELECT id, name, status FROM subcategories WHERE category_id = ?", (cat_id,))
        subs = await cursor.fetchall()
    
    if not subs:
        await callback.message.edit_text(f"No subcategories in {cat[0]}.")
        return

    builder = InlineKeyboardMarkup(inline_keyboard=[])
    for sub_id, name, status in subs:
        text = f"{name} {'(OFF)' if status == 'off' else ''}"
        builder.inline_keyboard.append([InlineKeyboardButton(text=text, callback_data=f"sub_{sub_id}")])
    builder.inline_keyboard.append([InlineKeyboardButton(text="🔙 Back", callback_data="back_cats")])
    
    await callback.message.edit_text(f"Select sub-category for {cat[0]}:", reply_markup=builder)

@dp.callback_query(F.data.startswith("sub_"))
async def handle_subcategory(callback: types.CallbackQuery, state: FSMContext):
    sub_id = int(callback.data.split("_")[1])
    async with await get_db() as db:
        cursor = await db.execute("SELECT s.name, s.status, c.name FROM subcategories s JOIN categories c ON s.category_id = c.id WHERE s.id = ?", (sub_id,))
        res = await cursor.fetchone()
        sub_name, status, cat_name = res
        
        if status == 'off':
            await callback.answer(f"Sorry, {sub_name} is currently OFF today.", show_alert=True)
            return
            
    await state.update_data(main_cat=cat_name, sub_cat=sub_name)
    await state.set_state(States.waiting_file)
    await callback.message.edit_text(f"📂 Selected: {cat_name} > {sub_name}\nNow send your file or paste content:")

@dp.message(States.waiting_file)
async def process_file_submission(message: types.Message, state: FSMContext):
    data = await state.get_data()
    order_id = generate_order_id("FILE")
    content = message.text if message.text else "File/Media"
    
    async with await get_db() as db:
        await db.execute("INSERT INTO file_orders (id, user_id, main_cat, sub_cat, content) VALUES (?, ?, ?, ?, ?)",
                         (order_id, message.from_user.id, data['main_cat'], data['sub_cat'], content))
        await db.commit()
    
    await state.clear()
    await message.answer(f"✅ Submitted! Order ID: {order_id}\nWait for admin approval.")
    
    # Notify Admin
    admin_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Approve", callback_data=f"apr_{order_id}"),
         InlineKeyboardButton(text="Reject", callback_data=f"rej_{order_id}")]
    ])
    await bot.send_message(FILE_ADMIN, f"🆕 New File Order: {order_id}\nUser: {message.from_user.id}\nCat: {data['main_cat']}\nSub: {data['sub_cat']}\nContent: {content}", reply_markup=admin_kb)

@dp.callback_query(F.data.startswith("apr_"))
async def approve_order(callback: types.CallbackQuery):
    order_id = callback.data.split("_")[1]
    async with await get_db() as db:
        cursor = await db.execute("SELECT user_id, amount FROM file_orders WHERE id = ?", (order_id,))
        order = await cursor.fetchone()
        if order:
            await db.execute("UPDATE file_orders SET status = 'approved' WHERE id = ?", (order_id,))
            # Add to pending balance logic (simplified for now as directly to balance)
            await db.execute("UPDATE users SET balance = balance + 10 WHERE id = ?", (order[0],)) # Placeholder amount
            await db.commit()
            await callback.message.edit_text(f"✅ Approved {order_id}")
            await bot.send_message(order[0], f"🎉 Your order {order_id} has been approved and balance added!")

@dp.message(F.text == "💰 Balance")
async def show_balance(message: types.Message):
    async with await get_db() as db:
        cursor = await db.execute("SELECT balance, pending_balance, rejected_balance FROM users WHERE id = ?", (message.from_user.id,))
        user = await cursor.fetchone()
    
    if user:
        text = f"💰 Total Balance: {user[0]}\n⏳ Pending: {user[1]}\n❌ Rejected: {user[2]}"
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Withdraw", callback_data="start_withdraw")]])
        await message.answer(text, reply_markup=kb)

@dp.message(F.text == "🛒 Buy Mail")
async def buy_mail_menu(message: types.Message):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Onetime Hotmail", callback_data="buy_hotmail")],
        [InlineKeyboardButton(text="Trusted Hotmail", callback_data="buy_trusted")],
        [InlineKeyboardButton(text="Gmail", callback_data="buy_gmail")]
    ])
    await message.answer("🛒 Select mail type to buy:", reply_markup=kb)

@dp.callback_query(F.data.startswith("buy_"))
async def process_buy_mail(callback: types.CallbackQuery):
    mail_type = callback.data.split("_")[1]
    price = 5.0 # Example price
    async with await get_db() as db:
        cursor = await db.execute("SELECT balance FROM users WHERE id = ?", (callback.from_user.id,))
        user = await cursor.fetchone()
        if user and user[0] >= price:
            order_id = generate_order_id("MAIL")
            await db.execute("UPDATE users SET balance = balance - ? WHERE id = ?", (price, callback.from_user.id))
            await db.execute("INSERT INTO mail_orders (id, user_id, mail_type, amount) VALUES (?, ?, ?, ?)", (order_id, callback.from_user.id, mail_type, price))
            await db.commit()
            await callback.message.answer(f"✅ Purchase successful! {mail_type} mail sent to your email. Order ID: {order_id}")
        else:
            await callback.answer("❌ Insufficient balance!", show_alert=True)

@dp.message(Command("admin"))
async def admin_menu(message: types.Message):
    if message.from_user.id not in ADMIN_IDS: return
    await message.answer("Admin Commands:\n/setrate - Toggle Cat/Sub status\n/deduct - Deduct Balance\n/stats - Bot Stats")

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
