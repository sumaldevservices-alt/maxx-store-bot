import httpx
import re
from typing import Tuple, Dict, Any
from config import GATEWAY_URL
from database import is_utr_used

# 10 to 24 alphanumeric reference
UTR_REGEX = re.compile(r"^[a-zA-Z0-9]{8,24}$")


async def verify_payment(utr: str, amount: float) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Verifies payment UTR with the external verification gateway.
    Returns: (is_success, display_message, raw_data)
    """
    clean_utr = utr.strip()

    if not clean_utr:
        return False, "❌ UTR / Transaction ID cannot be empty.", {}

    if not UTR_REGEX.match(clean_utr):
        return (
            False,
            "❌ Invalid UTR format. Please provide a valid 12-digit UPI reference number.",
            {},
        )

    # 1. Anti-Replay Check (local database)
    if await is_utr_used(clean_utr):
        return (
            False,
            "⚠️ This UTR has already been used for an order. Duplicate claims are prohibited.",
            {},
        )

    # 2. Call Verification API
    params = {
        "txn_id": clean_utr,
        "amount": f"{amount:.2f}",
    }

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.get(GATEWAY_URL, params=params)

        if resp.status_code != 200:
            return (
                False,
                f"❌ Gateway returned status {resp.status_code}. Please try again shortly.",
                {},
            )

        data = resp.json()
    except httpx.TimeoutException:
        return (
            False,
            "⏱️ Gateway verification timed out. Bank servers might be busy, please try again in 1 minute.",
            {},
        )
    except Exception as e:
        return False, f"❌ Error contacting verification gateway: {str(e)}", {}

    status = str(data.get("status", "")).lower()
    confidence = data.get("confidence", 0)

    # Success conditions
    if status in ["success", "ok"] or (confidence and confidence >= 80):
        return True, "✅ Payment successfully verified by bank gateway!", data

    # Failure / Not found
    msg = data.get("message") or "Payment not found or amount did not match."
    return False, f"❌ {msg}", data
