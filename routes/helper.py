from datetime import datetime, timezone
from flask import Blueprint, current_app, flash, g, jsonify, redirect, render_template, request, url_for
from models import Booking, Notification, Payment, Review, ServiceCategory, db
from routes.auth import LOCATION_COORDS
from services.invoice_service import create_or_update_invoice_for_booking
from services.notification_service import notify_booking_event
from services.qr_service import generate_booking_payment_qr, generate_helper_qr
from utils import role_required, save_uploaded_file

helper_bp = Blueprint("helper", __name__, url_prefix="/helper")


@helper_bp.route("/dashboard")
@role_required("helper")
def dashboard():
    hp = g.user.helper_profile
    if not hp.qr_code_path:
        generate_helper_qr(hp, request.url_root)
        db.session.commit()

    categories = ServiceCategory.query.filter_by(is_active=True).order_by(ServiceCategory.id).all()
    all_bookings = (
        Booking.query.filter_by(helper_id=hp.id)
        .order_by(Booking.created_at.desc())
        .all()
    )

    pending_requests = [b for b in all_bookings if b.status == "Pending"]
    upcoming_jobs = [b for b in all_bookings if b.status in ("Accepted", "On the Way", "Arriving", "In Progress")]
    history_jobs = [b for b in all_bookings if b.status in ("Completed", "Rejected", "Cancelled")]

    paid_payments = Payment.query.filter_by(helper_id=hp.id, payment_status="Paid").all()
    pending_payments = Payment.query.filter(
        Payment.helper_id == hp.id, Payment.payment_status != "Paid"
    ).all()
    total_earnings = sum(p.amount for p in paid_payments)
    pending_earnings = sum(p.amount for p in pending_payments)

    reviews = Review.query.filter_by(helper_id=hp.id).order_by(Review.created_at.desc()).all()
    notifications = (
        Notification.query.filter_by(user_id=g.user.id)
        .order_by(Notification.created_at.desc())
        .limit(10)
        .all()
    )
    selected_additional = [s.strip() for s in (hp.additional_services or "").split(",") if s.strip()]

    return render_template(
        "helper/dashboard.html",
        hp=hp,
        categories=categories,
        selected_additional=selected_additional,
        pending_requests=pending_requests,
        upcoming_jobs=upcoming_jobs,
        history_jobs=history_jobs,
        total_earnings=total_earnings,
        pending_earnings=pending_earnings,
        paid_payments=paid_payments,
        reviews=reviews,
        notifications=notifications,
        areas=LOCATION_COORDS.keys(),
    )


@helper_bp.route("/toggle-online", methods=["POST"])
@role_required("helper")
def toggle_online():
    hp = g.user.helper_profile
    hp.is_online = not hp.is_online
    db.session.commit()
    if request.headers.get("X-Requested-With") == "fetch" or request.is_json:
        return jsonify({"is_online": hp.is_online})
    flash(f"You are now {'Online (Available for Bookings)' if hp.is_online else 'Offline'}.", "info")
    return redirect(url_for("helper.dashboard"))


@helper_bp.route("/profile", methods=["POST"])
@role_required("helper")
def update_profile():
    hp = g.user.helper_profile
    full_name = request.form.get("full_name", "").strip()
    phone = request.form.get("phone", "").strip()
    primary_category_id = request.form.get("primary_category_id", type=int)
    additional_services = request.form.getlist("additional_services")
    skills = request.form.get("skills", "").strip()
    experience_years = request.form.get("experience_years", type=int) or 0
    service_location = request.form.get("service_location", "").strip()
    charge_type = request.form.get("charge_type", "fixed")
    service_charge = request.form.get("service_charge", type=float) or hp.service_charge
    working_hours_start = request.form.get("working_hours_start", "08:00")
    working_hours_end = request.form.get("working_hours_end", "20:00")
    working_days = ",".join(request.form.getlist("working_days")) or hp.working_days
    bio = request.form.get("bio", "").strip()

    if not full_name or not phone or not skills or not service_location:
        flash("Name, phone, skills, and service location are required.", "error")
        return redirect(url_for("helper.dashboard") + "#profile")

    g.user.full_name = full_name
    g.user.phone = phone
    if primary_category_id:
        hp.primary_category_id = primary_category_id
    hp.additional_services = ",".join(additional_services)
    hp.skills = skills
    hp.experience_years = max(0, experience_years)
    hp.service_location = service_location
    if service_location in LOCATION_COORDS:
        lat, lng = LOCATION_COORDS[service_location]
        hp.latitude, hp.longitude = lat, lng
        g.user.latitude, g.user.longitude = lat, lng
    hp.charge_type = charge_type if charge_type in ("hourly", "fixed", "depend_on_work") else "fixed"
    hp.service_charge = 0.0 if charge_type == "depend_on_work" and service_charge <= 0 else max(0.0, service_charge)
    hp.working_hours_start = working_hours_start
    hp.working_hours_end = working_hours_end
    hp.working_days = working_days
    hp.bio = bio

    try:
        pic = save_uploaded_file(request.files.get("profile_picture"), "profiles")
        if pic:
            g.user.profile_picture = pic
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("helper.dashboard") + "#profile")

    db.session.commit()
    flash("Helper profile and availability settings saved.", "success")
    return redirect(url_for("helper.dashboard") + "#profile")


