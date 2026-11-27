import asyncio
import database as db


async def seed():
    await db.init_db()

    # Product 1
    p1 = await db.add_product(
        name="Telegram Premium (1 Month)",
        description="Official Telegram Premium 1-Month Gift Link / Activation Code. Activates instantly on your account.",
        price=149.00,
    )
    await db.add_stock_items(p1, [
        "TG-PREM-GIFT-A89481-CLAIM-AT-T.ME",
        "TG-PREM-GIFT-B19284-CLAIM-AT-T.ME",
    ])

    # Product 2
    p2 = await db.add_product(
        name="Netflix 4K UHD Profile (Private)",
        description="Private single-screen UHD profile with custom 4-digit PIN lock. 30 days validity with replacement guarantee.",
        price=89.00,
    )
    await db.add_stock_items(p2, [
        "Account: netflix_vip01@stream.io | Pass: Str0ng#2026 | Profile: 4 | PIN: 1290",
        "Account: netflix_vip02@stream.io | Pass: Fast#2026! | Profile: 2 | PIN: 8812",
    ])

    # Product 3
    p3 = await db.add_product(
        name="YouTube Premium (6 Months)",
        description="Family invite link for 6 months ad-free YouTube + YouTube Music background play.",
        price=199.00,
    )
    await db.add_stock_items(p3, [
        "https://families.google.com/join/yt-invite-token-998811",
    ])

    print("Store seeded with 3 demo products and real stock!")


if __name__ == "__main__":
    asyncio.run(seed())
