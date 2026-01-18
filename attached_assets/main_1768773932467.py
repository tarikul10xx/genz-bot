import asyncio
import os
import random
import string
import datetime
import pandas as pd
import aiofiles
import shutil
import aiohttp  # পরে যদি Binance rate নেওয়ার জন্য লাগে
from aiogram import types, F, Dispatcher, Bot
from aiogram.filters import StateFilter
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from dotenv import load_dotenv
from aiogram.exceptions import TelegramBadRequest
from io import BytesIO
import aiosqlite

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")

# এডমিন আইডি — লিস্টে রাখুন, একাধিক এডমিনের জন্য কমা দিয়ে আইডি যোগ করুন
ADMIN_IDS = [int(id.strip()) for id in os.getenv("ADMIN_IDS", "0").split(",") if id.strip()]

bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

DB_NAME = "bot.db"
BACKUP_NAME = "bot_backup.db"

# ডিফল্ট USD রেট — পরে Binance থেকে রিয়েল-টাইম নেওয়া যাবে (বাংলা ছাড়া সব কারেন্সির জন্য)
USD_RATE = 124.0

class States(StatesGroup):
    waiting_file = State()
    withdraw_method = State()
    withdraw_number = State()
    withdraw_amount = State()
    random_gmail_done = State()
    reject_reason = State()
    support_ticket = State()
    tracking_order = State()
    withdraw_binance_id = State()
    withdraw_mobile_number = State()
    selecting_language = State()
    withdraw_guidance = State()

class AdminStates(StatesGroup):
    screenshot_wait = State()        # এপ্রুভের পর স্ক্রিনশট অপেক্ষা
    reject_reason = State()          # রিজেক্টের কারণ
    toggle_rate = State()
    toggle_format = State()
    toggle_last_time = State()
    toggle_report_time = State()
    release_quantity = State()
    user_quantity = State()
    waiting_payment_screenshot = State()

class ReportStates(StatesGroup):
    report_name = State()
    report_percentage = State()
    report_file = State()


class BroadcastStates(StatesGroup):
    content = State()  # টেক্সট বা মিডিয়া ক্যাপশন
    media_type = State()  # কী ধরনের মিডিয়া (text, photo, video, document)

# ==================== ট্রান্সলেশন ডিকশনারি ====================

LANGUAGES = {
    'bn': '🇧🇩 বাংলা',
    'en': '🇺🇸 English',
    'ur': '🇵🇰 اردو',
    'vi': '🇻🇳 Tiếng Việt'
}

