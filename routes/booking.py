import random
from datetime import datetime, timezone
from flask import Blueprint, current_app, flash, g, redirect, render_template, request, url_for
from models import Booking, HelperProfile, Payment, Review, ServiceCategory, db
from routes.auth import LOCATION_COORDS
from services.matching_service import recommend_helpers
from services.notification_service import notify_booking_event
from services.qr_service import generate_booking_payment_qr
from utils import login_required, role_required, save_uploaded_file, verify_booking_participant

booking_bp = Blueprint("booking", __name__)


@booking_bp.route("/book", methods=["GET", "POST"])
@booking_bp.route("/book/<int:helper_id>", methods=["GET", "POST"])
@role_required("customer")
def create_booking(helper_id: int | None = None):
    categories = ServiceCategory.query.filter_by(is_active=True).order_by(ServiceCategory.id).all()
    helpers = HelperProfile.query.order_by(HelperProfile.is_online.desc(), HelperProfile.avg_rating.desc()).all()
    selected_helper = HelperProfile.query.get(helper_id) if helper_id else None
    preselect_cat = request.args.get("category", "")
    preselect_desc = request.args.get("description", "")

    if request.method == "POST":
        service_category_id = request.form.get("service_category_id", type=int)
        chosen_helper_id = request.form.get("helper_id", type=int)
        budget_min = request.form.get("budget_min", type=float)
        budget_max = request.form.get("budget_max", type=float)
        problem_description = request.form.get("problem_description", "").strip()
        scheduled_date = request.form.get("scheduled_date", "").strip()
        # Normalize dd/mm/yyyy or dd/mm/yy or yyyy-mm-dd cleanly to DD/MM/YYYY
        if "-" in scheduled_date and len(scheduled_date) == 10 and scheduled_date[4] == "-":
            y, m, d = scheduled_date.split("-")
            scheduled_date = f"{d}/{m}/{y}"
        elif "/" in scheduled_date:
            parts = [p.strip() for p in scheduled_date.split("/")]
            if len(parts) == 3 and len(parts[2]) == 2:
                scheduled_date = f"{parts[0].zfill(2)}/{parts[1].zfill(2)}/20{parts[2]}"

        time_hr = request.form.get("time_hour", "").strip()
        time_min = request.form.get("time_minute", "").strip()
        time_ampm = request.form.get("time_ampm", "").strip()
        if time_hr and time_min and time_ampm:
            scheduled_time = f"{time_hr.zfill(2)}:{time_min.zfill(2)} {time_ampm}"
        else:
            scheduled_time = request.form.get("scheduled_time", "").strip()
            if scheduled_time == "Custom":
                custom_raw = request.form.get("custom_time", "").strip()
                if custom_raw:
                    try:
                        scheduled_time = datetime.strptime(custom_raw, "%H:%M").strftime("%I:%M %p")
                    except ValueError:
                        scheduled_time = custom_raw
                else:
                    scheduled_time = ""

        # Support both single Address box and structured parts
        flat_no = request.form.get("flat_no", "").strip()
        building_name = request.form.get("building_name", "").strip()
        nearby_place = request.form.get("nearby_place", "").strip()
        addr_area = request.form.get("addr_area", "").strip()
        district = request.form.get("district", "").strip()
        pincode = request.form.get("pincode", "").strip()
        area = request.form.get("area", "").strip()

        structured_parts = [
            flat_no,
            building_name,
            f"Near {nearby_place}" if nearby_place else "",
            addr_area or area,
            district,
            f"Pincode: {pincode}" if pincode else "",
        ]
        assembled_address = ", ".join([p for p in structured_parts if p])
        service_address = request.form.get("service_address", "").strip() or assembled_address

        if request.form.get("confirm_terms_required") == "1" and request.form.get("confirm_terms") != "1":
            flash("Please tick the confirmation checkbox before confirming your booking.", "error")
            return render_template(
                "booking/create.html",
                categories=categories,
                helpers=helpers,
                selected_helper=selected_helper,
                areas=LOCATION_COORDS.keys(),
                preselect_cat=preselect_cat,
                preselect_desc=preselect_desc,
            )

        if not chosen_helper_id and service_category_id:
            cat_obj = ServiceCategory.query.get(service_category_id)
            recs = recommend_helpers(
                category_slug=cat_obj.slug if cat_obj else None,
                customer_lat=g.user.latitude or 19.0760,
                customer_lng=g.user.longitude or 72.8777,
                max_price=budget_max,
                limit=1,
            )
            if not recs:
                recs = recommend_helpers(
                    customer_lat=g.user.latitude or 19.0760,
                    customer_lng=g.user.longitude or 72.8777,
                    limit=1,
                )
            if recs:
                chosen_helper_id = recs[0]["helper"].id

        if not all([service_category_id, chosen_helper_id, problem_description, scheduled_date, scheduled_time, service_address]):
            flash("Please complete all required booking fields.", "error")
            return render_template(
                "booking/create.html",
                categories=categories,
                helpers=helpers,
                selected_helper=selected_helper,
                areas=LOCATION_COORDS.keys(),
                preselect_cat=preselect_cat,
                preselect_desc=preselect_desc,
            )

        helper = HelperProfile.query.get_or_404(chosen_helper_id)
        category = ServiceCategory.query.get_or_404(service_category_id)

        try:
            problem_photo = save_uploaded_file(request.files.get("problem_photo"), "problems")
        except ValueError as exc:
            flash(str(exc), "error")
            return render_template(
                "booking/create.html",
                categories=categories,
                helpers=helpers,
                selected_helper=helper,
                areas=LOCATION_COORDS.keys(),
                preselect_cat=category.slug,
                preselect_desc=problem_description,
            )

        lat_input = request.form.get("customer_lat", type=float)
        lng_input = request.form.get("customer_lng", type=float)
        if lat_input is not None and lng_input is not None:
            c_lat, c_lng = lat_input, lng_input
        else:
            c_lat, c_lng = LOCATION_COORDS.get(area, (g.user.latitude or 19.0760, g.user.longitude or 72.8777))

        start_otp = f"{random.randint(1000, 9999)}"
        est_amount = helper.service_charge
        if budget_min is not None and budget_max is not None and budget_max >= budget_min > 0:
            est_amount = round((budget_min + budget_max) / 2, 2)

        booking = Booking(
            booking_code="TEMP",
            customer_id=g.user.id,
            helper_id=helper.id,
            service_category_id=category.id,
            problem_description=problem_description,
            problem_photo=problem_photo,
            scheduled_date=scheduled_date,
            scheduled_time=scheduled_time,
            service_address=service_address,
            customer_lat=c_lat,
            customer_lng=c_lng,
            helper_current_lat=helper.latitude,
            helper_current_lng=helper.longitude,
            status="Pending",
            estimated_amount=est_amount,
            budget_min=budget_min,
            budget_max=budget_max,
            start_otp=start_otp,
            tracking_mode="simulated",
        )
        db.session.add(booking)
        db.session.flush()
        booking.booking_code = f"HH-{datetime.now(timezone.utc).strftime('%Y')}-{1000 + booking.id}"

        payment = Payment(
            booking_id=booking.id,
            customer_id=g.user.id,
            helper_id=helper.id,
            amount=helper.service_charge,
            payment_mode="UPI",
            payment_status="Unpaid",
            transaction_ref=f"TXN-HH-{booking.id}-INIT",
            gateway_mode="demo",
        )
        payment.qr_code_path = generate_booking_payment_qr(booking, helper.service_charge, request.url_root)
        db.session.add(payment)

        notify_booking_event(booking, "booking_confirmed")
        db.session.commit()

        flash(f"Booking {booking.booking_code} confirmed!", "success")
        return redirect(url_for("booking.booking_confirmation", booking_id=booking.id))

    return render_template(
        "booking/create.html",
        categories=categories,
        helpers=helpers,
        selected_helper=selected_helper,
        areas=LOCATION_COORDS.keys(),
        preselect_cat=preselect_cat,
        preselect_desc=preselect_desc,
    )


