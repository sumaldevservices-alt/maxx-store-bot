import logging
import random
import string
import html
from typing import Optional
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

from config import BOT_TOKEN, ADMIN_IDS
import database as db
import gateway
import qr_generator

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


def generate_order_code() -> str:
    rnd = "".join(random.choices(string.digits, k=6))
    return f"ORD-{rnd}"


# ==========================================
# USER COMMANDS & HANDLERS
# ==========================================

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not user:
        return

    await db.record_user(user.id, user.username, user.first_name)

    welcome_text = (
        f"👋 <b>Welcome to Maxx Store, {html.escape(user.first_name or 'Friend')}!</b>\n\n"
        "⚡ <b>Instant Delivery Digital Store</b> powered by real-time UPI verification.\n\n"
        "🛍️ <i>Browse accounts, keys, tools, and digital items below:</i>"
    )

    keyboard = [
        [InlineKeyboardButton("🛒 Browse Catalog", callback_data="menu_catalog")],
        [
            InlineKeyboardButton("📦 My Orders", callback_data="menu_orders"),
            InlineKeyboardButton("ℹ️ Help & Support", callback_data="menu_help"),
        ],
    ]
    if is_admin(user.id):
        keyboard.append([InlineKeyboardButton("⚙️ Admin Dashboard", callback_data="admin_dashboard")])

    reply_markup = InlineKeyboardMarkup(keyboard)

    if update.callback_query:
        await update.callback_query.answer()
        try:
            if update.callback_query.message and update.callback_query.message.photo:
                await update.callback_query.message.reply_text(
                    welcome_text, reply_markup=reply_markup, parse_mode=ParseMode.HTML
                )
            else:
                await update.callback_query.edit_message_text(
                    welcome_text, reply_markup=reply_markup, parse_mode=ParseMode.HTML
                )
        except Exception:
            await update.callback_query.message.reply_text(
                welcome_text, reply_markup=reply_markup, parse_mode=ParseMode.HTML
            )
    else:
        await update.message.reply_text(
            welcome_text, reply_markup=reply_markup, parse_mode=ParseMode.HTML
        )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    help_text = (
        "ℹ️ <b>How to buy on Maxx Store:</b>\n\n"
        "1. Click <b>🛒 Browse Catalog</b> and choose your item.\n"
        "2. Click <b>⚡ Buy Now</b> to generate a dynamic UPI payment QR code.\n"
        "3. Scan the QR code or pay to the UPI ID from PhonePe, GPay, or Paytm.\n"
        "4. Copy the <b>12-digit UPI Reference Number / UTR</b> from your payment app.\n"
        "5. <b>Send the UTR in this chat</b>.\n"
        "6. Bot will automatically verify the payment in 3 seconds and deliver your product immediately!\n\n"
        "📞 For any issues, contact store support or use /myorders to see past keys."
    )
    keyboard = [[InlineKeyboardButton("🔙 Main Menu", callback_data="menu_main")]]
    reply_markup = InlineKeyboardMarkup(keyboard)

    if update.callback_query:
        await update.callback_query.answer()
        try:
            if update.callback_query.message and update.callback_query.message.photo:
                await update.callback_query.message.reply_text(
                    help_text, reply_markup=reply_markup, parse_mode=ParseMode.HTML
                )
            else:
                await update.callback_query.edit_message_text(
                    help_text, reply_markup=reply_markup, parse_mode=ParseMode.HTML
                )
        except Exception:
            await update.callback_query.message.reply_text(
                help_text, reply_markup=reply_markup, parse_mode=ParseMode.HTML
            )
    else:
        await update.message.reply_text(
            help_text, reply_markup=reply_markup, parse_mode=ParseMode.HTML
        )