TEXTS = {
    "back": {
        "bn": "🔙 ব্যাক",
        "en": "🔙 Back",
        "ur": "🔙 واپس",
        "vi": "🔙 Quay lại"
    },

    "report_message": {
        "bn": "রিপোর্ট নাম: {name}\nরিপোর্ট এর পার্সেন্টিজ: {percent}।\nএকটু পরেই আপনাদের ব্যালেন্স এ টাকা যোগ হবে।",
        "en": "Report Name: {name}\nReport Percentage: {percent}.\nYour balance will be added soon.",
        "vi": "Tên Báo cáo: {name}\nPhần trăm Báo cáo: {percent}.\nSố dư của bạn sẽ được thêm vào sớm.",
        "ur": "رپورٹ کا نام: {name}\nرپورٹ کا فیصد: {percent}۔\nآپ کا بیلنس جلد شامل ہو جائے گا۔"
    },
    "enter_report_name": {
        "bn": "রিপোর্টের নাম লিখুন (যেমন: Pc Clone 1000x)",
        "en": "Enter report name (e.g., Pc Clone 1000x)",
        "vi": "Nhập tên báo cáo (ví dụ: Pc Clone 1000x)",
        "ur": "رپورٹ کا نام درج کریں (مثال: Pc Clone 1000x)"
    },
    "enter_report_percentage": {
        "bn": "রিপোর্টের পার্সেন্টিজ লিখুন (যেমন: 80%)",
        "en": "Enter report percentage (e.g., 80%)",
        "vi": "Nhập phần trăm báo cáo (ví dụ: 80%)",
        "ur": "رپورٹ کا فیصد درج کریں (مثال: 80%)"
    },
    "send_report_file": {
        "bn": "রিপোর্ট ফাইল (XLSX বা TXT) পাঠান।",
        "en": "Send the report file (XLSX or TXT).",
        "vi": "Gửi tệp báo cáo (XLSX hoặc TXT).",
        "ur": "رپورٹ فائل (XLSX یا TXT) بھیجیں۔"
    },
    "copy_order_success": {
        "bn": "আপনার অর্ডার আইডি কপি করার জন্য প্রস্তুত!",
        "en": "Your order ID is ready to copy!",
        "vi": "ID đơn hàng của bạn đã sẵn sàng để sao chép!",
        "ur": "آپ کا آرڈر آئی ڈی کاپی کرنے کے لیے تیار ہے!"
    },
    "report_sent_success": {
        "bn": "✅ রিপোর্ট সফলভাবে সবাইকে পাঠানো হয়েছে!",
        "en": "✅ Report successfully sent to all users!",
        "vi": "✅ Báo cáo đã được gửi thành công đến tất cả người dùng!",
        "ur": "✅ رپورٹ تمام صارفین کو کامیابی سے بھیج دی گئی!"
    },
    "invalid_input": {
        "bn": "অবৈধ ইনপুট! দয়া করে সঠিক লিখুন।",
        "en": "Invalid input! Please enter correctly.",
        "vi": "Đầu vào không hợp lệ! Vui lòng nhập đúng.",
        "ur": "غلط ان پٹ! براہ مہربانی درست درج کریں۔"
    },
    "balance": {
        "bn": "💰 ব্যালেন্স",
        "en": "💰 Balance",
        "ur": "💰 بیلنس",
        "vi": "💰 Số dư"
    },
    "close": {
        "bn": "❌ বন্ধ করুন",
        "en": "❌ Close",
        "ur": "❌ بند کریں",
        "vi": "❌ Đóng"
    },
    "deposit": {
        "bn": "➕ ডিপোজিট",
        "en": "➕ Deposit",
        "ur": "➕ ڈپازٹ",
        "vi": "➕ Nạp tiền"
    },
    "home": {
        "bn": "🏠 হোম",
        "en": "🏠 Home",
        "ur": "🏠 ہوم",
        "vi": "🏠 Trang chủ"
    },
    "join_channel": {
        "bn": "📢 জয়েন চ্যানেল",
        "en": "📢 Join Channel",
        "ur": "📢 چینل جوائن کریں",
        "vi": "📢 Tham gia kênh"
    },
    "language": {
        "bn": "🌐 ভাষা",
        "en": "🌐 Language",
        "ur": "🌐 زبان",
        "vi": "🌐 Ngôn ngữ",
    },
    "help_text": {
        "bn": "সাহায্য চান?",
        "en": "Help Text",
        "ur": "مدد کا متن",
        "vi": "Văn bản Trợ giúp"
    },
    "rules": {
        "bn": ("📜 রুলস + ভিডিও দেখুন"),
        "en": ("📜 Rules + Watch Video"),
        "ur": ("📜 قواعد + ویڈیو دیکھیں"),
        "vi": ("📜 Quy tắc + Xem Video")
    },
    "rules_menu": {
        "bn": "📜 রুলস + ভিডিও দেখুন",
        "en": "📜 Rules + Watch Video",
        "ur": "📜 قواعد + ویڈیو دیکھیں",
        "vi": "📜 Quy tắc + Xem Video"
    },
    "rules_title": {
        "bn": "নিয়মাবলী (Rules)",
        "en": "Rules",
        "ur": "قواعد (Rules)",
        "vi": "Quy tắc (Rules)"
    },
    "rule_today_rate": {
        "bn": "• শুধুমাত্র Today’s Rate-এ থাকা ফাইল জমা দিন",
        "en": "• Only submit files listed in Today’s Rate",
        "ur": "• صرف آج کی ریٹ میں موجود فائلیں جمع کروائیں",
        "vi": "• Chỉ gửi file có trong Today's Rate"
    },
    "rule_wrong_category": {
        "bn": "• ভুল ক্যাটাগরি/সাব-ক্যাটাগরিতে ফাইল দিলে রিজেক্ট হবে",
        "en": "• Submitting in wrong category/sub-category will be rejected",
        "ur": "• غلط کیٹیگری/سب کیٹیگری میں فائل جمع کرانے پر مسترد ہو جائے گی",
        "vi": "• Gửi vào danh mục/phân mục sai sẽ bị từ chối"
    },
    "rule_duplicate_spam": {
        "bn": "• ডুপ্লিকেট বা স্প্যাম ফাইল দিলে অ্যাকাউন্ট ব্যান হতে পারে",
        "en": "• Duplicate or spam files may lead to account ban",
        "ur": "• ڈوپلیکیٹ یا اسپیم فائلیں جمع کرانے سے اکاؤن্ট بین ہو سکتا ہے",
        "vi": "• File trùng lặp hoặc spam có thể dẫn đến tài khoản bị cấm"
    },
    "rule_min_balance": {
        "bn": "• উইথড্র করার আগে মিনিমাম ব্যালেন্স ৫০ টাকা হতে হবে",
        "en": "• Minimum balance of 0.45$ required before withdrawal",
        "ur": "• واپسی سے پہلے کم از کم 0.45$ بیلنس ضروری ہے",
        "vi": "• Cần tối thiểu 0.45$ trong số dư trước khi rút tiền"
    },
    "video_guide_title": {
        "bn": "ভিডিও গাইড:",
        "en": "Video Guide:",
        "ur": "ویڈیو گائیڈ:",
        "vi": "Hướng dẫn video:"
    },
    "video_guide_link_text": {
        "bn": "কিভাবে সঠিকভাবে কাজ করবেন → ক্লিক করে দেখুন",
        "en": "How to work correctly → Click to watch",
        "ur": "صحیح طریقے سے کام کرنے کا طریقہ → دیکھنے کے لیے کلک کریں",
        "vi": "Cách làm việc đúng → Nhấn để xem"
    },
    "rules_contact_support": {
        "bn": "কোনো সমস্যা হলে সাপোর্ট টিমের সাথে যোগাযোগ করুন।",
        "en": "Contact Support Team if you have any problem.",
        "ur": "اگر کوئی مسئلہ ہو تو سپورٹ ٹیم سے رابطہ کریں۔",
        "vi": "Nếu gặp vấn đề, hãy liên hệ Đội ngũ Hỗ trợ."
    },


    "help_menu": {
        "bn": "হেল্প",
        "en": "Help",
        "ur": "مدد",
        "vi": "Trợ giúp"
    },
    "help_title": {
        "bn": "ঘরে বসে না থেকে আনলিমিটেড ইনকাম করুন! আরো অনেক কিছু 🔥",
        "en": "Don't sit at home – Earn Unlimited Income! And much more 🔥",
        "ur": "گھر بیٹھے نہ رہیں – لامحدود آمدنی کریں! اور بھی بہت کچھ 🔥",
        "vi": "Đừng ngồi nhà – Kiếm Thu Nhập Không Giới Hạn! Và còn nhiều hơn nữa 🔥"
    },
    "support_button": {
        "bn": "📞 সাপোর্ট টিম",
        "en": "📞 Support Team",
        "ur": "📞 سپورٹ ٹیم",
        "vi": "📞 Đội ngũ hỗ trợ"
    },
    "method_channel_button": {
        "bn": "💳 মেথড চ্যানেল",
        "en": "💳 Method Channel",
        "ur": "💳 میتھڈ چینل",
        "vi": "💳 Kênh Phương thức"
    },
    "rules_button": {
        "bn": "📜 রুলস + ভিডিও দেখুন",
        "en": "📜 Rules + Watch Video",
        "ur": "📜 قواعد + ویڈیو دیکھیں",
        "vi": "📜 Quy tắc + Xem Video"
    },
    "back_to_main": {
        "bn": "← মেইন মেনুতে ফিরুন",
        "en": "← Back to Main Menu",
        "ur": "← مین مینو پر واپس",
        "vi": "← Quay lại Menu Chính"
    },


    "language_changed": {
        "bn": "✅ তোমার সোনার বাংলা হয়েছে!",
        "en": "✅ Language changed successfully!",
        "ur": "✅ زبان کامیابی سے تبدیل ہوگئی!",
        "vi": "✅ Ngôn ngữ đã thay đổi thành công!"
    },
    "profile": {
        "bn": "👤 আপনার কাম দেখুন",
        "en": "👤 Profile",
        "ur": "👤 پروفائل",
        "vi": "👤 Hồ sơ"
    },
    "rate": {
        "bn": "💱 রেট",
        "en": "💱 Rate",
        "ur": "💱 ریٹ",
        "vi": "💱 Tỷ giá"
    },
    "referral": {
        "bn": "🎁 রেফারেল",
        "en": "🎁 Referral",
        "ur": "🎁 ریفرل",
        "vi": "🎁 Giới thiệu"
    },
    "select_language": {
        "bn": "আপনার পছন্দের ভাষা নির্বাচন করুন:",
        "en": "Select your preferred language:",
        "ur": "اپنی پسندیدہ زبان منتخب کریں:",
        "vi": "Chọn ngôn ngữ bạn muốn:"
    },
    "support": {
        "bn": "🆘 সাপোর্ট",
        "en": "🆘 Support",
        "ur": "🆘 سپورٹ",
        "vi": "🆘 Hỗ trợ"
    },
    "welcome": {
        "bn": "🌟 স্বাগতম! ফাইল শেয়ার করে আয় করুন 💰",
        "en": "🌟 Welcome! Earn by sharing files 💰",
        "ur": "🌟 خوش آمدید! فائل شیئر کرکے کمائیں 💰",
        "vi": "🌟 Chào mừng! Kiếm tiền bằng cách chia sẻ file 💰"
    },
    "withdraw": {
        "bn": "➖ উইথড্র",
        "en": "➖ Withdraw",
        "ur": "➖ وڈرا",
        "vi": "➖ Rút tiền"
    },
    "main_facebook": {
        "bn": "📘 ফেসবুক",
        "en": "📘 Facebook",
        "ur": "📘 فیس بک",
        "vi": "📘 Facebook"
    },
    "main_instagram": {
        "bn": "📷 ইনস্টাগ্রাম",
        "en": "📷 Instagram",
        "ur": "📷 انسٹاگرام",
        "vi": "📷 Instagram"
    },
    "main_coins": {
        "bn": "🪙 কয়েনস",
        "en": "🪙 Coins",
        "ur": "🪙 کوائنز",
        "vi": "🪙 Coins"
    },
    "main_gmail": {
        "bn": "📧 জিমেইল",
        "en": "📧 Gmail",
        "ur": "📧 جی میل",
        "vi": "📧 Gmail"
    },
    "main_others": {
        "bn": "📂 অন্যান্য",
        "en": "📂 Others",
        "ur": "📂 دیگر",
        "vi": "📂 Khác"
    },
    "sub_webmail": {
        "bn": "ওয়েবমেইল",
        "en": "Webmail",
        "ur": "ویب میل",
        "vi": "Webmail"
    },
    "sub_anymail": {
        "bn": "এনিমেইল",
        "en": "Anymail",
        "ur": "اینیمییل",
        "vi": "Anymail"
    },
    "sub_number": {
        "bn": "নাম্বার",
        "en": "Number",
        "ur": "نمبر",
        "vi": "Number"
    },
    "sub_pc_clone_cookies": {
        "bn": "পিসি ক্লোন কুকিজ",
        "en": "PC Clone Cookies",
        "ur": "پی سی کلون کوکیز",
        "vi": "PC Clone Cookies"
    },
    "sub_hotmail": {
        "bn": "হটমেইল",
        "en": "Hotmail",
        "ur": "ہاٹ میل",
        "vi": "Hotmail"
    },
    "hotmail_30plus_friend": {
        "bn": "হটমেইল ৩০+ ফ্রেন্ড",
        "en": "Hotmail 30+ Friends",
        "ur": "ہاٹ میل 30+ دوست",
        "vi": "Hotmail 30+ Bạn bè"
    },
    "hotmail_00friend": {
        "bn": "হটমেইল ০০ ফ্রেন্ড",
        "en": "Hotmail 00 Friends",
        "ur": "ہاٹ میل 00 دوست",
        "vi": "Hotmail 00 Bạn bè"
    },
    "sub_instagram_cookies": {
        "bn": "ইনস্টাগ্রাম কুকিজ",
        "en": "Instagram Cookies",
        "ur": "انسٹاگرام کوکیز",
        "vi": "Instagram Cookies"
    },
    "sub_instagram_2fa": {
        "bn": "ইনস্টাগ্রাম ২এফএ",
        "en": "Instagram 2FA",
        "ur": "انسٹاگرام 2FA",
        "vi": "Instagram 2FA"
    },
    "sub_niva_coin": {
        "bn": "নিভা কয়েন",
        "en": "Niva Coin",
        "ur": "نیوا کوائن",
        "vi": "Niva Coin"
    },
    "sub_ns_coin": {
        "bn": "এনএস কয়েন",
        "en": "NS Coin",
        "ur": "این ایس کوائن",
        "vi": "NS Coin"
    },
    "sub_topfollow": {
        "bn": "টপফলো",
        "en": "Topfollow",
        "ur": "ٹاپ فالو",
        "vi": "Topfollow"
    },
    "sub_nitra_coin": {
        "bn": "নাইট্রা কয়েন",
        "en": "Nitra Coin",
        "ur": "نائٹرا کوائن",
        "vi": "Nitra Coin"
    },
    "sub_other_coins": {
        "bn": "অন্যান্য কয়েন",
        "en": "Other Coins",
        "ur": "دیگر کوائنز",
        "vi": "Coins khác"
    },
    "sub_gmail_files": {
        "bn": "জিমেইল ফাইলস",
        "en": "Gmail Files",
        "ur": "جی میل فائلز",
        "vi": "Gmail Files"
    },
    "sub_random_gmail": {
        "bn": "র‍্যান্ডম জিমেইল",
        "en": "Random Gmail",
        "ur": "رینڈم جی میل",
        "vi": "Gmail Ngẫu nhiên"
    },
    "sub_other_files": {
        "bn": "অন্যান্য ফাইল",
        "en": "Other Files",
        "ur": "دیگر فائلیں",
        "vi": "File khác"
    },
    "pc_clone_1000x": {
        "bn": "পিসি ক্লোন ১০০০x",
        "en": "PC Clone 1000x",
        "ur": "پی سی کلون 1000x",
        "vi": "PC Clone 1000x"
    },
    "pc_clone_6155_56x": {
        "bn": "6155/56x কুকিজ",
        "en": "6155/56x Cookies",
        "ur": "6155/56x کوکیز",
        "vi": "6155/56x Cookies"
    },
    "send_files": {
        "bn": "📤 ফাইল / কয়েন পাঠান",
        "en": "📤 Send Files / Coins",
        "ur": "📤 فائلز / کوائنز بھیجیں",
        "vi": "📤 Gửi File / Coin"
    },
    "today_rate": {
        "bn": "💰 আজকের রেট",
        "en": "💰 Today Rate",
        "ur": "💰 آج کا ریٹ",
        "vi": "💰 Tỷ giá hôm nay"
    },
    "my_files": {
        "bn": "📁 আমার ফাইলসমূহ",
        "en": "📁 My Files",
        "ur": "📁 میری فائلیں",
        "vi": "📁 File của tôi"
    },
    "my_stats": {
        "bn": "📊 আমার পরিসংখ্যান",
        "en": "📊 My Stats",
        "ur": "📊 میرے اعدادوشمار",
        "vi": "📊 Thống kê của tôi"
    },
    "settings": {
        "bn": "⚙️ সেটিংস",
        "en": "⚙️ Settings",
        "ur": "⚙️ سیٹنگز",
        "vi": "⚙️ Cài đặt"
    },
    "withdraw_method": {
        "bn": "💸 উইথড্র মেথড নির্বাচন করুন:",
        "en": "💸 Select Withdraw Method:",
        "ur": "💸 واپسی کا طریقہ منتخب کریں:",
        "vi": "💸 Chọn phương thức rút tiền:"
    },
    "select_main_category": {
        "bn": "📂 ক্যাটাগরি নির্বাচন করুন:",
        "en": "📂 Select Category:",
        "ur": "📂 زمرہ منتخب کریں:",
        "vi": "📂 Chọn danh mục:"
    },
    "select_sub_category": {
        "bn": "{category} এর সাব-ক্যাটাগরি নির্বাচন করুন:",
        "en": "Select sub-category for {category}:",
        "ur": "{category} کے لیے سب زمرہ منتخب کریں:",
        "vi": "Chọn danh mục con cho {category}:"
    },
    "hotmail_prompt": {
        "bn": "📬 হটমেইল সাব-ক্যাটাগরি নির্বাচন করুন:",
        "en": "📬 Select Hotmail sub-sub category:",
        "ur": "📬 ہاٹ میل سب سب کیٹیگری منتخب کریں:",
        "vi": "📬 Chọn danh mục con của Hotmail:"
    },
    "pc_clone_prompt": {
        "bn": "🖥️ পিসি ক্লোন কুকিজ সাব-ক্যাটাগরি নির্বাচন করুন:",
        "en": "🖥️ Select PC Clone Cookies sub-sub category:",
        "ur": "🖥️ پی سی کلون کوکیز سب سب کیٹیگری منتخب کریں:",
        "vi": "🖥️ Chọn danh mục con của PC Clone Cookies:"
    },
    "suggested_gmail": {
        "bn": "সাজেস্টেড জিমেইল:",
        "en": "Suggested Gmail:",
        "ur": "تجویز کردہ جی میل:",
        "vi": "Gmail được gợi ý:"
    },
    "strong_password": {
        "bn": "স্ট্রং পাসওয়ার্ড:",
        "en": "Strong Password:",
        "ur": "مضبوط پاس ورڈ:",
        "vi": "Mật khẩu mạnh:"
    },
    "create_gmail_instruction": {
        "bn": "এই ইমেইল দিয়ে নতুন জিমেইল অ্যাকাউন্ট তৈরি করুন।",
        "en": "Create a new Gmail account using this email.",
        "ur": "اس ای میل کا استعمال کرتے ہوئے نیا جی میل اکاؤنٹ بنائیں۔",
        "vi": "Tạo tài khoản Gmail mới bằng email này."
    },
    "press_done": {
        "bn": "হয়ে গেলে 'Done' চাপুন।",
        "en": "Press 'Done' when completed.",
        "ur": "مکمل ہونے پر 'Done' دبائیں۔",
        "vi": "Nhấn 'Done' khi hoàn thành."
    },
    "random_gmail_title": {
        "bn": "📧 র‍্যান্ডম জিমেইল",
        "en": "📧 Random Gmail",
        "ur": "📧 رینڈم جی میل",
        "vi": "📧 Gmail Ngẫu nhiên"
    },
    "random_gmail_desc": {
        "bn": "এই সাজেস্টেড ইমেইল এবং পাসওয়ার্ড ব্যবহার করুন।",
        "en": "Use this suggested email and password.",
        "ur": "اس تجویز کردہ ای میل اور پاس ورڈ کا استعمال کریں۔",
        "vi": "Sử dụng email và mật khẩu được gợi ý này."
    },
    "send_file_prompt": {
        "bn": "📂 এখন আপনার ফাইল পাঠান।",
        "en": "📂 Now send your file.",
        "ur": "📂 اب اپنی فائل بھیجیں۔",
        "vi": "📂 Bây giờ gửi file của bạn."
    },
    "coin_user_prompt": {
        "bn": "কয়েন পাঠানোর জন্য ইউজার: @{coin_user}",
        "en": "Send coins to user: @{coin_user}",
        "ur": "کوائنز بھیجنے کے لیے صارف: @{coin_user}",
        "vi": "Gửi coin cho người dùng: @{coin_user}"
    },
    "done": {
        "bn": "✅ সম্পন্ন",
        "en": "✅ Done",
        "ur": "✅ مکمل",
        "vi": "✅ Hoàn thành"
    },
    "cancel": {
        "bn": "❌ বাতিল",
        "en": "❌ Cancel",
        "ur": "❌ منسوخ",
        "vi": "❌ Hủy"
    },
    "file_received": {
        "bn": "✅ ফাইল গৃহীত হয়েছে!",
        "en": "✅ File received!",
        "ur": "✅ فائل موصول ہوئی!",
        "vi": "✅ Đã nhận file!"
    },
    "order_id_label": {
        "bn": "🆔 অর্ডার আইডি:",
        "en": "🆔 Order ID:",
        "ur": "🆔 آرڈر آئی ڈی:",
        "vi": "🆔 Order ID:"
    },
    "category_label": {
        "bn": "🔹 ক্যাটাগরি:",
        "en": "🔹 Category:",
        "ur": "🔹 زمرہ:",
        "vi": "🔹 Danh mục:"
    },
    "rate_label": {
        "bn": "💰 রেট:",
        "en": "💰 Rate:",
        "ur": "💰 ریٹ:",
        "vi": "💰 Tỷ giá:"
    },
    "quantity_question": {
        "bn": "কতগুলো ডেটা আছে তা লিখুন (সংখ্যা):",
        "en": "How many data? (Enter number):",
        "ur": "کتنے ڈیٹا ہیں؟ (نمبر لکھیں):",
        "vi": "Có bao nhiêu data? (Nhập số):"
    },
    "invalid_quantity": {
        "bn": "❌ দয়া করে সঠিক সংখ্যা লিখুন (যেমন: ৫০)",
        "en": "❌ Please enter a valid number (e.g., 50)",
        "ur": "❌ براہ مہربانی درست نمبر لکھیں",
        "vi": "❌ Vui lòng nhập số hợp lệ"
    },
    "new_file_received": {
        "bn": "🆕 নতুন ফাইল জমা পড়েছে",
        "en": "🆕 New file submitted",
        "ur": "🆕 نئی فائل جمع ہوئی",
        "vi": "🆕 File mới được gửi"
    },
    "submitted_at": {
        "bn": "📅 জমা দেওয়া হয়েছে:",
        "en": "📅 Submitted at:",
        "ur": "📅 جمع کرایا گیا:",
        "vi": "📅 Gửi lúc:"
    },
    "user_claimed": {
        "bn": "👤 ক্লেইম করেছেন:",
        "en": "👤 Claimed:",
        "ur": "👤 دعویٰ:",
        "vi": "👤 Đã yêu cầu:"
    },
    "user_total": {
        "bn": "💳 মোট পরিমাণ:",
        "en": "💳 Total Amount:",
        "ur": "💳 کل رقم:",
        "vi": "💳 Tổng số tiền:"
    },
    "per_data": {
        "bn": "প্রতি ডেটা",
        "en": "per data",
        "ur": "فی ڈیٹا",
        "vi": "mỗi data"
    },
    "file_submitted_success": {
        "bn": "✅ ফাইল সফলভাবে এডমিনের কাছে পাঠানো হয়েছে!",
        "en": "✅ File successfully sent to admin!",
        "ur": "✅ فائل ایڈمن کو بھیج دی گئی!",
        "vi": "✅ Đã gửi file thành công!"
    },
    "home_title": {
    "bn": "হাই! Gen Z International এর মেইন মেনুতে স্বাগতম 🔥\n\nবন্ধুদের ইনভাইট করলেই ৬ টাকা করে বোনাস! সাথে তারা ফাইল পাঠালে সেখান থেকেও টাকা পাবেন।\nসবার আগে টুডে রেইট জেনে নিন — যেগুলো আছে সেগুলো ব্যতীত ফাইল পাঠাবেন না।\nরুলস জানতে 'রুলস' এ ক্লিক করুন।",
    "en": "Hey! Welcome to Gen Z International Main Menu 🔥\n\nInvite friends and get ৳6 bonus each! Plus, earn more when they submit files.\nCheck Today's Rates first — only submit files that are listed there.\nClick 'Rules' to know the rules.",
    "ur": "ہائے! جنرل زی انٹرنیشنل مین مینو میں خوش آمدید 🔥\n\nدوستوں کو مدعو کریں اور ہر ایک پر ৳6 بونس حاصل کریں! جب وہ فائلیں جمع کروائیں گے تو وہاں سے بھی پیسے ملیں گے۔\nسب سے پہلے آج کی ریٹ چیک کریں — جو ریٹ میں ہیں وہی فائلیں جمع کروائیں۔\nرولز جاننے کے لیے 'رولز' پر کلک کریں۔",
    "vi": "Chào bạn! Chào mừng đến Menu Chính Gen Z International 🔥\n\nMời bạn bè tham gia nhận ngay 6৳ tiền thưởng mỗi người! Khi họ gửi file bạn cũng sẽ kiếm thêm tiền.\nKiểm tra Today's Rates trước — chỉ gửi những file có trong danh sách hôm nay.\nNhấn 'Rules' để xem quy tắc."
    },

    "file_submitted_success": {"bn": "✅ ফাইল সফলভাবে এডমিনের কাছে পাঠানো হয়েছে!", "en": "✅ File successfully sent to admin!", "ur": "✅ فائل ایڈمن کو بھیج دی گئی!", "vi": "✅ Đã gửi file thành công!"},
    "track_instruction": {"bn": "স্ট্যাটাস দেখতে → 📋 ট্র্যাক অর্ডার", "en": "Check status → 📋 Track Order", "ur": "اسٹیٹس دیکھیں → 📋 ٹریک آرڈر", "vi": "Xem trạng thái → 📋 Theo dõi đơn"},
    "copy_order_id": {"bn": "📋 কপি অর্ডার আইডি", "en": "📋 Copy Order ID", "ur": "📋 آرڈر آئی ڈی کاپی کریں", "vi": "📋 Sao chép Order ID"},
    "gmail_request_sent": {"bn": "✅ আপনার রিকোয়েস্ট এডমিনের কাছে পাঠানো হয়েছে।", "en": "✅ Your request has been sent to admin.", "ur": "✅ آپ کی درخواست ایڈمن کو بھیج دی گئی۔", "vi": "✅ Yêu cầu đã được gửi đến admin."},
    "gmail_approved": {"bn": "অভিনন্দন! আপনার র‍্যান্ডম জিমেইল রিকোয়েস্ট এপ্রুভ হয়েছে।", "en": "Congratulations! Your random Gmail request approved.", "ur": "مبارک ہو! آپ کی رینڈم جی میل درخواست منظور ہوگئی۔", "vi": "Chúc mừng! Yêu cầu Gmail ngẫu nhiên đã được duyệt."},
    "gmail_rejected": {"bn": "দুঃখিত! আপনার রিকোয়েস্ট রিজেক্ট হয়েছে।", "en": "Sorry! Your request was rejected.", "ur": "معذرت! آپ کی درخواست مسترد ہوگئی۔", "vi": "Xin lỗi! Yêu cầu bị từ chối."},
    "gmail_next_step": {"bn": "এখন আপনি ফাইল পাঠাতে পারবেন।", "en": "Now you can send files.", "ur": "اب آپ فائلیں بھیج سکتے ہیں۔", "vi": "Bây giờ bạn có thể gửi file."},
    "auto_count_label": {"bn": "🤖 অটো কাউন্ট:", "en": "🤖 Auto Count:", "ur": "🤖 خودکار شمار:", "vi": "🤖 Đếm tự động:"},
    "approved_amount": {"bn": "💰 এপ্রুভকৃত পরিমাণ:", "en": "💰 Approved Amount:", "ur": "💰 منظور شدہ رقم:", "vi": "💰 Số tiền được duyệt:"},
    "payment_soon": {"bn": "⏳ পেমেন্ট শীঘ্রই প্রসেস হবে।", "en": "⏳ Payment will be processed soon.", "ur": "⏳ ادائیگی جلد ہوگی۔", "vi": "⏳ Thanh toán sẽ sớm được xử lý."},
    "withdraw_approved": {"bn": "✅ আপনার উইথড্র এপ্রুভ হয়েছে!", "en": "✅ Your withdraw has been approved!", "ur": "✅ آپ کی واپسی منظور ہوگئی!", "vi": "✅ Yêu cầu rút tiền đã được duyệt!"},
    "amount_label": {"bn": "💰 পরিমাণ:", "en": "💰 Amount:", "ur": "💰 رقم:", "vi": "💰 Số tiền:"},
    "send_screenshot_prompt": {"bn": "পেমেন্টের স্ক্রিনশট এডমিনকে পাঠান।", "en": "Send payment screenshot to admin.", "ur": "ادائیگی کا اسکرین شاٹ ایڈمن کو بھیجیں۔", "vi": "Gửi ảnh chụp màn hình thanh toán cho admin."},
    "approve_notification": {"bn": "🎉 অভিনন্দন! আপনার ফাইল এপ্রুভ হয়েছে!", "en": "🎉 Congratulations! Your file approved!", "ur": "🎉 مبارک ہو! آپ کی فائل منظور ہوگئی!", "vi": "🎉 Chúc mừng! File của bạn đã được duyệt!"},
    "file_rejected": {"bn": "আপনার ফাইল রিজেক্ট হয়েছে।", "en": "Your file has been rejected.", "ur": "آپ کی فائل مسترد ہوگئی۔", "vi": "File của bạn đã bị từ chối."},
    "reason_label": {"bn": "কারণ:", "en": "Reason:", "ur": "وجہ:", "vi": "Lý do:"},
    "try_again_prompt": {"bn": "দয়া করে সঠিক ফাইল পাঠান।", "en": "Please send correct file.", "ur": "براہ مہربانی درست فائل بھیجیں۔", "vi": "Vui lòng gửi file đúng."},
    "reject_success": {"bn": "রিজেক্ট করা হয়েছে। ইউজারকে জানানো হয়েছে।", "en": "Rejected. User notified.", "ur": "مسترد ہوگئی۔ صارف کو مطلع کیا گیا۔", "vi": "Đã từ chối. Người dùng đã được thông báo."},
    "reason_required": {"bn": "কারণ লিখুন।", "en": "Please enter reason.", "ur": "وجہ لکھیں۔", "vi": "Vui lòng nhập lý do."},
    "withdraw_min_error": {"bn": "সর্বনিম্ন ৫০ টাকা।", "en": "Minimum 50 Tk.", "ur": "کم از کم 50 Tk", "vi": "Tối thiểu 50 Tk"},
    "insufficient_balance": {"bn": "ব্যালেন্স যথেষ্ট নয়।", "en": "Insufficient balance.", "ur": "بیلنس ناکافی ہے۔", "vi": "Số dư không đủ."},
    "new_withdraw_request": {"bn": "নতুন উইথড্র রিকোয়েস্ট", "en": "New Withdraw Request", "ur": "نیا واپسی کا درخواست", "vi": "Yêu cầu rút tiền mới"},
    "method_label": {"bn": "মেথড:", "en": "Method:", "ur": "طریقہ:", "vi": "Phương thức:"},
    "number_label": {"bn": "নম্বর:", "en": "Number:", "ur": "نمبر:", "vi": "Số tài khoản:"},
    "withdraw_success": {"bn": "উইথড্র রিকোয়েস্ট সফলভাবে পাঠানো হয়েছে!", "en": "Withdraw request sent successfully!", "ur": "واپسی کی درخواست کامیابی سے بھیج دی گئی!", "vi": "Yêu cầu rút tiền đã được gửi!"},
    "approve_usage": {"bn": "❌ ব্যবহার: /approve অর্ডার_আইডি", "en": "❌ Usage: /approve order_id", "ur": "❌ استعمال: /approve آرڈر_آئی_ڈی", "vi": "❌ Cách dùng: /approve order_id"},
    "approve_success_admin": {"bn": "✅ অর্ডার {order_id} এপ্রুভ করা হয়েছে। {amount}{currency} যোগ হয়েছে।", "en": "✅ Order {order_id} approved. {amount}{currency} added.", "ur": "✅ آرڈر {order_id} منظور ہوگیا۔ {amount}{currency} شامل کیا گیا۔", "vi": "✅ Order {order_id} đã duyệt. Đã cộng {amount}{currency}."},
    "reject_usage": {"bn": "❌ ব্যবহার: /reject অর্ডার_আইডি [কারণ]", "en": "❌ Usage: /reject order_id [reason]", "ur": "❌ استعمال: /reject آرڈر_آئی_ڈی [وجہ]", "vi": "❌ Cách dùng: /reject order_id [lý do]"},
    "enter_reject_reason": {"bn": "কারণ লিখুন অর্ডার {order_id} এর জন্য:", "en": "Enter reason for order {order_id}:", "ur": "آرڈر {order_id} کی وجہ لکھیں:", "vi": "Nhập lý do cho order {order_id}:"},
    "release_usage": {"bn": "❌ ব্যবহার: /release অর্ডার_আইডি কোয়ান্টিটি", "en": "❌ Usage: /release order_id quantity", "ur": "❌ استعمال: /release آرڈر_آئی_ڈی مقدار", "vi": "❌ Cách dùng: release order_id số lượng"},
    "release_not_reported": {"bn": "❌ এই অর্ডার রিপোর্টের অপেক্ষায় নেই।", "en": "❌ This order is not in reported state.", "ur": "❌ یہ آرڈر رپورٹ کا انتظار نہیں کر رہا۔", "vi": "❌ Order này chưa ở trạng thái reported."},
    "release_success_admin": {"bn": "✅ রিলিজ সফল! অর্ডার {order_id} — {quantity} × রেট = {amount}{currency}", "en": "✅ Release successful! Order {order_id} — {quantity} × rate = {amount}{currency}", "ur": "✅ ریلیز کامیاب! آرڈر {order_id} — {quantity} × ریٹ = {amount}{currency}", "vi": "✅ Release thành công! Order {order_id} — {quantity} × rate = {amount}{currency}"},
    "payment_released": {"bn": "🎉 পেমেন্ট রিলিজ হয়েছে!", "en": "🎉 Payment released!", "ur": "🎉 ادائیگی جاری ہوگئی!", "vi": "🎉 Thanh toán đã được giải ngân!"},
    "released_quantity": {"bn": "রিলিজকৃত কোয়ান্টিটি:", "en": "Released quantity:", "ur": "جاری کردہ مقدار:", "vi": "Số lượng đã giải ngân:"},
    "withdraw_completed": {"bn": "✅ উইথড্র সম্পন্ন হয়েছে!", "en": "✅ Withdraw completed!", "ur": "✅ واپسی مکمل ہوگئی!", "vi": "✅ Rút tiền hoàn tất!"},
    "track_order_prompt": {"bn": "📋 অর্ডার আইডি লিখুন:", "en": "📋 Enter Order ID:", "ur": "📋 آرڈر آئی ڈی لکھیں:", "vi": "📋 Nhập Order ID:"},
    "file_order_status": {"bn": "📁 ফাইল অর্ডার স্ট্যাটাস", "en": "📁 File Order Status", "ur": "📁 فائل آرڈر کی حیثیت", "vi": "📁 Trạng thái đơn file"},
    "withdraw_order_status": {"bn": "💸 উইথড্র অর্ডার স্ট্যাটাস", "en": "💸 Withdraw Order Status", "ur": "💸 واپسی آرڈر کی حیثیت", "vi": "💸 Trạng thái đơn rút tiền"},
    "status_pending": {"bn": "⏳ পেন্ডিং", "en": "⏳ Pending", "ur": "⏳ زیر التوا", "vi": "⏳ Đang chờ"},
    "status_reported": {"bn": "⏳ রিপোর্ট অপেক্ষায়", "en": "⏳ Waiting for report", "ur": "⏳ رپورٹ کا انتظار", "vi": "⏳ Chờ duyệt"},
    "status_approved": {"bn": "✅ এপ্রুভড", "en": "✅ Approved", "ur": "✅ منظور", "vi": "✅ Đã duyệt"},
    "status_rejected": {"bn": "❌ রিজেক্টেড", "en": "❌ Rejected", "ur": "❌ مسترد", "vi": "❌ Bị từ chối"},
    "your_files": {"bn": "📁 আপনার সব ফাইল", "en": "📁 Your Files", "ur": "📁 آپ کی فائلیں", "vi": "📁 File của bạn"},
    "no_files": {"bn": "কোনো ফাইল নেই।", "en": "No files found.", "ur": "کوئی فائل نہیں ملی۔", "vi": "Không tìm thấy file."},
    "recent_files": {"bn": "সাম্প্রতিক ফাইলসমূহ:", "en": "Recent Files:", "ur": "حالیہ فائلیں:", "vi": "File gần đây:"},
    "use_track_for_more": {"bn": "সব দেখতে ট্র্যাক অর্ডার ব্যবহার করুন।", "en": "Use Track Order for all.", "ur": "سب دیکھنے کے لیے ٹریک آرڈر استعمال کریں۔", "vi": "Sử dụng Track Order để xem tất cả."},
    "your_balance": {"bn": "💳 আপনার ব্যালেন্স", "en": "💳 Your Balance", "ur": "💳 آپ کا بیلنس", "vi": "💳 Số dư của bạn"},
    "total_earnings": {"bn": "মোট আয়:", "en": "Total Earnings:", "ur": "کل آمدنی:", "vi": "Tổng thu nhập:"},
    "pending_withdraw": {"bn": "পেন্ডিং উইথড্র:", "en": "Pending Withdraw:", "ur": "زیر التوا واپسی:", "vi": "Rút tiền đang chờ:"},
    "withdraw_history": {"bn": "উইথড্র হিস্টোরি:", "en": "Withdraw History:", "ur": "واپسی کی تاریخ:", "vi": "Lịch sử rút tiền:"},
    "no_withdraws": {"bn": "কোনো উইথড্র নেই।", "en": "No withdraws.", "ur": "کوئی واپسی نہیں۔", "vi": "Không có rút tiền."},
    "today_rates_header": {"bn": "💎 সবাই ID Submit শুরু করুন 💎", "en": "💎 Start Submitting IDs 💎", "ur": "💎 سب آئی ڈی جمع کرنا شروع کریں 💎", "vi": "💎 Bắt đầu gửi ID 💎"},
    "submit_last_time": {"bn": "🌙 সময়মতো Submit করতে থাকুন 🌙", "en": "🌙 Submit on time 🌙", "ur": "🌙 وقت پر جمع کروائیں 🌙", "vi": "🌙 Gửi đúng giờ 🌙"},
    "format_label": {"bn": "📄 ফরম্যাট:", "en": "📄 Format:", "ur": "📄 فارمیٹ:", "vi": "📄 Định dạng:"},
    "last_time_label": {"bn": "⏰ লাস্ট টাইম:", "en": "⏰ Last Time:", "ur": "⏰ آخری وقت:", "vi": "⏰ Giờ cuối:"},
    "report_time_label": {"bn": "📊 রিপোর্ট টাইম:", "en": "📊 Report Time:", "ur": "📊 رپورٹ کا وقت:", "vi": "📊 Giờ báo cáo:"},
    "updated_at": {"bn": "🗓 আপডেট:", "en": "🗓 Updated:", "ur": "🗓 اپ ڈیٹ:", "vi": "🗓 Cập nhật:"},
    "admin_inbox_note": {"bn": "《 All ADMIN RATE INBOX 》", "en": "《 All ADMIN RATE INBOX 》", "ur": "《 تمام ایڈمن ریٹ ان باکس 》", "vi": "《 All ADMIN RATE INBOX 》"},
    "file_name_note": {"bn": "📛 কি ধরনের ID দিচ্ছেন তা অবশ্যই ফাইল নামে লিখে দিন ✅", "en": "📛 Mention ID type in file name ✅", "ur": "📛 جو ID دے رہے ہیں اس کی قسم فائل کے نام میں لکھیں ✅", "vi": "📛 Ghi loại ID vào tên file ✅"},
    "motivation_note": {"bn": "🚀 সফলতার জন্য কঠোর পরিশ্রম করুন! 💪 আমরা সবাই মিলে এগিয়ে যাই", "en": "🚀 Work hard for success! 💪 Let's move forward together", "ur": "🚀 کامیابی کے لیے محنت کریں! 💪 ہم سب مل کر آگے بڑھیں", "vi": "🚀 Làm việc chăm chỉ để thành công! 💪 Cùng nhau tiến lên"},
    "referral_header": {"bn": "👥 রেফারেল সিস্টেম", "en": "👥 Referral System", "ur": "👥 ریفرل سسٹم", "vi": "👥 Hệ thống giới thiệu"},
    "your_referral_link": {"bn": "আপনার রেফার লিঙ্ক:", "en": "Your referral link:", "ur": "آپ کا ریفرل لنک:", "vi": "Link giới thiệu của bạn:"},
    "total_referrals": {"bn": "মোট রেফার:", "en": "Total referrals:", "ur": "کل ریفرل:", "vi": "Tổng giới thiệu:"},
    "referral_bonus": {"bn": "প্রতি রেফারে ৫ টাকা + মাল্টি-লেভেল বোনাস!", "en": "5 Tk per referral + multi-level bonus!", "ur": "ہر ریفرل پر 5 ٹکا + ملٹی لیول بونس!", "vi": "5 Tk mỗi giới thiệu + thưởng đa cấp!"},
    "settings_header": {"bn": "⚙️ সেটিংস", "en": "⚙️ Settings", "ur": "⚙️ سیٹنگز", "vi": "⚙️ Cài đặt"},
    "change_language": {"bn": "🌐 ভাষা পরিবর্তন", "en": "🌐 Change Language", "ur": "🌐 زبان تبدیل کریں", "vi": "🌐 Thay đổi ngôn ngữ"},
    "withdraw_method": {"bn": "💸 উইথড্র মেথড সিলেক্ট করুন:", "en": "💸 Select Withdraw Method:", "ur": "💸 واپسی کا طریقہ منتخب کریں:", "vi": "💸 Chọn phương thức rút tiền:"},
    "withdraw_number": {"bn": "📱 নম্বর লিখুন:", "en": "📱 Enter Number:", "ur": "📱 نمبر لکھیں:", "vi": "📱 Nhập số:"},
    "withdraw_amount": {"bn": "💰 অ্যামাউন্ট লিখুন (মিনিমাম ৫০):", "en": "💰 Enter Amount (Min 50):", "ur": "💰 رقم لکھیں (کم از کم 50):", "vi": "💰 Nhập số tiền (Tối thiểu 50):"},
    "my_stats_header": {"bn": "📊 আপনার স্ট্যাটাস", "en": "📊 Your Stats", "ur": "📊 آپ کے اعدادوشمار", "vi": "📊 Thống kê của bạn"},
    "balance_label": {"bn": "💰 ব্যালেন্স:", "en": "💰 Balance:", "ur": "💰 بیلنس:", "vi": "💰 Số dư:"},
    "withdraw_stats": {"bn": "💸 উইথড্র স্ট্যাটাস", "en": "💸 Withdraw Stats", "ur": "💸 واپسی کے اعداد", "vi": "💸 Thống kê rút tiền"},
    "pending_withdraws": {"bn": "⏳ পেন্ডিং উইথড্র:", "en": "⏳ Pending Withdraws:", "ur": "⏳ زیر التوا واپسیاں:", "vi": "⏳ Rút tiền đang chờ:"},
    "pending_amount": {"bn": "💰 পেন্ডিং পরিমাণ:", "en": "💰 Pending Amount:", "ur": "💰 زیر التوا رقم:", "vi": "💰 Số tiền đang chờ:"},
    "total_paid": {"bn": "✅ মোট পে-আউট:", "en": "✅ Total Paid:", "ur": "✅ کل ادا شدہ:", "vi": "✅ Tổng đã thanh toán:"},
    "file_stats": {"bn": "📁 ফাইল স্ট্যাটাস", "en": "📁 File Stats", "ur": "📁 فائل کے اعداد", "vi": "📁 Thống kê file"},
    "referred_users": {"bn": "রেফার করেছেন:", "en": "Referred users:", "ur": "ریفر کیے گئے صارفین:", "vi": "Người được giới thiệu:"},
    "refresh": {"bn": "🔄 রিফ্রেশ", "en": "🔄 Refresh", "ur": "🔄 تازہ کریں", "vi": "🔄 Làm mới"},
    "user_not_found": {"bn": "❌ তথ্য পাওয়া যায়নি। /start দিন।", "en": "❌ Data not found. Use /start.", "ur": "❌ ڈیٹا نہیں ملا۔ /start استعمال کریں۔", "vi": "❌ Không tìm thấy dữ liệu. Dùng /start."},
    "admin_user_stats_header": {"bn": "👤 ইউজার স্ট্যাটাস (এডমিন)", "en": "👤 User Stats (Admin)", "ur": "👤 صارف کے اعداد (ایڈمن)", "vi": "👤 Thống kê người dùng (Admin)"},
    "userstats_usage": {"bn": "❌ ব্যবহার: /userstats আইডি", "en": "❌ Usage: /userstats id", "ur": "❌ استعمال: /userstats آئی ڈی", "vi": "❌ Cách dùng: /userstats id"},
    "invalid_user_id": {"bn": "❌ সঠিক আইডি দিন।", "en": "❌ Enter valid ID.", "ur": "❌ درست آئی ڈی دیں۔", "vi": "❌ Nhập ID hợp lệ."},
    "bot_rules": {"bn": "📜 <b>বটের নিয়মাবলী</b>\n\n✅ যা করতে পারবেন:\n• সঠিক ক্যাটাগরিতে ফাইল পাঠান\n• রেফার করে বোনাস পান\n\n❌ যা করবেন না:\n• ডুপ্লিকেট/ফেক ফাইল পাঠাবেন না\n• স্প্যাম করবেন না\n\nভায়োলেশন করলে ব্যান।", "en": "📜 <b>Bot Rules</b>\n\n✅ Allowed:\n• Send correct files\n• Earn referral bonus\n\n❌ Not allowed:\n• Fake/duplicate files\n• Spam\n\nViolation = Ban.", "ur": "📜 <b>بوٹ کے قواعد</b>\n\n✅ اجازت:\n• درست فائلیں بھیجیں\n• ریفرل بونس کمائیں\n\n❌ منع:\n• جعلی فائلیں\n• اسپیم\n\nخلاف ورزی = بین", "vi": "📜 <b>Quy tắc Bot</b>\n\n✅ Được phép:\n• Gửi file đúng\n• Kiếm bonus giới thiệu\n\n❌ Cấm:\n• File giả/lặp\n• Spam\n\nVi phạm = Cấm"},
    "invite_header": {"bn": "👥 রেফারেল লিঙ্ক", "en": "👥 Referral Link", "ur": "👥 ریفرل لنک", "vi": "👥 Link giới thiệu"},
    "your_link": {"bn": "আপনার লিঙ্ক:", "en": "Your link:", "ur": "آپ کا لنک:", "vi": "Link của bạn:"},
    "total_referred": {"bn": "মোট রেফার:", "en": "Total referred:", "ur": "کل ریفرل:", "vi": "Tổng giới thiệu:"},
    "referral_bonus_info": {"bn": "প্রতি রেফারে ৫ টাকা + MLM বোনাস!", "en": "5 Tk per referral + MLM bonus!", "ur": "ہر ریفرل پر 5 ٹکا + MLM بونس!", "vi": "5 Tk mỗi người + thưởng MLM!"},
    "share_link": {"bn": "📤 শেয়ার করুন", "en": "📤 Share", "ur": "📤 شیئر کریں", "vi": "📤 Chia sẻ"},
    "file_order_details": {"bn": "📁 ফাইল অর্ডার ডিটেইলস", "en": "📁 File Order Details", "ur": "📁 فائل آرڈر کی تفصیلات", "vi": "📁 Chi tiết đơn file"},
    "withdraw_order_details": {"bn": "💸 উইথড্র অর্ডার ডিটেইলস", "en": "💸 Withdraw Order Details", "ur": "💸 واپسی آرڈر کی تفصیلات", "vi": "💸 Chi tiết đơn rút tiền"},
    "trackorder_usage": {"bn": "❌ ব্যবহার: /trackorder অর্ডার_আইডি", "en": "❌ Usage: /trackorder order_id", "ur": "❌ استعمال: /trackorder آرڈر_آئی_ڈی", "vi": "❌ Cách dùng: /trackorder order_id"},
    "error_occurred": {"bn": "❌ সমস্যা হয়েছে।", "en": "❌ An error occurred.", "ur": "❌ خرابی ہوئی۔", "vi": "❌ Lỗi xảy ra."},
    "multi_release_usage": {"bn": "❌ ব্যবহার:\n/release\nORDER1 20\nORDER2 15", "en": "❌ Usage:\n/release\nORDER1 20\nORDER2 15"},
    "multi_release_success": {"bn": "✅ {count}টি রিলিজ সফল", "en": "✅ {count} releases successful"},
    "failed_list": {"bn": "❌ ব্যর্থ:", "en": "❌ Failed:"},
    "addbalance_usage": {"bn": "❌ ব্যবহার: /addbalance আইডি পরিমাণ", "en": "❌ Usage: /addbalance id amount"},
    "addbalance_success": {"bn": "✅ ব্যালেন্স যোগ করা হয়েছে", "en": "✅ Balance added"},
    "balance_added": {"bn": "🎉 বোনাস যোগ হয়েছে!", "en": "🎉 Bonus added!"},
    "deduct_usage": {"bn": "❌ ব্যবহার: /deduct অর্ডার পরিমাণ [কারণ]", "en": "❌ Usage: /deduct order amount [reason]"},
    "deduct_success": {"bn": "টাকা কাটা হয়েছে অর্ডার {order_id} থেকে {amount} ৳", "en": "Deducted {amount} ৳ from order {order_id}"},
    "balance_deducted": {"bn": "⚠️ ব্যালেন্স থেকে কাটা হয়েছে", "en": "⚠️ Deducted from balance"},
    "default_deduct_reason": {"bn": "ভুল রিলিজ", "en": "Wrong release"},
    "setrate_usage": {"bn": "❌ সঠিক ফরম্যাটে লাইন দিন", "en": "❌ Enter lines in correct format"},
    "setrate_success": {"bn": "✅ {count}টি রেট আপডেট হয়েছে। {broadcast} জনকে ব্রডকাস্ট করা হয়েছে।", "en": "✅ {count} rates updated. Broadcast to {broadcast} users."},
    "no_rates_updated": {"bn": "❌ কোনো রেট আপডেট হয়নি।", "en": "❌ No rates updated."},
    "skipped_rates": {"bn": "স্কিপ হয়েছে:", "en": "Skipped:"},
    "rate_broadcast_footer": {"bn": "《 ADMIN RATE INBOX 》\nসঠিক ফাইল নামে ID টাইপ লিখুন ✅", "en": "《 ADMIN RATE INBOX 》\nMention ID type in file name ✅"},
    "profile_not_found": {"bn": "প্রোফাইল পাওয়া যায়নি।", "en": "Profile not found."},
    "profile_header": {"bn": "👤 আপনার প্রোফাইল", "en": "👤 Your Profile"},
    "admin_profile_header": {"bn": "👤 ইউজার প্রোফাইল (এডমিন)", "en": "👤 User Profile (Admin)"},
    "admin_profile_usage": {"bn": "❌ ব্যবহার: /profile আইডি", "en": "❌ Usage: /profile id"},
    "toggle_usage": {"bn": "❌ ব্যবহার: /toggle ক্যাটাগরি on/off", "en": "❌ Usage: /toggle category on/off"},
    "toggle_on_off_only": {"bn": "❌ শুধু 'on' বা 'off'", "en": "❌ Only 'on' or 'off'"},
    "category_disabled": {"bn": "{category} বন্ধ করা হয়েছে।", "en": "{category} disabled."},
    "category_enabled": {"bn": "{category} চালু করা হয়েছে।", "en": "{category} enabled."},
    "invalid_rate": {"bn": "❌ সঠিক রেট লিখুন।", "en": "❌ Enter valid rate."},
    "format_required": {"bn": "❌ ফরম্যাট লিখুন।", "en": "❌ Enter format."},
    "toggle_complete": {"bn": "{category} সফলভাবে সেট হয়েছে!\nরেট: {rate}\nফরম্যাট: {format}\nলাস্ট টাইম: {last_time}\nরিপোর্ট টাইম: {report_time}", "en": "{category} set successfully!\nRate: {rate}\nFormat: {format}\nLast Time: {last_time}\nReport Time: {report_time}"},
    "support_prompt": {"bn": "🆘 আপনার সমস্যা লিখুন।", "en": "🆘 Describe your issue."},
    "support_sent": {"bn": "✅ টিকেট পাঠানো হয়েছে।", "en": "✅ Ticket sent."},
    "bot_stats_header": {"bn": "🤖 বট স্ট্যাটস", "en": "🤖 Bot Stats"},
    "admin_help_text": {"bn": "<b>🔧 এডমিন কমান্ড</b>\n\n/stats\n/pending\n/reported\n/setrate\n/broadcast ইত্যাদি", "en": "<b>🔧 Admin Commands</b>\n\n/stats\n/pending\n/reported\n/setrate\n/broadcast etc."},
    "refer_bonus_received": {"bn": "🎉 রেফার বোনাস পেয়েছেন!", "en": "🎉 Referral Bonus Received!", "ur": "🎉 ریفرل بونس ملا!", "vi": "🎉 Nhận thưởng giới thiệu!"},
    "level_label": {"bn": "লেভেল:", "en": "Level:", "ur": "لیول:", "vi": "Cấp:"},
    "bonus_amount": {"bn": "বোনাস:", "en": "Bonus:", "ur": "بونس:", "vi": "Thưởng:"},
    "from_user": {"bn": "ইউজার থেকে:", "en": "From user:", "ur": "صارف سے:", "vi": "Từ người dùng:"},

    "daily_morning_motivation": {"bn": "🤲 ইনশাআল্লাহ আজ অনেক ফাইল এপ্রুভ হবে!\nসকাল থেকে Submit শুরু করুন 💪\nআল্লাহ আপনার রিজিক বাড়িয়ে দিন 🤲", "en": "🤲 InshaAllah many files will be approved today!\nStart submitting from morning 💪", "ur": "🤲 انشاءاللہ آج بہت فائلیں منظور ہوں گی!\nصبح سے جمع کروائیں 💪", "vi": "🤲 InshaAllah hôm nay nhiều file sẽ được duyệt!\nBắt đầu gửi từ sáng 💪"},

    "daily_afternoon_reminder": {"bn": "⏰ দুপুর হয়ে গেছে!\nযারা এখনো Submit করেননি — তাড়াতাড়ি করুন\nLast Time 11 PM BD ⏳", "en": "⏰ Afternoon already!\nThose who haven't submitted yet — do it fast\nLast Time 11 PM BD ⏳", "ur": "⏰ دوپہر ہوگئی!\nجو ابھی تک جمع نہیں کرائے — جلدی کریں\nآخری وقت 11 PM BD ⏳", "vi": "⏰ Đã đến chiều!\nAi chưa gửi thì gửi nhanh nhé\nGiờ cuối 11 PM BD ⏳"},    "refer_bonus_received": {"bn": "🎉 রেফার বোনাস পেয়েছেন!", "en": "🎉 Referral Bonus Received!", "ur": "🎉 ریفرل بونس ملا!", "vi": "🎉 Nhận thưởng giới thiệu!"},
    "level_label": {"bn": "লেভেল:", "en": "Level:", "ur": "لیول:", "vi": "Cấp:"},
    "bonus_amount": {"bn": "বোনাস:", "en": "Bonus:", "ur": "بونس:", "vi": "Thưởng:"},
    "from_user": {"bn": "ইউজার থেকে:", "en": "From user:", "ur": "صارف سے:", "vi": "Từ người dùng:"},

    "daily_morning_motivation": {"bn": "🤲 ইনশাআল্লাহ আজ অনেক ফাইল এপ্রুভ হবে!\nসকাল থেকে Submit শুরু করুন 💪\nআল্লাহ আপনার রিজিক বাড়িয়ে দিন 🤲", "en": "🤲 InshaAllah many files will be approved today!\nStart submitting from morning 💪", "ur": "🤲 انشاءاللہ آج بہت فائلیں منظور ہوں گی!\nصبح سے جمع کروائیں 💪", "vi": "🤲 InshaAllah hôm nay nhiều file sẽ được duyệt!\nBắt đầu gửi từ sáng 💪"},

    "daily_afternoon_reminder": {"bn": "⏰ দুপুর হয়ে গেছে!\nযারা এখনো Submit করেননি — তাড়াতাড়ি করুন\nLast Time 11 PM BD ⏳", "en": "⏰ Afternoon already!\nThose who haven't submitted yet — do it fast\nLast Time 11 PM BD ⏳", "ur": "⏰ دوپہر ہوگئی!\nجو ابھی تک جمع نہیں کرائے — جلدی کریں\nآخری وقت 11 PM BD ⏳", "vi": "⏰ Đã đến chiều!\nAi chưa gửi thì gửi nhanh nhé\nGiờ cuối 11 PM BD ⏳"},
    "back_to_balance": {"bn": "← ব্যালেন্সে ফিরে যান", "en": "← Back to Balance", "ur": "← واپس بیلنس پر", "vi": "← Quay lại số dư"}
}    

# ট্রান্সলেশন ফাংশন (ডাটাবেস লক এড়ানোর জন্য দ্রুত এবং async)
async def t(user_id: int, key: str, **kwargs) -> str:
    # ইউজারের ভাষা পাওয়া (get_user ফাংশন ডাটাবেস থেকে নেবে)
    user = await get_user(user_id)
    lang = user['language'].lower() if user and user.get('language') else 'bn'
    
    # টেক্সট খোঁজা: প্রথমে সরাসরি key → না পেলে bn ডিফল্ট
    text = TEXTS.get(key, {}).get(lang) or TEXTS.get(key, {}).get('bn') or key
    
    # যদি placeholder থাকে (যেমন {amount}) তাহলে format করা
    if kwargs:
        try:
            text = text.format(**kwargs)
        except KeyError:
            pass  # যদি কোনো placeholder না মেলে তাহলে ছেড়ে দিব
    return text

# ==================== ক্যাটাগরি লিস্ট (আপডেটেড) ====================
MAIN_CATEGORIES = ["Facebook", "Instagram", "Coins", "Gmail", "Others"]

SUB_CATEGORIES = {
    "Facebook": [
        "Webmail",
        "Anymail",
        "Number",
        "PC Clone Cookies",
        "Hotmail"              # নতুন Hotmail সাব-ক্যাটাগরি যোগ করা
    ],
    "Instagram": ["Instagram Cookies", "Instagram 2FA"],
    "Coins": ["Niva Coin", "Riva Coin", "Ns Coin", "Topfollow", "Nitra Coin", "Other Coins"],
    "Gmail": ["Gmail Files", "Random Gmail"],
    "Others": ["Other Files"]
}

# Hotmail এর অধীনে সাব-সাব ক্যাটাগরি
HOTMAIL_SUB = [
    "Hotmail 30+ Friend",   # নতুন যোগ করা
    "Hotmail 00 Friend"     # নতুন যোগ করা
]

