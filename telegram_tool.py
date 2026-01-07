import asyncio
import json
import random
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from aiogram import Bot, Dispatcher, types
from aiogram.utils import executor
from aiogram.contrib.fsm_storage.memory import MemoryStorage
from aiogram.dispatcher import FSMContext
from aiogram.dispatcher.filters.state import State, StatesGroup

# ================= CONFIG =================
BOT_TOKEN = "8599684311:AAGUlKa8A9qMLvNF20ui3dMZr-3UVxrUuCY"
OWNER_ID = 97458811
DATA_FILE = "users.json"
DEVELOPER_USERNAME = "@vxxsmk"

storage = MemoryStorage()
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(bot, storage=storage)

TASKS = {}
PAUSE_FLAGS = {}
SPAM_TRACK = {}

# ================= DATA =================
def load_users():
    try:
        with open(DATA_FILE, "r") as f:
            return json.load(f)
    except:
        return {}

def save_users(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=2)

USERS = load_users()

# ================= STATES =================
class Flow(StatesGroup):
    email = State()
    password = State()
    subject = State()
    body = State()
    recipients = State()
    count = State()
    delete_email = State()

# ================= EMAIL =================
def send_email(subject, body, sender, password, recipients):
    msg = MIMEMultipart()
    msg["From"] = sender
    msg["To"] = ", ".join(recipients)
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain"))

    server = smtplib.SMTP("smtp.gmail.com", 587)
    server.starttls()
    server.login(sender, password)
    server.sendmail(sender, recipients, msg.as_string())
    server.quit()

# ================= BACKGROUND =================
async def bulk_sender(user_id, subject, body, recipients, count):
    pause_event = PAUSE_FLAGS[user_id]
    accounts = USERS[str(user_id)]["accounts"]

    sent = 0
    progress = await bot.send_message(user_id, "🚀 بدأ الإرسال...")

    for _ in range(count):
        await pause_event.wait()
        acc = random.choice(accounts)

        await asyncio.to_thread(
            send_email,
            subject,
            body,
            acc["email"],
            acc["password"],
            recipients
        )

        sent += 1
        await progress.edit_text(
            f"📊 التقدم\n✅ المرسل: {sent}\n⏳ المتبقي: {count - sent}"
        )
        await asyncio.sleep(random.uniform(0.5, 5))

    await bot.send_message(user_id, "✅ انتهى الإرسال")
    TASKS.pop(user_id, None)

# ================= KEYBOARD =================
def main_kb(uid):
    from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
    kb = ReplyKeyboardMarkup(resize_keyboard=True)
    kb.add(KeyboardButton("➕ إضافة إيميل"), KeyboardButton("📧 عرض الإيميلات"))
    kb.add(KeyboardButton("📤 بدء الإرسال"))
    kb.add(KeyboardButton("⏸ إيقاف مؤقت"), KeyboardButton("▶️ استئناف"))
    kb.add(KeyboardButton("📩 راسل المطور"))
    if uid == OWNER_ID:
        kb.add(KeyboardButton("👑 لوحة المالك"))
    return kb

# ================= START =================
@dp.message_handler(commands=['start'])
async def start(msg: types.Message):
    uid = str(msg.from_user.id)
    if uid not in USERS:
        USERS[uid] = {"accounts": []}
        save_users(USERS)
    await msg.answer("👋 مرحباً بك", reply_markup=main_kb(msg.from_user.id))

# ================= ADD EMAIL =================
@dp.message_handler(lambda m: m.text == "➕ إضافة إيميل", state="*")
async def add_email(msg: types.Message):
    await Flow.email.set()
    await msg.answer("📧 أدخل الإيميل:")

@dp.message_handler(state=Flow.email)
async def e1(msg: types.Message, state: FSMContext):
    await state.update_data(email=msg.text)
    await Flow.password.set()
    await msg.answer("🔑 أدخل App Password:")

