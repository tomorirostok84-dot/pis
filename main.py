import asyncio
import sqlite3
import random
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import BotCommand, InlineKeyboardMarkup, InlineKeyboardButton

# === КОНФИГУРАЦИЯ ===
TOKEN = "8640357411:AAFECuRWHZzVflcMytgrZPTmXlfQYdZaDD8"
ADMIN_IDS = [8777986259] # Твой ID

bot = Bot(token=TOKEN)
dp = Dispatcher()

# === БАЗА ДАННЫХ ===
def init_db():
    conn = sqlite3.connect("dick_game.db")
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS users 
                      (user_id INTEGER PRIMARY KEY, username TEXT, size INTEGER, 
                       last_use TEXT, last_bonus TEXT, 
                       last_forest TEXT DEFAULT '2000-01-01 00:00:00',
                       last_bite TEXT DEFAULT '2000-01-01 00:00:00',
                       last_bomb TEXT DEFAULT '2000-01-01 00:00:00',
                       shield INTEGER DEFAULT 0, viagra INTEGER DEFAULT 0, sneakers INTEGER DEFAULT 0)''')
    
    # Добавляем колонки КД, если их нет
    cursor.execute("PRAGMA table_info(users)")
    cols = [c[1] for c in cursor.fetchall()]
    for game_col in ['last_forest', 'last_bite', 'last_bomb']:
        if game_col not in cols:
            cursor.execute(f"ALTER TABLE users ADD COLUMN {game_col} TEXT DEFAULT '2000-01-01 00:00:00'")
    
    conn.commit()
    conn.close()

def get_user(user_id, username="Игрок"):
    conn = sqlite3.connect("dick_game.db")
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    if not row:
        cursor.execute("INSERT INTO users (user_id, username, size, last_use, last_bonus) VALUES (?, ?, ?, ?, ?)", 
                       (user_id, username, 10, "2000-01-01 00:00:00", "2000-01-01 00:00:00"))
        conn.commit()
        cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        row = cursor.fetchone()
    conn.close()
    return dict(row)

def update_user(user_id, **kwargs):
    conn = sqlite3.connect("dick_game.db")
    cursor = conn.cursor()
    for key, value in kwargs.items():
        cursor.execute(f"UPDATE users SET {key} = ? WHERE user_id = ?", (value, user_id))
    conn.commit()
    conn.close()

def check_cd(last_time_str, hours=6):
    last_time = datetime.strptime(last_time_str, "%Y-%m-%d %H:%M:%S")
    now = datetime.now()
    if now - last_time < timedelta(hours=hours):
        remain = timedelta(hours=hours) - (now - last_time)
        return False, f"{remain.seconds // 3600}ч. {(remain.seconds // 60) % 60}м."
    return True, None

# === ИГРЫ С КД 6 ЧАСОВ ===

@dp.message(Command("forest", "лес"))
async def cmd_forest(message: types.Message):
    u = get_user(message.from_user.id, message.from_user.full_name)
    can_play, time_left = check_cd(u['last_forest'])
    if not can_play:
        return await message.reply(f"⏳ Лес еще не восстановился! Заходи через {time_left} 🌲")

    event = random.randint(1, 3)
    if event == 1:
        change, txt = 10, "🍄 Ого! Ты нашел Золотой гриб! +10 см! ✨"
    elif event == 2:
        change, txt = -10, "🍄 Ой... Ты съел поганку. -10 см! 🤢"
    else:
        change, txt = 0, "🍄 Ты гулял по лесу, но грибов не нашел. 🌲"
    
    update_user(u['user_id'], size=max(1, u['size'] + change), last_forest=datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    await message.reply(txt)

@dp.message(Command("bite", "кусь"))
async def cmd_bite(message: types.Message):
    if not message.reply_to_message: return await message.reply("🧛 Ответь на сообщение жертвы!")
    u = get_user(message.from_user.id, message.from_user.full_name)
    can_play, time_left = check_cd(u['last_bite'])
    if not can_play:
        return await message.reply(f"⏳ Твои клыки еще не выросли! Жди {time_left} 🧛")

    tar = get_user(message.reply_to_message.from_user.id, message.reply_to_message.from_user.full_name)
    if u['user_id'] == tar['user_id']: return

    update_user(u['user_id'], last_bite=datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    if random.random() < 0.3:
        steal = random.randint(1, 5)
        if tar['shield'] > 0:
            update_user(tar['user_id'], shield=tar['shield'] - 1)
            return await message.answer(f"🛡 {tar['username']} спасся ЩИТОМ!")
        update_user(u['user_id'], size=u['size'] + steal)
        update_user(tar['user_id'], size=max(1, tar['size'] - steal))
        await message.answer(f"🧛 ВАМПИР! {u['username']} украл {steal} см у {tar['username']}! 🩸")
    else:
        await message.reply("🧛 Промах! Жертва убежала. 💨")

@dp.message(Command("bomb", "мина"))
async def cmd_bomb(message: types.Message):
    u = get_user(message.from_user.id, message.from_user.full_name)
    can_play, time_left = check_cd(u['last_bomb'])
    if not can_play:
        return await message.reply(f"⏳ Саперы еще работают! Жди {time_left} 💣")
    
    if u['size'] < 31: return await message.reply("🤏 Нужно хотя бы 31 см для этой игры!")
    
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="📦 1", callback_data="bomb_game"),
        InlineKeyboardButton(text="📦 2", callback_data="bomb_game"),
        InlineKeyboardButton(text="📦 3", callback_data="bomb_game")
    ]])
    await message.answer("💣 Коробка 1 - мина (-30), 2 и 3 - бонус (+15). Рискнешь? 👇", reply_markup=kb)

@dp.callback_query(F.data == "bomb_game")
async def bomb_click(callback: types.CallbackQuery):
    u = get_user(callback.from_user.id)
    update_user(u['user_id'], last_bomb=datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    if random.random() < 0.33:
        update_user(u['user_id'], size=max(1, u['size'] - 30))
        await callback.message.edit_text(f"💥 БУУУМ! Минус 30 см! 📉")
    else:
        update_user(u['user_id'], size=u['size'] + 15)
        await callback.message.edit_text(f"🎁 УДАЧА! +15 см! 📈")

# === АДМИНКА И ОСТАЛЬНОЕ ===

@dp.message(lambda m: m.from_user.id in ADMIN_IDS and m.text and m.text.startswith(('/give', '/take', '/set')))
async def admin_tools(message: types.Message):
    args = message.text.split()
    cmd = args[0].replace('/', '').lower()
    target_id, amount = None, 0
    if message.reply_to_message:
        target_id = message.reply_to_message.from_user.id
        if len(args) > 1: amount = int(args[1])
    elif len(args) == 3:
        target_id, amount = int(args[1]), int(args[2])
    if not target_id: return
    u = get_user(target_id)
    if cmd == "give": update_user(target_id, size=u['size'] + amount)
    elif cmd == "take": update_user(target_id, size=max(1, u['size'] - amount))
    elif cmd == "set": update_user(target_id, size=amount)
    await message.answer(f"✅ Готово! Стало {amount if cmd=='set' else 'изменено'} см.")

@dp.message(Command("me"))
async def cmd_me(message: types.Message):
    u = get_user(message.from_user.id, message.from_user.full_name)
    await message.reply(f"👤 {u['username']}\n📏 Размер: {u['size']} см")

@dp.message(Command("top"))
async def cmd_top(message: types.Message):
    conn = sqlite3.connect("dick_game.db")
    rows = conn.execute("SELECT username, size FROM users ORDER BY size DESC LIMIT 10").fetchall()
    await message.answer("🏆 ТОП-10:\n" + "\n".join([f"{i+1}. {r[0]} - {r[1]} см" for i, r in enumerate(rows)]))

@dp.message(Command("dick"))
async def cmd_dick(message: types.Message):
    u = get_user(message.from_user.id, message.from_user.full_name)
    lu_dt = datetime.strptime(u['last_use'], "%Y-%m-%d %H:%M:%S")
    if datetime.now() - lu_dt < timedelta(days=1): return await message.reply("⏳ Жди 24 часа!")
    change = random.randint(10, 25) if u['viagra'] > 0 else random.randint(-5, 12)
    if u['viagra'] > 0: update_user(u['user_id'], viagra=u['viagra'] - 1)
    new_size = max(1, u['size'] + change)
    update_user(u['user_id'], size=new_size, last_use=datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    await message.reply(f"🎰 Результат: {change} см. Итог: {new_size} см ✨")

@dp.message(Command("shop"))
async def cmd_shop(message: types.Message):
    await message.answer("🛒 МАГАЗИН\n1. shield (5 см)\n2. viagra (10 см)\n3. sneakers (15 см)\n\nКупить: /buy [название]")

@dp.message(Command("buy"))
async def cmd_buy(message: types.Message):
    args = message.text.split()
    if len(args) < 2: return
    item, u = args[1].lower(), get_user(message.from_user.id, message.from_user.full_name)
    prices = {"shield": 5, "viagra": 10, "sneakers": 15}
    if item in prices and u['size'] > prices[item]:
        update_user(u['user_id'], size=u['size'] - prices[item], **{item: u[item] + 1})
        await message.reply(f"✅ Куплено: {item}")
    else: await message.reply("❌ Ошибка")

async def main():
    init_db()
    await bot.set_my_commands([BotCommand(command="/dick", description="🎰 Рулетка"), BotCommand(command="/forest", description="🍄 Лес"), BotCommand(command="/bite", description="🧛 Кусь"), BotCommand(command="/bomb", description="💣 Сапер"), BotCommand(command="/me", description="👤 Профиль"), BotCommand(command="/top", description="🏆 Топ")])
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
  