PC_CLONE_SUB = ["PC Clone 1000x", "6155/56x Cookies"]
async def init_db():
    """
    ডাটাবেস ইনিশিয়ালাইজ করা — প্রথমবার চালালে টেবিল তৈরি করবে
    পুরোনো ডাটাবেসে নতুন কলাম যোগ করবে (মাইগ্রেশনের মতো)
    লক প্রবলেম এড়ানোর জন্য শুধু একটা কানেকশন ব্যবহার করা হচ্ছে এখানে
    """
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        
        await db.executescript('''
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                full_name TEXT,
                language TEXT DEFAULT 'bn',
                pending INTEGER DEFAULT 0,
                reported INTEGER DEFAULT 0,
                approved INTEGER DEFAULT 0,
                rejected INTEGER DEFAULT 0,
                earnings_bdt REAL DEFAULT 0.0,
                earnings_usd REAL DEFAULT 0.0,
                payment_method TEXT,
                payment_number TEXT,
                referrer INTEGER,
                referral_count INTEGER DEFAULT 0,    -- রেফারেল কাউন্ট (নতুন যোগ করা)
                last_login DATE
            );

            CREATE TABLE IF NOT EXISTS files (
                id                INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id           INTEGER NOT NULL,
                category          TEXT NOT NULL,
                sub_category      TEXT,
                sub_sub_category  TEXT,               -- Hotmail 30+ বা অন্য ক্যাটাগরি
                status            TEXT NOT NULL DEFAULT 'pending',
                rate              REAL NOT NULL,      -- per data rate
                message_id        INTEGER UNIQUE,      -- Telegram message ID (যদি দরকার হয়)
                created_at        DATETIME DEFAULT CURRENT_TIMESTAMP,
                data_count        INTEGER DEFAULT 0,   -- অটো কাউন্ট
                user_claimed_count INTEGER DEFAULT 0,  -- user_claimed_count যোগ করা হয়েছে
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS rates (
                category TEXT,
                sub_category TEXT,
                rate_bdt REAL DEFAULT 5.0,
                rate_usd REAL DEFAULT 0.0,           -- USD রেট (Binance অনুসারে পরে আপডেট হবে)
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (category, sub_category)
            );

            CREATE TABLE IF NOT EXISTS toggles (
                item TEXT PRIMARY KEY,
                enabled INTEGER DEFAULT 1
            );
            CREATE TABLE IF NOT EXISTS pending_gmails (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                full_name TEXT,
                username TEXT,
                suggested_email TEXT NOT NULL,
                suggested_password TEXT NOT NULL,
                status TEXT DEFAULT 'pending',  -- pending, approved, rejected
                requested_at TEXT,
                approved_by INTEGER,
                approved_at TEXT
            );
            CREATE TABLE IF NOT EXISTS withdraw_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                amount_bdt REAL,
                amount_usd REAL DEFAULT 0.0,
                currency TEXT,                       -- BDT, USDT, BTC ইত্যাদি
                method TEXT,
                number TEXT,
                status TEXT DEFAULT 'pending',
                requested_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                processed_at DATETIME
            );
        ''')

        # ------------------ মাইগ্রেশন: পুরোনো ডাটাবেসে নতুন কলাম যোগ করা ------------------

        # 1. users টেবিলে referral_count (যদি না থাকে)
        try:
            await db.execute("ALTER TABLE users ADD COLUMN referral_count INTEGER DEFAULT 0")
            await db.commit()
            print("users টেবিলে referral_count কলাম যোগ করা হয়েছে।")
        except aiosqlite.OperationalError as e:
            if "duplicate column name" not in str(e).lower():
                print(f"referral_count যোগ করতে সমস্যা: {e}")

        # 2. files টেবিলে sub_sub_category (Hotmail এর অধীনে সাব-সাব ক্যাটাগরির জন্য)
        try:
            await db.execute("ALTER TABLE files ADD COLUMN sub_sub_category TEXT")
            await db.commit()
            print("files টেবিলে sub_sub_category কলাম যোগ করা হয়েছে।")
        except aiosqlite.OperationalError as e:
            if "duplicate column name" not in str(e).lower():
                print(f"sub_sub_category যোগ করতে সমস্যা: {e}")

        # 3. rates টেবিলে নতুন স্ট্রাকচার (category + sub_category দিয়ে প্রাইমারি কী)
        # পুরোনো rates টেবিলে শুধু category ছিল — নতুন করে মাইগ্রেট করব
        try:
            # পুরোনো ডাটা ব্যাকআপ নেওয়া (যদি থাকে)
            await db.execute("INSERT OR IGNORE INTO rates (category, sub_category, rate_bdt) SELECT category, NULL, rate_bdt FROM old_rates")
            await db.execute("DROP TABLE IF EXISTS old_rates")
        except aiosqlite.OperationalError:
            pass  # পুরোনো টেবিল না থাকলে কিছু করার নেই

        # rates টেবিলে rate_usd এবং updated_at যোগ (পুরোনো ভার্সনের জন্য)
        try:
            await db.execute("ALTER TABLE rates ADD COLUMN rate_usd REAL DEFAULT 0.0")
            await db.execute("ALTER TABLE rates ADD COLUMN updated_at DATETIME DEFAULT CURRENT_TIMESTAMP")
            await db.commit()
        except aiosqlite.OperationalError:
            pass

        # withdraw_requests এ amount_usd যোগ
        try:
            await db.execute("ALTER TABLE withdraw_requests ADD COLUMN amount_usd REAL DEFAULT 0.0")
            await db.execute("ALTER TABLE withdraw_requests ADD COLUMN currency TEXT")
            await db.commit()
        except aiosqlite.OperationalError:
            pass

        await db.commit()
        print("ডাটাবেস সফলভাবে ইনিশিয়ালাইজড এবং মাইগ্রেশন সম্পন্ন হয়েছে।")
                # ------------------ অতিরিক্ত মাইগ্রেশন: নতুন কলাম যোগ করা ------------------

        # 1. files টেবিলে user_claimed_count (ইউজার যা ক্লেইম করেছে তার কাউন্ট)
        try:
            await db.execute("ALTER TABLE files ADD COLUMN user_claimed_count INTEGER DEFAULT 0")
            await db.commit()
            print("files টেবিলে user_claimed_count কলাম যোগ করা হয়েছে।")
        except aiosqlite.OperationalError as e:
            if "duplicate column name" not in str(e).lower():
                print(f"user_claimed_count যোগ করতে সমস্যা: {e}")

        # 2. users টেবিলে pending_withdraw (পেন্ডিং উইথড্র অ্যামাউন্ট ট্র্যাক করার জন্য)
        try:
            await db.execute("ALTER TABLE users ADD COLUMN pending_withdraw REAL DEFAULT 0.0")
            await db.commit()
            print("users টেবিলে pending_withdraw কলাম যোগ করা হয়েছে।")
        except aiosqlite.OperationalError as e:
            if "duplicate column name" not in str(e).lower():
                print(f"pending_withdraw যোগ করতে সমস্যা: {e}")

        # 3. withdraw_requests টেবিলে processed_by (কে প্রসেস করেছে তার এডমিন আইডি)
        try:
            await db.execute("ALTER TABLE withdraw_requests ADD COLUMN processed_by INTEGER")
            await db.commit()
            print("withdraw_requests টেবিলে processed_by কলাম যোগ করা হয়েছে।")
        except aiosqlite.OperationalError as e:
            if "duplicate column name" not in str(e).lower():
                print(f"processed_by যোগ করতে সমস্যা: {e}")

        # 4. অন্যান্য নতুন কলাম যোগ (order_id, username, data_count ইত্যাদি)
        new_columns = [
            ("files", "order_id", "TEXT"),
            ("files", "username", "TEXT"),
            ("files", "data_count", "INTEGER DEFAULT 1"),
            ("withdraw_requests", "order_id", "TEXT"),
            ("withdraw_requests", "created_at", "DATETIME DEFAULT CURRENT_TIMESTAMP")  # withdraw_requests-এ created_at
        ]
        for table, col, col_type in new_columns:
            try:
                await db.execute(f"ALTER TABLE {table} ADD COLUMN {col} {col_type}")
                await db.commit()
                print(f"{table} টেবিলে {col} কলাম যোগ করা হয়েছে।")
            except aiosqlite.OperationalError as e:
                if "duplicate column name" not in str(e).lower():
                    print(f"{col} যোগ করতে সমস্যা: {e}")

        # 5. rates টেবিলে অতিরিক্ত অ্যাডমিন কন্ট্রোল কলামসমূহ
        rates_extra_columns = [
            ("display_name", "TEXT"),           # ক্যাটাগরির সুন্দর নাম দেখানোর জন্য
            ("format_text", "TEXT"),            # ফাইল ফরম্যাট দেখানোর জন্য
            ("last_time", "INTEGER DEFAULT 0"), # লাস্ট আপলোড টাইম ট্র্যাক
            ("report_time", "INTEGER DEFAULT 0")  # রিপোর্ট টাইম
        ]
        for col, col_type in rates_extra_columns:
            try:
                await db.execute(f"ALTER TABLE rates ADD COLUMN {col} {col_type}")
            except aiosqlite.OperationalError as e:
                if "duplicate column name" not in str(e).lower():
                    print(f"rates টেবিলে {col} যোগ করতে সমস্যা: {e}")
        await db.commit()
        print("rates টেবিলে অতিরিক্ত কলাম যোগ করা হয়েছে।")

        # ------------------ ডিফল্ট রেট এবং টগল ইনসার্ট ------------------
        # প্রত্যেক মেইন + সাব ক্যাটাগরির জন্য ডিফল্ট রেট সেট করা
        for main in MAIN_CATEGORIES:
            for sub in SUB_CATEGORIES.get(main, []):
                category_key = f"{main}_{sub.replace(' ', '_')}"  # স্পেস থাকলে আন্ডারস্কোর
                await db.execute("""
                    INSERT OR IGNORE INTO rates (category, sub_category, rate_bdt, rate_usd)
                    VALUES (?, ?, 5.0, 0.0)
                """, (main, sub))

                # টগল আইটেম (যেমন রেট টগল, রিপোর্ট টগল ইত্যাদি)
                await db.execute("INSERT OR IGNORE INTO toggles (item, enabled) VALUES (?, 1)", (f"rate_{category_key}",))
                await db.execute("INSERT OR IGNORE INTO toggles (item, enabled) VALUES (?, 1)", (f"upload_{category_key}",))

        # Hotmail এর সাব-সাব ক্যাটাগরির জন্যও ডিফল্ট রেট
        for sub_sub in HOTMAIL_SUB:
            await db.execute("""
                INSERT OR IGNORE INTO rates (category, sub_category, sub_sub_category, rate_bdt, rate_usd)
                VALUES (?, ?, ?, 5.0, 0.0)
            """, ("Facebook", "Hotmail", sub_sub))

        await db.commit()
        print("ডিফল্ট রেট এবং টগলসমূহ সফলভাবে সেট করা হয়েছে।")

        print("সম্পূর্ণ ডাটাবেস মাইগ্রেশন সম্পন্ন হয়েছে।")

# ==================== ডাটাবেস হেল্পার ফাংশন (অপটিমাইজড ও লক-ফ্রি) ====================

async def update_user_language(user_id: int, new_lang: str):
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.cursor() as cursor:
            # চেক করো ইউজার আগে থেকে আছে কিনা
            await cursor.execute("SELECT 1 FROM users WHERE user_id = ?", (user_id,))
            exists = await cursor.fetchone()

            if exists:
                # পুরোনো ইউজার — শুধু language আপডেট করো
                await cursor.execute(
                    "UPDATE users SET language = ? WHERE user_id = ?",
                    (new_lang, user_id)
                )
            else:
                # নতুন ইউজার — শুধু যেগুলো দরকার সেগুলো দিয়ে INSERT করো
                # বাকিগুলো টেবিলে ডিফল্ট ভ্যালু থাকলে সেটাই নেবে
                await cursor.execute("""
                    INSERT INTO users (user_id, language, full_name, username, joined_at)
                    VALUES (?, ?, ?, ?, datetime('now'))
                """, (
                    user_id,
                    new_lang,
                    "",  # full_name (পরে /start বা অন্য জায়গা থেকে আপডেট করতে পারো)
                    ""   # username
                ))
        await db.commit()

async def migrate_database():
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.cursor() as cursor:
            # চেক করো কলাম আছে কি না
            await cursor.execute("PRAGMA table_info(files)")
            columns = [col[1] for col in await cursor.fetchall()]
            
            if 'user_claimed_count' not in columns:
                print("Adding user_claimed_count column...")
                await cursor.execute("ALTER TABLE files ADD COLUMN user_claimed_count INTEGER DEFAULT 0")
                await db.commit()
                print("Column added successfully.")
            else:
                print("user_claimed_count column already exists.")

# বট শুরু হওয়ার আগে চালাও
asyncio.run(migrate_database())

async def get_user(user_id: int):
    """ইউজারের সম্পূর্ণ ডাটা ডিক্ট আকারে রিটার্ন করে"""
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None


