# main.py
import telebot
from telebot import types
import json
import os
import time
from datetime import datetime
import config

BOT_TOKEN = config.BOT_TOKEN
DATA_FILE = config.DATA_FILE
PAYMENTS_DIR = config.PAYMENTS_DIR

bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML")

# ---------- HELPERS ----------
def ensure_dirs():
    if not os.path.exists(PAYMENTS_DIR):
        os.makedirs(PAYMENTS_DIR)

def load_data():
    if not os.path.exists(DATA_FILE):
        # create default structure if missing
        data = {
            "admins": [config.MASTER_ADMIN_ID, config.SECOND_ADMIN_ID],
            "users": {},
            "orders": [],
            "prices": {
                "100💎": 13000,
                "210💎": 25000,
                "560💎": 62000,
                "1000💎": 110000,
                "2180💎": 210000
            },
            "card": config.CARD_NUMBER,
            "promos": {}
        }
        save_data(data)
    else:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        # ensure admins list contains master and second admin
        if "admins" not in data:
            data["admins"] = [config.MASTER_ADMIN_ID, config.SECOND_ADMIN_ID]
            save_data(data)
    return data

def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

def generate_order_id():
    return str(int(time.time() * 1000))

def ensure_user(user):
    data = load_data()
    uid = str(user.id)
    if uid not in data["users"]:
        data["users"][uid] = {
            "total_orders": 0,
            "balance": 0,
            "joined_at": datetime.utcnow().isoformat()
        }
        save_data(data)

def is_admin(user_id):
    data = load_data()
    return int(user_id) in [int(a) for a in data.get("admins", [])]

def add_admin(requester_id, new_admin_id):
    data = load_data()
    # only master-admin (first admin in list) can add/remove admins
    master = int(data["admins"][0]) if data.get("admins") else int(config.MASTER_ADMIN_ID)
    if int(requester_id) != master:
        return False, "Faqat master-admin yangi admin qo‘shishi mumkin."
    new_admin_id = int(new_admin_id)
    if new_admin_id in data["admins"]:
        return False, "Ushbu ID allaqachon admin."
    data["admins"].append(new_admin_id)
    save_data(data)
    return True, "Yangi admin qo'shildi."

def remove_admin(requester_id, remove_id):
    data = load_data()
    master = int(data["admins"][0]) if data.get("admins") else int(config.MASTER_ADMIN_ID)
    if int(requester_id) != master:
        return False, "Faqat master-admin adminni o‘chirishi mumkin."
    remove_id = int(remove_id)
    if remove_id == master:
        return False, "Master-adminni o‘chirish mumkin emas."
    if remove_id not in data["admins"]:
        return False, "Bunday admin topilmadi."
    data["admins"].remove(remove_id)
    save_data(data)
    return True, "Admin o‘chirildi."

def find_order(data, oid):
    for o in data.get("orders", []):
        if o.get("id") == oid:
            return o
    return None

# ---------- START ----------
@bot.message_handler(commands=['start'])
def start(msg):
    ensure_user(msg.from_user)
    data = load_data()
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add("💎 Almaz sotib olish", "💰 Balansni to'ldirish")
    # profile + news on same row
    markup.add("🧾 Profil", "🆕 Yangiliklar")
    markup.add("📞 Yordam")
    if is_admin(msg.from_user.id):
        markup.add("👑 Admin panel")
    bot.send_message(msg.chat.id, "👋 Salom! Free Fire almaz botiga xush kelibsiz.", reply_markup=markup)

# ---------- NEWS ----------
@bot.message_handler(func=lambda m: m.text == "🆕 Yangiliklar")
def news_section(msg):
    txt = (
        "📰 <b>So‘nggi yangiliklar</b>\n\n"
        "- 🔔 Bugungi chegirmalar va e'lonlar kanalimizda\n"
        f"📢 Kanalga obuna bo‘ling: {config.CHANNEL_LINK}"
    )
    bot.send_message(msg.chat.id, txt)

# ---------- BUY ----------
@bot.message_handler(func=lambda m: m.text == "💎 Almaz sotib olish")
def buy_almaz(msg):
    data = load_data()
    prices = data.get("prices", {})
    markup = types.InlineKeyboardMarkup()
    for name, price in prices.items():
        markup.add(types.InlineKeyboardButton(f"{name} - {price} so'm", callback_data=f"buy_{name}"))
    bot.send_message(msg.chat.id, "💎 Qancha almaz olmoqchisiz?", reply_markup=markup)

