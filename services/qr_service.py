from pathlib import Path
import qrcode
from flask import current_app


def _save_qr_image(payload: str, filename: str) -> str:
    qr_dir = Path(current_app.config["UPLOAD_FOLDER"]) / "qrcodes"
    qr_dir.mkdir(parents=True, exist_ok=True)
    filepath = qr_dir / filename

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=3,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0f172a", back_color="#ffffff")
    img.save(filepath)
    return f"/uploads/qrcodes/{filename}"


def generate_helper_qr(helper_profile, base_url: str = "") -> str:
    """Generate a unique QR code for a helper profile."""
    prefix = base_url.rstrip("/")
    payload = f"{prefix}/qr/helper/{helper_profile.id}"
    filename = f"helper_{helper_profile.id}.png"
    rel_path = _save_qr_image(payload, filename)
    helper_profile.qr_code_path = rel_path
    return rel_path


def generate_booking_payment_qr(booking, amount: float, base_url: str = "") -> str:
    """Generate a booking-specific payment QR code (display/scan only, not payment proof)."""
    prefix = base_url.rstrip("/")
    payload = f"{prefix}/qr/booking/{booking.id}?amount={amount:.2f}&code={booking.booking_code}"
    filename = f"booking_{booking.id}.png"
    return _save_qr_image(payload, filename)