async def add_user(user_id: int, username: str, full_name: str, referrer: int = None):
    """নতুন ইউজার যোগ করা বা আপডেট করা"""
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
            INSERT INTO users (user_id, username, full_name, last_login)
            VALUES (?, ?, ?, DATE('now'))
            ON CONFLICT(user_id) DO UPDATE SET
                username = excluded.username,
                full_name = excluded.full_name,
                last_login = DATE('now')
        """, (user_id, username or "", full_name or ""))
        await db.commit()
    
    if referrer:
        await give_refer_bonus(user_id)  # ধরে নিচ্ছি এই ফাংশন পরে আছে


async def get_rate(category: str, sub_category: str = None, sub_sub_category: str = None, lang: str = 'bn'):
    """
    রেট রিটার্ন করবে — ইউজারের ভাষা অনুসারে BDT বা USD
    """
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        query = "SELECT rate_bdt FROM rates WHERE category = ?"
        params = [category]

        if sub_sub_category:
            query += " AND sub_category = ? AND sub_sub_category = ?"
            params.extend([sub_category, sub_sub_category])
        elif sub_category:
            query += " AND sub_category = ?"
            params.append(sub_category)
        else:
            query += " AND sub_category IS NULL AND sub_sub_category IS NULL"

        async with db.execute(query, params) as cursor:
            row = await cursor.fetchone()

            if row and row['rate_bdt'] is not None:
                rate_bdt = float(row['rate_bdt'])
            else:
                rate_bdt = 5.0  # ডিফল্ট BDT রেট

    # ভাষা অনুসারে কনভার্ট
    if lang == 'bn':
        return {"bdt": rate_bdt, "usd": round(rate_bdt / USD_RATE, 4)}
    else:
        rate_usd = round(rate_bdt / USD_RATE, 4)
        return {"bdt": rate_bdt, "usd": rate_usd}

async def is_enabled(item: str) -> bool:
    """টগল চেক করা (যেমন upload বা rate toggle)"""
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("SELECT enabled FROM toggles WHERE item = ?", (item,)) as cursor:
            row = await cursor.fetchone()
            return bool(row[0]) if row else True


async def get_coin_user() -> str:
    return "genzraiyaan"


# ==================== ইনলাইন কীবোর্ড ফাংশন (ইউজার vs এডমিন আলাদা + ট্রান্সলেটেড) ====================

async def main_menu(user_id: int):
    """ইউজার বা এডমিনের জন্য সম্পূর্ণ আলাদা মেইন মেনু"""
    user = await get_user(user_id)
    lang = user['language'] if user and user.get('language') else 'bn'
    is_admin = user_id in ADMIN_IDS

    if is_admin:
        return await admin_main_menu(lang)
    else:
        return await main_menu(lang)


async def get_back_kb(lang: str):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text=await t(0, "back", lang=lang),  # async তাই await
            callback_data="main_menu"
        )]
    ])

async def main_menu(lang: str):
    """সাধারণ ইউজারের জন্য সুন্দর মেইন মেনু"""
    kb = [
        [InlineKeyboardButton(text=await t(lang, "send_files"), callback_data="send_files")],
        [
            InlineKeyboardButton(text=await t(lang, "today_rate"), callback_data="today_rate"),
            InlineKeyboardButton(text=await t(lang, "my_files"), callback_data="files_menu")
        ],
        [
            InlineKeyboardButton(text=await t(lang, "balance"), callback_data="balance_menu"),  
            InlineKeyboardButton(text=await t(lang, "withdraw"), callback_data="withdraw_start"),
            InlineKeyboardButton(text=await t(lang, "Withdraw History"), callback_data="withdraw_history")
        ],
        [
            InlineKeyboardButton(text=await t(lang, "referral"), callback_data="referral"),
            InlineKeyboardButton(text=await t(lang, "track_order"), callback_data="track_order")
            
        ],
        [InlineKeyboardButton(text=await t(lang, "join_channel"), url="https://t.me/genzinternational")],  # চ্যানেল লিঙ্ক পরিবর্তন করুন
        [
            InlineKeyboardButton(text=await t(lang, "my_stats"), callback_data="mystats"),
            InlineKeyboardButton(text=await t(lang, "help_menu") ,callback_data="help_menu"),
            InlineKeyboardButton(text=await t(lang, "OTP number Bot"), callback_data="otp_menu")
        ],
        [InlineKeyboardButton(text=await t(lang, "settings"), callback_data="settings")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=kb)
async def admin_main_menu(lang: str = 'bn') -> InlineKeyboardMarkup:
    """এডমিনের পাওয়ারফুল মেইন মেনু — বাংলা + ইংরেজি সাপোর্ট"""
    
    # যদি t() ফাংশনে lang প্যারামিটার না থাকে তাহলে নিচের মতো করে নিবে
    async def tr(key: str) -> str:
        return await t(0, key, lang=lang) if 'lang=' in str(t) else await t(0, key)

    kb = [
        [InlineKeyboardButton(text=await tr("admin_user_stats"),         callback_data="admin_user_stats")],
        [InlineKeyboardButton(text=await tr("admin_total_users"),        callback_data="admin_total_users")],
        
        [InlineKeyboardButton(text=await tr("admin_pending_files"),      callback_data="admin_pending_files")],
        [InlineKeyboardButton(text=await tr("admin_approved_files"),     callback_data="admin_approved_files")],
        [InlineKeyboardButton(text=await tr("admin_rejected_files"),     callback_data="admin_rejected_files")],
        
        [InlineKeyboardButton(text=await tr("admin_pending_withdraws"),  callback_data="admin_pending_withdraws")],
        [InlineKeyboardButton(text=await tr("admin_approved_withdraws"), callback_data="admin_approved_withdraws")],
        
        [InlineKeyboardButton(text=await tr("admin_set_rates"),          callback_data="admin_set_rates")],
        [InlineKeyboardButton(text=await tr("admin_bot_stats"),          callback_data="admin_bot_stats")],
        [InlineKeyboardButton(text=await tr("admin_toggles"),            callback_data="admin_toggles")],
        
        [InlineKeyboardButton(text=await tr("admin_broadcast"),         callback_data="admin_broadcast_start")],
        [InlineKeyboardButton(text=await tr("admin_ban_user"),           callback_data="admin_ban_user")],
        [InlineKeyboardButton(text=await tr("admin_unban_user"),         callback_data="admin_unban_user")],
        
        [InlineKeyboardButton(text=await tr("admin_settings"),          callback_data="admin_settings")],
        [InlineKeyboardButton(text="🔙 " + await tr("back_to_main"),     callback_data="main_menu")]
    ]
    
    return InlineKeyboardMarkup(inline_keyboard=kb)


# ব্যাক বাটন — পূর্বের স্টেটে ফিরবে (হোমে না গিয়ে)
async def back_button(lang: str, callback_data: str = "back"):
    kb = [[InlineKeyboardButton(text=await t(lang, "back"), callback_data=callback_data)]]
    return InlineKeyboardMarkup(inline_keyboard=kb)


# কাজ শেষে বাটন রিমোভ করার জন্য (edit_message_reply_markup)
async def remove_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[])
# অন্যান্য কিবোর্ড ফাংশনের সাথে
async def back_button(user_id: int):
    ...

async def remove_keyboard():
    ...

# এখানে পেস্ট করুন
async def main_menu_kb(user_id: int, lang: str):
    kb = [
        [InlineKeyboardButton(text=await t(user_id, "send_files"), callback_data="send_files")],
        [
            InlineKeyboardButton(text=await t(user_id, "today_rate"), callback_data="today_rate"),
            InlineKeyboardButton(text=await t(user_id, "my_files"), callback_data="files_menu")
        ],
        [
            InlineKeyboardButton(text=await t(user_id, "balance"), callback_data="balance_menu"),
            InlineKeyboardButton(text=await t(user_id, "withdraw"), callback_data="withdraw_start")
        ],
        [
            InlineKeyboardButton(text=await t(user_id, "my_stats"), callback_data="mystats"),
            InlineKeyboardButton(text=await t(user_id, "referral"), callback_data="referral")
        ],
        [InlineKeyboardButton(text=await t(user_id, "track_order"), callback_data="track_order")],
        [InlineKeyboardButton(text=await t(user_id, "join_channel"), url="https://t.me/your_channel_link")],  # আপনার চ্যানেল লিঙ্ক দিন
        [
            InlineKeyboardButton(text=await t(user_id, "support"), url="https://t.me/your_support_link"),  # আপনার সাপোর্ট লিঙ্ক দিন
            InlineKeyboardButton(text=await t(user_id, "settings"), callback_data="settings")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=kb)
# সেটিংস মেনু (ভাষা চেঞ্জ সহ)
async def settings_menu(user_id: int):
    user = await get_user(user_id)
    lang = user['language'] if user else 'en'
    
    kb = [
        [InlineKeyboardButton(text=LANGUAGES['bn']['name'], callback_data="lang_bn")],
        [InlineKeyboardButton(text=LANGUAGES['en']['name'], callback_data="lang_en")],
        [InlineKeyboardButton(text=LANGUAGES['ur']['name'], callback_data="lang_ur")],
        [InlineKeyboardButton(text=LANGUAGES['vi']['name'], callback_data="lang_vi")],
        [InlineKeyboardButton(text=await t(lang, "back"), callback_data="main_menu")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=kb)

@dp.message(Command("start"))
async def start_command(message: types.Message, state: FSMContext):
    user_id = message.from_user.id

    # ইউজার ডাটা ফেচ করো
    user = await get_user(user_id)

    if user and user.get('language'):
        # পুরোনো ইউজার — ভাষা আছে, সরাসরি মেইন মেনু দেখাও
        lang = user['language']
        welcome_text = await t(user_id, "welcome_back")  # অথবা "welcome" যাই চাও
        await message.answer(
            welcome_text,
            reply_markup=await main_menu_kb(user_id, lang)
        )
    else:
        # নতুন ইউজার — ভাষা সিলেক্ট করতে বলো
        default_lang = 'bn'

        kb = []
        for code, name in LANGUAGES.items():
            kb.append([InlineKeyboardButton(text=name, callback_data=f"set_lang_{code}")])

        await message.answer(
            await t(user_id, "select_language", lang=default_lang),
            reply_markup=InlineKeyboardMarkup(inline_keyboard=kb)
        )

        # ভাষা সিলেক্ট স্টেটে যাও
        await state.set_state(States.selecting_language)

    await state.clear()  # পুরোনো স্টেট ক্লিয়ার (নিরাপদে)


@dp.callback_query(F.data.startswith("set_lang_"))
async def set_language(call: types.CallbackQuery, state: FSMContext):
    user_id = call.from_user.id
    new_lang = call.data.split("_")[2]

    # ডাটাবেসে ভাষা সেভ করো
    await update_user_language(user_id, new_lang)  # তোমার ফাংশন

    # স্টেট ক্লিয়ার (যদি selecting_language স্টেটে থাকে)
    await state.clear()

    # ভাষা চেঞ্জ মেসেজ + মেইন মেনু
    await call.message.edit_text(
        await t(new_lang, "language_changed"),
        reply_markup=None  # পুরোনো বাটন সরাও
    )

    # মেইন মেনু দেখাও
    await call.message.answer(
        await t(new_lang, "welcome GEN Z"),  # অথবা তোমার ওয়েলকাম টেক্সট
        reply_markup=await main_menu_kb(user_id, new_lang)
    )

    await call.answer()

@dp.callback_query(F.data.startswith("lang_"))
async def set_lang(call: types.CallbackQuery):
    lang_code = call.data.split("_")[1]
    if lang_code not in ['bn', 'en', 'ur', 'vi']:
        await call.answer("Invalid language!", show_alert=True)
        return

    user_id = call.from_user.id
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("UPDATE users SET language = ? WHERE user_id = ?", (lang_code, user_id))
        await db.commit()

    success_text = await t(user_id, "language_changed")
    await call.message.edit_text(success_text, reply_markup=await main_menu(user_id))
    await call.answer(success_text)


@dp.callback_query(F.data == "main_menu")
async def home(call: types.CallbackQuery):
    user_id = call.from_user.id
    home_title = await t(user_id, "home_title")
    await call.message.edit_text(home_title, reply_markup=await main_menu(user_id))
    await call.answer()


@dp.callback_query(F.data == "send_files")
async def send_files(call: types.CallbackQuery):
    user_id = call.from_user.id
    lang = (await get_user(user_id))['language']

    kb = []
    for cat in MAIN_CATEGORIES:
        translated_cat = TEXTS[f"main_{cat.lower()}"][lang]
        kb.append([InlineKeyboardButton(text=translated_cat, callback_data=f"maincat_{cat}")])

    # ব্যাক বাটন — send_files থেকে main_menu তে ফিরবে
    kb.append([InlineKeyboardButton(text=await t(lang, "back"), callback_data="main_menu")])

    select_text = await t(user_id, "select_main_category")
    await call.message.edit_text(select_text, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))
    await call.answer()


@dp.callback_query(F.data.startswith("maincat_"))
async def main_cat_selected(call: types.CallbackQuery):
    user_id = call.from_user.id
    lang = (await get_user(user_id))['language']
    cat = call.data.split("_")[1]

    translated_cat = TEXTS[f"main_{cat.lower()}"][lang]

    kb = []
    sub_cats = SUB_CATEGORIES.get(cat, [])

    for sub in sub_cats:
        full_key = f"{cat}_{sub.replace(' ', '_')}"
        if await is_enabled(f"upload_{full_key}"):
            translated_sub = TEXTS.get(f"sub_{sub.lower().replace(' ', '_')}", {}).get(lang, sub)
            callback = f"subcat_{cat}_{sub}"
            kb.append([InlineKeyboardButton(text=translated_sub, callback_data=callback)])

    # Hotmail এর সাব-সাব ক্যাটাগরি যদি থাকে
    if cat == "Facebook" and "Hotmail" in sub_cats:
        # Hotmail সিলেক্ট করলে পরে সাব-সাব দেখাবে — এখানে শুধু Hotmail দেখাচ্ছি
        pass  # পরের হ্যান্ডলারে করব

    # ব্যাক বাটন — send_files মেনুতে ফিরবে
    kb.append([InlineKeyboardButton(text=await t(lang, "back"), callback_data="send_files")])

    sub_text = await t(user_id, "select_sub_category", category=translated_cat)
    await call.message.edit_text(sub_text, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))
    await call.answer()

@dp.callback_query(F.data.startswith("subcat_"))
async def sub_cat_selected(call: types.CallbackQuery, state: FSMContext):
    user_id = call.from_user.id
    lang = (await get_user(user_id))['language']
    full_cat = call.data.split("_", 1)[1]

    await state.update_data(category=full_cat, prev_callback="maincat")

    use_usd = lang != 'bn'
    currency = 'usd' if use_usd else 'bdt'

    if "PC Clone Cookies" in full_cat:
        kb = []
        for sub in PC_CLONE_SUB:
            translated_sub = TEXTS.get(f"pc_clone_{sub.lower().replace(' ', '_')}", sub)
            callback = f"subsubcat_{full_cat}_{sub}"
            kb.append([InlineKeyboardButton(text=translated_sub, callback_data=callback)])

        kb.append([InlineKeyboardButton(text=await t(lang, "back"), callback_data="back_to_categories")])
        kb.append([InlineKeyboardButton(text=await t(lang, "home"), callback_data="home")])

        markup = InlineKeyboardMarkup(inline_keyboard=kb)
        pc_prompt = await t(user_id, "pc_clone_prompt")
        await call.message.edit_text(pc_prompt, reply_markup=markup, parse_mode="HTML")

    elif "Hotmail" in full_cat:
        kb = []
        for sub_sub in HOTMAIL_SUB:
            key = sub_sub.lower().replace(' ', '_').replace('+', 'plus')
            translated_sub = TEXTS.get(f"hotmail_{key}", {}).get(lang, sub_sub)
            callback = f"subsubcat_{full_cat}_{sub_sub}"
            kb.append([InlineKeyboardButton(text=translated_sub, callback_data=callback)])

        kb.append([InlineKeyboardButton(text=await t(lang, "back"), callback_data="back_to_categories")])
        kb.append([InlineKeyboardButton(text=await t(lang, "home"), callback_data="home")])

        markup = InlineKeyboardMarkup(inline_keyboard=kb)
        hotmail_prompt = await t(user_id, "hotmail_prompt")
        await call.message.edit_text(hotmail_prompt, reply_markup=markup, parse_mode="HTML")

    elif "Random Gmail" in full_cat:
        import string
        import random

        lowercase = string.ascii_lowercase
        digits = string.digits
        special = "!@#$%^&*()_+-=[]{}|;:,.<>?"
        all_chars = string.ascii_letters + digits + special

        username_len = random.randint(8, 12)
        username = ''.join(random.choices(lowercase + digits, k=username_len))
        email = f"{username}@gmail.com"

        password_len = random.randint(12, 16)
        password = (
            random.choice(string.ascii_uppercase) +
            random.choice(lowercase) +
            random.choice(digits) +
            random.choice(special) +
            ''.join(random.choices(all_chars, k=password_len - 4))
        )

        # ডাটাবেসে সেভ করে request_id নেওয়া
        async with aiosqlite.connect(DB_NAME) as db:
            async with db.cursor() as cursor:
                await cursor.execute("""
                    INSERT INTO pending_gmails 
                    (user_id, full_name, username, suggested_email, suggested_password, status, requested_at)
                    VALUES (?, ?, ?, ?, ?, 'pending', datetime('now'))
                    RETURNING id
                """, (
                    user_id,
                    call.from_user.full_name,
                    call.from_user.username,
                    email,
                    password
                ))
                row = await cursor.fetchone()
                request_id = row[0]
            await db.commit()

        # ইউজারকে সাজেস্টেড জিমেইল দেখানো
        suggestion_text = (
            await t(user_id, "suggested_gmail") + f"\n<code>{email}</code>\n\n" +
            await t(user_id, "strong_password") + f"\n<code>{password}</code>\n\n" +
            await t(user_id, "create_gmail_instruction") + "\n\n" +
            await t(user_id, "press_done")
        )

        kb = [
            [InlineKeyboardButton(text=await t(lang, "done"), callback_data=f"gmail_done_{request_id}")],
            [InlineKeyboardButton(text=await t(lang, "back"), callback_data="back_to_categories")],
            [InlineKeyboardButton(text=await t(lang, "home"), callback_data="home")]
        ]

        title = await t(user_id, "random_gmail_title")
        desc = await t(user_id, "random_gmail_desc")
        final_text = f"<b>{title}</b>\n\n{suggestion_text}\n\n{desc}"

        await call.message.edit_text(final_text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))
        await state.set_state(States.random_gmail_done)

    else:
        text = await t(user_id, "send_file_prompt")
        if "Coin" in full_cat:
            coin_user = await get_coin_user()
            text += f"\n\n{await t(user_id, 'coin_user_prompt', coin_user=coin_user)}"

        kb = [
            [InlineKeyboardButton(text=await t(lang, "cancel"), callback_data="cancel_order")],
            [InlineKeyboardButton(text=await t(lang, "home"), callback_data="home")]
        ]

        await state.update_data(prev_msg_id=call.message.message_id)

        await call.message.edit_text(
            text,
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=kb)
        )
        await state.set_state(States.waiting_file)

    await call.answer()


@dp.callback_query(F.data == "ready_send")
async def ready_send(call: types.CallbackQuery, state: FSMContext):
    user_id = call.from_user.id
    lang = (await get_user(user_id))['language']

    text = await t(user_id, "send_file_prompt")

    kb = [
        [InlineKeyboardButton(text=await t(lang, "cancel"), callback_data="cancel_order")],
        [InlineKeyboardButton(text=await t(lang, "home"), callback_data="home")]
    ]

    await state.update_data(prev_msg_id=call.message.message_id)

    await call.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=kb)
    )
    await state.set_state(States.waiting_file)

    await call.answer()

@dp.callback_query(F.data.startswith("copyid_"))
async def copy_user_id(call: types.CallbackQuery):
    try:
        user_id = call.data.split("_")[1]
        await call.answer(text=user_id, show_alert=True, cache_time=60)
    except:
        await call.answer("Invalid User ID", show_alert=True)

@dp.callback_query(F.data.startswith("gmail_done_"))
async def gmail_done(call: types.CallbackQuery, state: FSMContext):
    user_id = call.from_user.id
    lang = (await get_user(user_id))['language']
    request_id = int(call.data.split("_")[-1])

    # ডাটাবেস থেকে সাজেস্টেড জিমেইল ও পাসওয়ার্ড নেওয়া
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.cursor() as cursor:
            await cursor.execute("""
                SELECT suggested_email, suggested_password 
                FROM pending_gmails 
                WHERE id = ? AND user_id = ?
            """, (request_id, user_id))
            row = await cursor.fetchone()
            if not row:
                await call.answer("Request not found!", show_alert=True)
                return
            email, password = row

    # পুরোনো অ্যাপ্রুভড জিমেইলগুলো (সর্বোচ্চ ৫টা)
    previous_done = ""
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.cursor() as cursor:
            await cursor.execute("""
                SELECT suggested_email, suggested_password, approved_at 
                FROM pending_gmails 
                WHERE user_id = ? AND status = 'approved' 
                ORDER BY approved_at DESC 
                LIMIT 5
            """, (user_id,))
            rows = await cursor.fetchall()
            if rows:
                previous_done = "\n\n📜 <b>পূর্বের অ্যাপ্রুভড জিমেইলসমূহ (সর্বশেষ ৫টি):</b>\n"
                for i, (prev_email, prev_pass, appr_time) in enumerate(rows, 1):
                    previous_done += f"{i}. <code>{prev_email}</code> | পাস: <code>{prev_pass}</code> | তারিখ: {appr_time}\n"

    # এডমিনের জন্য বাটন
    admin_kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Approve", callback_data=f"gmail_approve_{request_id}"),
            InlineKeyboardButton(text="❌ Reject", callback_data=f"gmail_reject_{request_id}")
        ],
        [InlineKeyboardButton(text="📋 Copy User ID", callback_data=f"copyid_{user_id}")]
    ])

    current_time = datetime.datetime.now().strftime("%d %b %Y, %I:%M %p")

    caption = (
        "🆕 <b>নতুন র‍্যান্ডম জিমেইল রিকোয়েস্ট</b>\n\n"
        f"👤 <b>নাম:</b> {call.from_user.full_name}\n"
        f"📛 <b>ইউজারনেইম:</b> @{call.from_user.username or 'None'}\n"
        f"🆔 <b>ইউজার আইডি:</b> <code>{user_id}</code>\n"
        f"🕐 <b>সাবমিট করা হয়েছে:</b> {current_time}\n\n"
        f"📧 <b>সাজেস্টেড ইমেইল:</b> <code>{email}</code>\n"
        f"🔑 <b>পাসওয়ার্ড:</b> <code>{password}</code>\n\n"
        f"🆔 <b>রিকোয়েস্ট আইডি:</b> <code>{request_id}</code>"
        f"{previous_done}"
    )

    for admin_id in ADMIN_IDS:
        try:
            await bot.send_message(
                chat_id=admin_id,
                text=caption,
                parse_mode="HTML",
                reply_markup=admin_kb
            )
        except:
            pass

    success_text = await t(user_id, "gmail_request_sent")
    await call.message.edit_text(success_text, reply_markup=await main_menu_kb(user_id, lang))
    await state.clear()
    await call.answer()

async def handle_gmail_admin(call: types.CallbackQuery, action: str):
    if call.from_user.id not in ADMIN_IDS:
        await call.answer("❌ You are not authorized!", show_alert=True)
        return

    try:
        request_id = int(call.data.split("_")[-1])
    except:
        await call.answer("Invalid data.", show_alert=True)
        return

    # ডাটাবেস থেকে ইউজার আইডি ও জিমেইল ডাটা নেওয়া
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.cursor() as cursor:
            await cursor.execute("""
                SELECT user_id FROM pending_gmails WHERE id = ?
            """, (request_id,))
            row = await cursor.fetchone()
            if not row:
                await call.answer("Request not found!", show_alert=True)
                return
            target_user_id = row[0]

            if action == "approve":
                await cursor.execute("""
                    UPDATE pending_gmails 
                    SET status = 'approved', approved_by = ?, approved_at = datetime('now')
                    WHERE id = ?
                """, (call.from_user.id, request_id))
            else:
                await cursor.execute("""
                    UPDATE pending_gmails 
                    SET status = 'rejected' WHERE id = ?
                """, (request_id,))
        await db.commit()

    status_emoji = "✅" if action == "approve" else "❌"
    status_text_key = "gmail_approved" if action == "approve" else "gmail_rejected"

    try:
        await bot.send_message(
            target_user_id,
            f"{status_emoji} {await t(target_user_id, status_text_key)}\n\n" +
            await t(target_user_id, "gmail_next_step"),
            parse_mode="HTML"
        )
    except:
        pass

    new_caption = (call.message.text or "") + f"\n\n{status_emoji} <b>{action.capitalize()}d by Admin</b>"
    try:
        await call.message.edit_text(new_caption, parse_mode="HTML")
    except TelegramBadRequest:
        pass

    await call.answer(f"Gmail request {action}d.")

@dp.callback_query(F.data.startswith("gmail_approve_"))
async def gmail_approve(call: types.CallbackQuery):
    await handle_gmail_admin(call, "approve")

@dp.callback_query(F.data.startswith("gmail_reject_"))
async def gmail_reject(call: types.CallbackQuery):
    await handle_gmail_admin(call, "reject")

# ফাইল রিসিভ + পরিমাণ জিজ্ঞাসা
@dp.message(States.waiting_file, F.document | F.photo)
async def receive_file(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    lang = (await get_user(user_id))['language']
    data = await state.get_data()
    full_cat = data.get("category", "Unknown")

    # রেট + কারেন্সি (বাংলা ছাড়া USD)
    rate_info = await get_rate(full_cat.split('_')[0], full_cat.split('_')[1])
    use_usd = lang != 'bn'
    rate = rate_info['usd'] if use_usd else rate_info['bdt']
    currency_symbol = "$" if use_usd else "৳"

    # অর্ডার আইডি + টাইম
    order_id = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
    current_time = datetime.datetime.now().strftime("%d %b %Y, %I:%M %p")

    file_id = message.document.file_id if message.document else message.photo[-1].file_id
    is_document = message.document is not None

    await state.update_data(
        temp_order_id=order_id,
        temp_file_id=file_id,
        temp_is_document=is_document,
        temp_category=full_cat,
        temp_rate=rate,
        temp_currency=currency_symbol,
        temp_message_id=message.message_id,
        submit_time=current_time
    )
    await state.set_state(AdminStates.user_quantity)

    # পুরোনো প্রম্পট মেসেজের বাটন রিমোভ
    prev_msg_id = data.get('prev_msg_id')
    if prev_msg_id:
        try:
            await bot.edit_message_reply_markup(chat_id=message.chat.id, message_id=prev_msg_id, reply_markup=None)
        except:
            pass

    quantity_prompt = (
        await t(user_id, "file_received") + "\n\n" +
        await t(user_id, "order_id_label") + f" <code>{order_id}</code>\n" +
        await t(user_id, "submitted_at") + f" {current_time}\n" +
        await t(user_id, "category_label") + f" {full_cat.replace('_', ' ')}\n" +
        await t(user_id, "rate_label") + f" {rate} {currency_symbol} " + await t(user_id, "per_data") + "\n\n" +
        await t(user_id, "quantity_question")
    )

    await message.answer(quantity_prompt, parse_mode="HTML")


# ইউজার পরিমাণ লিখলে → এডমিনের কাছে পাঠানো
# অর্ডার আইডি কপি বাটন

@dp.callback_query(F.data.startswith("copyorder_"))
async def copy_order_id(call: types.CallbackQuery):
    order_id = call.data.split("_")[1]
    user_id = call.from_user.id
    lang = (await get_user(user_id))['language']

    copy_text = (
        await t(user_id, "copy_order_success") + "\n\n"
        f"<b>Order ID:</b> <code>{order_id}</code>\n\n"
        "লং প্রেস করে 'Copy' করুন।"
    )

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=await t(user_id, "back"), callback_data="main_menu")]
    ])

    # ইউজারকে মেসেজ পাঠাও
    await call.message.answer(copy_text, parse_mode="HTML", reply_markup=kb)

    # অ্যালার্ট দেখাও
    await call.answer("Order ID ready to copy!", show_alert=False)

# ইউজার পরিমাণ লিখলে → এডমিনের কাছে পাঠানো (উন্নত ভার্সন)
@dp.message(AdminStates.user_quantity)
async def user_quantity_received(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    lang = (await get_user(user_id))['language']
    use_usd = lang != 'bn'  # বাংলা ছাড়া সবাই USD দেখবে
    currency = '$' if use_usd else '৳'

    try:
        user_count = int(message.text.strip())
        if user_count <= 0:
            raise ValueError
    except ValueError:
        await message.answer(await t(user_id, "invalid_quantity"), parse_mode="HTML")
        return

    data = await state.get_data()
    order_id = data['temp_order_id']
    file_id = data['temp_file_id']
    is_document = data['temp_is_document']
    full_cat = data['temp_category']
    rate = data['temp_rate']  # ইতিমধ্যে USD/BDT অনুসারে সেট করা আছে receive_file-এ
    auto_count = data.get('temp_auto_count', 0)  # যদি অটো কাউন্ট থাকে
    submit_time = data['submit_time']

    user_total = rate * user_count

    # এডমিনের কাছে পাঠানো — শক্তিশালী বাটন
    admin_kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Approve", callback_data=f"approve_{order_id}"),
            InlineKeyboardButton(text="❌ Reject", callback_data=f"reject_{order_id}")
        ],
        [
            InlineKeyboardButton(text="💸 Release Payment", callback_data=f"release_{order_id}"),
            InlineKeyboardButton(text="📋 Copy User ID", callback_data=f"copyid_{user_id}")
        ],
        [InlineKeyboardButton(text="🤖 Auto Count", callback_data=f"autocount_{order_id}_{auto_count}")]
    ])

    current_time = datetime.datetime.now().strftime("%d %b %Y, %I:%M %p")

    caption = (
        await t(user_id, "new_file_received") + "\n\n" +
        await t(user_id, "order_id_label") + f" <code>{order_id}</code>\n" +
        await t(user_id, "submitted_at") + f" {current_time}\n" +
        await t(user_id, "category_label") + f" {full_cat.replace('_', ' ')}\n" +
        await t(user_id, "rate_label") + f" {rate}{currency} " + await t(user_id, "per_data") + "\n" +
        await t(user_id, "auto_count_label") + f" <b>{auto_count}</b>\n" +
        await t(user_id, "user_claimed") + f" <b>{user_count}</b>\n" +
        await t(user_id, "user_total") + f" <b>{user_total}{currency}</b>\n\n" +
        await t(user_id, "name_label") + f" {message.from_user.full_name}\n" +
        await t(user_id, "username_label") + f" @{message.from_user.username or 'None'}\n" +
        await t(user_id, "user_id_label") + f" <code>{user_id}</code>"
    )

    if is_document:
        sent_msg = await bot.send_document(ADMIN_IDS[0], file_id, caption=caption, parse_mode="HTML", reply_markup=admin_kb)
    else:
        sent_msg = await bot.send_photo(ADMIN_IDS[0], file_id, caption=caption, parse_mode="HTML", reply_markup=admin_kb)

    # ডাটাবেসে সেভ — লক-ফ্রি + অটো কাউন্ট সহ
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("""
            INSERT INTO files
            (user_id, category, sub_category, status, rate, message_id, order_id, username, 
             user_claimed_count, data_count, created_at)
            VALUES (?, ?, ?, 'pending', ?, ?, ?, ?, ?, ?, DATETIME('now'))
        """, (
            user_id,
            full_cat.split('_')[0],
            full_cat.split('_')[1],
            rate,
            sent_msg.message_id,
            order_id,
            message.from_user.username or "",
            user_count,   # user_claimed_count
            auto_count    # data_count (অটো কাউন্ট বা পরে এডমিন সেট করবে)
        ))
        await db.execute("UPDATE users SET pending = pending + 1 WHERE user_id = ?", (user_id,))
        await db.commit()

    # ইউজারকে সাকসেস মেসেজ
    success_msg = (
        await t(user_id, "file_submitted_success") + "\n\n" +
        await t(user_id, "order_id_label") + f" <code>{order_id}</code>\n" +
        await t(user_id, "submitted_at") + f" {current_time}\n" +
        await t(user_id, "auto_count_label") + f" {auto_count}\n" +
        await t(user_id, "user_claimed") + f" <b>{user_count}</b>\n" +
        await t(user_id, "user_total") + f" <b>{user_total}{currency}</b>\n\n" +
        await t(user_id, "track_instruction")
    )

    copy_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=await t(user_id, "copy_order_id"), callback_data=f"copyorder_{order_id}")],
        [InlineKeyboardButton(text=await t(user_id, "home"), callback_data="main_menu")]
    ])

    await message.answer(success_msg, parse_mode="HTML", reply_markup=copy_kb)
    await state.clear()


# ================ Approve হ্যান্ডলার (এডমিন ওনলি) ================
@dp.callback_query(F.data.startswith("approve_"))
async def approve_file(call: types.CallbackQuery):
    if call.from_user.id not in ADMIN_IDS:
        await call.answer("❌ Unauthorized!", show_alert=True)
        return

    order_id = call.data.split("_")[1]

    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.cursor() as cursor:
            await cursor.execute("""
                SELECT user_id, rate, user_claimed_count, data_count 
                FROM files
                WHERE order_id = ?
            """, (order_id,))
            row = await cursor.fetchone()
            if not row:
                await call.answer("⚠️ File not found.", show_alert=True)
                return

            user_id = row['user_id']
            rate = row['rate']
            final_count = row['data_count'] or row['user_claimed_count'] or 0

            # অ্যাপ্রুভ করলে ব্যালেন্সে কোনো টাকা যোগ হবে না
            # শুধু স্ট্যাটাস চেঞ্জ + pending কমাবে + reported বাড়াবে (যদি চাও)
            await cursor.execute("UPDATE files SET status = 'approved' WHERE order_id = ?", (order_id,))
            await cursor.execute("""
                UPDATE users
                SET pending = pending - 1
                WHERE user_id = ?
            """, (user_id,))
        await db.commit()

    current_time = datetime.datetime.now().strftime("%d %b %Y, %I:%M %p")
    lang = (await get_user(user_id))['language']
    currency = '$' if lang != 'bn' else '৳'

    # ইউজারকে নোটিফিকেশন (টাকা যোগ হয়নি বলে উল্লেখ করা)
    notify_msg = (
        await t(user_id, "approve_notification") + "\n\n" +
        await t(user_id, "submitted_at") + f" {current_time}\n" +
        await t(user_id, "order_id_label") + f" <code>{order_id}</code>\n" +
        await t(user_id, "approved_success") + "\n\n" +
        await t(user_id, "payment_pending")  # "পেমেন্ট অ্যাডমিন রিলিজ করলে ব্যালেন্সে যোগ হবে"
    )

    copy_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=await t(user_id, "copy_order_id"), callback_data=f"copy_order_{order_id}")]
    ])

    try:
        await bot.send_message(user_id, notify_msg, parse_mode="HTML", reply_markup=copy_kb)
    except:
        pass

    # এডমিন মেসেজ আপডেট + বাটন রিমোভ
    new_caption = (call.message.caption or call.message.text) + f"\n\n✅ Approved by Admin\n(পেমেন্ট রিলিজ করতে 'Release Payment' বাটন চাপুন)"

    try:
        await call.message.edit_caption(caption=new_caption, parse_mode="HTML", reply_markup=None)
    except:
        await call.message.edit_text(new_caption, parse_mode="HTML", reply_markup=None)

    await call.answer("Approved ✅")

# ================ Withdraw Approve (এডমিন ওনলি) ================


# ================ Reject হ্যান্ডলার (এডমিন ওনলি + উন্নত) ================
@dp.callback_query(F.data.startswith("reject_"))
async def reject_file(call: types.CallbackQuery, state: FSMContext):
    if call.from_user.id not in ADMIN_IDS:
        await call.answer("Unauthorized!", show_alert=True)
        return

    try:
        order_id = call.data.split("_")[1]

        async with aiosqlite.connect(DB_NAME) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute("""
                SELECT user_id, rate, user_claimed_count, data_count, category, sub_category 
                FROM files WHERE order_id = ?
            """, (order_id,)) as cursor:
                row = await cursor.fetchone()
                if not row:
                    await call.answer("File not found or already processed.", show_alert=True)
                    return

        user_id = row['user_id']
        rate = row['rate']
        final_count = row['data_count'] or row['user_claimed_count']
        total_amount = rate * final_count
        full_cat = f"{row['category']}_{row['sub_category']}".replace(' ', '_')

        # স্টেটে সেভ
        await state.update_data(
            reject_order_id=order_id,
            reject_user_id=user_id,
            reject_amount=total_amount,
            reject_category=full_cat.replace('_', ' '),
            reject_message_id=call.message.message_id,
            reject_chat_id=call.message.chat.id
        )
        await state.set_state(States.reject_reason)

        # এডমিনকে কারণ চাওয়া
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=await t(0, "cancel"), callback_data="cancel_reject")]
        ])

        new_caption = (call.message.caption or call.message.text) + "\n\n❌ <b>Rejecting... Please enter reason below:</b>"
        await call.message.edit_caption(caption=new_caption, parse_mode="HTML", reply_markup=kb)
        await call.answer("Enter reject reason.")

    except Exception as e:
        await call.answer("Error occurred.", show_alert=True)
        print(f"Reject init error: {e}")


@dp.message(States.reject_reason)
async def process_reject_reason(message: types.Message, state: FSMContext):
    if message.from_user.id not in ADMIN_IDS:
        await state.clear()
        return

    reason = message.text.strip()
    if not reason:
        await message.answer(await t(message.from_user.id, "reason_required"))
        return

    data = await state.get_data()
    order_id = data.get('reject_order_id')
    user_id = data.get('reject_user_id')
    total_amount = data.get('reject_amount', 0)
    category = data.get('reject_category', 'Unknown')
    msg_id = data.get('reject_message_id')
    chat_id = data.get('reject_chat_id')

    if not order_id or not user_id:
        await message.answer("Error: Data missing. Try again.")
        await state.clear()
        return

    # ডাটাবেস আপডেট
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("UPDATE files SET status = 'rejected' WHERE order_id = ?", (order_id,))
        await db.execute("UPDATE users SET pending = pending - 1, rejected = rejected + 1 WHERE user_id = ?", (user_id,))
        await db.commit()

    # ইউজারকে নোটিফিকেশন (ভাষা + কারেন্সি অনুযায়ী)
    lang = (await get_user(user_id))['language']
    currency = '$' if lang != 'bn' else '৳'
    current_time = datetime.datetime.now().strftime("%d %b %Y, %I:%M %p")

    reject_msg = (
        await t(user_id, "file_rejected") + "\n\n" +
        await t(user_id, "order_id_label") + f" <code>{order_id}</code>\n" +
        await t(user_id, "submitted_at") + f" {current_time}\n" +
        await t(user_id, "category_label") + f" {category}\n" +
        await t(user_id, "user_total") + f" <b>{total_amount}{currency}</b>\n" +
        await t(user_id, "reason_label") + f" <i>{reason}</i>\n\n" +
        await t(user_id, "try_again_prompt")
    )

    copy_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=await t(user_id, "copy_order_id"), callback_data=f"copyorder_{order_id}")]
    ])

    try:
        await bot.send_message(user_id, reject_msg, parse_mode="HTML", reply_markup=copy_kb)
    except:
        pass

    # এডমিনকে কনফার্ম
    await message.answer(
        await t(message.from_user.id, "reject_success") + f"\n🆔 <code>{order_id}</code>\n📅 {current_time}\n📛 {reason}",
        parse_mode="HTML"
    )

    # পুরোনো মেসেজের বাটন রিমোভ
    try:
        await bot.edit_message_reply_markup(chat_id=chat_id, message_id=msg_id, reply_markup=None)
        await bot.edit_message_caption(
            chat_id=chat_id, message_id=msg_id,
            caption=(message.caption or message.text) + f"\n\nRejected by Admin\nReason: {reason}",
            parse_mode="HTML"
        )
    except:
        pass

    await state.clear()


@dp.callback_query(F.data == "cancel_reject")
async def cancel_reject(call: types.CallbackQuery, state: FSMContext):
    if call.from_user.id not in ADMIN_IDS:
        return

    await state.clear()
    try:
        original = (call.message.caption or call.message.text).split("\n\n❌ <b>Rejecting...")[0]
        await call.message.edit_caption(caption=original + "\n\nCancel reject", parse_mode="HTML")
    except:
        pass
    await call.answer("Reject cancelled.")


# ================ Withdraw ফ্লো (উন্নত + USD সাপোর্ট) ================
# মোবাইল নাম্বার বা Binance ID ইনপুট

@dp.message(StateFilter(States.withdraw_mobile_number, States.withdraw_amount))
async def withdraw_input_received(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    lang = (await get_user(user_id))['language']
    data = await state.get_data()
    method = data.get('withdraw_method')
    available = data.get('available_amount', 0.0)

    current_state = await state.get_state()

    # ব্যাক বাটন (ফাংশন থেকে নেওয়া যায়, যদি আগে থেকে ডিফাইন থাকে)
    back_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=await t(user_id, "back"), callback_data="main_menu")]
    ])

    input_text = message.text.strip()

    if current_state == States.withdraw_mobile_number.state:
        # মোবাইল/বিন্যান্স ID ভ্যালিডেশন
        if method == "binance":
            # Binance ID: ইমেইল বা UID
            if "@" not in input_text and not input_text.isdigit():
                await message.answer(await t(user_id, "invalid_binance_id"), reply_markup=back_kb)
                return
            await state.update_data(binance_id=input_text)
            field_name = "Binance ID"
        else:
            # বাংলাদেশী মোবাইল: 01 দিয়ে শুরু + ১১ ডিজিট
            if not (input_text.startswith("01") and len(input_text) == 11 and input_text.isdigit()):
                await message.answer(await t(user_id, "invalid_mobile"), reply_markup=back_kb)
                return
            await state.update_data(mobile_number=input_text)
            field_name = "Mobile Number"

        currency = "$" if method == "binance" else "৳"
        text = (
            f"<b>{field_name}:</b> <code>{input_text}</code>\n\n"
            f"💰 <b>Available for Withdraw:</b> {available:.2f}{currency}\n\n"
            + await t(user_id, "enter_amount")
        )

        await message.answer(text, parse_mode="HTML", reply_markup=back_kb)
        await state.set_state(States.withdraw_amount)
        await state.update_data(input_confirmed=True)  # পরের স্টেপে অ্যামাউন্ট নেওয়ার জন্য ফ্ল্যাগ
        return

    # যদি withdraw_amount স্টেট হয় (দ্বিতীয় ইনপুট)
    elif current_state == States.withdraw_amount.state:
        try:
            amount = float(message.text.replace(",", "").strip())
            if amount <= 0:
                raise ValueError
        except ValueError:
            await message.answer(await t(user_id, "invalid_amount"), reply_markup=back_kb)
            return

        # এখানে পরের লজিক (কনফার্মেশন, সেভ ইত্যাদি) যোগ করো
        # উদাহরণ:
        currency = "$" if method == "binance" else "৳"
        confirm_text = (
            await t(user_id, "confirm_withdraw") + "\n\n"
            f"📱 <b>Method:</b> {method.capitalize()}\n"
            f"💳 <b>Amount:</b> {amount:.2f}{currency}\n"
        )

        kb = [
            [InlineKeyboardButton(text="✅ Confirm", callback_data=f"confirm_withdraw_{amount:.2f}")],
            [InlineKeyboardButton(text=await t(user_id, "cancel"), callback_data="cancel_withdraw")]
        ]

        await message.answer(confirm_text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))
        await state.update_data(requested_amount=amount)
        # পরের স্টেপে যাও (যদি দরকার হয়)
        return

    # যদি কোনো অপ্রত্যাশিত স্টেট হয়
    await message.answer("কিছু ভুল হয়েছে। আবার শুরু করুন।", reply_markup=back_kb)


# মোবাইল নাম্বার বা Binance ID ইনপুট
@dp.callback_query(F.data == "cancel_order", StateFilter(States.waiting_file))
async def cancel_file_upload(call: types.CallbackQuery, state: FSMContext):
    user_id = call.from_user.id
    lang = (await get_user(user_id))['language']

    await state.clear()  # স্টেট ক্লিয়ার
    await call.message.edit_text(await t(user_id, "order_cancelled"), reply_markup=await main_menu_kb(user_id, lang))
    await call.answer()

@dp.callback_query(F.data == "withdraw_history")
async def withdraw_history(call: types.CallbackQuery):
    user_id = call.from_user.id
    user = await get_user(user_id)
    if not user:
        await call.answer(await t(user_id, "user_not_found"), show_alert=True)
        return

    lang = user['language']
    use_usd = lang != 'bn'
    currency = '$' if use_usd else '৳'

    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row

        # সামারি (pending + approved)
        async with db.execute("""
            SELECT 
                COUNT(CASE WHEN status = 'pending' THEN 1 END) as pending_count,
                COALESCE(SUM(CASE WHEN status = 'pending' THEN amount_bdt ELSE 0 END), 0) as pending_total,
                COALESCE(SUM(CASE WHEN status = 'approved' THEN amount_bdt ELSE 0 END), 0) as approved_total
            FROM withdraw_requests 
            WHERE user_id = ?
        """, (user_id,)) as cursor:
            summary = await cursor.fetchone()

        # হিস্ট্রি (শেষ ১০-১৫টা)
        async with db.execute("""
            SELECT 
                order_id,
                status,
                amount_bdt,
                amount_usd,
                requested_at,
                method
            FROM withdraw_requests
            WHERE user_id = ?
            ORDER BY requested_at DESC
            LIMIT 15
        """, (user_id,)) as cursor:
            history_rows = await cursor.fetchall()

    # টেক্সট তৈরি
    text = await t(user_id, "withdraw_history_title", default="📤 উইথড্র হিস্ট্রি") + "\n\n"

    text += "<b>সারাংশ</b>\n"
    text += f"Pending: {summary['pending_count']} ({summary['pending_total']:.2f}{currency})\n"
    text += f"Approved/Paid: {summary['approved_total']:.2f}{currency}\n\n"

    text += "<b>হিস্ট্রি (সাম্প্রতিক)</b>\n"
    if not history_rows:
        text += await t(user_id, "no_withdraws", default="কোনো উইথড্র রেকর্ড পাওয়া যায়নি।") + "\n"
    else:
        for row in history_rows:
            # amount লজিক তোমার স্টাইল অনুযায়ী
            amount = row['amount_usd'] if use_usd and row['amount_usd'] is not None else row['amount_bdt']
            amount_str = f"{float(amount or 0):.2f}{currency}"

            date_str = (row['requested_at'] or "—")[:19].replace("T", " ")
            status_key = f"status_{row['status']}"
            status_text = await t(user_id, status_key, default=row['status'].capitalize())
            method = row['method'] or "—"

            text += f"🆔 <code>{row['order_id']}</code>\n"
            text += f"📅 {date_str}\n"
            text += f"💰 {amount_str}\n"
            text += f"🔄 {status_text}\n"
            text += f"Method: {method}\n"
            text += "──────────────────────\n"

    # বাটন (তোমার স্টাইলের সাথে মিলিয়ে)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=await t(user_id, "Balance"), callback_data="balance_menu")],
        [InlineKeyboardButton(text=await t(user_id, "Earn More"), callback_data="send_files")],
        [InlineKeyboardButton(text=await t(user_id, "Home"), callback_data="main_menu")]
    ])

    try:
        await call.message.edit_text(
            text,
            parse_mode="HTML",
            reply_markup=kb,
            disable_web_page_preview=True
        )
    except TelegramBadRequest:
        # যদি একই টেক্সট হয় তাহলে নতুন মেসেজ
        await call.message.answer(
            text,
            parse_mode="HTML",
            reply_markup=kb,
            disable_web_page_preview=True
        )

    await call.answer()


@dp.callback_query(F.data == "home", StateFilter(States.waiting_file))
async def home_from_waiting(call: types.CallbackQuery, state: FSMContext):
    user_id = call.from_user.id
    lang = (await get_user(user_id))['language']

    await state.clear()
    await call.message.edit_text(await t(user_id, "welcome_back"), reply_markup=await main_menu_kb(user_id, lang))
    await call.answer()


@dp.message(StateFilter(States.withdraw_mobile_number))
async def withdraw_number_received(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    lang = (await get_user(user_id))['language']
    input_text = message.text.strip()

    data = await state.get_data()
    method = data.get('withdraw_method')
    available = data.get('available_amount', 0.0)
    currency = data.get('currency', '৳')
    min_amount = data.get('min_amount', 50)

    # ভ্যালিডেশন
    if method == "binance":
        if "@" not in input_text and not input_text.isdigit():
            await message.answer(await t(user_id, "invalid_binance_id"))
            return
        await state.update_data(binance_id=input_text)
        field_name = "Binance ID"
    else:
        if not (input_text.startswith("01") and len(input_text) == 11 and input_text.isdigit()):
            await message.answer(await t(user_id, "invalid_mobile"))
            return
        await state.update_data(mobile_number=input_text)
        field_name = "Mobile Number"

    # গাইডেন্স ছাড়াই সরাসরি অ্যামাউন্ট চাও
    text = (
        f"<b>{field_name}:</b> <code>{input_text}</code>\n\n"
        f"💰 <b>উপলব্ধ ব্যালেন্স:</b> {available:.2f}{currency}\n"
        f"📉 <b>মিনিমাম উইথড্র:</b> {min_amount:.2f}{currency}\n\n"
        "এখন আপনার উইথড্র অ্যামাউন্ট লিখুন:"
    )

    await message.answer(text, parse_mode="HTML")
    await state.set_state(States.withdraw_amount)



@dp.callback_query(F.data.startswith("confirm_withdraw_"))
async def confirm_withdraw(call: types.CallbackQuery, state: FSMContext):
    user_id = call.from_user.id
    lang = (await get_user(user_id))['language']

    # amount নেওয়া
    amount_str = call.data.split("_")[-1]
    try:
        amount = float(amount_str)
    except ValueError:
        await call.answer("Invalid amount!", show_alert=True)
        return

    data = await state.get_data()
    method = data.get('withdraw_method', 'Unknown')
    number = data.get('mobile_number') or data.get('binance_id') or 'N/A'
    currency = "$" if method == "binance" else "৳"

    order_id = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
    current_time = datetime.datetime.now().strftime("%d %b %Y, %I:%M %p")

    try:
        async with aiosqlite.connect(DB_NAME) as db:
            await db.execute("""
                INSERT INTO withdraw_requests
                (user_id, amount_bdt, amount_usd, currency, method, number, order_id, status, requested_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?)
            """, (
                user_id,
                amount if currency == '৳' else 0,
                amount if currency == '$' else 0,
                currency,
                method,
                number,
                order_id,
                current_time
            ))
            await db.execute("UPDATE users SET pending_withdraw = pending_withdraw + ? WHERE user_id = ?", (amount, user_id))
            await db.commit()
    except Exception as e:
        print(f"Database error in withdraw: {e}")
        await call.answer("কিছু ভুল হয়েছে! পরে আবার চেষ্টা করুন।", show_alert=True)
        return

    # ইউজারকে সাকসেস মেসেজ
    success_msg = (
        await t(user_id, "withdraw_success") + "\n\n" +
        await t(user_id, "order_id_label") + f" <code>{order_id}</code>\n" +
        await t(user_id, "submitted_at") + f" {current_time}\n" +
        await t(user_id, "amount_label") + f" <b>{amount:.2f}{currency}</b>\n" +
        await t(user_id, "method_label") + f" <b>{method.upper()}</b>\n" +
        (await t(user_id, "number_label") + f" <code>{number}</code>\n" if number != 'N/A' else "") +
        await t(user_id, "track_instruction")
    )

    copy_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=await t(user_id, "copy_order_id"), callback_data=f"copyorder_{order_id}")]
    ])

    await call.message.edit_text(success_msg, parse_mode="HTML", reply_markup=copy_kb)
    await state.clear()
    await call.answer("Withdraw request sent!")

    # এডমিন নোটিফিকেশন (এখন নিরাপদে পাঠানো হচ্ছে)
    admin_text = (
        "🆕 নতুন উইথড্র রিকোয়েস্ট!\n\n" +
        f"Order ID: <code>{order_id}</code>\n" +
        f"User ID: <code>{user_id}</code>\n" +
        f"Username: @{call.from_user.username or 'None'}\n" +
        f"Method: {method.upper()}\n" +
        f"Amount: {amount:.2f}{currency}\n" +
        f"Number/ID: <code>{number}</code>\n" +
        f"Time: {current_time}"
    )

    kb_rows.append([
        InlineKeyboardButton(text="Approve", callback_data=f"admin_approvewd_{row['order_id']}"),
        InlineKeyboardButton(text="Reject", callback_data=f"admin_rejectwd_{row['order_id']}")
    ])
    kb_rows.append([InlineKeyboardButton(text="View Profile", callback_data=f"profile_{row['user_id']}")])

    try:
        await bot.send_message(ADMIN_IDS[0], admin_text, parse_mode="HTML", reply_markup=admin_kb)
    except Exception as e:
        print(f"Admin notification failed: {e}")
        # চুপ থাকো বা লগ করো


# ================ এডমিন কমান্ডস (ইনলাইন + কমান্ড দুটোই সাপোর্ট) ================

# /approve কমান্ড — এডমিন ওনলি
@dp.message(Command("approve"), F.from_user.id.in_(ADMIN_IDS))
async def cmd_approve(message: types.Message):
    try:
        order_id = message.text.split(maxsplit=1)[1].upper().strip()
    except IndexError:
        await message.answer(await t(message.from_user.id, "approve_usage"))
        return

    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT user_id, rate, user_claimed_count, data_count, category, sub_category 
            FROM files WHERE order_id = ?
        """, (order_id,)) as cursor:
            row = await cursor.fetchone()
            if not row:
                await message.answer(await t(message.from_user.id, "order_not_found", order_id=order_id))
                return

        user_id = row['user_id']
        rate = row['rate']
        final_count = row['data_count'] or row['user_claimed_count']
        amount = rate * final_count

        await db.execute("UPDATE files SET status = 'reported' WHERE order_id = ?", (order_id,))
        await db.execute("""
            UPDATE users 
            SET pending = pending - 1, reported = reported + 1, earnings_bdt = earnings_bdt + ?
            WHERE user_id = ?
        """, (amount, user_id))
        await db.commit()

    lang = (await get_user(user_id))['language']
    currency = '$' if lang != 'bn' else '৳'
    current_time = datetime.datetime.now().strftime("%d %b %Y, %I:%M %p")

    notify_msg = (
        await t(user_id, "approve_notification") + "\n\n" +
        await t(user_id, "submitted_at") + f" {current_time}\n" +
        await t(user_id, "order_id_label") + f" <code>{order_id}</code>\n" +
        await t(user_id, "approved_amount") + f" <b>{amount}{currency}</b>\n" +
        await t(user_id, "payment_soon")
    )

    copy_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=await t(user_id, "copy_order_id"), callback_data=f"copyorder_{order_id}")]
    ])

    try:
        await bot.send_message(user_id, notify_msg, parse_mode="HTML", reply_markup=copy_kb)
    except:
        pass

    await message.answer(await t(message.from_user.id, "approve_success_admin", order_id=order_id, amount=amount, currency=currency))