async def show_catalog(update: Update, context: ContextTypes.DEFAULT_TYPE):
    products = await db.get_products()
    if not products:
        msg = "📦 <b>Store is currently being stocked!</b>\n\nPlease check back in a few minutes."
        keyboard = [[InlineKeyboardButton("🔙 Main Menu", callback_data="menu_main")]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        if update.callback_query:
            await update.callback_query.edit_message_text(msg, reply_markup=reply_markup, parse_mode=ParseMode.HTML)
        else:
            await update.message.reply_text(msg, reply_markup=reply_markup, parse_mode=ParseMode.HTML)
        return

    text = "🛍️ <b>Available Products & Digital Items:</b>\n\n"
    keyboard = []
    for p in products:
        stock = p["stock_count"]
        stock_badge = f"✅ Stock: {stock}" if stock > 0 else "❌ Out of Stock"
        btn_text = f"{p['name']} — ₹{p['price']:.2f} ({stock_badge})"
        keyboard.append([InlineKeyboardButton(btn_text, callback_data=f"prod_{p['id']}")])

    keyboard.append([InlineKeyboardButton("🔙 Main Menu", callback_data="menu_main")])
    reply_markup = InlineKeyboardMarkup(keyboard)

    if update.callback_query:
        await update.callback_query.edit_message_text(
            text, reply_markup=reply_markup, parse_mode=ParseMode.HTML
        )
    else:
        await update.message.reply_text(
            text, reply_markup=reply_markup, parse_mode=ParseMode.HTML
        )


async def product_details_handler(update: Update, context: ContextTypes.DEFAULT_TYPE, product_id: int):
    query = update.callback_query
    await query.answer()

    product = await db.get_product(product_id)
    if not product:
        await query.edit_message_text("❌ Product not found.")
        return

    stock = product["stock_count"]
    status_icon = "🟢 In Stock" if stock > 0 else "🔴 Out of Stock"

    text = (
        f"📦 <b>{html.escape(product['name'])}</b>\n\n"
        f"📝 <b>Description:</b>\n{html.escape(product['description'] or 'No description provided.')}\n\n"
        f"💰 <b>Price:</b> ₹{product['price']:.2f}\n"
        f"📊 <b>Availability:</b> {status_icon} ({stock} remaining)\n"
    )

    buttons = []
    if stock > 0:
        buttons.append([InlineKeyboardButton("⚡ Buy Now (Instant Delivery)", callback_data=f"buy_{product['id']}")])
    else:
        buttons.append([InlineKeyboardButton("❌ Out of Stock", callback_data="noop")])

    buttons.append([
        InlineKeyboardButton("🔙 Catalog", callback_data="menu_catalog"),
        InlineKeyboardButton("🏠 Menu", callback_data="menu_main"),
    ])

    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode=ParseMode.HTML)


async def buy_product_handler(update: Update, context: ContextTypes.DEFAULT_TYPE, product_id: int):
    query = update.callback_query
    user = update.effective_user
    await query.answer()

    product = await db.get_product(product_id)
    if not product or product["stock_count"] <= 0:
        await query.edit_message_text(
            "❌ Sorry! This item is currently out of stock.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Catalog", callback_data="menu_catalog")]]),
        )
        return

    # Cancel any previous pending order
    await db.cancel_pending_orders_for_user(user.id)

    order_code = generate_order_code()
    amount = float(product["price"])
    await db.create_order(order_code, user.id, user.username or "", product_id, amount)

    upi_id = await db.get_setting("upi_id")
    payee_name = await db.get_setting("payee_name")

    # Generate UPI URI, Deep Links, and QR Image
    uri, deep_links, qr_bio = qr_generator.generate_upi_payment_data(
        vpa=upi_id,
        name=payee_name,
        amount=amount,
        order_code=order_code,
        note=f"Order {order_code}",
    )

    caption = (
        f"🛍️ <b>Order #{order_code} Created!</b>\n\n"
        f"📦 <b>Item:</b> {html.escape(product['name'])}\n"
        f"💰 <b>Payable Amount:</b> <code>₹{amount:.2f}</code>\n"
        f"🆔 <b>UPI ID:</b> <code>{html.escape(upi_id)}</code> (tap to copy)\n\n"
        "📱 <b>How to pay:</b>\n"
        "1. Scan the QR code above OR pay using any UPI app.\n"
        "2. Copy the <b>12-digit UTR / Reference Number</b> from your payment receipt.\n"
        "3. <b>Send the 12-digit UTR in this chat</b>.\n\n"
        "⏱️ Verification is 100% automated!"
    )

    keyboard = [
        [
            InlineKeyboardButton("PhonePe", url=deep_links["PhonePe"]),
            InlineKeyboardButton("Paytm", url=deep_links["Paytm"]),
        ],
        [
            InlineKeyboardButton("❌ Cancel Order", callback_data=f"cancel_order_{order_code}"),
        ],
    ]

    await query.message.reply_photo(
        photo=qr_bio,
        caption=caption,
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode=ParseMode.HTML,
    )


