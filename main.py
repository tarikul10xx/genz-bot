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

# --- Multi-Language & Currency Support ---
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
        "ur": "رپورٹ کا নাম درج کریں (مثال: Pc Clone 1000x)"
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
        "bn": "📢 জয়েন চ্যানেল",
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
        "vi": "✅ Ngôn ngữ đã تبدیل ہوگئی!"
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
        "ur": "📷 ইনস্টাগ্রাম",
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
        "ur": "ویব میل",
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
        "ur": "انস্টাগ্রাম কোকিজ",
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
        "bn": "এই ইমেইল দিয়ে নতুন জিমেইল অ্যাকাউন্ট তৈরি করুন।",
        "en": "Create a new Gmail account using this email.",
        "ur": "اس ای میل کا استعمال کرتے ہوئے نیا جی میل اکاؤنٹ بنائیں۔",
        "vi": "Tạo tài khoản Gmail mới bằng email này."
    },
    "press_done": {
        "bn": "হয়ে গেলে 'Done' চাপুন।",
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
        "bn": "কয়েন পাঠানোর জন্য ইউজার: @{coin_user}",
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
        "bn": "✅ ফাইল গৃহীত হয়েছে!",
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
        "bn": "❌ দয়া করে সঠিক সংখ্যা লিখুন (যেমন: ৫০)",
        "en": "❌ Please enter a valid number (e.g., 50)",
        "ur": "❌ براہ مہربانی درست نمبر لکھیں",
        "vi": "❌ Vui lòng nhập số hợp lệ"
    },
    "new_file_received": {
        "bn": "🆕 নতুন ফাইল জমা পড়েছে",
        "en": "🆕 New file submitted",
        "ur": "🆕 نئی فائل جمع ہوئی",
        "vi": "🆕 File mới được gửi"
    },
    "submitted_at": {
        "bn": "📅 জমা দেওয়া হয়েছে:",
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
    "copy_order_id": {
        "bn": "📋 কপি অর্ডার আইডি",
        "en": "📋 Copy Order ID",
        "ur": "📋 آرڈر آئی ڈی کاپی کریں",
        "vi": "📋 Sao chép Order ID"
    },
    "main_menu": {
        "send": {"bn": "📤 ফাইল / কয়েন পাঠান", "en": "📤 Send Files / Coins", "ur": "📤 فائلز / کوائنز بھیجیں", "vi": "📤 Gửi File / Coin"},
        "balance": {"bn": "💰 ব্যালেন্স", "en": "💰 Balance", "ur": "💰 بیلنس", "vi": "💰 Số dư"},
        "buy": {"bn": "🛒 মেইল কিনুন", "en": "🛒 Buy Mail", "ur": "🛒 میل خریدیں", "vi": "🛒 Mua Mail"},
        "deposit": {"bn": "➕ ডিপোজিট", "en": "➕ Deposit", "ur": "➕ ڈپازٹ", "vi": "➕ Nạp tiền"},
        "files": {"bn": "📁 আমার ফাইলসমূহ", "en": "📁 My Files", "ur": "📁 میری فائلیں", "vi": "📁 File của tôi"},
        "rules": {"bn": "📜 রুলস", "en": "📜 Rules", "ur": "📜 اصول", "vi": "📜 Quy tắc"},
        "settings": {"bn": "⚙️ সেটিংস", "en": "⚙️ Settings", "ur": "⚙️ ترتیبات", "vi": "⚙️ Cài đặt"}
    },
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
        "📲 <b>Termux Setup Guide (Step by Step):</b>\n\n"
        "1️⃣ <b>Install Termux</b> from F-Droid or GitHub (not Play Store).\n"
        "2️⃣ <b>Update Packages:</b>\n"
        "<code>pkg update && pkg upgrade -y</code>\n"
        "3️⃣ <b>Install Required Tools:</b>\n"
        "<code>pkg install python git nodejs -y</code>\n"
        "4️⃣ <b>Clone Your Bot Repo:</b>\n"
        "<code>git clone [YOUR_REPO_URL]</code>\n"
        "<code>cd [YOUR_REPO_NAME]</code>\n"
        "5️⃣ <b>Install Dependencies:</b>\n"
        "<code>pip install aiogram aiosqlite pandas python-dotenv aiohttp aiofiles</code>\n"
        "6️⃣ <b>Configure Env:</b>\n"
        "Create a <code>.env</code> file with <code>BOT_TOKEN</code> and <code>ADMIN_IDS</code>.\n"
        "7️⃣ <b>Run Your Bot:</b>\n"
        "<code>python main.py</code>\n\n"
        "🚀 <b>Tip:</b> Use <code>pkg install screen</code> and run <code>screen python main.py</code> to keep the bot running in background."
    )
    await message.answer(guide)

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
