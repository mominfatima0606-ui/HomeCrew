from flask import Blueprint, g, jsonify, render_template, request
from models import Booking, db
from services.notification_service import notify_booking_event
from services.tracking_service import advance_simulated_helper_position, compute_tracking_snapshot
from utils import login_required, verify_booking_participant

tracking_bp = Blueprint("tracking", __name__)


@tracking_bp.route("/bookings/<int:booking_id>/track")
@login_required
def track_booking(booking_id: int):
    booking = Booking.query.get_or_404(booking_id)
    verify_booking_participant(booking, g.user)
    snapshot = compute_tracking_snapshot(booking, optimized=True)
    return render_template("tracking.html", booking=booking, snapshot=snapshot)


@tracking_bp.route("/api/tracking/<int:booking_id>")
@login_required
def get_tracking(booking_id: int):
    booking = Booking.query.get_or_404(booking_id)
    verify_booking_participant(booking, g.user)
    optimized = request.args.get("optimized", "1") != "0"
    return jsonify(compute_tracking_snapshot(booking, optimized=optimized))


@tracking_bp.route("/api/tracking/<int:booking_id>/simulate", methods=["POST"])
@login_required
def simulate_step(booking_id: int):
    booking = Booking.query.get_or_404(booking_id)
    verify_booking_participant(booking, g.user)
    prev_status = booking.status
    booking.tracking_mode = "simulated"
    snapshot = advance_simulated_helper_position(booking)
    if booking.status != prev_status:
        if booking.status == "On the Way":
            notify_booking_event(booking, "helper_on_the_way")
        elif booking.status == "Arriving":
            notify_booking_event(booking, "helper_arriving")
    db.session.commit()
    return jsonify(snapshot)


@tracking_bp.route("/api/tracking/<int:booking_id>/update-gps", methods=["POST"])
@login_required
def update_real_gps(booking_id: int):
    booking = Booking.query.get_or_404(booking_id)
    verify_booking_participant(booking, g.user)
    data = request.get_json(silent=True) or {}
    lat = data.get("lat")
    lng = data.get("lng")
    if lat is None or lng is None:
        return jsonify({"error": "Latitude and longitude required."}), 400
    booking.helper_current_lat = float(lat)
    booking.helper_current_lng = float(lng)
    booking.tracking_mode = "gps"
    db.session.commit()
    return jsonify(compute_tracking_snapshot(booking, optimized=True))


@tracking_bp.route("/api/tracking/<int:booking_id>/update-customer-gps", methods=["POST"])
@login_required
def update_customer_real_gps(booking_id: int):
    booking = Booking.query.get_or_404(booking_id)
    verify_booking_participant(booking, g.user)
    data = request.get_json(silent=True) or {}
    lat = data.get("lat")
    lng = data.get("lng")
    if lat is None or lng is None:
        return jsonify({"error": "Latitude and longitude required."}), 400
    booking.customer_lat = float(lat)
    booking.customer_lng = float(lng)
    db.session.commit()
    return jsonify(compute_tracking_snapshot(booking, optimized=True))