async def cancel_order_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user = update.effective_user
    await query.answer()

    await db.cancel_pending_orders_for_user(user.id)
    text = "❌ <b>Order Cancelled.</b>\n\nYou can start a new purchase anytime from the catalog."
    reply_markup = InlineKeyboardMarkup([[InlineKeyboardButton("🛒 Browse Catalog", callback_data="menu_catalog")]])

    try:
        if query.message and query.message.photo:
            await query.edit_message_caption(
                caption=text,
                reply_markup=reply_markup,
                parse_mode=ParseMode.HTML,
            )
        else:
            await query.edit_message_text(
                text=text,
                reply_markup=reply_markup,
                parse_mode=ParseMode.HTML,
            )
    except Exception:
        await query.message.reply_text(
            text=text,
            reply_markup=reply_markup,
            parse_mode=ParseMode.HTML,
        )


async def my_orders_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    orders = await db.get_user_orders(user.id, limit=5)

    if not orders:
        msg = "📦 <b>You have not made any purchases yet.</b>"
        keyboard = [[InlineKeyboardButton("🛒 Browse Catalog", callback_data="menu_catalog")]]
        if update.callback_query:
            await update.callback_query.answer()
            await update.callback_query.edit_message_text(
                msg, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode=ParseMode.HTML
            )
        else:
            await update.message.reply_text(
                msg, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode=ParseMode.HTML
            )
        return

    text = "📦 <b>Your Recent Orders:</b>\n\n"
    for o in orders:
        status_emoji = "✅" if o["status"] == "COMPLETED" else "⏳"
        text += (
            f"<b>Order #{o['order_code']}</b> — {status_emoji} {o['status']}\n"
            f"Item: {html.escape(o['product_name'])} | Amount: ₹{o['amount']:.2f}\n"
        )
        if o["status"] == "COMPLETED" and o.get("delivered_content"):
            text += f"🔑 <b>Key/Content:</b> <code>{html.escape(o['delivered_content'])}</code>\n"
        text += "-------------------------\n"

    keyboard = [
        [InlineKeyboardButton("🛒 Browse Catalog", callback_data="menu_catalog")],
        [InlineKeyboardButton("🔙 Main Menu", callback_data="menu_main")],
    ]
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(
            text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode=ParseMode.HTML
        )
    else:
        await update.message.reply_text(
            text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode=ParseMode.HTML
        )


# ==========================================
# UTR SUBMISSION & VERIFICATION HANDLER
# ==========================================

