from flask import Flask, g, render_template
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import text
from config import Config
from models import Booking, Notification, db
from seed import seed_database
from utils import get_current_user

csrf = CSRFProtect()


def _ensure_schema_columns():
    """Safely add newly introduced columns and relax review booking constraint on existing SQLite DBs."""
    user_cols = {row[1] for row in db.session.execute(text("PRAGMA table_info(users)")).fetchall()}
    if "firebase_uid" not in user_cols:
        db.session.execute(text("ALTER TABLE users ADD COLUMN firebase_uid VARCHAR(128)"))

    cols = {row[1] for row in db.session.execute(text("PRAGMA table_info(bookings)")).fetchall()}
    if "budget_min" not in cols:
        db.session.execute(text("ALTER TABLE bookings ADD COLUMN budget_min FLOAT"))
    if "budget_max" not in cols:
        db.session.execute(text("ALTER TABLE bookings ADD COLUMN budget_max FLOAT"))
    if "start_otp" not in cols:
        db.session.execute(text("ALTER TABLE bookings ADD COLUMN start_otp VARCHAR(6) NOT NULL DEFAULT '4829'"))
    if "cancellation_reason" not in cols:
        db.session.execute(text("ALTER TABLE bookings ADD COLUMN cancellation_reason TEXT DEFAULT ''"))

    # Make reviews.booking_id nullable so customers can post reviews directly on helper profiles.
    rev_info = db.session.execute(text("PRAGMA table_info(reviews)")).fetchall()
    booking_col = next((row for row in rev_info if row[1] == "booking_id"), None)
    if booking_col and booking_col[3] == 1:  # notnull == 1 in legacy SQLite schema
        db.session.execute(text("PRAGMA foreign_keys=OFF"))
        db.session.execute(text("""
            CREATE TABLE reviews_new (
                id INTEGER NOT NULL PRIMARY KEY,
                booking_id INTEGER REFERENCES bookings(id),
                customer_id INTEGER NOT NULL REFERENCES users(id),
                helper_id INTEGER NOT NULL REFERENCES helper_profiles(id),
                rating INTEGER NOT NULL,
                comment TEXT NOT NULL,
                completion_photo VARCHAR(255) DEFAULT '',
                feedback_tags VARCHAR(200) DEFAULT '',
                is_flagged BOOLEAN NOT NULL DEFAULT 0,
                created_at DATETIME NOT NULL
            )
        """))
        db.session.execute(text("""
            INSERT INTO reviews_new (id, booking_id, customer_id, helper_id, rating, comment, completion_photo, feedback_tags, is_flagged, created_at)
            SELECT id, booking_id, customer_id, helper_id, rating, comment, completion_photo, feedback_tags, is_flagged, created_at FROM reviews
        """))
        db.session.execute(text("DROP TABLE reviews"))
        db.session.execute(text("ALTER TABLE reviews_new RENAME TO reviews"))
        db.session.execute(text("CREATE INDEX IF NOT EXISTS ix_reviews_booking_id ON reviews (booking_id)"))
        db.session.execute(text("PRAGMA foreign_keys=ON"))

    db.session.commit()
    for bk in Booking.query.filter((Booking.start_otp == "") | (Booking.start_otp.is_(None))).all():
        bk.start_otp = f"{1000 + (bk.id * 173) % 9000}"

    # Upgrade legacy helper avatars to 3D tool-based category icons.
    cat_icon_map = {
        "plumbing": "/static/images/cat-plumbing.png",
        "electrical": "/static/images/cat-electrical.png",
        "cleaning": "/static/images/cat-cleaning.png",
        "carpentry": "/static/images/cat-carpentry.png",
        "ac-repair": "/static/images/cat-ac-repair.png",
        "painting": "/static/images/cat-painting.png",
        "appliance-repair": "/static/images/cat-appliance-repair.png",
    }
    from models import HelperProfile
    for hp in HelperProfile.query.all():
        if hp.user and (
            not hp.user.profile_picture
            or "/static/images/avatar-helper-" in hp.user.profile_picture
        ):
            slug = hp.primary_category.slug if hp.primary_category else ""
            hp.user.profile_picture = cat_icon_map.get(slug, "/static/images/cat-plumbing.png")
    db.session.commit()


def create_app(test_config: dict | None = None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    Config.ensure_directories()
    db.init_app(app)
    csrf.init_app(app)

    # Register Blueprints
    from routes.main import main_bp
    from routes.auth import auth_bp
    from routes.customer import customer_bp
    from routes.helper import helper_bp
    from routes.booking import booking_bp
    from routes.ai import ai_bp
    from routes.chat import chat_bp
    from routes.tracking import tracking_bp
    from routes.payment import payment_bp
    from routes.admin import admin_bp
    from routes.api import api_bp

    for bp in [
        main_bp,
        auth_bp,
        customer_bp,
        helper_bp,
        booking_bp,
        ai_bp,
        chat_bp,
        tracking_bp,
        payment_bp,
        admin_bp,
        api_bp,
    ]:
        app.register_blueprint(bp)

    @app.before_request
    def load_logged_in_user():
        g.user = get_current_user()
        g.unread_notifications = (
            Notification.query.filter_by(user_id=g.user.id, is_read=False).count()
            if g.user
            else 0
        )

    @app.template_filter("format_dmy")
    def format_dmy_filter(val):
        if not val:
            return ""
        s = str(val).strip()
        if len(s) == 10 and s[4] == "-" and s[7] == "-":
            y, m, d = s.split("-")
            return f"{d}/{m}/{y}"
        return s

    @app.template_filter("format_rate")
    def format_rate_filter(helper_obj):
        if not helper_obj:
            return ""
        if getattr(helper_obj, "charge_type", "") == "depend_on_work":
            charge = getattr(helper_obj, "service_charge", 0) or 0
            return f"Depends on Work (Est. ₹{int(charge)})" if charge > 0 else "Depends on Work"
        return f"₹{int(getattr(helper_obj, 'service_charge', 0) or 0)}/{helper_obj.charge_type}"

    @app.errorhandler(404)
    def not_found(err):
        return render_template("error.html", code=404, message="Page not found."), 404

    @app.errorhandler(403)
    def forbidden(err):
        return render_template("error.html", code=403, message="You do not have access to this resource."), 403

    with app.app_context():
        db.create_all()
        _ensure_schema_columns()
        seed_database()

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5050, debug=True)