@bot.callback_query_handler(func=lambda c: c.data.startswith("buy_"))
def ask_ffid(call):
    almaz = call.data.replace("buy_", "")
    bot.send_message(call.message.chat.id, f"🎮 Free Fire ID raqamingizni kiriting (almaz: {almaz})")
    bot.register_next_step_handler(call.message, lambda m: choose_payment_for_order(m, almaz))

def choose_payment_for_order(msg, almaz):
    ffid = msg.text.strip()
    data = load_data()
    price = data["prices"].get(almaz)
    if price is None:
        bot.send_message(msg.chat.id, "❌ Noto'g'ri almaz tanlandi.")
        return
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("💳 Click/Payme (chek yuborish)", callback_data=f"pay_click_{almaz}_{ffid}"))
    markup.add(types.InlineKeyboardButton("🏦 Kartadan to'lash (chek yuborish)", callback_data=f"pay_card_{almaz}_{ffid}"))
    markup.add(types.InlineKeyboardButton("💸 Balansdan to'lash", callback_data=f"pay_balance_{almaz}_{ffid}"))
    bot.send_message(msg.chat.id, f"💰 {almaz} narxi: {price} so'm\nTo'lov usulini tanlang:", reply_markup=markup)

# ---------- PAYMENT HANDLING ----------
@bot.callback_query_handler(func=lambda c: c.data.startswith(("pay_click_","pay_card_","pay_balance_")))
def payment_choice(call):
    parts = call.data.split("_")
    method = parts[1]
    almaz = parts[2]
    ffid = parts[3]
    data = load_data()
    price = data["prices"].get(almaz)
    if method == "balance":
        uid = str(call.from_user.id)
        ensure_user(call.from_user)
        data = load_data()
        bal = data["users"].get(uid, {}).get("balance", 0)
        if bal >= price:
            data["users"][uid]["balance"] = bal - price
            oid = generate_order_id()
            order = {
                "id": oid,
                "user_id": call.from_user.id,
                "username": getattr(call.from_user, "username", ""),
                "almaz": almaz,
                "price": price,
                "ffid": ffid,
                "method": "balance",
                "status": "approved",
                "created_at": datetime.utcnow().isoformat()
            }
            data["orders"].append(order)
            data["users"][uid]["total_orders"] = data["users"][uid].get("total_orders",0) + 1
            save_data(data)
            bot.send_message(call.message.chat.id, f"✅ To'lov balansdan yechildi. Buyurtma ID: {oid}. Almaz tez orada yuboriladi.")
            # notify all admins about new order
            for adm in data.get("admins", []):
                try:
                    bot.send_message(int(adm), f"💳 Yangi buyurtma (balans) ID:{oid}\n@{order['username']}\n{almaz} - {price} so'm\nFFID: {ffid}\nStatus: approved")
                except:
                    pass
        else:
            bot.send_message(call.message.chat.id, f"❌ Sizning balansingiz yetarli emas. Joriy balans: {bal} so'm")
        return

    data = load_data()
    card = data.get("card", config.CARD_NUMBER)
    if method == "card":
        bot.send_message(call.message.chat.id, f"💳 Kartaga o‘tkazing:\n<code>{card}</code>\n💰 Miqdor: {price} so'm\nTo'lovni amalga oshirib, chek (screenshot)ni yuboring yoki tranzaksiya ID sini kiriting.")
    else:
        bot.send_message(call.message.chat.id, f"💸 Click/Payme orqali {price} so'm to‘lang.\nSo‘ngra chekni rasm holatda yuboring yoki tranzaksiya ID sini kiriting.")
    bot.register_next_step_handler(call.message, lambda m: handle_manual_payment(m, almaz, ffid, price, method))