@helper_bp.route("/documents", methods=["POST"])
@role_required("helper")
def upload_documents():
    hp = g.user.helper_profile
    try:
        gov_id = save_uploaded_file(
            request.files.get("gov_id_doc"),
            "documents",
            current_app.config["ALLOWED_DOC_EXTENSIONS"],
        )
        cert = save_uploaded_file(
            request.files.get("certificate_doc"),
            "documents",
            current_app.config["ALLOWED_DOC_EXTENSIONS"],
        )
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("helper.dashboard") + "#documents")

    if not gov_id and not cert:
        flash("Please choose at least one verification document to upload.", "warning")
        return redirect(url_for("helper.dashboard") + "#documents")

    if gov_id:
        hp.gov_id_doc = gov_id
    if cert:
        hp.certificate_doc = cert
    hp.verification_status = "pending"
    hp.verification_notes = "Documents re-submitted for admin review."
    db.session.commit()
    flash("Documents uploaded and queued for administrator verification.", "success")
    return redirect(url_for("helper.dashboard") + "#documents")


@helper_bp.route("/bookings/<int:booking_id>/action", methods=["POST"])
@role_required("helper")
def booking_action(booking_id: int):
    hp = g.user.helper_profile
    booking = Booking.query.get_or_404(booking_id)
    if booking.helper_id != hp.id:
        flash("Unauthorized booking action.", "error")
        return redirect(url_for("helper.dashboard"))

    action = request.form.get("action", "")
    if booking.status != "Pending":
        flash("Only pending booking requests can be accepted or rejected.", "warning")
        return redirect(url_for("helper.dashboard"))

    if action == "accept":
        booking.status = "Accepted"
        notify_booking_event(booking, "booking_accepted")
        flash(f"Booking {booking.booking_code} accepted!", "success")
    elif action == "reject":
        reason = request.form.get("rejection_reason", "Schedule conflict").strip()
        booking.status = "Rejected"
        booking.rejection_reason = reason
        notify_booking_event(booking, "booking_rejected", extra=f"Reason: {reason}")
        flash(f"Booking {booking.booking_code} rejected.", "info")
    else:
        flash("Invalid action.", "error")

    db.session.commit()
    return redirect(url_for("helper.dashboard"))


@helper_bp.route("/bookings/<int:booking_id>/status", methods=["POST"])
@role_required("helper")
def update_job_status(booking_id: int):
    hp = g.user.helper_profile
    booking = Booking.query.get_or_404(booking_id)
    if booking.helper_id != hp.id:
        flash("Unauthorized booking update.", "error")
        return redirect(url_for("helper.dashboard"))

    new_status = request.form.get("status", "")
    allowed = {"Accepted", "On the Way", "Arriving", "In Progress", "Completed"}
    if new_status not in allowed:
        flash("Invalid job status selected.", "error")
        return redirect(url_for("helper.dashboard"))

    booking.status = new_status
    event_map = {
        "On the Way": "helper_on_the_way",
        "Arriving": "helper_arriving",
        "In Progress": "job_started",
        "Completed": "job_completed",
    }

    if new_status == "Completed":
        booking.helper_current_lat = booking.customer_lat
        booking.helper_current_lng = booking.customer_lng
        labour = request.form.get("labour_charges", type=float)
        material = request.form.get("material_costs", type=float) or 0.0
        additional = request.form.get("additional_charges", type=float) or 0.0
        discount = request.form.get("discount_amount", type=float) or 0.0
        notes = request.form.get("invoice_notes", "").strip()

        inv = create_or_update_invoice_for_booking(
            booking,
            labour_charges=labour if labour is not None else booking.estimated_amount,
            material_costs=material,
            additional_charges=additional,
            discount_amount=discount,
            notes=notes,
        )
        if not booking.payment:
            p = Payment(
                booking_id=booking.id,
                customer_id=booking.customer_id,
                helper_id=hp.id,
                amount=inv.total_amount,
                payment_mode="UPI",
                payment_status="Unpaid",
                transaction_ref=f"TXN-HH-{booking.id}-INIT",
                gateway_mode="demo",
            )
            p.qr_code_path = generate_booking_payment_qr(booking, inv.total_amount, request.url_root)
            db.session.add(p)
        else:
            booking.payment.qr_code_path = generate_booking_payment_qr(
                booking, inv.total_amount, request.url_root
            )
        hp.completed_jobs += 1

    if new_status in event_map:
        notify_booking_event(booking, event_map[new_status])

    db.session.commit()
    flash(f"Booking {booking.booking_code} updated to '{new_status}'.", "success")
    return redirect(request.referrer or url_for("helper.dashboard"))


@helper_bp.route("/bookings/<int:booking_id>/confirm-cash", methods=["POST"])
@role_required("helper")
def confirm_cash_payment(booking_id: int):
    hp = g.user.helper_profile
    booking = Booking.query.get_or_404(booking_id)
    if booking.helper_id != hp.id or not booking.payment:
        flash("Payment record not found.", "error")
        return redirect(url_for("helper.dashboard"))

    if booking.payment.payment_mode != "Cash":
        flash("Only Cash payments can be confirmed manually by the helper.", "warning")
        return redirect(url_for("helper.dashboard"))

    booking.payment.payment_status = "Paid"
    booking.payment.paid_at = datetime.now(timezone.utc)
    notify_booking_event(
        booking,
        "payment_successful",
        extra=f"Cash payment of ₹{booking.payment.amount:.2f} confirmed by helper.",
    )
    db.session.commit()
    flash("Cash payment confirmed as Paid.", "success")
    return redirect(request.referrer or url_for("helper.dashboard"))
