import io
from urllib.parse import urlencode, quote
from typing import Dict, Tuple
import qrcode


def generate_upi_payment_data(
    vpa: str,
    name: str,
    amount: float,
    order_code: str,
    note: str = "",
) -> Tuple[str, Dict[str, str], io.BytesIO]:
    """
    Builds UPI URI, deep links, and creates a QR code BytesIO object.
    """
    clean_vpa = vpa.strip()
    clean_name = name.strip()
    formatted_amount = f"{amount:.2f}"
    order_note = note or f"Pay for {order_code}"

    # NPCI standard query parameters
    params = {
        "pa": clean_vpa,
        "pn": clean_name,
        "am": formatted_amount,
        "cu": "INR",
        "tn": order_note,
        "tr": order_code,
    }
    encoded_query = urlencode(params)
    standard_uri = f"upi://pay?{encoded_query}"

    # App-specific deep links
    deep_links = {
        "PhonePe": f"phonepe://pay?{encoded_query}",
        "Google Pay": f"tez://upi/pay?{encoded_query}",
        "Paytm": f"paytmmp://pay?{encoded_query}",
        "BHIM": f"bhim://pay?{encoded_query}",
    }

    # Generate QR Code image in-memory
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=2,
    )
    qr.add_data(standard_uri)
    qr.make(fit=True)

    img = qr.make_image(fill_color="black", back_color="white")
    bio = io.BytesIO()
    bio.name = f"{order_code}_qr.png"
    img.save(bio, "PNG")
    bio.seek(0)

    return standard_uri, deep_links, bio