# /reject কমান্ড — এডমিন ওনলি
@dp.message(Command("reject"), F.from_user.id.in_(ADMIN_IDS))
async def cmd_reject(message: types.Message, state: FSMContext):
    try:
        parts = message.text.split(maxsplit=2)
        order_id = parts[1].upper().strip()
        reason = parts[2] if len(parts) > 2 else None
    except IndexError:
        await message.answer(await t(message.from_user.id, "reject_usage"))
        return

    if not reason:
        # কারণ না দিলে স্টেটে নিয়ে যাও
        await state.update_data(reject_order_id=order_id, reject_cmd=True)
        await state.set_state(States.reject_reason)
        await message.answer(await t(message.from_user.id, "enter_reject_reason", order_id=order_id))
        return

    # কারণ সহ সরাসরি রিজেক্ট
    await process_reject(order_id, message.from_user.id, reason, state)


# /release কমান্ড — এডমিন ওনলি



@dp.message(Command("release"), F.from_user.id.in_(ADMIN_IDS))
async def cmd_release(message: types.Message):
    try:
        args = message.text.split()
        if len(args) != 3:
            raise ValueError
        order_id = args[1].upper()
        quantity = int(args[2])
        if quantity <= 0:
            raise ValueError
    except:
        await message.answer(await t(message.from_user.id, "release_usage"))
        return

    USD_RATE = 124  # গ্লোবাল রেট

    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.cursor() as cursor:
            await cursor.execute("""
                SELECT user_id, rate, data_count, status
                FROM files
                WHERE order_id = ?
            """, (order_id,))
            row = await cursor.fetchone()
            if not row:
                await message.answer(await t(message.from_user.id, "order_not_found"))
                return

            if row['status'] not in ['approved', 'reported']:
                await message.answer(await t(message.from_user.id, "release_not_available"))
                return

            user_id = row['user_id']
            rate = row['rate']  # rate যা-ই হোক (BDT বা USD)

            # ধরে নেওয়া হচ্ছে rate BDT-তে সেভ (যদি USD-তে সেভ হয় তাহলে আলাদা চেক করো)
            amount_bdt = rate * quantity
            amount_usd = round(amount_bdt / USD_RATE, 4)

            # যদি rate USD-তে সেভ হয় (ছোট নাম্বার যেমন 0.0403), তাহলে rate_usd = rate
            # এটা চেক করার জন্য rate < 1 হলে USD ধরে নেওয়া যায়
            if rate < 1:  # যেমন 0.0403
                amount_usd = rate * quantity
                amount_bdt = round(amount_usd * USD_RATE, 2)

            # দুই ফিল্ডই আপডেট
            await cursor.execute("""
                UPDATE users
                SET earnings_bdt = earnings_bdt + ?,
                    earnings_usd = earnings_usd + ?,
                    reported = reported - 1,
                    approved = approved + 1
                WHERE user_id = ?
            """, (amount_bdt, amount_usd, user_id))

            await cursor.execute("UPDATE files SET status = 'released', data_count = ? WHERE order_id = ?", (quantity, order_id))
        await db.commit()

    # ইউজারকে নোটিফাই
    user = await get_user(user_id)
    lang = user['language']
    currency = '$' if lang != 'bn' else '৳'
    amount_display = amount_usd if lang != 'bn' else amount_bdt
    current_time = datetime.datetime.now().strftime("%d %b %Y, %I:%M %p")

    notify_msg = (
        await t(user_id, "payment_released") + "\n\n" +
        await t(user_id, "order_id_label") + f" <code>{order_id}</code>\n" +
        await t(user_id, "released_quantity") + f" <b>{quantity}</b>\n" +
        await t(user_id, "approved_amount") + f" <b>{amount_display:.4f}{currency}</b>\n" +
        await t(user_id, "released_at") + f" {current_time}\n\n" +
        await t(user_id, "track_instruction")
    )

    copy_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=await t(user_id, "copy_order_id"), callback_data=f"copy_order_{order_id}")]
    ])

    try:
        await bot.send_message(user_id, notify_msg, parse_mode="HTML", reply_markup=copy_kb)
    except:
        pass

    await message.answer(
        f"✅ রিলিজ সফল!\n"
        f"অর্ডার: <code>{order_id}</code>\n"
        f"ক্যান্টিটি: {quantity}\n"
        f"যোগ হয়েছে: <b>{amount_display:.4f}{currency}</b>\n"
        f"সময়: {current_time}",
        parse_mode="HTML"
    )
# ================ উইথড্র এপ্রুভ + স্ক্রিনশট ================


@dp.callback_query(F.data.startswith("admin_approvewd_"))
async def withdraw_approve(call: types.CallbackQuery, state: FSMContext):
    if call.from_user.id not in ADMIN_IDS:
        await call.answer("Unauthorized!", show_alert=True)
        return

    # callback_data থেকে order_id নেওয়া — user_id আর লাগবে না
    # admin_approvewd_ORDERID → ORDERID
    try:
        order_id = call.data.split("_", 2)[2]  # শুধু শেষ অংশ নেওয়া
    except IndexError:
        await call.answer("Invalid callback data.", show_alert=True)
        return

    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.cursor() as cursor:
            # শুধু order_id দিয়ে খোঁজো
            await cursor.execute("""
                SELECT user_id, amount_bdt, amount_usd, currency, status
                FROM withdraw_requests
                WHERE order_id = ?
            """, (order_id,))
            row = await cursor.fetchone()

            if not row:
                await call.answer("Withdraw request not found or already processed.", show_alert=True)
                return

            if row['status'] != 'pending':
                await call.answer("Already processed!", show_alert=True)
                return

            user_id = row['user_id']
            amount_bdt = row['amount_bdt'] or 0
            amount_usd = row['amount_usd'] or 0
            currency = row['currency']

            if not row or row['status'] != 'pending':
                await call.answer("Request not found or already processed.", show_alert=True)
                return

        # এখানে pending কমানো
                await cursor.execute("UPDATE users SET pending_withdraw = pending_withdraw - ? WHERE user_id = ?", (amount, user_id))

            # ব্যালেন্স থেকে কাটা (যদি চাও না কাটতে, এই লাইন মুছে ফেলো)
            if currency == '$':
                await cursor.execute("UPDATE users SET earnings_usd = earnings_usd - ? WHERE user_id = ?", (amount_usd, user_id))
            else:
                await cursor.execute("UPDATE users SET earnings_bdt = earnings_bdt - ? WHERE user_id = ?", (amount_bdt, user_id))

            # স্ট্যাটাস চেঞ্জ
            await cursor.execute("UPDATE withdraw_requests SET status = 'approved' WHERE order_id = ?", (order_id,))
        await db.commit()

    # ইউজারকে নোটিফাই
    amount = amount_usd if currency == '$' else amount_bdt
    notify_msg = (
        "✅ আপনার উইথড্র রিকোয়েস্ট অ্যাপ্রুভ হয়েছে!\n" +
        f"Order ID: <code>{order_id}</code>\n" +
        f"Amount: {amount:.2f}{currency}\n" +
        "পেমেন্ট শীঘ্রই পাঠানো হবে।"
    )
    try:
        await bot.send_message(user_id, notify_msg, parse_mode="HTML")
    except Exception as e:
        print(f"User notification failed: {e}")

    # অ্যাডমিন মেসেজ আপডেট + স্ক্রিনশট চাওয়া
    new_text = call.message.text + "\n\n✅ Approved\nপেমেন্ট স্ক্রিনশট পাঠান (ফটো/ডকুমেন্ট):"
    await call.message.edit_text(new_text, parse_mode="HTML")

    # স্টেটে ডাটা সেভ করো
    await state.update_data(
        wd_user_id=user_id,
        wd_order_id=order_id,
        wd_amount=amount,
        wd_currency=currency
    )
    await state.set_state(AdminStates.waiting_payment_screenshot)

    await call.answer("Approved! Send payment screenshot.")

@dp.message(AdminStates.waiting_payment_screenshot, F.photo | F.document)
async def receive_payment_screenshot(message: types.Message, state: FSMContext):
    if message.from_user.id not in ADMIN_IDS:
        return

    data = await state.get_data()
    user_id = data.get('wd_user_id')
    order_id = data.get('wd_order_id')
    amount = data.get('wd_amount')
    currency = data.get('wd_currency', '৳')

    if not user_id or not order_id:
        await message.answer("No pending withdraw.")
        await state.clear()
        return

    caption = (
        await t(user_id, "withdraw_completed") + "\n\n" +
        await t(user_id, "order_id_label") + f" <code>{order_id}</code>\n" +
        await t(user_id, "amount_label") + f" <b>{amount:.2f}{currency}</b>\n" +
        "পেমেন্ট পাঠানো হয়েছে। ধন্যবাদ!"
    )

    if message.photo:
        await bot.send_photo(user_id, message.photo[-1].file_id, caption=caption, parse_mode="HTML")
    elif message.document:
        await bot.send_document(user_id, message.document.file_id, caption=caption, parse_mode="HTML")

    await message.answer(f"Screenshot sent to user (Order: {order_id})")
    await state.clear()

# ================ প্রোফাইল ভিউ (এডমিন) ================
@dp.callback_query(F.data.startswith("admin_viewuser_"))
async def admin_view_profile(call: types.CallbackQuery):
    if call.from_user.id not in ADMIN_IDS:
        await call.answer("Unauthorized!", show_alert=True)
        return

    try:
        target_user_id = int(call.data.split("_")[2])
        user = await get_user(target_user_id)
        if not user:
            await call.answer("User not found.")
            return

        lang = user['language']
        earnings_display = user['earnings_usd'] if lang != 'bn' and user['earnings_usd'] > 0 else user['earnings_bdt']
        currency = '$' if lang != 'bn' and user['earnings_usd'] > 0 else '৳'

        profile_text = (
            await t(call.from_user.id, "admin_profile_title") + "\n\n" +
            await t(call.from_user.id, "user_id_label") + f" <code>{target_user_id}</code>\n" +
            await t(call.from_user.id, "name_label") + f" {user['full_name']}\n" +
            await t(call.from_user.id, "username_label") + f" @{user['username'] or 'None'}\n" +
            await t(call.from_user.id, "language") + f" {lang.upper()}\n\n" +
            await t(call.from_user.id, "balance") + f" <b>{earnings_display}{currency}</b>\n\n" +
            f"Pending: {user['pending']} | Reported: {user['reported']}\n" +
            f"Approved: {user['approved']} | Rejected: {user['rejected']}\n" +
            f"Referrals: {user.get('referral_count', 0)}"
        )

        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Back", callback_data="main_menu")]
        ])

        await call.message.edit_text(profile_text, parse_mode="HTML", reply_markup=kb)
        await call.answer()
    except Exception as e:
        await call.answer("Error.")
        print(f"Profile error: {e}")


# ================ ট্র্যাক অর্ডার ================
@dp.callback_query(F.data == "track_order")
async def start_tracking(call: types.CallbackQuery, state: FSMContext):
    user_id = call.from_user.id
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text=await t(user_id, "back", default="← ফিরে যান"),
            callback_data="main_menu"
        )]
    ])

    prompt_text = await t(user_id, "ENTER_ORDER_ID", default="অর্ডার আইডি দিন\nউদাহরণ: DGSHDGDG বা ABC123XYZ")
    
    try:
        await call.message.edit_text(
            text=prompt_text,
            parse_mode="HTML",
            reply_markup=kb
        )
    except Exception as e:
        # যদি এডিট না হয় (যেমন মেসেজ খুব পুরানো), নতুন মেসেজ পাঠাও
        await call.message.answer(
            text=prompt_text,
            parse_mode="HTML",
            reply_markup=kb
        )
    
    await state.set_state(States.tracking_order)
    await call.answer()

@dp.message(States.tracking_order)
async def process_tracking(message: types.Message, state: FSMContext):
    order_id = message.text.strip().upper()
    user_id = message.from_user.id

    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row

        # ফাইল অর্ডার চেক
        async with db.execute("SELECT status, created_at FROM files WHERE order_id = ? AND user_id = ?", (order_id, user_id)) as cursor:
            file_row = await cursor.fetchone()

        # উইথড্র অর্ডার চেক
        async with db.execute("SELECT status, amount_bdt, amount_usd, currency, requested_at FROM withdraw_requests WHERE order_id = ? AND user_id = ?", (order_id, user_id)) as cursor:
            wd_row = await cursor.fetchone()

    lang = (await get_user(user_id))['language']
    currency = '$' if lang != 'bn' else '৳'

    if file_row:
        status_text = {
            'pending': await t(user_id, "status_pending"),
            'reported': await t(user_id, "status_reported"),
            'approved': await t(user_id, "status_approved"),
            'rejected': await t(user_id, "status_rejected")
        }.get(file_row['status'], file_row['status'])

        response = (
            await t(user_id, "file_order_status") + "\n\n" +
            await t(user_id, "order_id_label") + f" <code>{order_id}</code>\n" +
            await t(user_id, "status_label") + f" {status_text}\n" +
            await t(user_id, "submitted_at") + f" {file_row['created_at']}"
        )
    elif wd_row:
        amount = wd_row['amount_usd'] if lang != 'bn' and wd_row['amount_usd'] > 0 else wd_row['amount_bdt']
        status_text = {
            'pending': await t(user_id, "status_pending"),
            'approved': await t(user_id, "status_approved"),
            'rejected': await t(user_id, "status_rejected")
        }.get(wd_row['status'], wd_row['status'])

        response = (
            await t(user_id, "withdraw_order_status") + "\n\n" +
            await t(user_id, "order_id_label") + f" <code>{order_id}</code>\n" +
            await t(user_id, "amount_label") + f" <b>{amount}{currency}</b>\n" +
            await t(user_id, "status_label") + f" {status_text}\n" +
            await t(user_id, "submitted_at") + f" {wd_row['requested_at']}"
        )
    else:
        response = await t(user_id, "order_not_found", order_id=order_id)

    await message.answer(response, parse_mode="HTML", reply_markup=await main_menu(user_id))
    await state.clear()
# ================ Files Menu (উন্নত + টেবল ফরম্যাট) ================


from collections import defaultdict  # ফাইলের উপরে যোগ করো

@dp.callback_query(F.data == "files_menu")
async def files_menu(call: types.CallbackQuery):
    user_id = call.from_user.id
    user = await get_user(user_id)
    lang = user['language']
    currency = '$' if lang != 'bn' else '৳'

    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT order_id, status, created_at, rate, data_count, category, sub_category
            FROM files WHERE user_id = ? ORDER BY created_at DESC
        """, (user_id,)) as cursor:
            rows = await cursor.fetchall()

    if not rows:
        text = await t(user_id, "no_files")
        reply_markup = await main_menu(user_id)
    else:
        from collections import defaultdict
        status_counts = defaultdict(int)
        file_details = []  # এখানে সব ফাইলের ডিটেইলস জমা হবে
        # ↑ এখান থেকে o) মুছে ফেলা হয়েছে

        for row in rows:
            status = row['status']
            status_counts[status] += 1

            amount = row['rate'] * (row['data_count'] or 0)
            time = row['created_at'][:19].replace('T', ' ')

            total_label = await t(user_id, 'total_label') or 'Total'

            info = (
                f"{await t(user_id, 'order_id_label')} <code>{row['order_id']}</code>\n"
                f"{await t(user_id, 'submitted_at')} {time}\n"
                f"{await t(user_id, 'category_label')} {row['category']} {row['sub_category'] or ''}\n"
                f"{await t(user_id, 'rate_label')} {row['rate']:.4f}{currency} per data\n"
                f"🤖 Auto Count: {row['data_count'] or 0}\n"
                f"{total_label} {amount:.4f}{currency}\n"
            )
            file_details.append(info)

        # মেসেজের শুরু
        text = await t(user_id, "your_files") + "\n\n"
        text += f"{await t(user_id, 'status_pending')}: {status_counts['pending']}\n"
        text += f"{await t(user_id, 'status_reported')}: {status_counts['reported']}\n"
        text += f"{await t(user_id, 'status_approved')}: {status_counts['approved']}\n"
        text += f"{await t(user_id, 'status_rejected')}: {status_counts['rejected']}\n"
        text += f"Released: {status_counts.get('released', 0)}\n\n"

        kb = []

        if len(rows) > 5:
            text += await t(user_id, "recent_files") + "\n\n"
            for row in rows[:5]:
                t_short = row['created_at'][:16].replace('T', ' ')
                text += f"<code>{row['order_id']}</code> - {row['status']} - {t_short}\n"
            text += "\n" + await t(user_id, "use_track_for_more")
            kb.append([InlineKeyboardButton(text=await t(user_id, "track_order"), callback_data="track_order")])
        else:
            # ৫টার কম হলে পুরা ডিটেইলস দেখাবে
            text += "".join(file_details)

        kb.append([InlineKeyboardButton(text=await t(user_id, "back"), callback_data="main_menu")])
        reply_markup = InlineKeyboardMarkup(inline_keyboard=kb)

    await call.message.edit_text(text, parse_mode="HTML", reply_markup=reply_markup)
    await call.answer()
# ================ Balance Menu (উন্নত + পেন্ডিং উইথড্র লিস্ট) ================

@dp.callback_query(F.data == "balance_menu")
async def balance_menu(call: types.CallbackQuery):
    user_id = call.from_user.id
    # print("Balance menu called by user:", user_id)  # ডেভেলপমেন্টে রাখতে পারো

    user = await get_user(user_id)
    if not user:
        await call.answer("User not found!", show_alert=True)
        return

    lang = user.get('language', 'bn')
    use_usd = lang != 'bn'
    currency = '$' if use_usd else '৳'
    USD_RATE = 124  # পরে config বা DB থেকে আনতে পারো

    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        
        async with db.execute("""
            SELECT earnings_bdt, earnings_usd, pending_withdraw
            FROM users
            WHERE user_id = ?
        """, (user_id,)) as cursor:
            user_row = await cursor.fetchone()

        if not user_row:
            await call.answer(await t(user_id, "user_not_found", default="User data not found!"), show_alert=True)
            return

        # Earnings হিসাব
        earnings_bdt = float(user_row['earnings_bdt'] or 0)
        earnings_usd = float(user_row['earnings_usd'] or 0)

        earnings = (
            earnings_usd if use_usd and earnings_usd > 0 else
            round(earnings_bdt / USD_RATE, 2) if use_usd else
            earnings_bdt
        )

        pending_bdt = float(user_row['pending_withdraw'] or 0)
        pending = (
            round(pending_bdt / USD_RATE, 2) if use_usd else
            pending_bdt
        )

    # মেসেজ তৈরি
    text = await t(user_id, "your_balance") + "\n\n"
    text += f"{await t(user_id, 'total_earnings')}: <b>{earnings:.2f}{currency}</b>\n"
    text += f"{await t(user_id, 'pending_withdraw')}: <b>{pending:.2f}{currency}</b>\n\n"

    # অতিরিক্ত ইনফো যোগ করা যেতে পারে (উদাহরণ)
    text += await t(user_id, "balance_info_extra", default="• Earnings are updated after approval.\n• Pending amount will be available after processing.\n")

    # কীবোর্ড — তিনটা বাটন
    kb = [
        [InlineKeyboardButton(text=await t(user_id, "withdraw"), callback_data="withdraw_start")],
        [InlineKeyboardButton(text=await t(user_id, "withdraw_history"), callback_data="withdraw_history")],
        [InlineKeyboardButton(text=await t(user_id, "back"), callback_data="main_menu")]
    ]

    reply_markup = InlineKeyboardMarkup(inline_keyboard=kb)

    try:
        await call.message.edit_text(
            text,
            parse_mode="HTML",
            reply_markup=reply_markup,
            disable_web_page_preview=True
        )
    except TelegramBadRequest:
        pass  # same message হলে চুপ থাকবে
    except Exception as e:
        # print(f"Balance menu edit failed: {e}")  # ডেভেলপমেন্টে রাখতে পারো
        pass

    await call.answer()

# ================ Today Rate (ভাষা + কারেন্সি অনুসারে + রিয়েল USD rate) ================

@dp.callback_query(F.data == "today_rate")
async def today_rate(call: types.CallbackQuery):
    user_id = call.from_user.id
    user = await get_user(user_id)
    lang = user['language'] if user else 'bn'
    use_usd = lang != 'bn'
    currency = '$' if use_usd else '৳'
    USD_RATE = 124  # তোমার গ্লোবাল রেট

    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT display_name, rate_bdt, format_text, last_time, report_time, updated_at
            FROM rates
            WHERE display_name IS NOT NULL AND display_name != ''
            ORDER BY updated_at DESC
        """) as cursor:
            rows = await cursor.fetchall()

    if not rows:
        text = await t(user_id, "no_rates")
    else:
        text = await t(user_id, "today_rates_header") + "\n\n"

        for row in rows:
            rate_bdt = row['rate_bdt'] or 0
            rate_display = round(rate_bdt / USD_RATE, 2) if use_usd else rate_bdt

            # লাস্ট টাইম GMT-এ দেখানো
            last_time_raw = row['last_time'] or "N/A"
            last_time_display = last_time_raw.replace("BD", "GMT") if "BD" in last_time_raw else last_time_raw + " GMT"

            # ভাষা অনুসারে সুন্দর করা (অপশনাল কিন্তু প্রফেশনাল লাগবে)
            if lang == 'bn':
                last_time_display = last_time_display.replace("PM GMT", "রাতে GMT").replace("AM GMT", "সকালে GMT")

            text += f"<b>{row['display_name']}</b>\n"
            text += await t(user_id, "rate_label") + f" <b>{rate_display:.2f}{currency}</b>\n"
            text += await t(user_id, "format_label") + f" <b>{row['format_text'] or 'N/A'}</b>\n"
            text += await t(user_id, "last_time_label") + f" <b>{last_time_display}</b>\n"
            text += await t(user_id, "report_time_label") + f" <b>{row['report_time'] or 'N/A'}</b>\n"
            text += await t(user_id, "updated_at") + f" {row['updated_at'] or 'Old'}\n\n"

        text += await t(user_id, "admin_inbox_note") + "\n\n"
        text += await t(user_id, "file_name_note") + "\n\n"
        text += await t(user_id, "motivation_note") + "\n\n"
        text += "📢 চ্যানেলে জয়েন করুন: https://t.me/genzinternational"

    kb = [[InlineKeyboardButton(text=await t(user_id, "back"), callback_data="main_menu")]]

    reply_markup = InlineKeyboardMarkup(inline_keyboard=kb)

    try:
        await call.message.edit_text(text, parse_mode="HTML", reply_markup=reply_markup, disable_web_page_preview=True)
    except TelegramBadRequest:
        pass

    await call.answer()

# ================ Referral (উন্নত) ================
@dp.callback_query(F.data == "referral")
async def referral(call: types.CallbackQuery):
    user_id = call.from_user.id
    lang = (await get_user(user_id))['language']
    bot_info = await bot.get_me()
    ref_link = f"https://t.me/{bot_info.username}?start={user_id}"

    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT referral_count FROM users WHERE user_id = ?", (user_id,)) as cursor:
            row = await cursor.fetchone()
            count = row['referral_count'] if row else 0

    text = await t(user_id, "referral_header") + "\n\n"
    text += await t(user_id, "your_referral_link") + f" <code>{ref_link}</code>\n\n"
    text += await t(user_id, "total_referrals") + f" {count}\n"
    text += await t(user_id, "referral_bonus")

    kb = [[InlineKeyboardButton(text=await t(user_id, "back"), callback_data="main_menu")]]
    reply_markup = InlineKeyboardMarkup(inline_keyboard=kb)

    await call.message.edit_text(text, parse_mode="HTML", reply_markup=reply_markup)
    await call.answer()


# ================ Settings Menu (উন্নত) ================
@dp.callback_query(F.data == "settings")
async def settings_menu(call: types.CallbackQuery):
    user_id = call.from_user.id
    lang = (await get_user(user_id))['language']

    text = await t(user_id, "settings_header")

    kb = [
        # Change Language বাটন — সবসময় ইংরেজিতে
        [InlineKeyboardButton(text="🌐 Change Language", callback_data="change_language")],
        [InlineKeyboardButton(text=await t(lang, "back"), callback_data="main_menu")]
    ]

    reply_markup = InlineKeyboardMarkup(inline_keyboard=kb)

    try:
        await call.message.edit_text(text, parse_mode="HTML", reply_markup=reply_markup)
    except TelegramBadRequest:
        pass  # যদি একই মেসেজ হয়

    await call.answer()

@dp.callback_query(F.data == "change_language")
async def change_language(call: types.CallbackQuery):
    user_id = call.from_user.id
    lang = (await get_user(user_id))['language']

    kb = []
    for code, name in LANGUAGES.items():
        kb.append([InlineKeyboardButton(text=name, callback_data=f"set_lang_{code}")])

    kb.append([InlineKeyboardButton(text=await t(lang, "back"), callback_data="settings")])

    reply_markup = InlineKeyboardMarkup(inline_keyboard=kb)

    await call.message.edit_text(await t(user_id, "select_language"), reply_markup=reply_markup)
    await call.answer()

