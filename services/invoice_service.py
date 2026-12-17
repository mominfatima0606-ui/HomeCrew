from datetime import datetime, timezone
from pathlib import Path
from flask import current_app
from fpdf import FPDF, XPos, YPos
from models import Invoice, db


def generate_invoice_pdf(invoice: Invoice) -> str:
    """Create a clean, printable PDF invoice saved under invoices/."""
    invoice_dir = Path(current_app.config["INVOICE_FOLDER"])
    invoice_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{invoice.invoice_number}.pdf"
    filepath = invoice_dir / filename

    booking = invoice.booking
    customer = booking.customer
    helper_user = booking.helper.user
    service_name = booking.service_category.name if booking.service_category else "Home Service"
    payment_mode = booking.payment.payment_mode if booking.payment else "Not Selected"
    payment_status = booking.payment.payment_status if booking.payment else "Unpaid"

    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)

    # Header band
    pdf.set_fill_color(15, 118, 110)
    pdf.rect(0, 0, 210, 36, "F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 20)
    pdf.set_xy(14, 10)
    pdf.cell(100, 10, "HomeCrew")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_xy(14, 21)
    pdf.cell(100, 6, "AI-Powered Home Services Marketplace | Official Tax Invoice")

    pdf.set_font("Helvetica", "B", 12)
    pdf.set_xy(130, 12)
    pdf.cell(66, 8, f"Invoice #{invoice.invoice_number}", align="R")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_xy(130, 21)
    gen_str = invoice.generated_at.strftime("%d %b %Y, %I:%M %p") if invoice.generated_at else ""
    pdf.cell(66, 6, f"Generated: {gen_str}", align="R")

    pdf.set_text_color(15, 23, 42)
    pdf.set_y(46)

    # Customer & Booking Details
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(95, 7, "Billed To (Customer):", new_x=XPos.RIGHT, new_y=YPos.TOP)
    pdf.cell(95, 7, "Service Details:", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_font("Helvetica", "", 10)
    pdf.cell(95, 6, f"Name: {customer.full_name}", new_x=XPos.RIGHT, new_y=YPos.TOP)
    pdf.cell(95, 6, f"Booking ID: {booking.booking_code}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.cell(95, 6, f"Phone: {customer.phone}", new_x=XPos.RIGHT, new_y=YPos.TOP)
    pdf.cell(95, 6, f"Service: {service_name}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.cell(95, 6, f"Email: {customer.email}", new_x=XPos.RIGHT, new_y=YPos.TOP)
    pdf.cell(95, 6, f"Helper: {helper_user.full_name} (ID #{booking.helper.id})", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.cell(95, 6, f"Booking Date: {booking.scheduled_date} {booking.scheduled_time}", new_x=XPos.RIGHT, new_y=YPos.TOP)
    pdf.cell(95, 6, f"Payment Mode: {payment_mode} ({payment_status})", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.ln(3)
    pdf.multi_cell(185, 6, f"Service Address: {booking.service_address}")
    pdf.ln(5)

    # Line items table header
    pdf.set_fill_color(241, 245, 249)
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(135, 9, "  Charge Description", border=1, fill=True)
    pdf.cell(50, 9, "Amount (INR)  ", border=1, align="R", fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    rows = [
        ("Labour Charges", invoice.labour_charges),
        ("Material Costs", invoice.material_costs),
        ("Additional Charges", invoice.additional_charges),
        ("Platform / Service Fee", invoice.platform_fee),
        ("Taxes (GST where applicable)", invoice.tax_amount),
    ]
    if invoice.discount_amount > 0:
        rows.append(("Discount", -invoice.discount_amount))

    pdf.set_font("Helvetica", "", 10)
    for label, val in rows:
        pdf.cell(135, 8, f"  {label}", border=1)
        prefix = "-" if val < 0 else ""
        pdf.cell(50, 8, f"{prefix}Rs. {abs(val):.2f}  ", border=1, align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_fill_color(236, 253, 245)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(135, 10, "  Total Payable Amount", border=1, fill=True)
    pdf.cell(50, 10, f"Rs. {invoice.total_amount:.2f}  ", border=1, align="R", fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    if invoice.notes:
        pdf.ln(5)
        pdf.set_font("Helvetica", "I", 9)
        pdf.multi_cell(185, 5, f"Notes: {invoice.notes}")

    pdf.ln(10)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(100, 116, 139)
    pdf.cell(0, 6, "Thank you for using HomeCrew. This is a computer-generated invoice.", align="C")

    pdf.output(str(filepath))
    rel_path = f"/invoices/{filename}"
    invoice.pdf_path = rel_path
    return rel_path


def create_or_update_invoice_for_booking(
    booking,
    labour_charges: float | None = None,
    material_costs: float = 0.0,
    additional_charges: float = 0.0,
    discount_amount: float = 0.0,
    notes: str = "",
) -> Invoice:
    """Automatically generate or update an itemized invoice upon job completion."""
    labour = float(labour_charges if labour_charges is not None else booking.estimated_amount or booking.helper.service_charge)
    materials = max(0.0, float(material_costs or 0.0))
    additional = max(0.0, float(additional_charges or 0.0))
    platform_fee = 30.0
    subtotal = labour + materials + additional + platform_fee
    # 5% standard service tax on platform + labour where applicable, kept transparent
    tax_amount = round(platform_fee * 0.18, 2)
    discount = max(0.0, float(discount_amount or 0.0))
    total = round(max(0.0, subtotal + tax_amount - discount), 2)

    invoice = booking.invoice
    if not invoice:
        inv_num = f"INV-{datetime.now(timezone.utc).strftime('%Y')}-{1000 + booking.id}"
        invoice = Invoice(
            invoice_number=inv_num,
            booking_id=booking.id,
        )
        db.session.add(invoice)

    invoice.labour_charges = round(labour, 2)
    invoice.material_costs = round(materials, 2)
    invoice.additional_charges = round(additional, 2)
    invoice.platform_fee = round(platform_fee, 2)
    invoice.tax_amount = tax_amount
    invoice.discount_amount = round(discount, 2)
    invoice.total_amount = total
    invoice.notes = notes or invoice.notes or "Generated automatically upon service completion."

    db.session.flush()
    generate_invoice_pdf(invoice)

    # Sync unpaid payment amount if payment hasn't been paid yet
    if booking.payment and booking.payment.payment_status != "Paid":
        booking.payment.amount = total

    return invoice
