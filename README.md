<div align="center">

# 🛍️ Maxx Store — Automated UPI Telegram Store Bot

### **Zero-Fee Automated Digital Product Sales Engine with Real-Time UPI Verification**

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Telegram](https://img.shields.io/badge/Telegram-Bot%20API%20v22-0088cc?style=for-the-badge&logo=telegram&logoColor=white)](https://core.telegram.org/bots)
[![Fintech](https://img.shields.io/badge/Fintech-UPI%20Auto--Verify-00C853?style=for-the-badge&logo=cashapp&logoColor=white)](https://npci.org.in)
[![Database](https://img.shields.io/badge/SQLite-WAL%20Mode-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://sqlite.org)
[![License](https://img.shields.io/badge/License-MIT-green?style=for-the-badge)](LICENSE)

<p align="center">
  <b>A production-grade Telegram store bot engineered for selling digital items (software keys, accounts, subscriptions, licenses, courses) with dynamic NPCI UPI QR generation, automated 3-second bank gateway verification, and instant zero-downtime stock delivery.</b>
</p>

</div>

---

## ⚡ Core Capabilities

- ⚡ **Zero Gateway Commissions:** Direct customer-to-merchant UPI payments with 0% middleman fees.
- 📱 **Dynamic QR Generation:** Custom QR code images built on-the-fly with unique order codes, exact amounts, and payee metadata.
- 🔗 **Deep-Link Intent Buttons:** 1-tap redirect buttons for **PhonePe**, **Google Pay**, **Paytm**, and standard UPI apps.
- 🛡️ **Anti-Replay Fraud Protection:** Cryptographically enforces single-use UTR tracking in an atomic SQLite WAL table to prevent double spending.
- 📦 **Instant Auto-Delivery:** Upon gateway approval, available stock is atomically detached and delivered to the buyer within seconds.
- 🚨 **Admin Telemetry & Broadcast:** Real-time sale alerts to admin user IDs, stock exhaustion warnings, product management, and broadcast announcements.

---

## 🏗️ Architecture Flow

```text
[ Buyer ] ── Selects Product ──> [ Bot creates Order #ORD-XXXXX ]
                                        │
                                 Generates Dynamic QR + Deep Links
                                        │
                                  [ Payment Made ]
                                        │
[ Buyer ] ── Submits 12-Digit UTR ──────> [ Anti-Replay Check (DB) ]
                                                │ (Pass)
                                        [ Bank Verification Gateway ]
                                                │ (Approved)
                                        [ Atomic Stock Claim ]
                                                │
[ Buyer Receives Product Key ] <────────┴────────> [ Admin Receives Alert ]
```

---

## 🛠️ Admin Commands

Only authorized user IDs in `ADMIN_IDS` can access these commands:

| Command | Usage | Description |
| :--- | :--- | :--- |
| `/admin` | `/admin` | Interactive dashboard with revenue, users, and stock stats |
| `/addproduct` | `/addproduct Name \| Price \| Description` | Create a new digital product listing |
| `/delproduct` | `/delproduct <id>` | Delete an existing product |
| `/addstock` | `/addstock <product_id> <content>` | Add a single license key/account/file link |
| `/setupi` | `/setupi yourname@bank` | Live-update merchant UPI ID |
| `/broadcast` | `/broadcast Message` | Announce updates to all registered users |

---

## 🚀 Setup & Deployment

### 1. Environment Config (`.env`)
```env
BOT_TOKEN=your_telegram_bot_token
ADMIN_IDS=7250129503
GATEWAY_URL=https://payment-wine-kappa.vercel.app/api/verify
DEFAULT_UPI_ID=akash-sumal@fam
DEFAULT_PAYEE_NAME=Maxx Store
DB_PATH=store.db
```

### 2. Systemd Daemon (24/7 Background Run)
```ini
[Unit]
Description=Maxx Store Telegram Bot
After=network.target

[Service]
Type=simple
WorkingDirectory=/home/ubuntu/maxx_store_bot
ExecStart=/home/ubuntu/maxx_store_bot/venv/bin/python bot.py
Restart=always
RestartSec=5

[Install]
WantedBy=default.target
```

```bash
systemctl --user enable --now maxx-store-bot.service
```

---

## 📜 License

MIT License. Developed & Maintained by **Sumal Dev Services**.