@dp.callback_query(F.data.startswith("wm_"))
async def withdraw_method_selected(call: types.CallbackQuery, state: FSMContext):
    user_id = call.from_user.id
    lang = (await get_user(user_id))['language']
    method = call.data[3:]  # wm_bkash → bkash

    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.cursor() as cursor:
            await cursor.execute("SELECT earnings_bdt, earnings_usd FROM users WHERE user_id = ?", (user_id,))
            row = await cursor.fetchone()
            if not row:
                await call.answer("User not found!", show_alert=True)
                return
            earnings_bdt = row['earnings_bdt'] or 0
            earnings_usd = row['earnings_usd'] or 0

    USD_RATE = 124

    back_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=await t(lang, "back"), callback_data="main_menu")]
    ])

    if method == "binance":
        available = round(earnings_bdt / USD_RATE, 2)
        currency = "$"
        min_amount = 0.40  # তোমার চাওয়া অনুসারে
        text = await t(user_id, "binance_enter_id")
        next_state = States.withdraw_mobile_number  # Binance ID-র জন্য একই স্টেট ব্যবহার করা যায়
        await state.update_data(withdraw_method="binance", available_amount=available, currency=currency, min_amount=min_amount)
    else:
        available = earnings_bdt
        currency = "৳"
        min_amount = 50
        method_name = {"bkash": "Bkash", "nagad": "Nagad", "rocket": "Rocket"}.get(method, method.capitalize())
        text = await t(user_id, "enter_mobile_number")
        next_state = States.withdraw_mobile_number
        await state.update_data(withdraw_method=method, available_amount=available, currency=currency, min_amount=min_amount)

    full_text = (
        f"<b>{method_name if method != 'binance' else 'Binance'} Withdraw</b>\n"
        f"💰 <b>Available:</b> {available:.2f}{currency}\n\n"
        f"{text}"
    )

    try:
        await call.message.edit_text(full_text, parse_mode="HTML", reply_markup=back_kb)
    except TelegramBadRequest:
        await call.message.answer(full_text, parse_mode="HTML", reply_markup=back_kb)

    await state.set_state(next_state)
    await call.answer()

@dp.callback_query(F.data == "change_lang")
async def change_lang(call: types.CallbackQuery):
    kb = []
    for code, lang_dict in LANGUAGES.items():
        kb.append([InlineKeyboardButton(text=lang_dict['name'], callback_data=f"lang_{code}")])
    kb.append([InlineKeyboardButton(text=await t(call.from_user.id, "back"), callback_data="settings")])

    await call.message.edit_text(await t(call.from_user.id, "select_language"), reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))
    await call.answer()


# ================ Withdraw Start (পূর্বের পুরোনো বাটন রিমোভ) ================


@dp.message(StateFilter(States.withdraw_amount))
async def withdraw_amount_received(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    lang = (await get_user(user_id))['language']
    data = await state.get_data()
    method = data.get('withdraw_method')
    available = data.get('available_amount', 0.0)

    # মিনিমাম অ্যামাউন্ট সেট
    MIN_BDT = 50
    USD_RATE = 124
    min_amount = MIN_BDT if method != "binance" else round(MIN_BDT / USD_RATE, 2)
    currency = "$" if method == "binance" else "৳"

    # গাইডেন্স দেখানোর জন্য চেক (প্রথমবার)
    if not data.get('guidance_sent', False):
        guidance_text = (
            f"💳 <b>উপলব্ধ ব্যালেন্স:</b> {available:.2f}{currency}\n"
            f"📉 <b>মিনিমাম উইথড্র:</b> {min_amount:.2f}{currency}\n\n"
            "কীভাবে লিখবেন:\n"
            "• শুধু নাম্বার লিখুন (কমা বা টাকা চিহ্ন লাগবে না)\n"
            "• উদাহরণ: 100 বা 250.50\n"
            "• মিনিমামের নিচে লিখলে অ্যাকসেপ্ট হবে না\n\n"
            f"এখন আপনার উইথড্র অ্যামাউন্ট লিখুন:"
        )

        await message.answer(guidance_text, parse_mode="HTML")
        await state.update_data(guidance_sent=True)
        return  # গাইড দেখানোর পর এখানেই শেষ — পরের মেসেজ অ্যামাউন্ট হিসেবে নেবে

    # এখন ইউজারের অ্যামাউন্ট ইনপুট নেওয়া (গাইডের পরের মেসেজ)
    try:
        amount_str = message.text.replace(",", "").strip()
        amount = float(amount_str)
        if amount <= 0:
            raise ValueError
    except:
        await message.answer(await t(user_id, "invalid_amount"))
        return

    if amount < min_amount:
        await message.answer(await t(user_id, "min_amount_error", min_amount=min_amount))
        return

    if amount > available:
        await message.answer(await t(user_id, "insufficient_balance"))
        return

    # কনফার্মেশন মেসেজ
    confirm_text = (
        await t(user_id, "confirm_withdraw") + "\n\n"
        f"📱 <b>Method:</b> {method.capitalize()}\n"
        f"💳 <b>Amount:</b> {amount:.2f}{currency}\n"
    )

    kb = [
        [InlineKeyboardButton(text="✅ Confirm", callback_data=f"confirm_withdraw_{amount:.2f}")],
        [InlineKeyboardButton(text=await t(lang, "cancel"), callback_data="cancel_withdraw")]
    ]

    await message.answer(confirm_text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))
    await state.update_data(requested_amount=amount)
@dp.callback_query(F.data == "withdraw_start")
async def withdraw_start(call: types.CallbackQuery, state: FSMContext):
    print("Withdraw start called by user:", call.from_user.id)
    user_id = call.from_user.id
    
    # ইউজার ডাটা নাও (যাতে ভাষা পাওয়া যায়)
    user = await get_user(user_id)
    if not user:
        await call.answer("User not found!", show_alert=True)
        return
    
    lang = user['language'] or 'bn'

    # উইথড্র মেথড বাটনগুলো
    kb = [
        [InlineKeyboardButton(text="Bkash", callback_data="wm_bkash")],
        [InlineKeyboardButton(text="Nagad", callback_data="wm_nagad")],
        [InlineKeyboardButton(text="Rocket", callback_data="wm_rocket")],
        [InlineKeyboardButton(text="Binance", callback_data="wm_binance")],
        [InlineKeyboardButton(text=await t(user_id, "back"), callback_data="main_menu")]
    ]
    
    reply_markup = InlineKeyboardMarkup(inline_keyboard=kb)

    text = await t(user_id, "withdraw_method")  # "উইথড্র পদ্ধতি নির্বাচন করুন" ইত্যাদি

    # পুরোনো মেসেজের রিপ্লাই মার্কআপ ক্লিয়ার করো (যাতে পুরোনো বাটন না থাকে)
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass  # যদি মেসেজ এডিট না যায়, চুপ থাকো

    # নতুন টেক্সট + নতুন কীবোর্ড সেট করো
    try:
        await call.message.edit_text(
            text,
            parse_mode="HTML",
            reply_markup=reply_markup
        )
    except TelegramBadRequest:
        # যদি এডিট না হয় (যেমন মেসেজ খুব পুরোনো), তাহলে নতুন মেসেজ পাঠাও
        await call.message.answer(text, parse_mode="HTML", reply_markup=reply_markup)

    # স্টেট সেট করো
    await state.set_state(States.withdraw_method)
    await call.answer()
# পুরোনো কোডগুলোর সাথে মার্জ করুন (যেমন wm_, wn, wa)

#Admin All Callback Query

# Pending Files - Callback Query Handler
@dp.callback_query(F.data == "admin_pending_files")
async def admin_pending_files(call: types.CallbackQuery):
    if call.from_user.id not in ADMIN_IDS:
        await call.answer("Unauthorized!", show_alert=True)
        return

    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT 
                f.order_id, 
                f.user_id, 
                f.category, 
                f.sub_category, 
                f.rate, 
                f.user_claimed_count, 
                f.created_at, 
                u.full_name, 
                u.username
            FROM files f
            JOIN users u ON f.user_id = u.user_id
            WHERE f.status = 'pending'
            ORDER BY f.created_at DESC
            LIMIT 20
        """) as cursor:
            rows = await cursor.fetchall()

    if not rows:
        await call.message.edit_text(await t(call.from_user.id, "no_pending_files"))
        await call.answer()
        return

    text = await t(call.from_user.id, "pending_files_title") + "\n\n"
    kb_rows = []

    for row in rows:
        total = row['rate'] * row['user_claimed_count']
        dt = datetime.datetime.strptime(row['created_at'], "%Y-%m-%d %H:%M:%S")
        date_str = dt.strftime("%d %b %Y, %I:%M %p")

        text += (
            f"🆔 <b>{await t(call.from_user.id, 'order_id_label')}</b> <code>{row['order_id']}</code>\n"
            f"📅 <b>{await t(call.from_user.id, 'submitted_at')}</b> {date_str}\n"
            f"👤 <b>{await t(call.from_user.id, 'name_label')}</b> {row['full_name']}\n"
            f"@{row['username'] or 'None'} | <code>{row['user_id']}</code>\n"
            f"🔹 {row['category']} - {row['sub_category']}\n"
            f"📊 <b>{row['user_claimed_count']}</b> × {row['rate']} = <b>{total:.2f} ৳</b>\n"
            "──────────────────────\n\n"
        )

        kb_rows.append([
            InlineKeyboardButton(text="Approve", callback_data=f"approve_file_{row['order_id']}"),
            InlineKeyboardButton(text="Reject", callback_data=f"reject_file_{row['order_id']}")
        ])
        kb_rows.append([InlineKeyboardButton(text="View Profile", callback_data=f"profile_{row['user_id']}")])

    kb_rows.append([InlineKeyboardButton(text=await t(call.from_user.id, "back"), callback_data="admin_main")])

    reply_markup = InlineKeyboardMarkup(inline_keyboard=kb_rows)

    try:
        await call.message.edit_text(text, parse_mode="HTML", reply_markup=reply_markup)
    except TelegramBadRequest:
        pass

    await call.answer()


# User Stats - Callback Query Handler (সম্পূর্ণ ইউজার ডাটাবেস দেখাবে)
@dp.callback_query(F.data == "admin_user_stats")
async def admin_user_stats(call: types.CallbackQuery):
    if call.from_user.id not in ADMIN_IDS:
        await call.answer("Unauthorized!", show_alert=True)
        return

    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.cursor() as cursor:
            await cursor.execute("SELECT COUNT(*) as total FROM users")
            total = (await cursor.fetchone())['total']

            await cursor.execute("SELECT COUNT(*) as today FROM users WHERE DATE(joined_at) = DATE('now')")
            today = (await cursor.fetchone())['today']

            # সম্পূর্ণ ইউজার লিস্ট (শেষ ২০ জনের সম্পূর্ণ ডাটা)
            await cursor.execute("""
                SELECT 
                    user_id, 
                    full_name, 
                    username, 
                    language, 
                    earnings_bdt, 
                    earnings_usd, 
                    pending, 
                    reported, 
                    approved, 
                    rejected, 
                    referral_count, 
                    referrer, 
                    joined_at
                FROM users 
                ORDER BY joined_at DESC 
                LIMIT 20
            """)
            users = await cursor.fetchall()

    text = (
        "📊 <b>Admin User Statistics</b>\n\n"
        f"👥 Total Users: <b>{total}</b>\n"
        f"🆕 Today Joined: <b>{today}</b>\n\n"
        "<b>Recent Users (Last 20) - Full Database View</b>\n"
        "──────────────────────\n\n"
    )

    for u in users:
        lang = u['language'] or 'bn'
        currency = '$' if lang != 'bn' else '৳'
        earnings = u['earnings_usd'] if lang != 'bn' and u['earnings_usd'] is not None else u['earnings_bdt'] or 0

        text += (
            f"🆔 <code>{u['user_id']}</code>\n"
            f"👤 Name: {u['full_name'] or 'N/A'}\n"
            f"Username: @{u['username'] or 'None'}\n"
            f"🌍 Language: {lang.upper()}\n"
            f"💰 Balance: {earnings:.2f}{currency}\n"
            f"Pending: {u['pending']}\n"
            f"Reported: {u['reported']}\n"
            f"Approved: {u['approved']}\n"
            f"Rejected: {u['rejected']}\n"
            f"Referral Count: {u['referral_count'] or 0}\n"
            f"Referrer ID: {u['referrer'] or 'None'}\n"
            f"Joined: {u['joined_at'] or 'N/A'}\n"
            "──────────────────────\n\n"
        )

    kb = [[InlineKeyboardButton(text=await t(call.from_user.id, "back"), callback_data="admin_main")]]

    try:
        await call.message.edit_text(text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))
    except TelegramBadRequest:
        pass

    await call.answer()

# wa-এ USD সাপোর্ট যোগ করুন (পুরোনো কোডে ইতিমধ্যে আছে)
@dp.callback_query(F.data.startswith("set_lang_"))
async def set_language(call: types.CallbackQuery):
    new_lang = call.data.split("_")[2]
    
    if new_lang not in LANGUAGES:
        await call.answer("Invalid language.", show_alert=True)
        return

    user_id = call.from_user.id

    # ডাটাবেসে ভাষা আপডেট করো
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.cursor() as cursor:
            await cursor.execute("UPDATE users SET language = ? WHERE user_id = ?", (new_lang, user_id))
        await db.commit()

    # ভাষা চেঞ্জ সাকসেস মেসেজ (নতুন ভাষায় দেখাবে)
    success_text = await t(user_id, "language_changed", lang=new_lang)

    # পুরোনো ভাষা সিলেক্ট মেনু সরিয়ে মেইন মেনু দেখাও
    await call.message.edit_text(
        success_text,
        reply_markup=await main_menu_kb(user_id, new_lang)
    )

    await call.answer()

@dp.message(Command("restart"), F.from_user.id.in_(ADMIN_IDS))
async def restart_bot(message: types.Message):
    await message.answer(await t(message.from_user.id, "restarting"))
    import os
    os.system("pkill -f main.py && python main.py &")




@dp.message(Command("sendreport"), F.from_user.id.in_(ADMIN_IDS))
async def start_send_report(message: types.Message, state: FSMContext):
    lang = (await get_user(message.from_user.id))['language']
    await message.answer(await t(message.from_user.id, "enter_report_name"))
    await state.set_state(ReportStates.report_name)

@dp.message(ReportStates.report_name)
async def get_report_name(message: types.Message, state: FSMContext):
    report_name = message.text.strip()
    if not report_name:
        await message.answer(await t(message.from_user.id, "invalid_input"))
        return

    await state.update_data(report_name=report_name)
    await message.answer(await t(message.from_user.id, "enter_report_percentage"))
    await state.set_state(ReportStates.report_percentage)

@dp.message(ReportStates.report_percentage)
async def get_report_percentage(message: types.Message, state: FSMContext):
    percentage = message.text.strip()
    if not percentage:
        await message.answer(await t(message.from_user.id, "invalid_input"))
        return

    await state.update_data(percentage=percentage)
    await message.answer(await t(message.from_user.id, "send_report_file"))
    await state.set_state(ReportStates.report_file)

@dp.message(ReportStates.report_file, F.document | F.text)
async def get_report_file(message: types.Message, state: FSMContext):
    data = await state.get_data()
    report_name = data['report_name']
    percentage = data['percentage']

    # ফাইল সেভ বা পাঠানোর জন্য file_id নেওয়া
    if message.document:
        file_id = message.document.file_id
        file_name = message.document.file_name
        if not file_name.endswith(('.xlsx', '.txt')):
            await message.answer(await t(message.from_user.id, "invalid_input"))
            return
    else:
        await message.answer(await t(message.from_user.id, "invalid_input"))
        return

    success = 0
    failed = 0
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("SELECT user_id, language FROM users") as cursor:
            users = await cursor.fetchall()

    for (uid, user_lang) in users:
        try:
            msg = TEXTS["report_message"][user_lang or 'bn'].format(name=report_name, percent=percentage)
            await bot.send_document(
                uid,
                file_id,
                caption=msg,
                parse_mode="HTML"
            )
            success += 1
        except:
            failed += 1

    await message.answer(
        await t(message.from_user.id, "report_sent_success") + f"\nসফল: {success}\nফেল: {failed}"
    )
    await state.clear()


@dp.message(Command("pending"), F.from_user.id.in_(ADMIN_IDS))
async def list_pending(message: types.Message):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT f.order_id, f.user_id, f.category, f.sub_category, f.rate, f.user_claimed_count, f.created_at,
                   u.full_name, u.username
            FROM files f
            JOIN users u ON f.user_id = u.user_id
            WHERE f.status = 'pending'
            ORDER BY f.created_at DESC
        """) as cursor:
            rows = await cursor.fetchall()

    if not rows:
        await message.answer(await t(message.from_user.id, "pending_no_files"))
        return

    text = await t(message.from_user.id, "pending_files_title") + "\n\n"
    kb_rows = []

    for row in rows:
        total = row['rate'] * row['user_claimed_count']
        dt = datetime.datetime.strptime(row['created_at'], "%Y-%m-%d %H:%M:%S")
        date_str = dt.strftime("%d %b %Y, %I:%M %p")

        text += (
            f"🆔 <b>{await t(message.from_user.id, 'order_id_label')}</b> <code>{row['order_id']}</code>\n"
            f"📅 <b>{await t(message.from_user.id, 'submitted_at')}</b> {date_str}\n"
            f"👤 <b>{await t(message.from_user.id, 'name_label')}</b> {row['full_name']}\n"
            f"@{row['username'] or 'None'} | <code>{row['user_id']}</code>\n"
            f"🔹 {row['category']} - {row['sub_category']}\n"
            f"📊 <b>{row['user_claimed_count']}</b> × {row['rate']} = <b>{total} ৳</b>\n\n"
        )

        kb_rows.append([
            InlineKeyboardButton(text="Approve", callback_data=f"approve_{row['order_id']}"),
            InlineKeyboardButton(text="Reject", callback_data=f"reject_{row['order_id']}")
        ])
        kb_rows.append([InlineKeyboardButton(text="View Profile", callback_data=f"admin_viewuser_{row['user_id']}")])

    reply_markup = InlineKeyboardMarkup(inline_keyboard=kb_rows)
    await message.answer(text, parse_mode="HTML", reply_markup=reply_markup)

@dp.message(Command("pendingwd"), F.from_user.id.in_(ADMIN_IDS))
async def list_pending_withdraw(message: types.Message):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT 
                w.order_id, 
                w.user_id, 
                w.amount_bdt, 
                w.amount_usd, 
                w.currency, 
                w.method, 
                w.number, 
                w.requested_at,
                u.full_name, 
                u.username
            FROM withdraw_requests w
            JOIN users u ON w.user_id = u.user_id
            WHERE w.status = 'pending'
            ORDER BY w.requested_at DESC
            LIMIT 20
        """) as cursor:
            rows = await cursor.fetchall()

    if not rows:
        await message.answer(await t(message.from_user.id, "pending_no_withdraws"))
        return

    text = await t(message.from_user.id, "pending_withdraw_title") + "\n\n"
    kb_rows = []

    for row in rows:
        amount = row['amount_usd'] if row['currency'] == 'USD' else row['amount_bdt']
        currency_sym = '$' if row['currency'] == 'USD' else '৳'

        # requested_at ফরম্যাট: "14 Jan 2026, 02:38 AM"
        try:
            dt = datetime.datetime.strptime(row['requested_at'], "%d %b %Y, %I:%M %p")
            date_str = dt.strftime("%d %b %Y, %I:%M %p")
        except ValueError:
            date_str = row['requested_at']  # ফরম্যাট ম্যাচ না করলে রো ডাটা দেখাও
            print(f"Date parse error for order {row['order_id']}: {row['requested_at']}")

        text += (
            f"🆔 <b>{await t(message.from_user.id, 'order_id_label')}</b> <code>{row['order_id']}</code>\n"
            f"📅 <b>{await t(message.from_user.id, 'submitted_at')}</b> {date_str}\n"
            f"👤 {row['full_name']} | @{row['username'] or 'None'} | <code>{row['user_id']}</code>\n"
            f"💳 {row['method'].upper()} - <code>{row['number'] or 'N/A'}</code>\n"
            f"💰 <b>{amount:.2f}{currency_sym}</b>\n\n"
            "──────────────────────\n\n"
        )

        kb_rows.append([
            InlineKeyboardButton(text="Approve", callback_data=f"admin_approvewd_{row['order_id']}"),
            InlineKeyboardButton(text="Reject", callback_data=f"admin_rejectwd_{row['order_id']}")
        ])
        kb_rows.append([InlineKeyboardButton(text="View Profile", callback_data=f"profile_{row['user_id']}")])

    kb_rows.append([InlineKeyboardButton(text=await t(message.from_user.id, "back"), callback_data="admin_main")])

    reply_markup = InlineKeyboardMarkup(inline_keyboard=kb_rows)
    await message.answer(text, parse_mode="HTML", reply_markup=reply_markup)




@dp.callback_query(F.data.startswith("admin_rejectwd_"))
async def start_reject_withdraw(call: types.CallbackQuery, state: FSMContext):
    if call.from_user.id not in ADMIN_IDS:
        await call.answer("Unauthorized!", show_alert=True)
        return

    try:
        order_id = call.data.split("_")[2]
    except IndexError:
        await call.answer("Invalid data.", show_alert=True)
        return

    # order_id চেক করো ডাটাবেসে (যাতে নিশ্চিত হয়)
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT status FROM withdraw_requests WHERE order_id = ?", (order_id,)) as cursor:
            row = await cursor.fetchone()
            if not row or row['status'] != 'pending':
                await call.answer("Request not found or already processed.", show_alert=True)
                return

    # state-এ সেভ করো
    await state.update_data(reject_order_id=order_id)

    # স্টেটে যাও
    await state.set_state(States.reject_reason)

    await call.message.edit_text(
        call.message.text + "\n\nরিজেক্টের কারণ লিখুন (ইউজার দেখতে পাবে):"
    )
    await call.answer("কারণ লিখুন")

@dp.callback_query(F.data == "show_rules_video")
async def show_rules_and_video(call: types.CallbackQuery):
    user_id = call.from_user.id
    
    # ভিডিও লিঙ্ক (এখানে তোমার আসল লিঙ্ক বসাবে)
    video_link = "https://t.me/+vv2XUn_krNk2YTQ1"  # ← এটাকে চেঞ্জ করো

    # সব টেক্সট t() থেকে টেনে আনা হচ্ছে
    text = (
        f"<b>{await t(user_id, 'rules_title')}</b>\n\n"
        f"{await t(user_id, 'rule_today_rate')}\n"
        f"{await t(user_id, 'rule_wrong_category')}\n"
        f"{await t(user_id, 'rule_duplicate_spam')}\n"
        f"{await t(user_id, 'rule_min_balance')}\n\n"
        f"<b>{await t(user_id, 'video_guide_title')}</b>\n"
        f"<a href='{video_link}'>{await t(user_id, 'video_guide_link_text')}</a>\n\n"
        f"{await t(user_id, 'rules_contact_support')}"
    )

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text=await t(user_id, "back_to_main", default="← ফিরে যান"),
                callback_data="help_menu"
            )
        ]
    ])

    try:
        await call.message.edit_text(
            text=text,
            parse_mode="HTML",
            reply_markup=kb,
            disable_web_page_preview=False  # লিঙ্ক প্রিভিউ দেখাতে False রাখা হয়েছে
        )
    except Exception as e:
        await call.message.answer(
            text=text,
            parse_mode="HTML",
            reply_markup=kb,
            disable_web_page_preview=False
        )
        print(f"Rules edit failed: {e}")

    await call.answer()


@dp.message(StateFilter(States.reject_reason))
async def process_reject_reason(message: types.Message, state: FSMContext):
    if message.from_user.id not in ADMIN_IDS:
        return

    reason = message.text.strip()
    if not reason:
        await message.answer("কারণ লিখুন।")
        return

    data = await state.get_data()
    order_id = data.get('reject_order_id')

    if not order_id:
        await message.answer("No pending reject request. Try again.")
        await state.clear()
        return

    async with aiosqlite.connect(DB_NAME) as db:
        async with db.cursor() as cursor:
            await cursor.execute("SELECT user_id FROM withdraw_requests WHERE order_id = ?", (order_id,))
            row = await cursor.fetchone()
            if not row:
                await message.answer("Request not found.")
                await state.clear()
                return

            user_id = row['user_id']

            # রেকর্ড ডিলিট করো
            await cursor.execute("DELETE FROM withdraw_requests WHERE order_id = ?", (order_id,))
        await db.commit()

    # ইউজারকে নোটিফাই
    notify_msg = (
        "❌ আপনার উইথড্র রিকোয়েস্ট রিজেক্ট হয়েছে।\n" +
        f"Order ID: <code>{order_id}</code>\n" +
        f"কারণ: {reason}\n" +
        "আবার চেষ্টা করুন বা এডমিনের সাথে যোগাযোগ করুন।"
    )
    try:
        await bot.send_message(user_id, notify_msg, parse_mode="HTML")
    except:
        pass

    await message.answer(f"রিজেক্ট করা হয়েছে। কারণ: {reason}")
    await state.clear()
# Admin Approved Files - Callback Query Handler
@dp.callback_query(F.data == "admin_approved_files")
async def admin_approved_files(call: types.CallbackQuery):
    if call.from_user.id not in ADMIN_IDS:
        await call.answer("Unauthorized!", show_alert=True)
        return

    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT 
                f.order_id, 
                f.user_id, 
                f.category, 
                f.sub_category, 
                f.rate, 
                f.user_claimed_count, 
                f.created_at, 
                u.full_name, 
                u.username
            FROM files f
            JOIN users u ON f.user_id = u.user_id
            WHERE f.status = 'approved'
            ORDER BY f.created_at DESC
            LIMIT 20
        """) as cursor:
            rows = await cursor.fetchall()

    if not rows:
        await call.message.edit_text(await t(call.from_user.id, "no_approved_files"))
        await call.answer()
        return

    text = await t(call.from_user.id, "approved_files_title") + "\n\n"
    kb_rows = []

    for row in rows:
        total = row['rate'] * row['user_claimed_count']
        dt = datetime.datetime.strptime(row['created_at'], "%Y-%m-%d %H:%M:%S")
        date_str = dt.strftime("%d %b %Y, %I:%M %p")

        text += (
            f"🆔 <b>{await t(call.from_user.id, 'order_id_label')}</b> <code>{row['order_id']}</code>\n"
            f"📅 <b>{await t(call.from_user.id, 'submitted_at')}</b> {date_str}\n"
            f"👤 <b>{await t(call.from_user.id, 'name_label')}</b> {row['full_name']}\n"
            f"@{row['username'] or 'None'} | <code>{row['user_id']}</code>\n"
            f"🔹 {row['category']} - {row['sub_category']}\n"
            f"📊 <b>{row['user_claimed_count']}</b> × {row['rate']} = <b>{total:.2f} ৳</b>\n"
            "──────────────────────\n\n"
        )

        kb_rows.append([
            InlineKeyboardButton(text="Release Payment", callback_data=f"release_payment_{row['order_id']}"),
            InlineKeyboardButton(text="View Profile", callback_data=f"profile_{row['user_id']}")
        ])

    kb_rows.append([InlineKeyboardButton(text=await t(call.from_user.id, "back"), callback_data="admin_main")])

    reply_markup = InlineKeyboardMarkup(inline_keyboard=kb_rows)

    try:
        await call.message.edit_text(text, parse_mode="HTML", reply_markup=reply_markup)
    except TelegramBadRequest:
        pass

    await call.answer()


# Admin Rejected Files - Callback Query Handler
@dp.callback_query(F.data == "admin_rejected_files")
async def admin_rejected_files(call: types.CallbackQuery):
    if call.from_user.id not in ADMIN_IDS:
        await call.answer("Unauthorized!", show_alert=True)
        return

    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT 
                f.order_id, 
                f.user_id, 
                f.category, 
                f.sub_category, 
                f.rate, 
                f.user_claimed_count, 
                f.created_at, 
                u.full_name, 
                u.username
            FROM files f
            JOIN users u ON f.user_id = u.user_id
            WHERE f.status = 'rejected'
            ORDER BY f.created_at DESC
            LIMIT 20
        """) as cursor:
            rows = await cursor.fetchall()

    if not rows:
        await call.message.edit_text(await t(call.from_user.id, "no_rejected_files"))
        await call.answer()
        return

    text = await t(call.from_user.id, "rejected_files_title") + "\n\n"
    kb_rows = []

    for row in rows:
        total = row['rate'] * row['user_claimed_count']
        dt = datetime.datetime.strptime(row['created_at'], "%Y-%m-%d %H:%M:%S")
        date_str = dt.strftime("%d %b %Y, %I:%M %p")

        text += (
            f"🆔 <b>{await t(call.from_user.id, 'order_id_label')}</b> <code>{row['order_id']}</code>\n"
            f"📅 <b>{await t(call.from_user.id, 'submitted_at')}</b> {date_str}\n"
            f"👤 <b>{await t(call.from_user.id, 'name_label')}</b> {row['full_name']}\n"
            f"@{row['username'] or 'None'} | <code>{row['user_id']}</code>\n"
            f"🔹 {row['category']} - {row['sub_category']}\n"
            f"📊 <b>{row['user_claimed_count']}</b> × {row['rate']} = <b>{total:.2f} ৳</b>\n"
            "──────────────────────\n\n"
        )

        kb_rows.append([
            InlineKeyboardButton(text="Release Payment", callback_data=f"release_payment_{row['order_id']}"),
            InlineKeyboardButton(text="View Profile", callback_data=f"profile_{row['user_id']}")
        ])

    kb_rows.append([InlineKeyboardButton(text=await t(call.from_user.id, "back"), callback_data="admin_main")])

    reply_markup = InlineKeyboardMarkup(inline_keyboard=kb_rows)

    try:
        await call.message.edit_text(text, parse_mode="HTML", reply_markup=reply_markup)
    except TelegramBadRequest:
        pass

    await call.answer()


# Rejected Files - Message Command (তোমার চাওয়া অনুসারে)
@dp.message(Command("rejected"), F.from_user.id.in_(ADMIN_IDS))
async def list_rejected(message: types.Message):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT 
                f.order_id, 
                f.user_id, 
                f.category, 
                f.sub_category, 
                f.rate, 
                f.user_claimed_count, 
                f.created_at, 
                u.full_name, 
                u.username
            FROM files f
            JOIN users u ON f.user_id = u.user_id
            WHERE f.status = 'rejected'
            ORDER BY f.created_at DESC
            LIMIT 20
        """) as cursor:
            rows = await cursor.fetchall()

    if not rows:
        await message.answer(await t(message.from_user.id, "no_rejected_files"))
        return

    text = await t(message.from_user.id, "rejected_files_title") + "\n\n"

    for row in rows:
        total = row['rate'] * row['user_claimed_count']
        dt = datetime.datetime.strptime(row['created_at'], "%Y-%m-%d %H:%M:%S")
        date_str = dt.strftime("%d %b %Y, %I:%M %p")

        text += (
            f"order_id_label <code>{row['order_id']}</code>\n"
            f"জমা দেওয়া হয়েছে: {date_str}\n"
            f"category_label {row['category']} {row['sub_category'] or ''}\n"
            f"rate_label {row['rate']:.1f} ৳ প্রতি ডেটা\n"
            f"user_claimed {row['user_claimed_count'] or 0}\n"
            f"user_total {total:.1f} ৳\n\n"
            f"name_label {row['full_name'] or 'N/A'}\n"
            f"username_label @{row['username'] or 'None'}\n"
            f"user_id_label <code>{row['user_id']}</code>\n"
            "──────────────────────\n\n"
        )

    await message.answer(text, parse_mode="HTML")

@dp.message(Command("pendingfiles"), F.from_user.id.in_(ADMIN_IDS))
async def list_pending_files(message: types.Message):
    # pending কমান্ডের মতোই — একই লিস্ট
    await list_pending(message)

