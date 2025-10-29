# config.py
import os

# Prefer environment variables in production (safer).
BOT_TOKEN = os.getenv("BOT_TOKEN", "8402099225:AAGDqDX5GSDZ_0AcaMuPIkCYFbmlNglTCNQ")

# MASTER admin (sen) — o'zgartiring: integer Telegram ID
MASTER_ADMIN_ID = int(os.getenv("MASTER_ADMIN_ID", "7903688837"))

# Initial second admin (sheriging) — o'zgartiring: integer Telegram ID
SECOND_ADMIN_ID = int(os.getenv("SECOND_ADMIN_ID", "8054500480"))

# Yangiliklar kanal link
CHANNEL_LINK = os.getenv("CHANNEL_LINK", "https://t.me/babnikuzff")

# Karta raqami (foydalanuvchilarga ko'rsatiladi)
CARD_NUMBER = os.getenv("CARD_NUMBER", "9860176619790718")

# Data file
DATA_FILE = os.getenv("DATA_FILE", "data.json")

# Payments directory (optional)
PAYMENTS_DIR = os.getenv("PAYMENTS_DIR", "payments")