@booking_bp.route("/bookings/<int:booking_id>/confirmation")
@login_required
def booking_confirmation(booking_id: int):
    booking = Booking.query.get_or_404(booking_id)
    verify_booking_participant(booking, g.user)
    return render_template("booking/confirmation.html", booking=booking)


@booking_bp.route("/bookings/<int:booking_id>")
@login_required
def booking_detail(booking_id: int):
    booking = Booking.query.get_or_404(booking_id)
    verify_booking_participant(booking, g.user)
    return render_template("booking/detail.html", booking=booking)


@booking_bp.route("/bookings/<int:booking_id>/track-details")
@login_required
def booking_track_details(booking_id: int):
    booking = Booking.query.get_or_404(booking_id)
    verify_booking_participant(booking, g.user)

    status_rank = {
        "Pending": 1,
        "Accepted": 2,
        "On the Way": 3,
        "Arriving": 3,
        "In Progress": 4,
        "Completed": 5,
    }
    cur_rank = status_rank.get(booking.status, 1)
    created_str = booking.created_at.strftime("%I:%M %p") if booking.created_at else ""
    updated_str = booking.updated_at.strftime("%I:%M %p") if booking.updated_at else ""

    steps = [
        {
            "title": "Booking Placed",
            "desc": f"Your booking {booking.booking_code} was placed for {booking.service_category.name}.",
            "time": created_str,
            "done": True,
        },
        {
            "title": "Pending Confirmation",
            "desc": f"Waiting for {booking.helper.user.full_name} to review your booking request.",
            "time": created_str,
            "done": cur_rank >= 1,
        },
        {
            "title": "Confirmed",
            "desc": f"Confirmed for {booking.scheduled_date} at {booking.scheduled_time}.",
            "time": updated_str if cur_rank >= 2 else "",
            "done": cur_rank >= 2,
        },
        {
            "title": "On the Way",
            "desc": f"{booking.helper.user.full_name} is travelling to your service address.",
            "time": updated_str if cur_rank >= 3 else "",
            "done": cur_rank >= 3,
        },
        {
            "title": "Work in Progress",
            "desc": f"Service underway with verified OTP {booking.start_otp}.",
            "time": updated_str if cur_rank >= 4 else "",
            "done": cur_rank >= 4,
        },
        {
            "title": "Completed",
            "desc": "Job finished and itemized invoice ready.",
            "time": updated_str if cur_rank >= 5 else "",
            "done": cur_rank >= 5,
        },
    ]

    if booking.status in ("Cancelled", "Rejected"):
        steps = steps[:1] + [
            {
                "title": f"Booking {booking.status}",
                "desc": booking.cancellation_reason or booking.rejection_reason or f"This booking was {booking.status.lower()}.",
                "time": updated_str,
                "done": False,
                "cancelled": True,
            }
        ]

    return render_template("booking/track_details.html", booking=booking, timeline_steps=steps)