def handle_manual_payment(msg, almaz, ffid, price, method):
    data = load_data()
    uid = str(msg.from_user.id)
    ensure_user(msg.from_user)

    file_id = None
    trx_id = None
    if msg.photo:
        file_id = msg.photo[-1].file_id
    else:
        trx_id = msg.text.strip() if msg.text else None

    oid = generate_order_id()
    order = {
        "id": oid,
        "user_id": msg.from_user.id,
        "username": getattr(msg.from_user, "username", ""),
        "almaz": almaz,
        "price": price,
        "ffid": ffid,
        "method": method,
        "status": "pending",
        "created_at": datetime.utcnow().isoformat(),
        "payment_file_id": file_id,
        "payment_trx_id": trx_id
    }
    data["orders"].append(order)
    data["users"][uid]["total_orders"] = data["users"][uid].get("total_orders",0) + 1
    save_data(data)

    # notify admins with approve/reject
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("✅ Tasdiqlash", callback_data=f"approve_{oid}"),
               types.InlineKeyboardButton("❌ Rad etish", callback_data=f"reject_{oid}"))
    caption = (f"🆕 Yangi chek / to'lov tekshiruvi\nID: {oid}\n@{order['username']}\n{almaz} — {price} so'm\nFFID: {ffid}\nMethod: {method}\nStatus: pending")
    for adm in data.get("admins", []):
        try:
            if file_id:
                bot.send_photo(int(adm), file_id, caption=caption, reply_markup=markup)
            else:
                bot.send_message(int(adm), caption + (f"\nTrx ID: {trx_id}" if trx_id else ""), reply_markup=markup)
        except:
            pass

    bot.send_message(msg.chat.id, f"✅ To'lov ma'lumotlaringiz qabul qilindi. Admin tekshiradi. Buyurtma ID: {oid}")

# ---------- ADMIN CALLBACKS ----------
@bot.callback_query_handler(func=lambda c: c.data.startswith(("approve_","reject_")))
def admin_action(call):
    data = load_data()
    if not is_admin(call.from_user.id):
        bot.answer_callback_query(call.id, "Faqat admin ishlata oladi.")
        return
    parts = call.data.split("_")
    action = parts[0]
    oid = parts[1]
    order = find_order(data, oid)
    if not order:
        bot.answer_callback_query(call.id, "Order topilmadi.")
        return

    if action == "approve":
        # topup?
        if order.get("type") == "topup":
            uid = str(order["user_id"])
            data["users"].setdefault(uid, {"total_orders":0,"balance":0,"joined_at":datetime.utcnow().isoformat()})
            data["users"][uid]["balance"] = data["users"][uid].get("balance",0) + order.get("amount",0)
            order["status"] = "approved"
            save_data(data)
            bot.answer_callback_query(call.id, f"Top-up {oid} tasdiqlandi va balans qo'shildi.")
            try:
                bot.send_message(order["user_id"], f"💰 Top-up (ID:{oid}) tasdiqlandi. {order.get('amount',0)} so'm balansga qo'shildi.")
            except:
                pass
            return
        # normal order approval
        order["status"] = "approved"
        save_data(data)
        bot.answer_callback_query(call.id, f"Order {oid} tasdiqlandi.")
        try:
            bot.send_message(order["user_id"], f"🎉 Buyurtmangiz (ID: {oid}) tasdiqlandi. Almaz yuboriladi.")
        except:
            pass
    else:
        order["status"] = "rejected"
        save_data(data)
        bot.answer_callback_query(call.id, f"Order {oid} rad etildi.")
        try:
            bot.send_message(order["user_id"], f"❌ Buyurtmangiz (ID: {oid}) rad etildi. Iltimos, admin bilan bog'laning.")
        except:
            pass

# ---------- BALANCE TOP-UP ----------
@bot.message_handler(func=lambda m: m.text == "💰 Balansni to'ldirish")
def topup_start(msg):
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("🏦 Kartadan to'lash (chek yuborish)", callback_data="topup_card"))
    markup.add(types.InlineKeyboardButton("💳 Click/Payme (chek yuborish)", callback_data="topup_click"))
    bot.send_message(msg.chat.id, "💳 Balansni to'ldirish uchun usulni tanlang:", reply_markup=markup)

@bot.callback_query_handler(func=lambda c: c.data.startswith("topup_"))
def topup_choice(call):
    method = call.data.replace("topup_","")
    bot.send_message(call.message.chat.id, "🔢 To'ldirmoqchi bo'lgan summani kiriting (so'm):")
    bot.register_next_step_handler(call.message, lambda m: topup_amount_received(m, method))

def topup_amount_received(msg, method):
    try:
        amount = int(msg.text.strip())
    except:
        bot.send_message(msg.chat.id, "❌ Iltimos, son kiriting.")
        return
    bot.send_message(msg.chat.id, f"💰 {amount} so'm to'lovini amalga oshirib, chek (rasm) yuboring yoki tranzaksiya ID sini yozing.")
    bot.register_next_step_handler(msg, lambda m: handle_topup_receipt(m, amount, method))