async def text_message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    text = (update.message.text or "").strip()

    # Check if user has an active PENDING order
    pending_order = await db.get_pending_order_for_user(user.id)
    if not pending_order:
        # Check if they typed a 12-digit number without an order
        if text.isdigit() and len(text) in [12, 10, 11]:
            await update.message.reply_text(
                "⚠️ <b>No active pending order found!</b>\n\n"
                "Please select an item from <b>🛒 /catalog</b> and click <b>Buy Now</b> before submitting a UTR.",
                parse_mode=ParseMode.HTML,
            )
        return

    # User has a pending order! Let's treat this text as UTR.
    # Check if looks like a plausible UTR
    clean_utr = text.replace(" ", "").strip()
    if len(clean_utr) < 8 or len(clean_utr) > 25:
        await update.message.reply_text(
            "❌ <b>Invalid UTR format.</b>\n\n"
            "Please send the <b>12-digit UPI reference number</b> from your payment receipt (e.g., <code>412345678901</code>).",
            parse_mode=ParseMode.HTML,
        )
        return

    # Anti-replay check first
    if await db.is_utr_used(clean_utr):
        await update.message.reply_text(
            "⚠️ <b>UTR Already Redeemed!</b>\n\n"
            "This reference number has already been claimed for another order. Each payment can only be redeemed once.",
            parse_mode=ParseMode.HTML,
        )
        return

    wait_msg = await update.message.reply_text(
        f"⏳ <b>Verifying UTR <code>{html.escape(clean_utr)}</code> with bank gateway...</b>\n"
        "Please hold on for 2-3 seconds.",
        parse_mode=ParseMode.HTML,
    )

    amount = float(pending_order["amount"])
    is_success, msg, _ = await gateway.verify_payment(clean_utr, amount)

    if not is_success:
        keyboard = [
            [InlineKeyboardButton("🔄 Re-try Verification", callback_data="noop")],
            [InlineKeyboardButton("❌ Cancel Order", callback_data=f"cancel_order_{pending_order['order_code']}")],
        ]
        await wait_msg.edit_text(
            f"❌ <b>Verification Failed!</b>\n\n"
            f"<i>{html.escape(msg)}</i>\n\n"
            "💡 <b>Tips:</b>\n"
            "• If you just paid, wait 1 minute for bank settlement and send UTR again.\n"
            "• Ensure you transferred the exact amount: <b>₹{amount:.2f}</b>",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode=ParseMode.HTML,
        )
        return

    # Payment verified! Now claim stock item atomically
    delivered_item = await db.complete_order_and_claim_stock(pending_order["id"], clean_utr)

    if not delivered_item:
        await wait_msg.edit_text(
            "⚠️ <b>Payment Verified, but Stock is Exhausted!</b>\n\n"
            "Your payment of ₹{amount:.2f} with UTR <code>{clean_utr}</code> was received, but the item just went out of stock!\n"
            "Please contact store support with your order code <code>{pending_order['order_code']}</code> for instant manual delivery or refund.",
            parse_mode=ParseMode.HTML,
        )
        # Alert admin immediately!
        for admin_id in ADMIN_IDS:
            try:
                await context.bot.send_message(
                    chat_id=admin_id,
                    text=(
                        f"🚨 <b>URGENT: OUT OF STOCK SALE!</b>\n"
                        f"User: @{html.escape(user.username or 'none')} (ID: {user.id})\n"
                        f"Product: {html.escape(pending_order['product_name'])}\n"
                        f"Amount: ₹{amount:.2f}\n"
                        f"UTR: <code>{clean_utr}</code>\n"
                        f"Order Code: <code>{pending_order['order_code']}</code>"
                    ),
                    parse_mode=ParseMode.HTML,
                )
            except Exception as e:
                logger.error(f"Failed to notify admin {admin_id}: {e}")
        return

    # Success delivery!
    success_msg = (
        "🎉 <b>PAYMENT VERIFIED! PRODUCT DELIVERED</b>\n\n"
        f"📦 <b>Item:</b> {html.escape(pending_order['product_name'])}\n"
        f"🧾 <b>Order Ref:</b> <code>{pending_order['order_code']}</code>\n"
        f"🔢 <b>UTR:</b> <code>{clean_utr}</code>\n\n"
        "🔑 <b>YOUR PRODUCT / LICENSE / ACCESS DETAILS:</b>\n"
        f"<code>{html.escape(delivered_item)}</code>\n\n"
        "✅ <i>Thank you for shopping with Maxx Store! Save this key securely.</i>"
    )

    keyboard = [
        [InlineKeyboardButton("📦 My Orders", callback_data="menu_orders")],
        [InlineKeyboardButton("🛒 Buy Another Item", callback_data="menu_catalog")],
    ]
    await wait_msg.edit_text(
        success_msg, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode=ParseMode.HTML
    )

    # Notify Admin of the successful sale
    for admin_id in ADMIN_IDS:
        try:
            await context.bot.send_message(
                chat_id=admin_id,
                text=(
                    f"💰 <b>NEW SALE NOTIFICATION!</b>\n\n"
                    f"👤 <b>Customer:</b> @{html.escape(user.username or 'none')} (ID: <code>{user.id}</code>)\n"
                    f"📦 <b>Product:</b> {html.escape(pending_order['product_name'])}\n"
                    f"💵 <b>Amount:</b> ₹{amount:.2f}\n"
                    f"🔖 <b>UTR:</b> <code>{clean_utr}</code>\n"
                    f"🧾 <b>Order:</b> <code>{pending_order['order_code']}</code>"
                ),
                parse_mode=ParseMode.HTML,
            )
        except Exception as e:
            logger.error(f"Failed to notify admin {admin_id}: {e}")