@booking_bp.route("/bookings/history")
@login_required
def booking_history():
    status_filter = request.args.get("status", "All").strip()
    q = request.args.get("q", "").strip().lower()

    if g.user.role == "customer":
        query = Booking.query.filter_by(customer_id=g.user.id)
    elif g.user.role == "helper":
        query = Booking.query.filter_by(helper_id=g.user.helper_profile.id)
    else:
        query = Booking.query

    if status_filter and status_filter != "All":
        if status_filter == "In Progress":
            query = query.filter(Booking.status.in_(["On the Way", "Arriving", "In Progress"]))
        else:
            query = query.filter_by(status=status_filter)

    bookings = query.order_by(Booking.created_at.desc()).all()
    if q:
        bookings = [
            b
            for b in bookings
            if q in b.booking_code.lower()
            or q in (b.service_category.name.lower() if b.service_category else "")
            or q in b.helper.user.full_name.lower()
            or q in b.customer.full_name.lower()
        ]

    return render_template(
        "booking/history.html",
        bookings=bookings,
        status_filter=status_filter,
        search_q=request.args.get("q", ""),
    )


@booking_bp.route("/bookings/<int:booking_id>/cancel", methods=["POST"])
@login_required
def cancel_booking(booking_id: int):
    booking = Booking.query.get_or_404(booking_id)
    verify_booking_participant(booking, g.user)

    if booking.status in ("Completed", "Cancelled", "Rejected"):
        flash("This booking can no longer be cancelled.", "warning")
        return redirect(url_for("booking.booking_detail", booking_id=booking.id))

    if request.form.get("confirm_cancel_required") == "1" and request.form.get("confirm_cancel") != "1":
        flash("Please tick the confirmation checkbox before cancelling.", "error")
        return redirect(url_for("booking.booking_detail", booking_id=booking.id))

    reason = request.form.get("cancellation_reason", "").strip()
    if not reason:
        flash("Please provide a reason before cancelling the booking.", "error")
        return redirect(url_for("booking.booking_detail", booking_id=booking.id))

    booking.status = "Cancelled"
    booking.cancellation_reason = reason
    db.session.commit()
    flash(f"Booking {booking.booking_code} has been cancelled.", "info")
    return redirect(url_for("booking.booking_detail", booking_id=booking.id))