def handle_topup_receipt(msg, amount, method):
    data = load_data()
    uid = str(msg.from_user.id)
    ensure_user(msg.from_user)
    file_id = None
    trx_id = None
    if msg.photo:
        file_id = msg.photo[-1].file_id
    else:
        trx_id = msg.text.strip() if msg.text else None
    oid = generate_order_id()
    order = {
        "id": oid,
        "user_id": msg.from_user.id,
        "username": getattr(msg.from_user, "username", ""),
        "amount": amount,
        "method": method,
        "type": "topup",
        "status": "pending",
        "created_at": datetime.utcnow().isoformat(),
        "payment_file_id": file_id,
        "payment_trx_id": trx_id
    }
    data["orders"].append(order)
    save_data(data)

    # notify admins
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("✅ Tasdiqlash", callback_data=f"approve_{oid}"),
               types.InlineKeyboardButton("❌ Rad etish", callback_data=f"reject_{oid}"))
    caption = f"🔔 Top-up talabi\nID: {oid}\n@{order['username']}\nAmount: {amount} so'm\nMethod: {method}\nStatus: pending"
    for adm in data.get("admins", []):
        try:
            if file_id:
                bot.send_photo(int(adm), file_id, caption=caption, reply_markup=markup)
            else:
                bot.send_message(int(adm), caption + (f"\nTrx ID: {trx_id}" if trx_id else ""), reply_markup=markup)
        except:
            pass

    bot.send_message(msg.chat.id, "✅ To'lov ma'lumotlaringiz qabul qilindi. Admin tekshiradi.")

# ---------- ADMIN PANEL (text menu) ----------
@bot.message_handler(func=lambda m: m.text == "👑 Admin panel")
def admin_panel(msg):
    if not is_admin(msg.from_user.id):
        bot.send_message(msg.chat.id, "❌ Siz admin emassiz.")
        return
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add("📥 Yangi cheklar", "📦 Buyurtmalar ro'yxati")
    markup.add("💰 Balans qo'shish", "💳 Kartani o'zgartirish")
    markup.add("➕ Admin qo'shish", "➖ Adminni o'chirish")
    markup.add("📈 Statistika", "📤 Xabar yuborish")
    markup.add("⬅️ Orqaga")
    bot.send_message(msg.chat.id, "👑 Admin panel", reply_markup=markup)

@bot.message_handler(func=lambda m: m.text == "➕ Admin qo'shish")
def admin_add_start(msg):
    if not is_admin(msg.from_user.id):
        bot.send_message(msg.chat.id, "❌ Faqat admin ishlata oladi.")
        return
    bot.send_message(msg.chat.id, "🔢 Qo'shiladigan adminning Telegram ID sini yuboring:")
    bot.register_next_step_handler(msg, admin_add_confirm)

def admin_add_confirm(msg):
    try:
        new_id = int(msg.text.strip())
    except:
        bot.send_message(msg.chat.id, "❌ Noto'g'ri ID.")
        return
    ok, info = add_admin(msg.from_user.id, new_id)
    bot.send_message(msg.chat.id, info)
    if ok:
        try:
            bot.send_message(new_id, "👑 Siz admin sifatida qo‘shildingiz.")
        except:
            pass

@bot.message_handler(func=lambda m: m.text == "➖ Adminni o'chirish")
def admin_remove_start(msg):
    if not is_admin(msg.from_user.id):
        bot.send_message(msg.chat.id, "❌ Faqat admin ishlata oladi.")
        return
    bot.send_message(msg.chat.id, "🔢 O'chiriladigan adminning Telegram ID sini yuboring:")
    bot.register_next_step_handler(msg, admin_remove_confirm)

def admin_remove_confirm(msg):
    try:
        rem_id = int(msg.text.strip())
    except:
        bot.send_message(msg.chat.id, "❌ Noto'g'ri ID.")
        return
    ok, info = remove_admin(msg.from_user.id, rem_id)
    bot.send_message(msg.chat.id, info)
    if ok:
        try:
            bot.send_message(rem_id, "❌ Siz adminlikdan olib tashlandingiz.")
        except:
            pass

