from flask import Blueprint, abort, current_app, g, render_template, request, send_from_directory
from models import Booking, HelperProfile, Review, ServiceCategory, User
from services.ai_service import detect_problem_from_query
from services.matching_service import recommend_helpers
from services.qr_service import generate_helper_qr

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    categories = ServiceCategory.query.filter_by(is_active=True).order_by(ServiceCategory.id).all()
    c_lat = g.user.latitude if g.user else 19.0760
    c_lng = g.user.longitude if g.user else 72.8777
    top_helpers = recommend_helpers(customer_lat=c_lat, customer_lng=c_lng, only_online=False, limit=6)
    stats = {
        "helpers_count": HelperProfile.query.filter_by(verification_status="verified").count(),
        "customers_count": User.query.filter_by(role="customer").count(),
        "bookings_count": Booking.query.count(),
        "categories_count": len(categories),
    }
    return render_template("index.html", categories=categories, top_helpers=top_helpers, stats=stats)


@main_bp.route("/services")
def services():
    categories = ServiceCategory.query.filter_by(is_active=True).order_by(ServiceCategory.id).all()
    category_slug = request.args.get("category", "").strip()
    q = request.args.get("q", "").strip()
    max_price = request.args.get("max_price", type=float)
    only_online = request.args.get("online") == "1"

    c_lat = g.user.latitude if g.user else 19.0760
    c_lng = g.user.longitude if g.user else 72.8777
    effective_cat = None if category_slug in ("", "other") else category_slug
    detected_problem = detect_problem_from_query(q) if q else None
    matched = recommend_helpers(
        category_slug=effective_cat,
        customer_lat=c_lat,
        customer_lng=c_lng,
        max_price=max_price,
        only_online=only_online,
        search_query=q,
        limit=30,
    )
    return render_template(
        "services.html",
        categories=categories,
        matched_helpers=matched,
        detected_problem=detected_problem,
        selected_category=category_slug,
        search_query=q,
        max_price=max_price,
        only_online=only_online,
    )


@main_bp.route("/helpers/<int:helper_id>")
def helper_detail(helper_id: int):
    helper = HelperProfile.query.get_or_404(helper_id)
    if not helper.qr_code_path:
        generate_helper_qr(helper, request.url_root)
    reviews = (
        Review.query.filter_by(helper_id=helper.id, is_flagged=False)
        .order_by(Review.created_at.desc(), Review.id.desc())
        .all()
    )
    return render_template(
        "helper_detail.html",
        helper=helper,
        reviews=reviews,
    )


@main_bp.route("/qr/helper/<int:helper_id>")
def qr_helper_info(helper_id: int):
    helper = HelperProfile.query.get_or_404(helper_id)
    return render_template("qr_info.html", helper=helper, booking=None, amount=helper.service_charge)


@main_bp.route("/qr/booking/<int:booking_id>")
def qr_booking_info(booking_id: int):
    booking = Booking.query.get_or_404(booking_id)
    amount = booking.invoice.total_amount if booking.invoice else booking.estimated_amount
    return render_template("qr_info.html", helper=booking.helper, booking=booking, amount=amount)


@main_bp.route("/uploads/<path:filename>")
def serve_upload(filename: str):
    if ".." in filename:
        abort(403)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], filename)


@main_bp.route("/invoices/files/<path:filename>")
def serve_invoice_file(filename: str):
    if ".." in filename:
        abort(403)
    return send_from_directory(current_app.config["INVOICE_FOLDER"], filename)