# ==========================================
# ADMIN DASHBOARD & COMMANDS
# ==========================================

async def admin_dashboard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not is_admin(user.id):
        return

    stats = await db.get_store_stats()
    upi_id = await db.get_setting("upi_id")

    text = (
        "⚙️ <b>Maxx Store — Admin Control Panel</b>\n\n"
        f"👥 <b>Total Users:</b> {stats['total_users']}\n"
        f"🛍️ <b>Active Products:</b> {stats['total_products']}\n"
        f"📦 <b>Total Stock Available:</b> {stats['active_stock']}\n"
        f"✅ <b>Successful Sales:</b> {stats['total_orders']}\n"
        f"💰 <b>Total Revenue:</b> ₹{stats['total_revenue']:.2f}\n"
        f"🆔 <b>Active UPI ID:</b> <code>{html.escape(upi_id)}</code>\n\n"
        "<b>Available Admin Commands:</b>\n"
        "• <code>/addproduct Name | Price | Description</code>\n"
        "• <code>/delproduct ProductID</code>\n"
        "• <code>/addstock ProductID Content</code>\n"
        "• <code>/setupi new_upi@bank</code>\n"
        "• <code>/broadcast Message</code>\n"
        "• <code>/stats</code>"
    )

    keyboard = [
        [InlineKeyboardButton("🛒 View Catalog", callback_data="menu_catalog")],
        [InlineKeyboardButton("🔙 Main Menu", callback_data="menu_main")],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(
            text, reply_markup=reply_markup, parse_mode=ParseMode.HTML
        )
    else:
        await update.message.reply_text(
            text, reply_markup=reply_markup, parse_mode=ParseMode.HTML
        )


async def admin_add_product(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not is_admin(user.id):
        return

    text = " ".join(context.args)
    if "|" not in text:
        await update.message.reply_text(
            "❌ <b>Usage:</b>\n<code>/addproduct Name | Price | Description</code>\n\n"
            "<b>Example:</b>\n<code>/addproduct Netflix 1 Month | 99 | High quality 4K UHD Profile</code>",
            parse_mode=ParseMode.HTML,
        )
        return

    parts = [p.strip() for p in text.split("|")]
    if len(parts) < 2:
        await update.message.reply_text("❌ Missing name or price.")
        return

    name = parts[0]
    try:
        price = float(parts[1])
    except ValueError:
        await update.message.reply_text("❌ Price must be a valid number.")
        return

    desc = parts[2] if len(parts) > 2 else ""

    prod_id = await db.add_product(name, desc, price)
    await update.message.reply_text(
        f"✅ <b>Product Added Successfully!</b>\n\n"
        f"🆔 <b>ID:</b> <code>{prod_id}</code>\n"
        f"📦 <b>Name:</b> {html.escape(name)}\n"
        f"💰 <b>Price:</b> ₹{price:.2f}\n\n"
        f"👉 <i>Now add stock using:</i> <code>/addstock {prod_id} license_key_or_content</code>",
        parse_mode=ParseMode.HTML,
    )


async def admin_delete_product(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not is_admin(user.id):
        return

    if not context.args or not context.args[0].isdigit():
        await update.message.reply_text("❌ <b>Usage:</b> <code>/delproduct ProductID</code>", parse_mode=ParseMode.HTML)
        return

    prod_id = int(context.args[0])
    success = await db.delete_product(prod_id)
    if success:
        await update.message.reply_text(f"✅ Product <code>{prod_id}</code> deleted.")
    else:
        await update.message.reply_text(f"❌ Product <code>{prod_id}</code> not found.")


async def admin_add_stock(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not is_admin(user.id):
        return

    if len(context.args) < 2 or not context.args[0].isdigit():
        await update.message.reply_text(
            "❌ <b>Usage:</b>\n<code>/addstock ProductID Content/Key</code>\n\n"
            "<b>Example:</b>\n<code>/addstock 1 email:password123</code>",
            parse_mode=ParseMode.HTML,
        )
        return

    prod_id = int(context.args[0])
    content = " ".join(context.args[1:])

    product = await db.get_product(prod_id)
    if not product:
        await update.message.reply_text(f"❌ Product <code>{prod_id}</code> not found.")
        return

    count = await db.add_stock_items(prod_id, [content])
    new_stock = product["stock_count"] + count

    await update.message.reply_text(
        f"✅ <b>Stock Added!</b>\n\n"
        f"📦 <b>Product:</b> {html.escape(product['name'])}\n"
        f"📊 <b>Total Stock Now:</b> {new_stock}",
        parse_mode=ParseMode.HTML,
    )


async def admin_set_upi(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not is_admin(user.id):
        return

    if not context.args or "@" not in context.args[0]:
        await update.message.reply_text(
            "❌ <b>Usage:</b> <code>/setupi yourname@bank</code>", parse_mode=ParseMode.HTML
        )
        return

    new_upi = context.args[0].strip()
    await db.set_setting("upi_id", new_upi)
    await update.message.reply_text(
        f"✅ <b>UPI ID updated!</b>\n\nNew UPI ID: <code>{html.escape(new_upi)}</code>",
        parse_mode=ParseMode.HTML,
    )


async def admin_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not is_admin(user.id):
        return

    msg = " ".join(context.args)
    if not msg:
        await update.message.reply_text("❌ <b>Usage:</b> <code>/broadcast Your announcement</code>", parse_mode=ParseMode.HTML)
        return

    user_ids = await db.get_all_user_ids()
    sent = 0
    failed = 0

    status_msg = await update.message.reply_text(f"📢 Broadcasting to {len(user_ids)} users...")

    for uid in user_ids:
        try:
            await context.bot.send_message(
                chat_id=uid,
                text=f"📢 <b>Announcement from Maxx Store:</b>\n\n{html.escape(msg)}",
                parse_mode=ParseMode.HTML,
            )
            sent += 1
        except Exception:
            failed += 1

    await status_msg.edit_text(
        f"✅ <b>Broadcast Finished!</b>\n\nDelivered: {sent}\nFailed/Blocked: {failed}",
        parse_mode=ParseMode.HTML,
    )


# ==========================================
# CALLBACK ROUTER
# ==========================================

async def callback_router(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    data = query.data

    if data == "menu_main":
        await start_command(update, context)
    elif data == "menu_catalog":
        await query.answer()
        await show_catalog(update, context)
    elif data == "menu_orders":
        await my_orders_handler(update, context)
    elif data == "menu_help":
        await help_command(update, context)
    elif data == "admin_dashboard":
        await admin_dashboard(update, context)
    elif data.startswith("prod_"):
        prod_id = int(data.split("_")[1])
        await product_details_handler(update, context, prod_id)
    elif data.startswith("buy_"):
        prod_id = int(data.split("_")[1])
        await buy_product_handler(update, context, prod_id)
    elif data.startswith("cancel_order_"):
        await cancel_order_handler(update, context)
    elif data == "noop":
        await query.answer()


# ==========================================
# APPLICATION ENTRYPOINT
# ==========================================

def main():
    import asyncio

    # Initialize DB synchronously or in loop
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(db.init_db())

    app = ApplicationBuilder().token(BOT_TOKEN).build()

    # User commands
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("catalog", show_catalog))
    app.add_handler(CommandHandler("myorders", my_orders_handler))
    app.add_handler(CommandHandler("help", help_command))

    # Admin commands
    app.add_handler(CommandHandler("admin", admin_dashboard))
    app.add_handler(CommandHandler("stats", admin_dashboard))
    app.add_handler(CommandHandler("addproduct", admin_add_product))
    app.add_handler(CommandHandler("delproduct", admin_delete_product))
    app.add_handler(CommandHandler("addstock", admin_add_stock))
    app.add_handler(CommandHandler("setupi", admin_set_upi))
    app.add_handler(CommandHandler("broadcast", admin_broadcast))

    # Callbacks
    app.add_handler(CallbackQueryHandler(callback_router))

    # Text messages (UTR verification)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_message_handler))

    logger.info("Maxx Store Telegram Bot initialized and polling...")
    app.run_polling()


if __name__ == "__main__":
    main()