@bot.message_handler(func=lambda m: m.text == "📥 Yangi cheklar")
def admin_new_checks(msg):
    if not is_admin(msg.from_user.id):
        bot.send_message(msg.chat.id, "❌ Faqat admin ishlata oladi.")
        return
    data = load_data()
    pend = [o for o in data.get("orders", []) if o.get("status") == "pending"]
    if not pend:
        bot.send_message(msg.chat.id, "📭 Hozircha kutayotgan cheklar/top-up yo'q.")
        return
    for o in pend:
        if o.get("type") == "topup":
            caption = f"Top-up ID:{o['id']}\n@{o.get('username','')}\nAmount: {o.get('amount')} so'm\nMethod: {o.get('method')}"
        else:
            caption = f"Order ID:{o['id']}\n@{o.get('username','')}\n{ o.get('almaz','') } - { o.get('price','') } so'm\nFFID: { o.get('ffid','') }\nMethod: {o.get('method','')}"
        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton("✅ Tasdiqlash", callback_data=f"approve_{o['id']}"),
                   types.InlineKeyboardButton("❌ Rad etish", callback_data=f"reject_{o['id']}"))
        if o.get("payment_file_id"):
            try:
                bot.send_photo(msg.chat.id, o["payment_file_id"], caption=caption, reply_markup=markup)
            except:
                bot.send_message(msg.chat.id, caption + f"\nFile ID: {o.get('payment_file_id')}", reply_markup=markup)
        else:
            bot.send_message(msg.chat.id, caption, reply_markup=markup)

@bot.message_handler(func=lambda m: m.text == "📦 Buyurtmalar ro'yxati")
def admin_orders(msg):
    if not is_admin(msg.from_user.id):
        bot.send_message(msg.chat.id, "❌ Faqat admin ishlata oladi.")
        return
    data = load_data()
    if not data.get("orders"):
        bot.send_message(msg.chat.id, "📭 Buyurtmalar yo'q.")
        return
    text = "📦 Oxirgi 50 buyurtma:\n"
    for o in data.get("orders", [])[-50:]:
        if o.get("type") == "topup":
            text += f"Topup ID:{o['id']} | {o.get('amount')} so'm | {o.get('status')}\n"
        else:
            text += f"ID:{o['id']} | {o.get('almaz')} | {o.get('price')} so'm | {o.get('status')}\n"
    bot.send_message(msg.chat.id, text)

@bot.message_handler(func=lambda m: m.text == "💳 Kartani o'zgartirish")
def change_card(msg):
    if not is_admin(msg.from_user.id):
        bot.send_message(msg.chat.id, "❌ Faqat admin ishlata oladi.")
        return
    bot.send_message(msg.chat.id, "💳 Yangi kartani kiriting (masalan: 8600 **** **** 1234):")
    bot.register_next_step_handler(msg, save_new_card)

def save_new_card(msg):
    new_card = msg.text.strip()
    data = load_data()
    data["card"] = new_card
    save_data(data)
    bot.send_message(msg.chat.id, f"✅ Karta yangilandi: {new_card}")

@bot.message_handler(func=lambda m: m.text == "💰 Balans qo'shish")
def admin_add_balance_start(msg):
    if not is_admin(msg.from_user.id):
        bot.send_message(msg.chat.id, "❌ Faqat admin ishlata oladi.")
        return
    bot.send_message(msg.chat.id, "👤 Balans qo'shish uchun foydalanuvchi ID sini kiriting:")
    bot.register_next_step_handler(msg, ask_balance_user)

def ask_balance_user(msg):
    uid = msg.text.strip()
    if not uid.isdigit():
        bot.send_message(msg.chat.id, "❌ Noto'g'ri ID.")
        return
    bot.send_message(msg.chat.id, "💵 Qo'shiladigan summani kiriting (so'm):")
    bot.register_next_step_handler(msg, lambda m: do_add_balance(m, uid))

def do_add_balance(msg, uid):
    try:
        amount = int(msg.text.strip())
    except:
        bot.send_message(msg.chat.id, "❌ Noto'g'ri summa.")
        return
    data = load_data()
    if uid not in data["users"]:
        data["users"][uid] = {"total_orders":0, "balance":0, "joined_at": datetime.utcnow().isoformat()}
    data["users"][uid]["balance"] = data["users"][uid].get("balance",0) + amount
    save_data(data)
    bot.send_message(msg.chat.id, f"✅ {uid} ga {amount} so'm balans qo'shildi.")
    try:
        bot.send_message(int(uid), f"💰 Sizga admin tomonidan {amount} so'm balans qo'shildi.")
    except:
        pass

