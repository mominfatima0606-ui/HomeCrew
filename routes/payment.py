import uuid
from datetime import datetime, timezone
from pathlib import Path
from flask import Blueprint, current_app, flash, g, redirect, render_template, request, send_file, url_for
from models import Booking, Invoice, Payment, db
from services.invoice_service import create_or_update_invoice_for_booking, generate_invoice_pdf
from services.notification_service import notify_booking_event
from services.qr_service import generate_booking_payment_qr
from utils import login_required, verify_booking_participant

payment_bp = Blueprint("payment", __name__)

VALID_MODES = {"UPI", "QR Code", "Card", "Cash", "Net Banking"}


@payment_bp.route("/bookings/<int:booking_id>/pay", methods=["GET", "POST"])
@login_required
def pay_booking(booking_id: int):
    booking = Booking.query.get_or_404(booking_id)
    verify_booking_participant(booking, g.user)

    invoice = booking.invoice
    if not invoice:
        invoice = create_or_update_invoice_for_booking(booking)
        db.session.commit()

    payment = booking.payment
    if not payment:
        payment = Payment(
            booking_id=booking.id,
            customer_id=booking.customer_id,
            helper_id=booking.helper_id,
            amount=invoice.total_amount,
            payment_mode="UPI",
            payment_status="Unpaid",
            transaction_ref=f"TXN-HH-{booking.id}-{uuid.uuid4().hex[:6].upper()}",
            gateway_mode="demo",
        )
        payment.qr_code_path = generate_booking_payment_qr(booking, invoice.total_amount, request.url_root)
        db.session.add(payment)
        db.session.commit()
    elif not payment.qr_code_path:
        payment.qr_code_path = generate_booking_payment_qr(booking, invoice.total_amount, request.url_root)
        db.session.commit()

    gateway_configured = bool(
        current_app.config.get("RAZORPAY_KEY_ID") and current_app.config.get("RAZORPAY_KEY_SECRET")
    )

    if request.method == "POST":
        if g.user.role != "customer" and g.user.role != "admin":
            flash("Only the booking customer can initiate payment.", "error")
            return redirect(url_for("payment.pay_booking", booking_id=booking.id))

        if payment.payment_status == "Paid":
            flash("This booking is already paid.", "info")
            return redirect(url_for("payment.pay_booking", booking_id=booking.id))

        mode = request.form.get("payment_mode", "").strip()
        if mode not in VALID_MODES:
            flash("Please select a valid payment method.", "error")
            return redirect(url_for("payment.pay_booking", booking_id=booking.id))

        details_masked = ""
        if mode == "UPI":
            upi_id = request.form.get("upi_id", "").strip()
            if not upi_id or "@" not in upi_id:
                flash("Please enter a valid UPI ID (e.g., name@upi).", "error")
                return redirect(url_for("payment.pay_booking", booking_id=booking.id))
            details_masked = upi_id
        elif mode == "Card":
            card_num = request.form.get("card_number", "").replace(" ", "")
            card_exp = request.form.get("card_exp", "").strip()
            card_cvv = request.form.get("card_cvv", "").strip()
            if len(card_num) < 12 or not card_exp or len(card_cvv) < 3:
                flash("Please provide valid card number, expiry, and security code.", "error")
                return redirect(url_for("payment.pay_booking", booking_id=booking.id))
            details_masked = f"Card ending •••• {card_num[-4:]}"
        elif mode == "Net Banking":
            bank_name = request.form.get("bank_name", "").strip()
            if not bank_name:
                flash("Please select your bank for Net Banking.", "error")
                return redirect(url_for("payment.pay_booking", booking_id=booking.id))
            details_masked = f"Net Banking ({bank_name})"
        elif mode == "QR Code":
            details_masked = f"Booking QR ({booking.booking_code}) - Awaiting Gateway Webhook"
        elif mode == "Cash":
            details_masked = "Cash to Helper upon job completion"

        payment.payment_mode = mode
        payment.amount = invoice.total_amount
        payment.payment_details_masked = details_masked
        payment.transaction_ref = f"TXN-HH-{booking.id}-{uuid.uuid4().hex[:6].upper()}"

        if mode == "Cash":
            payment.payment_status = "Cash Pending Confirmation"
            payment.gateway_mode = "cash"
            notify_booking_event(
                booking,
                "payment_pending",
                extra="Customer selected Cash payment. Helper will confirm once received.",
            )
            db.session.commit()
            flash("Cash payment mode recorded. Your helper will confirm receipt upon completion.", "info")
        elif gateway_configured:
            # External payment gateway hook (requires live gateway verification signature)
            payment.payment_status = "Pending Gateway Verification"
            payment.gateway_mode = "razorpay"
            notify_booking_event(
                booking,
                "payment_pending",
                extra=f"Initiated {mode} payment via gateway ({payment.transaction_ref}).",
            )
            db.session.commit()
            flash("Payment submitted to gateway. Awaiting verified gateway confirmation.", "info")
        else:
            # Honest Demo Mode: never claim fake payment success!
            payment.payment_status = "Pending Gateway Verification"
            payment.gateway_mode = "demo"
            notify_booking_event(
                booking,
                "payment_pending",
                extra=f"{mode} payment submitted ({payment.transaction_ref}). Awaiting gateway/admin verification.",
            )
            db.session.commit()
            flash(
                "Payment request recorded as 'Pending Gateway Verification'. No real payment gateway is connected in demo mode.",
                "warning",
            )

        return redirect(url_for("payment.pay_booking", booking_id=booking.id))

    return render_template(
        "payment.html",
        booking=booking,
        invoice=invoice,
        payment=payment,
        gateway_configured=gateway_configured,
    )


@payment_bp.route("/invoices/<int:invoice_id>")
@login_required
def view_invoice(invoice_id: int):
    invoice = Invoice.query.get_or_404(invoice_id)
    verify_booking_participant(invoice.booking, g.user)
    return render_template("invoice.html", invoice=invoice, booking=invoice.booking)


@payment_bp.route("/invoices/<int:invoice_id>/pdf")
@login_required
def download_invoice_pdf(invoice_id: int):
    invoice = Invoice.query.get_or_404(invoice_id)
    verify_booking_participant(invoice.booking, g.user)

    pdf_file = Path(current_app.config["INVOICE_FOLDER"]) / f"{invoice.invoice_number}.pdf"
    if not pdf_file.exists():
        generate_invoice_pdf(invoice)
        db.session.commit()

    return send_file(
        pdf_file,
        as_attachment=True,
        download_name=f"{invoice.invoice_number}.pdf",
        mimetype="application/pdf",
    )


@payment_bp.route("/transactions")
@login_required
def transaction_history():
    if g.user.role == "customer":
        payments = Payment.query.filter_by(customer_id=g.user.id).order_by(Payment.created_at.desc()).all()
    elif g.user.role == "helper":
        payments = Payment.query.filter_by(helper_id=g.user.helper_profile.id).order_by(Payment.created_at.desc()).all()
    else:
        payments = Payment.query.order_by(Payment.created_at.desc()).all()

    return render_template("transactions.html", payments=payments)
