from datetime import datetime, timezone
from flask import Blueprint, flash, redirect, render_template, request, url_for
from models import Booking, Complaint, HelperProfile, Payment, Review, ServiceCategory, User, db
from services.notification_service import notify_booking_event
from utils import role_required

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/dashboard")
@role_required("admin")
def dashboard():
    total_customers = User.query.filter_by(role="customer").count()
    total_helpers = HelperProfile.query.count()
    total_bookings = Booking.query.count()
    paid_payments = Payment.query.filter_by(payment_status="Paid").all()
    total_revenue = sum(p.amount for p in paid_payments)

    pending_helpers = HelperProfile.query.filter_by(verification_status="pending").all()
    all_helpers = HelperProfile.query.order_by(HelperProfile.id.desc()).all()
    customers = User.query.filter_by(role="customer").order_by(User.created_at.desc()).all()
    categories = ServiceCategory.query.order_by(ServiceCategory.id).all()
    complaints = Complaint.query.order_by(Complaint.created_at.desc()).all()
    transactions = Payment.query.order_by(Payment.created_at.desc()).all()
    reviews = Review.query.order_by(Review.created_at.desc()).all()

    return render_template(
        "admin/dashboard.html",
        metrics={
            "total_customers": total_customers,
            "total_helpers": total_helpers,
            "total_bookings": total_bookings,
            "total_revenue": total_revenue,
            "pending_verifications": len(pending_helpers),
        },
        pending_helpers=pending_helpers,
        all_helpers=all_helpers,
        customers=customers,
        categories=categories,
        complaints=complaints,
        transactions=transactions,
        reviews=reviews,
    )


@admin_bp.route("/helpers/<int:helper_id>/verify", methods=["POST"])
@role_required("admin")
def verify_helper(helper_id: int):
    hp = HelperProfile.query.get_or_404(helper_id)
    decision = request.form.get("decision", "")
    notes = request.form.get("notes", "").strip()

    if decision not in ("verified", "rejected", "pending"):
        flash("Invalid verification status.", "error")
        return redirect(url_for("admin.dashboard") + "#verifications")

    hp.verification_status = decision
    hp.verification_notes = notes or f"Marked {decision} by admin."
    db.session.commit()
    flash(f"Helper {hp.user.full_name} marked as {decision}.", "success")
    return redirect(url_for("admin.dashboard") + "#verifications")


@admin_bp.route("/users/<int:user_id>/toggle", methods=["POST"])
@role_required("admin")
def toggle_user_active(user_id: int):
    user = User.query.get_or_404(user_id)
    if user.role == "admin":
        flash("Admin account cannot be suspended here.", "warning")
        return redirect(url_for("admin.dashboard"))
    user.is_active = not user.is_active
    db.session.commit()
    flash(f"Account {user.full_name} is now {'Active' if user.is_active else 'Suspended'}.", "info")
    return redirect(url_for("admin.dashboard") + "#users")


@admin_bp.route("/services", methods=["POST"])
@role_required("admin")
def manage_services():
    action = request.form.get("action", "add")
    if action == "toggle":
        cat_id = request.form.get("category_id", type=int)
        cat = ServiceCategory.query.get_or_404(cat_id)
        cat.is_active = not cat.is_active
        db.session.commit()
        flash(f"Category '{cat.name}' is now {'Active' if cat.is_active else 'Disabled'}.", "info")
        return redirect(url_for("admin.dashboard") + "#services")

    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()
    price_min = request.form.get("base_price_min", type=float) or 299.0
    price_max = request.form.get("base_price_max", type=float) or 999.0

    if not name or not description:
        flash("Service name and description are required.", "error")
        return redirect(url_for("admin.dashboard") + "#services")

    slug = name.lower().replace(" ", "-")
    if ServiceCategory.query.filter_by(slug=slug).first():
        flash("A service category with this name already exists.", "warning")
        return redirect(url_for("admin.dashboard") + "#services")

    cat = ServiceCategory(
        slug=slug,
        name=name,
        description=description,
        icon_name="wrench",
        base_price_min=price_min,
        base_price_max=price_max,
        is_active=True,
    )
    db.session.add(cat)
    db.session.commit()
    flash(f"Added new service category '{name}'.", "success")
    return redirect(url_for("admin.dashboard") + "#services")


@admin_bp.route("/complaints/<int:complaint_id>/resolve", methods=["POST"])
@role_required("admin")
def resolve_complaint(complaint_id: int):
    complaint = Complaint.query.get_or_404(complaint_id)
    status = request.form.get("status", "Resolved")
    notes = request.form.get("admin_notes", "").strip()

    if status not in ("Open", "In Review", "Resolved"):
        flash("Invalid complaint status.", "error")
        return redirect(url_for("admin.dashboard") + "#complaints")

    complaint.status = status
    complaint.admin_notes = notes
    if status == "Resolved":
        complaint.resolved_at = datetime.now(timezone.utc)
    db.session.commit()
    flash(f"Complaint #{complaint.id} updated to {status}.", "success")
    return redirect(url_for("admin.dashboard") + "#complaints")


@admin_bp.route("/payments/<int:payment_id>/verify", methods=["POST"])
@role_required("admin")
def verify_payment(payment_id: int):
    payment = Payment.query.get_or_404(payment_id)
    payment.payment_status = "Paid"
    payment.paid_at = datetime.now(timezone.utc)
    notify_booking_event(
        payment.booking,
        "payment_successful",
        extra=f"Payment of ₹{payment.amount:.2f} ({payment.payment_mode}) verified.",
    )
    db.session.commit()
    flash(f"Transaction {payment.transaction_ref} verified as Paid.", "success")
    return redirect(url_for("admin.dashboard") + "#transactions")


@admin_bp.route("/reviews/<int:review_id>/toggle-flag", methods=["POST"])
@role_required("admin")
def toggle_review_flag(review_id: int):
    review = Review.query.get_or_404(review_id)
    review.is_flagged = not review.is_flagged
    hp = review.helper
    visible_reviews = Review.query.filter_by(helper_id=hp.id, is_flagged=False).all()
    hp.total_reviews = len(visible_reviews)
    hp.avg_rating = round(sum(r.rating for r in visible_reviews) / len(visible_reviews), 2) if visible_reviews else 0.0
    db.session.commit()
    flash(f"Review #{review.id} {'flagged/hidden' if review.is_flagged else 'restored'}.", "info")
    return redirect(url_for("admin.dashboard") + "#reviews")