@bot.message_handler(func=lambda m: m.text == "📈 Statistika")
def stats(msg):
    if not is_admin(msg.from_user.id):
        bot.send_message(msg.chat.id, "❌ Faqat admin ishlata oladi.")
        return
    data = load_data()
    users_count = len(data.get("users",{}))
    orders_count = len(data.get("orders",[]))
    total_income = sum(o.get("price",0) for o in data.get("orders",[]) if o.get("status")=="approved" and o.get("type")!="topup")
    text = f"📊 Statistika:\n👥 Foydalanuvchilar: {users_count}\n📦 Buyurtmalar: {orders_count}\n✅ Tasdiqlangan tushum: {total_income} so'm"
    bot.send_message(msg.chat.id, text)

@bot.message_handler(func=lambda m: m.text == "📤 Xabar yuborish")
def admin_broadcast(msg):
    if not is_admin(msg.from_user.id):
        bot.send_message(msg.chat.id, "❌ Faqat admin ishlata oladi.")
        return
    bot.send_message(msg.chat.id, "📢 Yuboriladigan xabarni kiriting:")
    bot.register_next_step_handler(msg, do_broadcast)

def do_broadcast(msg):
    text = msg.text
    data = load_data()
    users = list(data.get("users",{}).keys())
    count = 0
    for uid in users:
        try:
            bot.send_message(int(uid), text)
            count += 1
        except:
            pass
    bot.send_message(msg.chat.id, f"✅ Xabar {count} foydalanuvchiga yuborildi.")

@bot.message_handler(func=lambda m: m.text == "⬅️ Orqaga")
def back(msg):
    start(msg)

# ---------- PROFILE & ORDERS ----------
@bot.message_handler(func=lambda m: m.text == "🧾 Profil")
def profile(msg):
    ensure_user(msg.from_user)
    data = load_data()
    u = data["users"].get(str(msg.from_user.id), {"total_orders":0,"balance":0,"joined_at":"-"})
    text = (f"👤 Profil\nID: {msg.from_user.id}\nJami buyurtmalar: {u.get('total_orders',0)}\n"
            f"Balans: {u.get('balance',0)} so'm\nRo'yxatdan o'tgan: {u.get('joined_at')}\n\n"
            "Buyurtmalarni ko'rish uchun: /myorders")
    bot.send_message(msg.chat.id, text)

@bot.message_handler(commands=['myorders'])
def myorders(msg):
    data = load_data()
    uid = str(msg.from_user.id)
    orders = [o for o in data.get("orders", []) if str(o.get("user_id","")) == uid]
    if not orders:
        bot.send_message(msg.chat.id, "📭 Buyurtmalaringiz yo'q.")
        return
    text = "📦 Sizning buyurtmalar:\n"
    for o in sorted(orders, key=lambda x: x.get("created_at",""), reverse=True):
        typ = o.get("type","purchase")
        if typ == "topup":
            text += f"Topup ID:{o['id']} | {o.get('amount')} so'm | {o.get('status')}\n"
        else:
            text += f"ID:{o['id']} | {o.get('almaz')} | {o.get('price')} so'm | {o.get('status')}\n"
    bot.send_message(msg.chat.id, text)

# ---------- SUPPORT ----------
@bot.message_handler(func=lambda m: m.text == "📞 Yordam")
def support(msg):
    bot.send_message(msg.chat.id, "📩 Murojaatingizni yozing — adminga yuboraman.")
    bot.register_next_step_handler(msg, forward_support)

def forward_support(msg):
    text = msg.text or ""
    user = msg.from_user
    data = load_data()
    # send to all admins
    for adm in data.get("admins", []):
        try:
            bot.send_message(int(adm), f"🆘 Yangi murojaat!\n👤 @{getattr(user,'username','')}\nID: {user.id}\n\n{text}")
        except:
            pass
    bot.send_message(msg.chat.id, "✅ Murojaatingiz adminlarga yuborildi.")

# ---------- FALLBACK ----------
@bot.message_handler(func=lambda m: True, content_types=['text','photo'])
def fallback(msg):
    if msg.content_type == "photo":
        bot.send_message(msg.chat.id, "Agar bu chek bo'lsa, iltimos kerakli buyurtma qadamida yuboring.")
    else:
        if msg.text and msg.text.startswith("/"):
            return
        bot.send_message(msg.chat.id, "🔹 Men tushunmadim. Asosiy menyudan tanlang yoki /start bosing.")

# ---------- RUN ----------
if __name__ == "__main__":
    ensure_dirs()
    print("🤖 Bot ishga tushdi (polling)...")
    bot.infinity_polling()