def _refresh_helper_rating(helper: HelperProfile) -> None:
    """Recompute helper's total review count and average rating."""
    all_reviews = Review.query.filter_by(helper_id=helper.id, is_flagged=False).all()
    helper.total_reviews = len(all_reviews)
    helper.avg_rating = round(sum(r.rating for r in all_reviews) / max(1, len(all_reviews)), 2)


@booking_bp.route("/bookings/<int:booking_id>/review", methods=["POST"])
@role_required("customer")
def submit_review(booking_id: int):
    booking = Booking.query.get_or_404(booking_id)
    if booking.customer_id != g.user.id:
        flash("You can only review your own bookings.", "error")
        return redirect(url_for("booking.booking_history"))

    rating = request.form.get("rating", type=int)
    comment = request.form.get("comment", "").strip()
    tags = ",".join(request.form.getlist("feedback_tags"))

    if not rating or rating < 1 or rating > 5 or not comment:
        flash("Please choose a 1–5 star rating and write a brief comment.", "error")
        return redirect(url_for("main.helper_detail", helper_id=booking.helper_id) + "#reviews-list")

    try:
        comp_photo = save_uploaded_file(request.files.get("completion_photo"), "reviews")
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("main.helper_detail", helper_id=booking.helper_id) + "#reviews-list")

    review = Review(
        booking_id=None if booking.review else booking.id,
        customer_id=g.user.id,
        helper_id=booking.helper_id,
        rating=rating,
        comment=comment,
        completion_photo=comp_photo,
        feedback_tags=tags,
    )
    db.session.add(review)
    db.session.flush()
    _refresh_helper_rating(booking.helper)

    db.session.commit()
    flash("Your rating and comment have been posted!", "success")
    return redirect(url_for("main.helper_detail", helper_id=booking.helper_id) + "#reviews-list")


@booking_bp.route("/helpers/<int:helper_id>/review", methods=["POST"])
@login_required
def helper_profile_review(helper_id: int):
    helper = HelperProfile.query.get_or_404(helper_id)
    if g.user.role == "helper" and g.user.helper_profile and g.user.helper_profile.id == helper.id:
        flash("You cannot review your own helper profile.", "warning")
        return redirect(url_for("main.helper_detail", helper_id=helper_id) + "#reviews-list")

    rating = request.form.get("rating", type=int)
    comment = request.form.get("comment", "").strip()
    tags = ",".join(request.form.getlist("feedback_tags"))

    if not rating or rating < 1 or rating > 5 or not comment:
        flash("Please choose a 1–5 star rating and write a brief comment.", "error")
        return redirect(url_for("main.helper_detail", helper_id=helper_id) + "#reviews-list")

    try:
        comp_photo = save_uploaded_file(request.files.get("completion_photo"), "reviews")
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("main.helper_detail", helper_id=helper_id) + "#reviews-list")

    eligible = (
        Booking.query.filter_by(customer_id=g.user.id, helper_id=helper.id)
        .order_by(Booking.created_at.desc())
        .first()
    )
    linked_booking_id = eligible.id if (eligible and not eligible.review) else None

    review = Review(
        booking_id=linked_booking_id,
        customer_id=g.user.id,
        helper_id=helper.id,
        rating=rating,
        comment=comment,
        completion_photo=comp_photo,
        feedback_tags=tags,
    )
    db.session.add(review)
    db.session.flush()
    _refresh_helper_rating(helper)

    db.session.commit()
    flash("Your rating and comment have been posted!", "success")
    return redirect(url_for("main.helper_detail", helper_id=helper_id) + "#reviews-list")