@dp.message_handler(state=Flow.password)
async def e2(msg: types.Message, state: FSMContext):
    uid = str(msg.from_user.id)
    data = await state.get_data()
    try:
        server = smtplib.SMTP("smtp.gmail.com", 587)
        server.starttls()
        server.login(data["email"], msg.text)
        server.quit()
    except:
        await msg.answer("❌ بيانات الإيميل غير صحيحة")
        await state.finish()
        return

    USERS[uid]["accounts"].append({
        "email": data["email"],
        "password": msg.text
    })
    USERS[uid]["accounts"] = USERS[uid]["accounts"][:5]
    save_users(USERS)
    await msg.answer("✅ تم حفظ الإيميل")
    await state.finish()

# ================= SHOW EMAILS =================
@dp.message_handler(lambda m: m.text == "📧 عرض الإيميلات", state="*")
async def show_emails(msg: types.Message, state: FSMContext):
    accs = USERS[str(msg.from_user.id)]["accounts"]
    if not accs:
        await msg.answer("❌ لا يوجد إيميلات")
        return
    text = "📧 إيميلاتك:\n"
    for i, a in enumerate(accs, 1):
        text += f"{i}- {a['email']}\n"
    text += "\n❌ أرسل رقم الإيميل للحذف"
    await msg.answer(text)
    await Flow.delete_email.set()

@dp.message_handler(state=Flow.delete_email)
async def delete_email(msg: types.Message, state: FSMContext):
    uid = str(msg.from_user.id)
    if msg.text.isdigit():
        idx = int(msg.text) - 1
        if 0 <= idx < len(USERS[uid]["accounts"]):
            USERS[uid]["accounts"].pop(idx)
            save_users(USERS)
            await msg.answer("✅ تم الحذف")
    await state.finish()

# ================= SEND =================
@dp.message_handler(lambda m: m.text == "📤 بدء الإرسال", state="*")
async def send_start(msg: types.Message):
    uid = str(msg.from_user.id)
    if not USERS[uid]["accounts"]:
        await msg.answer("❌ أضف إيميل أولاً")
        return
    await Flow.subject.set()
    await msg.answer("📝 العنوان:")

@dp.message_handler(state=Flow.subject)
async def s1(msg: types.Message, state: FSMContext):
    await state.update_data(subject=msg.text)
    await Flow.body.set()
    await msg.answer("✉️ نص الرسالة:")

@dp.message_handler(state=Flow.body)
async def s2(msg: types.Message, state: FSMContext):
    await state.update_data(body=msg.text)
    await Flow.recipients.set()
    await msg.answer("📨 الإيميلات (بفواصل):")

@dp.message_handler(state=Flow.recipients)
async def s3(msg: types.Message, state: FSMContext):
    await state.update_data(recipients=[x.strip() for x in msg.text.split(",")])
    await Flow.count.set()
    await msg.answer("🔢 عدد الإرسال:")

@dp.message_handler(state=Flow.count)
async def s4(msg: types.Message, state: FSMContext):
    uid = msg.from_user.id
    data = await state.get_data()
    PAUSE_FLAGS[uid] = asyncio.Event()
    PAUSE_FLAGS[uid].set()
    TASKS[uid] = asyncio.create_task(
        bulk_sender(uid, data["subject"], data["body"], data["recipients"], int(msg.text))
    )
    await msg.answer("🚀 بدأ الإرسال")
    await state.finish()

# ================= CONTROLS =================
@dp.message_handler(lambda m: m.text == "⏸ إيقاف مؤقت")
async def pause(msg: types.Message):
    if msg.from_user.id in PAUSE_FLAGS:
        PAUSE_FLAGS[msg.from_user.id].clear()
        await msg.answer("⏸ تم الإيقاف")

@dp.message_handler(lambda m: m.text == "▶️ استئناف")
async def resume(msg: types.Message):
    if msg.from_user.id in PAUSE_FLAGS:
        PAUSE_FLAGS[msg.from_user.id].set()
        await msg.answer("▶️ تم الاستئناف")

# ================= OWNER =================
@dp.message_handler(lambda m: m.text == "👑 لوحة المالك")
async def owner_panel(msg: types.Message):
    if msg.from_user.id == OWNER_ID:
        await msg.answer(
            f"👑 لوحة المالك\n📊 عدد المستخدمين: {len(USERS)}\n📈 النشطين الآن: {len(TASKS)}"
        )

# ================= RUN =================
if __name__ == "__main__":
    executor.start_polling(dp, skip_updates=True)
