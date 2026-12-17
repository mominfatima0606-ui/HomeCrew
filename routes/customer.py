from flask import Blueprint, flash, g, redirect, render_template, request, url_for
from models import Booking, Complaint, Notification, Payment, ServiceCategory, db
from routes.auth import LOCATION_COORDS
from services.matching_service import recommend_helpers
from utils import role_required, save_uploaded_file

customer_bp = Blueprint("customer", __name__, url_prefix="/customer")


@customer_bp.route("/dashboard")
@role_required("customer")
def dashboard():
    categories = ServiceCategory.query.filter_by(is_active=True).order_by(ServiceCategory.id).all()
    search_q = request.args.get("q", "").strip()
    cat_filter = request.args.get("category", "").strip()

    recommended = recommend_helpers(
        category_slug=cat_filter or None,
        customer_lat=g.user.latitude,
        customer_lng=g.user.longitude,
        search_query=search_q,
        limit=6,
    )
    nearby_online = recommend_helpers(
        customer_lat=g.user.latitude,
        customer_lng=g.user.longitude,
        only_online=True,
        limit=4,
    )
    nearby_online.sort(key=lambda item: item["distance_km"])

    all_bookings = (
        Booking.query.filter_by(customer_id=g.user.id)
        .order_by(Booking.created_at.desc())
        .all()
    )
    active_statuses = {"Pending", "Accepted", "On the Way", "Arriving", "In Progress"}
    current_bookings = [b for b in all_bookings if b.status in active_statuses]
    previous_bookings = [b for b in all_bookings if b.status not in active_statuses]

    payments = (
        Payment.query.filter_by(customer_id=g.user.id)
        .order_by(Payment.created_at.desc())
        .limit(10)
        .all()
    )
    notifications = (
        Notification.query.filter_by(user_id=g.user.id)
        .order_by(Notification.created_at.desc())
        .limit(12)
        .all()
    )
    complaints = (
        Complaint.query.filter_by(reporter_id=g.user.id)
        .order_by(Complaint.created_at.desc())
        .all()
    )

    return render_template(
        "customer/dashboard.html",
        categories=categories,
        recommended=recommended,
        nearby_online=nearby_online,
        current_bookings=current_bookings,
        previous_bookings=previous_bookings,
        payments=payments,
        notifications=notifications,
        complaints=complaints,
        areas=LOCATION_COORDS.keys(),
        search_q=search_q,
        cat_filter=cat_filter,
    )


@customer_bp.route("/profile", methods=["POST"])
@role_required("customer")
def update_profile():
    full_name = request.form.get("full_name", "").strip()
    phone = request.form.get("phone", "").strip()
    address = request.form.get("address", "").strip()
    area = request.form.get("area", "").strip()
    new_password = request.form.get("new_password", "")

    if not full_name or not phone or not address:
        flash("Name, phone, and address cannot be empty.", "error")
        return redirect(url_for("customer.dashboard") + "#settings")

    g.user.full_name = full_name
    g.user.phone = phone
    g.user.address = address
    if area in LOCATION_COORDS:
        g.user.latitude, g.user.longitude = LOCATION_COORDS[area]

    if new_password:
        if len(new_password) < 8:
            flash("New password must be at least 8 characters.", "error")
            return redirect(url_for("customer.dashboard") + "#settings")
        g.user.set_password(new_password)

    try:
        pic = save_uploaded_file(request.files.get("profile_picture"), "profiles")
        if pic:
            g.user.profile_picture = pic
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("customer.dashboard") + "#settings")

    db.session.commit()
    flash("Profile settings updated successfully.", "success")
    return redirect(url_for("customer.dashboard") + "#settings")


@customer_bp.route("/complaints", methods=["POST"])
@role_required("customer", "helper")
def file_complaint():
    booking_id = request.form.get("booking_id", type=int)
    subject = request.form.get("subject", "").strip()
    description = request.form.get("description", "").strip()

    if not subject or not description:
        flash("Please provide a subject and description for your support ticket.", "error")
        return redirect(request.referrer or url_for("customer.dashboard"))

    complaint = Complaint(
        booking_id=booking_id if booking_id else None,
        reporter_id=g.user.id,
        subject=subject,
        description=description,
        status="Open",
    )
    db.session.add(complaint)
    db.session.commit()
    flash("Support complaint submitted. An administrator will review it shortly.", "success")
    return redirect(request.referrer or url_for("customer.dashboard"))