@dp.message(Command("reported"), F.from_user.id.in_(ADMIN_IDS))
async def list_reported(message: types.Message):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.cursor() as cursor:
            await cursor.execute("""
                SELECT 
                    f.order_id,
                    f.category,
                    f.sub_category,
                    f.rate,
                    f.data_count,
                    f.user_claimed,
                    f.created_at,
                    u.full_name,
                    u.username,
                    u.user_id
                FROM files f
                JOIN users u ON f.user_id = u.user_id
                WHERE f.status = 'reported'
                ORDER BY f.created_at DESC
                LIMIT 20
            """)
            rows = await cursor.fetchall()

    if not rows:
        await message.answer(await t(message.from_user.id, "no_reported_files"))
        return

    text = await t(message.from_user.id, "reported_files_title") + "\n\n"
    kb_rows = []

    for row in rows:
        # কারেন্সি অনুসারে রেট দেখানো (ডিফল্ট bn ধরে নেওয়া)
        lang = 'bn'  # অ্যাডমিনের জন্য bn, চাইলে user['language'] নিতে পারো
        rate_display = f"{row['rate']:.1f} ৳ প্রতি ডেটা" if lang == 'bn' else f"${round(row['rate'] / 122, 2):.2f} per data"

        user_total = row['rate'] * (row['user_claimed'] or 0)

        file_text = (
            f"order_id_label <code>{row['order_id']}</code>\n"
            f"জমা দেওয়া হয়েছে: {row['created_at']}\n"
            f"category_label {row['category']} {row['sub_category'] or ''}\n"
            f"rate_label {rate_display}\n"
            f"user_claimed {row['user_claimed'] or 0}\n"
            f"user_total {user_total:.1f} ৳\n\n"
            f"name_label {row['full_name'] or 'N/A'}\n"
            f"username_label @{row['username'] or 'None'}\n"
            f"user_id_label <code>{row['user_id']}</code>\n"
            "──────────────────────\n\n"
        )

        text += file_text

        # Release বাটন যোগ করা (যদি চাও)
        kb_rows.append([
            InlineKeyboardButton(
                text=f"Release {row['order_id']}",
                callback_data=f"release_{row['order_id']}"
            )
        ])

    reply_markup = InlineKeyboardMarkup(inline_keyboard=kb_rows)

    await message.answer(text, parse_mode="HTML", reply_markup=reply_markup)

@dp.message(Command("approve"), F.from_user.id.in_(ADMIN_IDS))
async def manual_approve(message: types.Message):
    try:
        order_id = message.text.split()[1].upper()
    except IndexError:
        await message.answer(await t(message.from_user.id, "approve_usage"))
        return

    # approve_file লজিক কল করুন (callback-এর মতো)
    fake_call = types.CallbackQuery(
        id="manual",
        from_user=message.from_user,
        chat_instance="",
        data=f"approve_{order_id}",
        message=message
    )
    await approve_file(fake_call)

@dp.callback_query(F.data == "admin_pending_files")
async def admin_pending_files(call: types.CallbackQuery):
    if call.from_user.id not in ADMIN_IDS:
        await call.answer("Unauthorized!", show_alert=True)
        return

    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT 
                f.order_id,
                f.category,
                f.sub_category,
                f.rate,
                f.user_claimed_count,
                f.created_at,
                u.full_name,
                u.username,
                u.user_id
            FROM files f
            JOIN users u ON f.user_id = u.user_id
            WHERE f.status = 'pending'
            ORDER BY f.created_at DESC
            LIMIT 50
        """) as cursor:
            rows = await cursor.fetchall()

    if not rows:
        await call.message.edit_text(await t(call.from_user.id, "no_pending_files"))
        await call.answer()
        return

    text = await t(call.from_user.id, "pending_files_title") + "\n\n"

    for row in rows:
        total = row['rate'] * (row['user_claimed_count'] or 0)
        dt = datetime.datetime.strptime(row['created_at'], "%Y-%m-%d %H:%M:%S")
        date_str = dt.strftime("%d %b %Y, %I:%M %p")

        text += (
            f"order_id_label <code>{row['order_id']}</code>\n"
            f"জমা দেওয়া হয়েছে: {date_str}\n"  # সময় দেখানো হচ্ছে
            f"category_label {row['category']} {row['sub_category'] or ''}\n"
            f"rate_label {row['rate']:.1f} ৳ প্রতি ডেটা\n"
            f"user_claimed {row['user_claimed_count'] or 0}\n"
            f"user_total {total:.1f} ৳\n\n"
            f"name_label {row['full_name'] or 'N/A'}\n"
            f"username_label @{row['username'] or 'None'}\n"
            f"user_id_label <code>{row['user_id']}</code>\n"
            "──────────────────────\n\n"
        )

    kb = [[InlineKeyboardButton(text=await t(call.from_user.id, "back"), callback_data="admin_main")]]

    await call.message.edit_text(text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))
    await call.answer()


@dp.callback_query(F.data == "admin_approved_files")
async def admin_approved_files(call: types.CallbackQuery):
    if call.from_user.id not in ADMIN_IDS:
        await call.answer("Unauthorized!", show_alert=True)
        return

    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT 
                f.order_id,
                f.category,
                f.sub_category,
                f.rate,
                f.user_claimed_count,
                f.created_at,
                u.full_name,
                u.username,
                u.user_id
            FROM files f
            JOIN users u ON f.user_id = u.user_id
            WHERE f.status = 'approved'
            ORDER BY f.created_at DESC
            LIMIT 50
        """) as cursor:
            rows = await cursor.fetchall()

    if not rows:
        await call.message.edit_text(await t(call.from_user.id, "no_approved_files"))
        await call.answer()
        return

    text = await t(call.from_user.id, "approved_files_title") + "\n\n"

    for row in rows:
        total = row['rate'] * (row['user_claimed_count'] or 0)
        dt = datetime.datetime.strptime(row['created_at'], "%Y-%m-%d %H:%M:%S")
        date_str = dt.strftime("%d %b %Y, %I:%M %p")

        text += (
            f"order_id_label <code>{row['order_id']}</code>\n"
            f"জমা দেওয়া হয়েছে: {date_str}\n"  # সময় দেখানো হচ্ছে
            f"category_label {row['category']} {row['sub_category'] or ''}\n"
            f"rate_label {row['rate']:.1f} ৳ প্রতি ডেটা\n"
            f"user_claimed {row['user_claimed_count'] or 0}\n"
            f"user_total {total:.1f} ৳\n\n"
            f"name_label {row['full_name'] or 'N/A'}\n"
            f"username_label @{row['username'] or 'None'}\n"
            f"user_id_label <code>{row['user_id']}</code>\n"
            "──────────────────────\n\n"
        )

    kb = [[InlineKeyboardButton(text=await t(call.from_user.id, "back"), callback_data="admin_main")]]

    await call.message.edit_text(text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))
    await call.answer()


@dp.callback_query(F.data == "admin_rejected_files")
async def admin_rejected_files(call: types.CallbackQuery):
    if call.from_user.id not in ADMIN_IDS:
        await call.answer("Unauthorized!", show_alert=True)
        return

    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT 
                f.order_id,
                f.category,
                f.sub_category,
                f.rate,
                f.user_claimed_count,
                f.created_at,
                u.full_name,
                u.username,
                u.user_id
            FROM files f
            JOIN users u ON f.user_id = u.user_id
            WHERE f.status = 'rejected'
            ORDER BY f.created_at DESC
            LIMIT 50
        """) as cursor:
            rows = await cursor.fetchall()

    if not rows:
        await call.message.edit_text(await t(call.from_user.id, "no_rejected_files"))
        await call.answer()
        return

    text = await t(call.from_user.id, "rejected_files_title") + "\n\n"

    for row in rows:
        total = row['rate'] * (row['user_claimed_count'] or 0)
        dt = datetime.datetime.strptime(row['created_at'], "%Y-%m-%d %H:%M:%S")
        date_str = dt.strftime("%d %b %Y, %I:%M %p")

        text += (
            f"order_id_label <code>{row['order_id']}</code>\n"
            f"জমা দেওয়া হয়েছে: {date_str}\n"  # সময় দেখানো হচ্ছে
            f"category_label {row['category']} {row['sub_category'] or ''}\n"
            f"rate_label {row['rate']:.1f} ৳ প্রতি ডেটা\n"
            f"user_claimed {row['user_claimed_count'] or 0}\n"
            f"user_total {total:.1f} ৳\n\n"
            f"name_label {row['full_name'] or 'N/A'}\n"
            f"username_label @{row['username'] or 'None'}\n"
            f"user_id_label <code>{row['user_id']}</code>\n"
            "──────────────────────\n\n"
        )

    kb = [[InlineKeyboardButton(text=await t(call.from_user.id, "back"), callback_data="admin_main")]]

    await call.message.edit_text(text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))
    await call.answer()



@dp.callback_query(F.data.startswith("approve_file_"))
async def approve_file(call: types.CallbackQuery):
    if call.from_user.id not in ADMIN_IDS:
        await call.answer("Unauthorized!", show_alert=True)
        return

    order_id = call.data.split("_")[2]

    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.cursor() as cursor:
            await cursor.execute("SELECT user_id FROM files WHERE order_id = ?", (order_id,))
            row = await cursor.fetchone()
            if not row:
                await call.answer("File not found!", show_alert=True)
                return

            user_id = row['user_id']

            # অ্যাপ্রুভ করো — টাকা যোগ করবা না
            await cursor.execute("UPDATE files SET status = 'approved' WHERE order_id = ?", (order_id,))
            await cursor.execute("UPDATE users SET pending = pending - 1 WHERE user_id = ?", (user_id,))
        await db.commit()

    # ইউজারকে নোটিফাই (টাকা যোগ হয়নি বলে)
    lang = (await get_user(user_id))['language']
    notify_msg = (
        "✅ আপনার ফাইল অ্যাপ্রুভ হয়েছে!\n"
        "পেমেন্ট অ্যাডমিন রিলিজ করলে ব্যালেন্সে যোগ হবে।"
    )

    await bot.send_message(user_id, notify_msg, parse_mode="HTML")

    # অ্যাডমিন মেসেজ আপডেট
    new_text = call.message.text + "\n\n✅ Approved (Payment pending release)"
    await call.message.edit_text(new_text, parse_mode="HTML", reply_markup=None)

    await call.answer("Approved!")


@dp.message(Command("broadcast"), F.from_user.id.in_(ADMIN_IDS))
async def start_broadcast(message: types.Message, state: FSMContext):
    await message.answer(
        "📢 ব্রডকাস্ট শুরু করুন!\n\n"
        "প্রথমে মেসেজের কন্টেন্ট লিখুন বা ছবি/ভিডিও/ফাইল পাঠান।\n"
        "ক্যাপশন দিতে চাইলে টেক্সট লিখে পাঠান।"
    )
    await state.set_state(BroadcastStates.content)
@dp.callback_query(F.data == "help_menu")
async def show_help_menu(call: types.CallbackQuery):
    user_id = call.from_user.id
    
    # ভাষা নেওয়া (তোমার get_user ফাংশন অনুযায়ী)
    user = await get_user(user_id)
    lang = user.get('language', 'bn') if user else 'bn'

    text = await t(user_id, "help_title") + "\n\n"

    kb = [
        [
            InlineKeyboardButton(
                text=await t(user_id, "support_button"),
                url="https://t.me/teamraiyaan"
            )
        ],
        [
            InlineKeyboardButton(
                text=await t(user_id, "method_channel_button"),
                url="https://t.me/+vv2XUn_krNk2YTQ1"
            )
        ],
        [
            InlineKeyboardButton(
                text=await t(user_id, "rules_button"),
                callback_data="show_rules_video"
            )
        ],
        [
            InlineKeyboardButton(
                text=await t(user_id, "back_to_main"),
                callback_data="main_menu"
            )
        ]
    ]

    reply_markup = InlineKeyboardMarkup(inline_keyboard=kb)

    try:
        await call.message.edit_text(
            text=text,
            parse_mode="HTML",
            reply_markup=reply_markup,
            disable_web_page_preview=True
        )
    except TelegramBadRequest:
        # যদি edit না হয় তাহলে নতুন মেসেজ
        await call.message.answer(
            text=text,
            parse_mode="HTML",
            reply_markup=reply_markup,
            disable_web_page_preview=True
        )

    await call.answer()


# টেক্সট, ছবি, ভিডিও, ফাইল যেকোনো একটা পাঠালে
@dp.message(BroadcastStates.content)
async def receive_broadcast_content(message: types.Message, state: FSMContext):
    content_type = message.content_type

    if content_type == types.ContentType.TEXT:
        broadcast_text = message.text
        media_type = "text"
        file_id = None
        caption = broadcast_text  # টেক্সটই ক্যাপশন

    elif content_type == types.ContentType.PHOTO:
        file_id = message.photo[-1].file_id
        media_type = "photo"
        caption = message.caption or "ছবি সহ ব্রডকাস্ট"

    elif content_type == types.ContentType.VIDEO:
        file_id = message.video.file_id
        media_type = "video"
        caption = message.caption or "ভিডিও সহ ব্রডকাস্ট"

    elif content_type == types.ContentType.DOCUMENT:
        file_id = message.document.file_id
        media_type = "document"
        caption = message.caption or "ফাইল সহ ব্রডকাস্ট"

    else:
        await message.answer("শুধু টেক্সট, ছবি, ভিডিও বা ফাইল পাঠান।")
        return

    # ডাটা সেভ
    await state.update_data(
        broadcast_text=broadcast_text if content_type == types.ContentType.TEXT else None,
        file_id=file_id,
        media_type=media_type,
        caption=caption
    )

    confirm_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ সবাইকে পাঠান", callback_data="send_broadcast_now")],
        [InlineKeyboardButton(text="❌ বাতিল", callback_data="cancel_broadcast")]
    ])

    await message.answer(
        f"✅ কন্টেন্ট প্রিভিউ:\n\n{caption}\n\n"
        f"টাইপ: {media_type}\n"
        "এখন পাঠাবেন?",
        reply_markup=confirm_kb
    )
    await state.set_state(BroadcastStates.media_type)  # শেষ স্টেপ

# Confirm বাটন ক্লিক
@dp.callback_query(F.data == "send_broadcast_now")
async def send_broadcast_now(call: types.CallbackQuery, state: FSMContext):
    if call.from_user.id not in ADMIN_IDS:
        await call.answer("Unauthorized!", show_alert=True)
        return

    await call.answer("Broadcast শুরু হয়েছে... (একটু সময় লাগতে পারে)")

    data = await state.get_data()
    media_type = data['media_type']
    file_id = data.get('file_id')
    caption = data.get('caption') or data.get('broadcast_text')

    success = 0
    failed = 0
    total_users = 0

    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("SELECT user_id, language FROM users") as cursor:
            users = await cursor.fetchall()
            total_users = len(users)

    current_date = datetime.datetime.now().strftime("%d %B %Y, %I:%M %p")

    for uid, user_lang in users:
        try:
            header = {
                'bn': "📢 <b>আজকের গুরুত্বপূর্ণ নোটিশ</b>",
                'en': "📢 <b>Important Notice Today</b>",
                'vi': "📢 <b>Thông báo quan trọng hôm nay</b>",
                'ur': "📢 <b>آج کی اہم اطلاع</b>"
            }.get(user_lang or 'bn', "📢 <b>Important Notice Today</b>")

            full_caption = (
                f"{header}\n\n"
                f"📅 <i>{current_date}</i>\n\n"
                f"{caption}\n\n"
                "🔥 দ্রুত Submit করে Earnings বাড়ান!\n"
                "📢 চ্যানেলে জয়েন করুন: https://t.me/genzinternational\n"
                "💬 কোনো সমস্যা হলে এডমিনকে মেসেজ করুন"
            )

            if media_type == "text":
                await bot.send_message(uid, full_caption, parse_mode="HTML", disable_web_page_preview=True)
            elif media_type == "photo":
                await bot.send_photo(uid, file_id, caption=full_caption, parse_mode="HTML")
            elif media_type == "video":
                await bot.send_video(uid, file_id, caption=full_caption, parse_mode="HTML")
            elif media_type == "document":
                await bot.send_document(uid, file_id, caption=full_caption, parse_mode="HTML")

            success += 1
        except Exception:
            failed += 1

    result_text = (
        "✅ <b>ব্রডকাস্ট সম্পন্ন হয়েছে!</b>\n\n"
        f"👥 মোট ইউজার: <b>{total_users}</b>\n"
        f"✅ সফলভাবে পাঠানো: <b>{success}</b>\n"
        f"❌ পাঠানো যায়নি: <b>{failed}</b> (ব্লক করেছে বা বট বন্ধ)"
    )

    await call.message.edit_text(result_text, parse_mode="HTML")
    await state.clear()
    await call.answer("Broadcast sent!")

# Cancel বাটন
@dp.callback_query(F.data == "cancel_broadcast")
async def cancel_broadcast(call: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await call.message.edit_text("ব্রডকাস্ট বাতিল করা হয়েছে।")
    await call.answer()

# Admin Broadcast - Callback Query Handler
@dp.callback_query(F.data == "admin_broadcast")
async def admin_broadcast(call: types.CallbackQuery):
    if call.from_user.id not in ADMIN_IDS:
        await call.answer("Unauthorized!", show_alert=True)
        return

    lang = (await get_user(call.from_user.id))['language']

    text = (
        "📢 <b>ব্রডকাস্ট মেসেজ পাঠান</b>\n\n"
        "যে মেসেজ সবাইকে পাঠাতে চান, সেটা লিখে <u>এই মেসেজের রিপ্লাই</u> দিন।\n\n"
        "উদাহরণ:\n"
        "আজ থেকে Niva Coin রেট ৮ টাকা। সবাই দ্রুত Submit করুন!\n\n"
        "কমান্ড দিয়ে চাইলে: <code>/broadcast</code> আপনার মেসেজ"
    )

    kb = [[InlineKeyboardButton(text=await t(call.from_user.id, "back"), callback_data="admin_main")]]

    try:
        await call.message.edit_text(text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))
    except TelegramBadRequest:
        pass

    await call.answer()


# Admin Settings - Callback Query Handler
@dp.callback_query(F.data == "admin_settings")
async def admin_settings(call: types.CallbackQuery):
    if call.from_user.id not in ADMIN_IDS:
        await call.answer("Unauthorized!", show_alert=True)
        return

    lang = (await get_user(call.from_user.id))['language']

    text = await t(call.from_user.id, "settings_header")  # অ্যাডমিন সেটিংস হেডার

    kb = [
        [InlineKeyboardButton(text="🌐 Change Language", callback_data="change_language")],
        [InlineKeyboardButton(text="🔧 Bot Toggles", callback_data="admin_toggles")],
        [InlineKeyboardButton(text="⚙️ Other Settings", callback_data="admin_other_settings")],  # ভবিষ্যতে যোগ করতে পারো
        [InlineKeyboardButton(text=await t(call.from_user.id, "back"), callback_data="admin_main")]
    ]

    reply_markup = InlineKeyboardMarkup(inline_keyboard=kb)

    try:
        await call.message.edit_text(text, parse_mode="HTML", reply_markup=reply_markup)
    except TelegramBadRequest:
        pass

    await call.answer()


# Back to Admin Main - Callback Query Handler
@dp.callback_query(F.data == "admin_main")
async def back_to_admin_main(call: types.CallbackQuery):
    if call.from_user.id not in ADMIN_IDS:
        await call.answer("Unauthorized!", show_alert=True)
        return

    lang = (await get_user(call.from_user.id))['language']

    text = "🔧 <b>অ্যাডমিন প্যানেল</b>"

    try:
        await call.message.edit_text(text, reply_markup=await admin_main_menu(lang))
    except TelegramBadRequest:
        pass

    await call.answer()

@dp.message(Command("help"))
async def help_command(message: types.Message):
    await message.answer(await t(message.from_user.id, "help_text"), reply_markup=await main_menu(message.from_user.id))


@dp.message(Command("myrate"))
async def my_rate(message: types.Message):
    # today_rate-এর মতোই কোড, ভাষা + কারেন্সি সাপোর্ট সহ
    await today_rate(types.CallbackQuery(id="myrate", from_user=message.from_user, chat_instance="", data="today_rate", message=message))


@dp.callback_query(F.data == "myrate_refresh")
async def myrate_refresh(call: types.CallbackQuery):
    await today_rate(call)
@dp.message(Command("mystats"))
@dp.callback_query(F.data == "mystats")
async def my_stats(event: types.Message | types.CallbackQuery):
    if isinstance(event, types.CallbackQuery):
        message = event.message
        user_id = event.from_user.id
        await event.answer()
    else:
        message = event
        user_id = event.from_user.id

    user = await get_user(user_id)
    if not user:
        text = await t(user_id, "user_not_found")
        kb = back_home_kb()
        if isinstance(event, types.CallbackQuery):
            await message.edit_text(text, reply_markup=kb)
        else:
            await message.answer(text, reply_markup=kb)
        return

    lang = user['language']
    use_usd = lang != 'bn'
    currency = '$' if use_usd else '৳'

    # ডেটা আনপ্যাক
    pending = user['pending']
    reported = user['reported']
    approved = user['approved']
    rejected = user['rejected']
    earnings_bdt = user['earnings_bdt'] or 0
    earnings_usd = user['earnings_usd'] or 0
    earnings = earnings_usd if use_usd else earnings_bdt
    referral_count = user.get('referral_count', 0)

    # উইথড্র স্ট্যাটস
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT COUNT(*) as count, COALESCE(SUM(amount_bdt), 0) as total FROM withdraw_requests WHERE user_id = ? AND status = 'pending'", (user_id,)) as cursor:
            pending_wd = await cursor.fetchone()
        async with db.execute("SELECT COALESCE(SUM(amount_bdt), 0) as total FROM withdraw_requests WHERE user_id = ? AND status = 'approved'", (user_id,)) as cursor:
            paid_wd = await cursor.fetchone()

    pending_wd_count = pending_wd['count']
    pending_wd_amount = pending_wd['total']
    paid_wd_amount = paid_wd['total']

    text = await t(user_id, "my_stats_header") + "\n\n"

    text += await t(user_id, "balance_label") + f" <b>{earnings}{currency}</b>\n\n"

    text += "<b>" + await t(user_id, "withdraw_stats") + "</b>\n"
    text += await t(user_id, "pending_withdraws") + f" <b>{pending_wd_count}</b>\n"
    text += await t(user_id, "pending_amount") + f" <b>{pending_wd_amount}{currency}</b>\n"
    text += await t(user_id, "total_paid") + f" <b>{paid_wd_amount}{currency}</b>\n\n"

    text += "<b>" + await t(user_id, "file_stats") + "</b>\n"
    text += await t(user_id, "pending") + f" <b>{pending}</b>\n"
    text += await t(user_id, "reported") + f" <b>{reported}</b>\n"
    text += await t(user_id, "approved") + f" <b>{approved}</b>\n"
    text += await t(user_id, "rejected") + f" <b>{rejected}</b>\n\n"

    text += "<b>" + await t(user_id, "referral") + "</b>\n"
    text += await t(user_id, "referred_users") + f" <b>{referral_count}</b>\n"

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=await t(user_id, "withdraw"), callback_data="withdraw_start")],
        [InlineKeyboardButton(text=await t(user_id, "today_rate"), callback_data="today_rate")],
        [InlineKeyboardButton(text=await t(user_id, "refresh"), callback_data="mystats")],
        [InlineKeyboardButton(text=await t(user_id, "home"), callback_data="main_menu")]
    ])

    if isinstance(event, types.CallbackQuery):
        await message.edit_text(text, parse_mode="HTML", reply_markup=kb)
    else:
        await message.answer(text, parse_mode="HTML", reply_markup=kb)


@dp.message(Command("userstats"), F.from_user.id.in_(ADMIN_IDS))
async def admin_user_stats(message: types.Message):
    try:
        args = message.text.split()
        if len(args) < 2:
            await message.answer(await t(message.from_user.id, "userstats_usage"))
            return

        target_id = int(args[1])
        user = await get_user(target_id)

        if not user:
            await message.answer(await t(message.from_user.id, "user_not_found"))
            return

        lang = user['language']
        use_usd = lang != 'bn'
        currency = '$' if use_usd else '৳'
        earnings = user['earnings_usd'] if use_usd else user['earnings_bdt']

        referral_count = user.get('referral_count', 0)
        referrer = user.get('referrer', 'None')

        # উইথড্র স্ট্যাটস
        async with aiosqlite.connect(DB_NAME) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute("SELECT COUNT(*) as count, COALESCE(SUM(amount_bdt), 0) as total FROM withdraw_requests WHERE user_id = ? AND status = 'pending'", (target_id,)) as cursor:
                pending_wd = await cursor.fetchone()
            async with db.execute("SELECT COALESCE(SUM(amount_bdt), 0) as total FROM withdraw_requests WHERE user_id = ? AND status = 'approved'", (target_id,)) as cursor:
                paid_wd = await cursor.fetchone()

        stats_text = await t(message.from_user.id, "admin_user_stats_header") + "\n\n"
        stats_text += f"🆔 <b>ID:</b> <code>{target_id}</code>\n"
        stats_text += f"👤 <b>Name:</b> {user['full_name']}\n"
        stats_text += f"@{user['username'] or 'None'}\n"
        stats_text += f"🌍 <b>Language:</b> {lang.upper()}\n\n"

        stats_text += f"💰 <b>Balance:</b> {earnings}{currency}\n\n"

        stats_text += "<b>Withdraw Stats</b>\n"
        stats_text += f"Pending: {pending_wd['count']} ({pending_wd['total']}{currency})\n"
        stats_text += f"Paid: {paid_wd['total']}{currency}\n\n"

        stats_text += "<b>File Stats</b>\n"
        stats_text += f"Pending: {user['pending']}\n"
        stats_text += f"Reported: {user['reported']}\n"
        stats_text += f"Approved: {user['approved']}\n"
        stats_text += f"Rejected: {user['rejected']}\n\n"

        stats_text += "<b>Referral</b>\n"
        stats_text += f"Referred: {referral_count}\n"
        stats_text += f"Referrer ID: {referrer}\n"

        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Pending Withdraws", callback_data=f"admin_pendingwd_{target_id}")],
            [InlineKeyboardButton(text="File History", callback_data=f"admin_files_{target_id}")],
            [InlineKeyboardButton(text="Copy User ID", callback_data=f"copyid_{target_id}")],
            [InlineKeyboardButton(text="Back", callback_data="main_menu")]
        ])

        await message.answer(stats_text, parse_mode="HTML", reply_markup=kb)

    except ValueError:
        await message.answer(await t(message.from_user.id, "invalid_user_id"))
    except Exception as e:
        await message.answer(await t(message.from_user.id, "error_occurred"))
        print(f"Admin User Stats Error: {e}")


@dp.message(Command("rules"))
async def rules(message: types.Message):
    user_id = message.from_user.id
    rules_text = await t(user_id, "bot_rules")
    kb = back_home_kb()
    await message.answer(rules_text, parse_mode="HTML", reply_markup=kb)


@dp.message(Command("invite"))
async def invite_command(message: types.Message):
    user_id = message.from_user.id
    lang = (await get_user(user_id))['language']

    bot_info = await bot.get_me()
    ref_link = f"https://t.me/{bot_info.username}?start={user_id}"

    referral_count = (await get_user(user_id)).get('referral_count', 0)

    invite_text = (
        await t(user_id, "invite_header") + "\n\n" +
        await t(user_id, "your_link") + f" <code>{ref_link}</code>\n\n" +
        await t(user_id, "total_referred") + f" <b>{referral_count}</b>\n" +
        await t(user_id, "referral_bonus_info")
    )

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=await t(user_id, "share_link"), url=f"https://t.me/share/url?url={ref_link}")],
        [InlineKeyboardButton(text=await t(user_id, "home"), callback_data="main_menu")]
    ])

    await message.answer(invite_text, parse_mode="HTML", reply_markup=kb)


@dp.message(Command("trackorder"), F.from_user.id.in_(ADMIN_IDS))
async def admin_track_order(message: types.Message):
    try:
        order_id = message.text.split()[1].upper()

        async with aiosqlite.connect(DB_NAME) as db:
            db.row_factory = aiosqlite.Row

            # ফাইল চেক
            async with db.execute("""
                SELECT f.*, u.full_name, u.username
                FROM files f
                JOIN users u ON f.user_id = u.user_id
                WHERE f.order_id = ?
            """, (order_id,)) as cursor:
                file_row = await cursor.fetchone()

            if file_row:
                user_id = file_row['user_id']
                lang = (await get_user(user_id))['language']
                use_usd = lang != 'bn'
                currency = '$' if use_usd else '৳'
                amount = file_row['rate'] * file_row['data_count']

                date_str = datetime.datetime.strptime(file_row['created_at'], "%Y-%m-%d %H:%M:%S").strftime("%d %b %Y, %I:%M %p")

                text = (
                    await t(message.from_user.id, "file_order_details") + "\n\n" +
                    f"Order ID: <code>{order_id}</code>\n" +
                    f"Date: {date_str}\n" +
                    f"User: {file_row['full_name']} | @{file_row['username'] or 'None'} | <code>{user_id}</code>\n" +
                    f"Category: {file_row['category']} - {file_row['sub_category']}\n" +
                    f"Data: {file_row['data_count']} × {file_row['rate']} = <b>{amount}{currency}</b>\n" +
                    f"Status: <b>{file_row['status']}</b>"
                )

                kb = []
                if file_row['status'] == 'pending':
                    kb.append([
                        InlineKeyboardButton(text="Approve", callback_data=f"approve_{order_id}"),
                        InlineKeyboardButton(text="Reject", callback_data=f"reject_{order_id}")
                    ])
                elif file_row['status'] == 'reported':
                    kb.append([InlineKeyboardButton(text="Release", callback_data=f"release_btn_{order_id}")])

                kb.append([InlineKeyboardButton(text="View Profile", callback_data=f"admin_viewuser_{user_id}")])
                kb.append([InlineKeyboardButton(text="Copy Order ID", callback_data=f"copyorder_{order_id}")])
                kb.append([InlineKeyboardButton(text="Back", callback_data="main_menu")])

                await message.answer(text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))
                return

            # উইথড্র চেক
            async with db.execute("""
                SELECT w.*, u.full_name, u.username
                FROM withdraw_requests w
                JOIN users u ON w.user_id = u.user_id
                WHERE w.order_id = ?
            """, (order_id,)) as cursor:
                wd_row = await cursor.fetchone()

            if wd_row:
                user_id = wd_row['user_id']
                lang = (await get_user(user_id))['language']
                use_usd = lang != 'bn'
                currency = '$' if use_usd else '৳'
                amount = wd_row['amount_usd'] if use_usd else wd_row['amount_bdt']

                date_str = datetime.datetime.strptime(wd_row['requested_at'], "%Y-%m-%d %H:%M:%S").strftime("%d %b %Y, %I:%M %p")

                text = (
                    await t(message.from_user.id, "withdraw_order_details") + "\n\n" +
                    f"Order ID: <code>{order_id}</code>\n" +
                    f"Date: {date_str}\n" +
                    f"User: {wd_row['full_name']} | @{wd_row['username'] or 'None'} | <code>{user_id}</code>\n" +
                    f"Method: {wd_row['method'].upper()} - <code>{wd_row['number']}</code>\n" +
                    f"Amount: <b>{amount}{currency}</b>\n" +
                    f"Status: <b>{wd_row['status']}</b>"
                )

                kb = []
                if wd_row['status'] == 'pending':
                    kb.append([
                        InlineKeyboardButton(text="Approve", callback_data=f"admin_approvewd_{user_id}_{order_id}"),
                        InlineKeyboardButton(text="Reject", callback_data=f"admin_rejectwd_{user_id}_{order_id}")
                    ])

                kb.append([InlineKeyboardButton(text="View Profile", callback_data=f"admin_viewuser_{user_id}")])
                kb.append([InlineKeyboardButton(text="Copy Order ID", callback_data=f"copyorder_{order_id}")])
                kb.append([InlineKeyboardButton(text="Back", callback_data="main_menu")])

                await message.answer(text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))
                return

            await message.answer(await t(message.from_user.id, "order_not_found", order_id=order_id))

    except IndexError:
        await message.answer(await t(message.from_user.id, "trackorder_usage"))
    except Exception as e:
        await message.answer(await t(message.from_user.id, "error_occurred"))
        print(f"Admin Track Error: {e}")
async def admin_multi_release(message: types.Message):
    if message.from_user.id not in ADMIN_IDS:
        return

    lines = message.text.splitlines()[1:]  # /release এর পরের লাইনগুলো
    if not lines:
        await message.answer(
            await t(message.from_user.id, "multi_release_usage"),
            parse_mode="HTML"
        )
        return

    success_count = 0
    failed = []

    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row

        for line in lines:
            line = line.strip()
            if not line:
                continue

            parts = line.split()
            if len(parts) != 2:
                failed.append(f"{line} → ভুল ফরম্যাট")
                continue

            order_id = parts[0].upper()
            try:
                quantity = int(parts[1])
                if quantity <= 0:
                    raise ValueError
            except ValueError:
                failed.append(f"{order_id} → পরিমাণ সঠিক সংখ্যা হতে হবে")
                continue

            async with db.execute("""
                SELECT user_id, rate, data_count, status 
                FROM files WHERE order_id = ? AND status = 'reported'
            """, (order_id,)) as cursor:
                row = await cursor.fetchone()

            if not row:
                failed.append(f"{order_id} → রিপোর্টের অপেক্ষায় নেই বা পাওয়া যায়নি")
                continue

            if quantity > row['data_count']:
                failed.append(f"{order_id} → পরিমাণ সর্বোচ্চ {row['data_count']} হতে পারে")
                continue

            amount = row['rate'] * quantity

            # আপডেট
            await db.execute("""
                UPDATE users 
                SET earnings_bdt = earnings_bdt + ?, reported = reported - 1, approved = approved + 1 
                WHERE user_id = ?
            """, (amount, row['user_id']))

            await db.execute("UPDATE files SET status = 'approved', data_count = ? WHERE order_id = ?", (quantity, order_id))

            # ইউজারকে নোটিফিকেশন (ভাষা + কারেন্সি)
            lang = (await get_user(row['user_id']))['language']
            currency = '$' if lang != 'bn' else '৳'
            current_date = datetime.datetime.now().strftime("%d %b %Y, %I:%M %p")

            notify_msg = (
                await t(row['user_id'], "payment_released") + "\n\n" +
                await t(row['user_id'], "order_id_label") + f" <code>{order_id}</code>\n" +
                await t(row['user_id'], "released_quantity") + f" <b>{quantity}</b>\n" +
                await t(row['user_id'], "approved_amount") + f" <b>{amount}{currency}</b>\n" +
                await t(row['user_id'], "submitted_at") + f" {current_date}"
            )

            copy_kb = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text=await t(row['user_id'], "copy_order_id"), callback_data=f"copyorder_{order_id}")]
            ])

            try:
                await bot.send_message(row['user_id'], notify_msg, parse_mode="HTML", reply_markup=copy_kb)
            except:
                pass

            success_count += 1

        await db.commit()

    # এডমিনকে রিপোর্ট
    result_text = await t(message.from_user.id, "multi_release_success", count=success_count)
    if failed:
        result_text += "\n\n" + await t(message.from_user.id, "failed_list") + "\n" + "\n".join(f"• {f}" for f in failed)

    await message.answer(result_text, parse_mode="HTML")


@dp.message(Command("addbalance"), F.from_user.id.in_(ADMIN_IDS))
async def manual_add_balance(message: types.Message):
    try:
        args = message.text.split()
        if len(args) != 3:
            raise ValueError

        user_id = int(args[1])
        amount = float(args[2])
        if amount <= 0:
            raise ValueError
    except:
        await message.answer(await t(message.from_user.id, "addbalance_usage"), parse_mode="HTML")
        return

    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT full_name, earnings_bdt FROM users WHERE user_id = ?", (user_id,)) as cursor:
            user_row = await cursor.fetchone()

        if not user_row:
            await message.answer(await t(message.from_user.id, "user_not_found"))
            return

        new_balance = user_row['earnings_bdt'] + amount
        await db.execute("UPDATE users SET earnings_bdt = ? WHERE user_id = ?", (new_balance, user_id))
        await db.commit()

    # ইউজারকে নোটিফিকেশন
    try:
        await bot.send_message(
            user_id,
            await t(user_id, "balance_added") + f"\n\n" +
            await t(user_id, "added_amount") + f" <b>{amount} ৳</b>\n" +
            await t(user_id, "new_balance") + f" <b>{new_balance} ৳</b>",
            parse_mode="HTML"
        )
    except:
        pass

    await message.answer(
        await t(message.from_user.id, "addbalance_success") + "\n\n" +
        f"👤 {user_row['full_name']} (<code>{user_id}</code>)\n" +
        f"💰 +{amount} ৳ → নতুন ব্যালেন্স: <b>{new_balance} ৳</b>",
        parse_mode="HTML"
    )




@dp.message(Command("admin"))
async def cmd_admin(message: types.Message):
    user_id = message.from_user.id
    print(f"Admin command by: {user_id}")
    
    if user_id != YOUR_ADMIN_ID:  # ← এখানে তোমার ID হার্ডকোড করো
        await message.answer("Not admin.")
        return
    
    lang = 'bn'  # অথবা get_user থেকে নাও
    markup = await admin_main_menu(lang)
    await message.answer("Admin Menu (Test)", reply_markup=markup)

@dp.message(Command("setrate"), F.from_user.id.in_(ADMIN_IDS))
async def set_rate(message: types.Message):
    lines = message.text.splitlines()[1:]
    if not lines:
        await message.answer(await t(message.from_user.id, "setrate_usage"))
        return

    # উন্নত ক্যাটাগরি ম্যাপিং — কীওয়ার্ড ম্যাচ করে অটো ডিটেক্ট
    cat_keywords = {
        "Webmail": ["webmail", "00friend"],
        "Anymail": ["anymail"],
        "Number": ["number", "num"],
        "PC Clone Cookies": ["pc clone", "clone", "6155", "6156", "1000x"],
        "Instagram Cookies": ["instagram cookies", "ig cookies"],
        "Instagram 2FA": ["instagram 2fa", "ig 2fa"],
        "Niva Coin": ["niva"],
        "NS Coin": ["ns"],
        "Topfollow": ["topfollow", "top follow"],
        "Riva Coin": ["riva"],
        "Nitra Coin": ["nitra"],
        "Hotmail 00friend": ["hotmail 00friend", "hm00frnd"],
        "Hotmail 30+ friend": ["hotmail 30+ friend", "30+ friend", "hm30frnd"],
        "Gmail Files": ["gmail files", "gmail"],
        "Random Gmail": ["random gmail", "random"],
        "Other Files": ["other", "others"]
    }

    # ডিসপ্লে নাম ম্যাপ (Today Rate-এ দেখানোর জন্য)
    display_map = {
        "Webmail": "Facebook Webmail",
        "Anymail": "Facebook Anymail",
        "Number": "Facebook Number",
        "PC Clone Cookies": "Facebook PC Clone Cookies",
        "Instagram Cookies": "Instagram Cookies",
        "Instagram 2FA": "Instagram 2FA",
        "Niva Coin": "Niva Coin",
        "NS Coin": "NS Coin",
        "Topfollow": "Topfollow Coin",
        "Riva Coin": "Riva Coin",
        "Nitra Coin": "Nitra Coin",
        "Hotmail 30+ friend": "Hotmail 30+ friend",
        "Hotmail 00friend": "Hotmail 00friend",
        "Gmail Files": "Gmail Files",
        "Random Gmail": "Random Gmail",
        "Other Files": "Other Files"
    }

    updated = []
    skipped = []
    current_full_date = datetime.datetime.now().strftime("%d %B %Y, %I:%M %p")

    async with aiosqlite.connect(DB_NAME) as db:
        # প্রতিবার সব পুরোনো রেট মুছে ফেলো
        await db.execute("DELETE FROM rates")
        await db.commit()

        for line in lines:
            line = line.strip().lower()
            if not line or '=' not in line:
                skipped.append(f"{line} → ফরম্যাট ভুল")
                continue

            cat_part, value_part = line.split('=', 1)
            cat_part = cat_part.strip()

            # ক্যাটাগরি ডিটেক্ট
            matched_key = None
            for key, keywords in cat_keywords.items():
                if any(kw in cat_part for kw in keywords):
                    matched_key = key
                    break

            if not matched_key:
                skipped.append(f"{cat_part} → ক্যাটাগরি ম্যাচ হয়নি")
                continue

            db_category = matched_key.replace(" ", "_")
            display_name = display_map[matched_key]

            parts = [p.strip() for p in value_part.split('|')]
            try:
                rate_bdt = float(parts[0])
            except:
                skipped.append(f"{cat_part} → রেট সংখ্যা নয়")
                continue

            format_text = parts[1] if len(parts) > 1 else "UID | Pass"
            last_time = parts[2] if len(parts) > 2 else None
            report_time = parts[3] if len(parts) > 3 else "24 Hours"

            # নতুন রেট ঢোকাও
            await db.execute("""
                INSERT INTO rates
                (category, sub_category, rate_bdt, display_name, format_text, last_time, report_time, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, DATETIME('now'))
            """, (
                db_category.split('_')[0] if '_' in db_category else db_category,
                db_category.split('_')[1] if '_' in db_category else None,
                rate_bdt,
                display_name,
                format_text,
                last_time,
                report_time
            ))

            updated.append((display_name, rate_bdt, format_text, last_time or "N/A", report_time))

        await db.commit()

    if not updated:
        await message.answer(await t(message.from_user.id, "no_rates_updated"))
        return

    # ব্রডকাস্ট টেক্সট
    broadcast_text = (
        f"📅 <b>রেট আপডেট: {current_full_date}</b>\n\n"
        "💎 <b>সবাই Submit শুরু করুন!</b> 💎\n\n"
    )

    USD_RATE = 124
    for cat, rate, fmt, lt, rt in updated:
        usd = round(rate / USD_RATE, 2)
        broadcast_text += (
            f"<b>{cat}</b>\n"
            f"💸 রেট: <b>{rate} ৳ (${usd} USD)</b>\n"
            f"📄 ফরম্যাট: <b>{fmt}</b>\n"
            f"⏰ লাস্ট টাইম: <b>{lt}</b>\n"
            f"📊 রিপোর্ট টাইম: <b>{rt}</b>\n\n"
        )

    broadcast_text += (
        "🔥 Submit করে দ্রুত Earnings বাড়ান!\n\n"
        "📢 চ্যানেলে জয়েন করুন: https://t.me/genzinternational\n"
        "💬 কোনো সমস্যা হলে এডমিনকে মেসেজ করুন"
    )

    success = 0
    failed = 0
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("SELECT user_id FROM users") as cursor:
            users = await cursor.fetchall()

    for (uid,) in users:
        try:
            await bot.send_message(uid, broadcast_text, parse_mode="HTML", disable_web_page_preview=True)
            success += 1
        except:
            failed += 1

    result = await t(message.from_user.id, "setrate_success", success=success, total=len(users))
    if failed:
        result += f"\n\n⚠️ {failed} জনকে পাঠানো যায়নি (ব্লক করেছে)"
    if skipped:
        result += "\n\n❌ স্কিপ করা লাইন:\n" + "\n".join(skipped)

    await message.answer(result, parse_mode="HTML")


@dp.callback_query(F.data == "otp_menu")
async def otp_menu_handler(call: types.CallbackQuery):
    user_id = call.from_user.id
    
    # Optional: ইউজারকে একটা ছোট মেসেজ দেখাতে চাইলে (যেমন "Redirecting..." বা কোনো টেক্সট)
    # await call.message.edit_text("Redirecting to OTP Number GenZ...", reply_markup=None)
    
    # সরাসরি লিঙ্কে পাঠানোর জন্য URL বাটন
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="🔗 Go to OTP Number GenZ",
                url="https://t.me/otpnumbergenz"
            )
        ],
        [
            InlineKeyboardButton(
                text=await t(user_id, "back"),
                callback_data="main_menu"  # অথবা তোমার আগের মেনুতে ফেরত যাওয়ার জন্য
            )
        ]
    ])
    
    # মেসেজ এডিট করে নতুন বাটন দেখাও (অথবা নতুন মেসেজ পাঠাতে পারো)
    try:
        await call.message.edit_text(
            "Click the button below to open OTP Number GenZ:",
            reply_markup=kb,
            parse_mode="HTML"
        )
    except TelegramBadRequest:
        # যদি একই মেসেজ হয় তাহলে নতুন মেসেজ পাঠাও
        await call.message.answer(
            "Click the button below to open OTP Number GenZ:",
            reply_markup=kb,
            parse_mode="HTML"
        )
    
    await call.answer()  # ক্লিকের loading অ্যানিমেশন বন্ধ করতে

@dp.message(Command("profile"))
async def profile_command(message: types.Message):
    user_id = message.from_user.id
    user = await get_user(user_id)
    if not user:
        await message.answer(await t(user_id, "profile_not_found"))
        return

    lang = user['language']
    currency = '$' if lang != 'bn' else '৳'
    earnings = user['earnings_usd'] if lang != 'bn' else user['earnings_bdt']

    profile_text = (
        await t(user_id, "profile_header") + "\n\n" +
        f"🆔 <b>ID:</b> <code>{user_id}</code>\n" +
        f"👤 <b>Name:</b> {user['full_name']}\n" +
        f"@{user['username'] or 'None'}\n" +
        f"🌍 <b>Language:</b> {lang.upper()}\n\n" +
        f"💰 <b>Balance:</b> {earnings}{currency}\n\n" +
        f"Pending: {user['pending']} | Reported: {user['reported']}\n" +
        f"Approved: {user['approved']} | Rejected: {user['rejected']}\n\n" +
        f"Referred: {user.get('referral_count', 0)} users"
    )

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=await t(user_id, "balance"), callback_data="balance_menu")],
        [InlineKeyboardButton(text=await t(user_id, "my_files"), callback_data="files_menu")],
        [InlineKeyboardButton(text=await t(user_id, "referral"), callback_data="referral")],
        [InlineKeyboardButton(text=await t(user_id, "home"), callback_data="main_menu")]
    ])

    await message.answer(profile_text, parse_mode="HTML", reply_markup=kb)


@dp.message(Command("profile"), F.from_user.id.in_(ADMIN_IDS))
async def admin_profile(message: types.Message):
    try:
        target_id = int(message.text.split()[1])
    except:
        await message.answer(await t(message.from_user.id, "admin_profile_usage"))
        return

    user = await get_user(target_id)
    if not user:
        await message.answer(await t(message.from_user.id, "user_not_found"))
        return

    lang = user['language']
    currency = '$' if lang != 'bn' else '৳'
    earnings = user['earnings_usd'] if lang != 'bn' else user['earnings_bdt']

    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT order_id, created_at FROM files WHERE user_id = ? AND status = 'pending' ORDER BY created_at DESC LIMIT 5", (target_id,)) as cursor:
            pending_files = await cursor.fetchall()
        async with db.execute("SELECT order_id, created_at FROM files WHERE user_id = ? AND status = 'reported' ORDER BY created_at DESC LIMIT 5", (target_id,)) as cursor:
            reported_files = await cursor.fetchall()
        async with db.execute("SELECT order_id, requested_at FROM withdraw_requests WHERE user_id = ? AND status = 'pending' ORDER BY requested_at DESC LIMIT 5", (target_id,)) as cursor:
            pending_wd = await cursor.fetchall()

    profile_text = await t(message.from_user.id, "admin_profile_header") + "\n\n"
    profile_text += f"🆔 <code>{target_id}</code> | {user['full_name']} | @{user['username'] or 'None'}\n"
    profile_text += f"Language: {lang.upper()} | Balance: {earnings}{currency}\n\n"
    profile_text += f"Pending: {user['pending']} | Reported: {user['reported']} | Approved: {user['approved']} | Rejected: {user['rejected']}\n"
    profile_text += f"Referred: {user.get('referral_count', 0)}\n\n"

    if pending_files:
        profile_text += "Pending Files:\n"
        for row in pending_files:
            profile_text += f"• <code>{row['order_id']}</code> ({row['created_at'][:10]})\n"

    if reported_files:
        profile_text += "\nReported Files:\n"
        for row in reported_files:
            profile_text += f"• <code>{row['order_id']}</code> ({row['created_at'][:10]})\n"

    if pending_wd:
        profile_text += "\nPending Withdraws:\n"
        for row in pending_wd:
            profile_text += f"• <code>{row['order_id']}</code> ({row['requested_at'][:10]})\n"

    kb = [
        [InlineKeyboardButton(text="Copy User ID", callback_data=f"copyid_{target_id}")],
        [InlineKeyboardButton(text="Back", callback_data="main_menu")]
    ]
    reply_markup = InlineKeyboardMarkup(inline_keyboard=kb)

    await message.answer(profile_text, parse_mode="HTML", reply_markup=reply_markup)



@dp.message(Command("stats"), F.from_user.id.in_(ADMIN_IDS))
async def bot_stats(message: types.Message):
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("SELECT COUNT(*) FROM users") as cursor:
            total_users = (await cursor.fetchone())[0]
        async with db.execute("SELECT COALESCE(SUM(earnings_bdt), 0) FROM users") as cursor:
            total_earnings = (await cursor.fetchone())[0]
        async with db.execute("SELECT COUNT(*) FROM files WHERE status = 'pending'") as cursor:
            pending_files = (await cursor.fetchone())[0]
        async with db.execute("SELECT COUNT(*) FROM files WHERE status = 'reported'") as cursor:
            reported_files = (await cursor.fetchone())[0]
        async with db.execute("SELECT COUNT(*) FROM withdraw_requests WHERE status = 'pending'") as cursor:
            pending_wd = (await cursor.fetchone())[0]
        async with db.execute("SELECT COALESCE(SUM(amount_bdt), 0) FROM withdraw_requests WHERE status = 'approved'") as cursor:
            total_payout = (await cursor.fetchone())[0]

    text = await t(message.from_user.id, "bot_stats_header") + "\n\n"
    text += f"👥 Total Users: <b>{total_users}</b>\n"
    text += f"💰 Total Earnings: <b>{total_earnings} ৳</b>\n"
    text += f"📁 Pending Files: <b>{pending_files}</b>\n"
    text += f"⏳ Reported Files: <b>{reported_files}</b>\n"
    text += f"💸 Pending Withdraws: <b>{pending_wd}</b>\n"
    text += f"📤 Total Payout: <b>{total_payout} ৳</b>"

    await message.answer(text, parse_mode="HTML")


@dp.message(Command("adminhelp"), F.from_user.id.in_(ADMIN_IDS))
async def admin_help(message: types.Message):
    await message.answer(await t(message.from_user.id, "admin_help_text"), parse_mode="HTML", disable_web_page_preview=True)


@dp.message(Command("toggle"), F.from_user.id.in_(ADMIN_IDS))
async def toggle_category_start(message: types.Message, state: FSMContext):
    try:
        args = message.text.split()
        if len(args) != 3:
            await message.answer(await t(message.from_user.id, "toggle_usage"))
            return

        full_cat = args[1]
        action = args[2].lower()

        if action not in ["on", "off"]:
            await message.answer(await t(message.from_user.id, "toggle_on_off_only"))
            return

        async with aiosqlite.connect(DB_NAME) as db:
            if action == "off":
                await db.execute("DELETE FROM toggles WHERE item = ?", (f"upload_{full_cat}",))
                await db.commit()
                await message.answer(await t(message.from_user.id, "category_disabled", category=full_cat.replace('_', ' ')))
                return

            # অন করা
            await db.execute("INSERT OR REPLACE INTO toggles (item, enabled) VALUES (?, 1)", (f"upload_{full_cat}",))
            await db.commit()

            await state.update_data(toggle_cat=full_cat)
            await state.set_state(AdminStates.toggle_rate)
            await message.answer(await t(message.from_user.id, "category_enabled", category=full_cat.replace('_', ' ')) + "\n\n💰 রেট লিখুন:")

    except Exception as e:
        await message.answer(await t(message.from_user.id, "error_occurred"))
        print(e)


@dp.message(AdminStates.toggle_rate)
async def toggle_get_rate(message: types.Message, state: FSMContext):
    try:
        rate = float(message.text.strip())
        if rate < 0:
            raise ValueError
    except:
        await message.answer(await t(message.from_user.id, "invalid_rate"))
        return

    await state.update_data(toggle_rate=rate)
    await state.set_state(AdminStates.toggle_format)
    await message.answer(f"✅ রেট: {rate} ৳\n\n📄 ফরম্যাট লিখুন:")


@dp.message(AdminStates.toggle_format)
async def toggle_get_format(message: types.Message, state: FSMContext):
    format_text = message.text.strip()
    if not format_text:
        await message.answer(await t(message.from_user.id, "format_required"))
        return

    await state.update_data(toggle_format=format_text)
    await state.set_state(AdminStates.toggle_last_time)
    await message.answer(f"✅ ফরম্যাট: {format_text}\n\n⏰ লাস্ট টাইম লিখুন (ডিফল্ট: 11:00 PM BD):")


@dp.message(AdminStates.toggle_last_time)
async def toggle_get_last_time(message: types.Message, state: FSMContext):
    last_time = message.text.strip() or "11:00 PM BD"
    await state.update_data(toggle_last_time=last_time)
    await state.set_state(AdminStates.toggle_report_time)
    await message.answer(f"✅ লাস্ট টাইম: {last_time}\n\n📊 রিপোর্ট টাইম লিখুন (ডিফল্ট: 24 Hours):")


@dp.message(AdminStates.toggle_report_time)
async def toggle_get_report_time(message: types.Message, state: FSMContext):
    report_time = message.text.strip() or "24 Hours"
    data = await state.get_data()
    full_cat = data['toggle_cat']
    rate = data['toggle_rate']
    format_text = data['toggle_format']
    last_time = data['toggle_last_time']

    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
            INSERT OR REPLACE INTO rates
            (category, sub_category, rate_bdt, display_name, format_text, last_time, report_time, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, DATETIME('now'))
        """, (full_cat.split('_')[0], full_cat.split('_')[1], rate, full_cat.replace('_', ' '), format_text, last_time, report_time))
        await db.commit()

    await message.answer(
        await t(message.from_user.id, "toggle_complete", category=full_cat.replace('_', ' '), rate=rate, format=format_text, last_time=last_time, report_time=report_time)
    )
    await state.clear()


@dp.callback_query(F.data == "support")
async def support(call: types.CallbackQuery, state: FSMContext):
    await call.message.edit_text(await t(call.from_user.id, "support_prompt"))
    await state.set_state(States.support_ticket)
    await call.answer()

# Admin Pending Withdraws - Callback Query Handler
@dp.callback_query(F.data == "admin_pending_withdraws")
async def admin_pending_withdraws(call: types.CallbackQuery):
    if call.from_user.id not in ADMIN_IDS:
        await call.answer("Unauthorized!", show_alert=True)
        return

    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT 
                w.order_id, 
                w.user_id, 
                w.amount_bdt, 
                w.amount_usd, 
                w.method, 
                w.status, 
                w.requested_at, 
                u.full_name, 
                u.username
            FROM withdraw_requests w
            JOIN users u ON w.user_id = u.user_id
            WHERE w.status = 'pending'
            ORDER BY w.requested_at DESC
            LIMIT 20
        """) as cursor:
            rows = await cursor.fetchall()

    if not rows:
        await call.message.edit_text(await t(call.from_user.id, "no_pending_withdraws"))
        await call.answer()
        return

    text = await t(call.from_user.id, "pending_withdraws_title") + "\n\n"

    for row in rows:
        lang = 'bn'  # অ্যাডমিনের জন্য bn, চাইলে user['language'] নিতে পারো
        currency = '৳' if lang == 'bn' else '$'
        amount = row['amount_usd'] if lang != 'bn' else row['amount_bdt']

        text += (
            f"order_id_label <code>{row['order_id']}</code>\n"
            f"জমা দেওয়া হয়েছে: {row['requested_at']}\n"
            f"method_label {row['method'].capitalize()}\n"
            f"amount_label {amount:.2f}{currency}\n"
            f"name_label {row['full_name'] or 'N/A'}\n"
            f"username_label @{row['username'] or 'None'}\n"
            f"user_id_label <code>{row['user_id']}</code>\n"
            "──────────────────────\n\n"
        )

    kb = [[InlineKeyboardButton(text=await t(call.from_user.id, "back"), callback_data="admin_main")]]

    await call.message.edit_text(text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))
    await call.answer()


# Admin Set Rates - Callback Query Handler (গাইডলাইন + কমান্ড সাজেশন)
@dp.callback_query(F.data == "admin_set_rates")
async def admin_set_rates(call: types.CallbackQuery):
    if call.from_user.id not in ADMIN_IDS:
        await call.answer("Unauthorized!", show_alert=True)
        return

    text = (
        "💱 <b>রেট আপডেট করুন</b>\n\n"
        "নিচের ফরম্যাটে লিখে পাঠান (কমান্ড বা রিপ্লাই দিয়ে):\n\n"
        "<code>/setrate</code>\n"
        "Webmail = 10 | UID | Pass | 11:00 PM GMT\n"
        "Niva = 8 | UID | Pass | 10:00 PM GMT\n"
        "Hotmail = 15 | Email | Pass | 12:00 AM GMT</code>\n\n"
        "⚠️ শুধু যে ক্যাটাগরি চেঞ্জ করতে চান সেটাই লিখুন।\n"
        "কীওয়ার্ড ব্যবহার করুন: webmail, niva, ns, hotmail, gmail ইত্যাদি"
    )

    kb = [[InlineKeyboardButton(text=await t(call.from_user.id, "back"), callback_data="admin_main")]]

    await call.message.edit_text(text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))
    await call.answer()


# Admin Toggles - Callback Query Handler (টগল গাইড)
@dp.callback_query(F.data == "admin_toggles")
async def admin_toggles(call: types.CallbackQuery):
    if call.from_user.id not in ADMIN_IDS:
        await call.answer("Unauthorized!", show_alert=True)
        return

    text = (
        "🔧 <b>বট টগল সেটিংস</b>\n\n"
        "নিচের কমান্ড দিয়ে টগল করুন (এই মেসেজের রিপ্লাই দিয়ে):\n\n"
        "<code>/toggle maintenance on</code> — মেইনটেনেন্স চালু\n"
        "<code>/toggle maintenance off</code> — বন্ধ\n"
        "<code>/toggle submit on</code> — সাবমিট চালু\n"
        "<code>/toggle submit off</code> — বন্ধ\n\n"
        "বর্তমান স্ট্যাটাস দেখতে: <code>/status</code>"
    )

    kb = [[InlineKeyboardButton(text=await t(call.from_user.id, "back"), callback_data="admin_main")]]

    await call.message.edit_text(text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))
    await call.answer()


@dp.message(States.support_ticket)
async def receive_ticket(message: types.Message, state: FSMContext):
    admin_text = f"🆘 Support Ticket\nUser: {message.from_user.full_name} (@{message.from_user.username or 'None'}) | <code>{message.from_user.id}</code>\nMessage: {message.text}"
    for admin_id in ADMIN_IDS:
        try:
            await bot.send_message(admin_id, admin_text)
        except:
            pass

    await message.answer(await t(message.from_user.id, "support_sent"))
    await state.clear()
async def give_refer_bonus(new_user_id: int):
    """
    ৫ লেভেল MLM রেফার বোনাস সিস্টেম
    Level 1: ৫ টাকা
    Level 2-5: ২ টাকা করে
    """
    bonuses = [5, 2, 2, 2, 2]  # Level 0 = direct, Level 1-4 = indirect
    current = new_user_id
    level = 0

    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        while current and level < len(bonuses):
            async with db.execute("SELECT referrer, full_name, language FROM users WHERE user_id = ?", (current,)) as cursor:
                row = await cursor.fetchone()
                if not row or not row['referrer']:
                    break

                referrer_id = row['referrer']
                lang = row['language']

                bonus_amount = bonuses[level]
                await db.execute("UPDATE users SET earnings_bdt = earnings_bdt + ?, referral_count = referral_count + 1 WHERE user_id = ?", (bonus_amount, referrer_id))

                # রেফারারকে নোটিফিকেশন
                try:
                    notify_text = (
                        await t(referrer_id, "refer_bonus_received") + "\n\n" +
                        await t(referrer_id, "level_label") + f" <b>{level + 1}</b>\n" +
                        await t(referrer_id, "bonus_amount") + f" <b>{bonus_amount} ৳</b>\n" +
                        await t(referrer_id, "from_user") + f" <b>{row['full_name']}</b> (<code>{current}</code>)"
                    )
                    await bot.send_message(referrer_id, notify_text, parse_mode="HTML")
                except:
                    pass  # ব্লক করলে ইগনোর

                current = referrer_id
                level += 1

        await db.commit()


# ডেইলি মোটিভেশন + রিমাইন্ডার (সকাল ৮টা + দুপুর ২টা)
async def daily_motivation():
    messages = {
        8: "daily_morning_motivation",
        14: "daily_afternoon_reminder"
    }

    while True:
        now = datetime.datetime.now()
        hour = now.hour

        if hour in messages:
            key = messages[hour]
            async with aiosqlite.connect(DB_NAME) as db:
                async with db.execute("SELECT user_id, language FROM users") as cursor:
                    users = await cursor.fetchall()

            for uid, lang in users:
                try:
                    text = await t(uid, key)
                    await bot.send_message(uid, text, parse_mode="HTML", disable_web_page_preview=True)
                except:
                    pass

        await asyncio.sleep(1800)  # প্রতি ৩০ মিনিট চেক


# অটো ডেইলি ব্যাকআপ (রাত ১২টা)
async def daily_backup():
    while True:
        now = datetime.datetime.now()
        if now.hour == 0 and now.minute < 5:  # রাত ১২:০০-১২:০৫ এর মধ্যে
            backup_name = f"{BACKUP_NAME}_{now.strftime('%Y%m%d')}.db"
            if os.path.exists(DB_NAME):
                try:
                    shutil.copy(DB_NAME, backup_name)
                    # পুরোনো ব্যাকআপ রাখা (শেষ ৭ দিন)
                    backups = sorted([f for f in os.listdir('.') if f.startswith(BACKUP_NAME.split('.')[0])])
                    for old in backups[:-7]:
                        os.remove(old)
                    print(f"Backup created: {backup_name}")
                except Exception as e:
                    print(f"Backup failed: {e}")

        await asyncio.sleep(300)  # প্রতি ৫ মিনিট চেক


# অটো ক্লিনআপ: ৩০ দিনের পুরোনো পেন্ডিং ফাইল ডিলিট (যদি এডমিন চান)
async def cleanup_old_pending():
    while True:
        await asyncio.sleep(86400)  # প্রতিদিন চেক
        cutoff = (datetime.datetime.now() - datetime.timedelta(days=30)).strftime("%Y-%m-%d")

        async with aiosqlite.connect(DB_NAME) as db:
            await db.execute("DELETE FROM files WHERE status = 'pending' AND created_at < ?", (cutoff,))
            await db.commit()


# মেইন ফাংশন
async def main():
    await init_db()

    # ব্যাকগ্রাউন্ড টাস্ক শুরু
    asyncio.create_task(daily_motivation())
    asyncio.create_task(daily_backup())
    asyncio.create_task(cleanup_old_pending())

    print("Bot started successfully!")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
