from datetime import datetime, timezone
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


def utcnow():
    return datetime.now(timezone.utc)


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(25), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="customer", index=True)  # customer | helper | admin
    address = db.Column(db.Text, default="")
    latitude = db.Column(db.Float, default=19.0760)   # Default Mumbai coordinates for demo matching
    longitude = db.Column(db.Float, default=72.8777)
    profile_picture = db.Column(db.String(255), default="/static/images/default-avatar.svg")
    is_verified = db.Column(db.Boolean, default=False, nullable=False)
    otp_code = db.Column(db.String(10), nullable=True)
    otp_expires_at = db.Column(db.DateTime(timezone=True), nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    preferred_language = db.Column(db.String(5), default="en", nullable=False)
    firebase_uid = db.Column(db.String(128), nullable=True, index=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    helper_profile = db.relationship(
        "HelperProfile", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    customer_bookings = db.relationship(
        "Booking", back_populates="customer", foreign_keys="Booking.customer_id", lazy="dynamic"
    )
    notifications = db.relationship(
        "Notification", back_populates="user", cascade="all, delete-orphan", lazy="dynamic"
    )

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)


class ServiceCategory(db.Model):
    __tablename__ = "service_categories"

    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(60), unique=True, nullable=False, index=True)
    name = db.Column(db.String(80), nullable=False)
    description = db.Column(db.Text, nullable=False)
    icon_name = db.Column(db.String(40), default="wrench")
    base_price_min = db.Column(db.Float, default=299.0)
    base_price_max = db.Column(db.Float, default=999.0)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    helpers = db.relationship("HelperProfile", back_populates="primary_category", lazy="dynamic")


class HelperProfile(db.Model):
    __tablename__ = "helper_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)
    primary_category_id = db.Column(db.Integer, db.ForeignKey("service_categories.id"), nullable=False)
    additional_services = db.Column(db.Text, default="")  # Comma-separated category slugs
    skills = db.Column(db.Text, nullable=False, default="")
    experience_years = db.Column(db.Integer, default=1, nullable=False)
    bio = db.Column(db.Text, default="")
    service_location = db.Column(db.String(160), nullable=False, default="Mumbai Central")
    latitude = db.Column(db.Float, default=19.0820)
    longitude = db.Column(db.Float, default=72.8850)
    charge_type = db.Column(db.String(20), default="hourly", nullable=False)  # hourly | fixed
    service_charge = db.Column(db.Float, default=450.0, nullable=False)
    working_hours_start = db.Column(db.String(10), default="08:00")
    working_hours_end = db.Column(db.String(10), default="20:00")
    working_days = db.Column(db.String(80), default="Mon,Tue,Wed,Thu,Fri,Sat")
    is_online = db.Column(db.Boolean, default=True, nullable=False)
    verification_status = db.Column(db.String(20), default="pending", nullable=False)  # pending | verified | rejected
    verification_notes = db.Column(db.Text, default="")
    gov_id_doc = db.Column(db.String(255), default="")
    certificate_doc = db.Column(db.String(255), default="")
    qr_code_path = db.Column(db.String(255), default="")
    avg_rating = db.Column(db.Float, default=0.0, nullable=False)
    total_reviews = db.Column(db.Integer, default=0, nullable=False)
    completed_jobs = db.Column(db.Integer, default=0, nullable=False)
    completion_rate = db.Column(db.Float, default=100.0, nullable=False)

    user = db.relationship("User", back_populates="helper_profile")
    primary_category = db.relationship("ServiceCategory", back_populates="helpers")
    bookings = db.relationship("Booking", back_populates="helper", lazy="dynamic")
    reviews = db.relationship("Review", back_populates="helper", lazy="dynamic")


class Booking(db.Model):
    __tablename__ = "bookings"

    id = db.Column(db.Integer, primary_key=True)
    booking_code = db.Column(db.String(30), unique=True, nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    helper_id = db.Column(db.Integer, db.ForeignKey("helper_profiles.id"), nullable=False, index=True)
    service_category_id = db.Column(db.Integer, db.ForeignKey("service_categories.id"), nullable=False)
    problem_description = db.Column(db.Text, nullable=False)
    problem_photo = db.Column(db.String(255), default="")
    scheduled_date = db.Column(db.String(20), nullable=False)
    scheduled_time = db.Column(db.String(60), nullable=False)
    service_address = db.Column(db.Text, nullable=False)
    customer_lat = db.Column(db.Float, default=19.0760)
    customer_lng = db.Column(db.Float, default=72.8777)
    helper_current_lat = db.Column(db.Float, default=19.0950)
    helper_current_lng = db.Column(db.Float, default=72.8950)
    status = db.Column(db.String(30), default="Pending", nullable=False, index=True)
    # Pending | Accepted | Rejected | On the Way | Arriving | In Progress | Completed | Cancelled
    rejection_reason = db.Column(db.Text, default="")
    cancellation_reason = db.Column(db.Text, default="")
    estimated_amount = db.Column(db.Float, default=500.0, nullable=False)
    budget_min = db.Column(db.Float, nullable=True)
    budget_max = db.Column(db.Float, nullable=True)
    start_otp = db.Column(db.String(6), default="", nullable=False)
    tracking_mode = db.Column(db.String(20), default="simulated", nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    customer = db.relationship("User", back_populates="customer_bookings", foreign_keys=[customer_id])
    helper = db.relationship("HelperProfile", back_populates="bookings")
    service_category = db.relationship("ServiceCategory")
    payment = db.relationship("Payment", back_populates="booking", uselist=False, cascade="all, delete-orphan")
    invoice = db.relationship("Invoice", back_populates="booking", uselist=False, cascade="all, delete-orphan")
    review = db.relationship("Review", back_populates="booking", uselist=False, cascade="all, delete-orphan")
    messages = db.relationship("ChatMessage", back_populates="booking", cascade="all, delete-orphan", lazy="dynamic")


class Payment(db.Model):
    __tablename__ = "payments"

    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey("bookings.id"), nullable=True, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    helper_id = db.Column(db.Integer, db.ForeignKey("helper_profiles.id"), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    payment_mode = db.Column(db.String(30), nullable=False)  # UPI | QR Code | Card | Cash | Net Banking
    payment_status = db.Column(db.String(40), default="Unpaid", nullable=False)
    # Unpaid | Pending Gateway Verification | Cash Pending Confirmation | Paid | Failed
    transaction_ref = db.Column(db.String(80), nullable=False, index=True)
    gateway_mode = db.Column(db.String(30), default="demo", nullable=False)
    qr_code_path = db.Column(db.String(255), default="")
    payment_details_masked = db.Column(db.String(120), default="")
    paid_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    booking = db.relationship("Booking", back_populates="payment")
    customer = db.relationship("User", foreign_keys=[customer_id])
    helper = db.relationship("HelperProfile", foreign_keys=[helper_id])


class Invoice(db.Model):
    __tablename__ = "invoices"

    id = db.Column(db.Integer, primary_key=True)
    invoice_number = db.Column(db.String(40), unique=True, nullable=False, index=True)
    booking_id = db.Column(db.Integer, db.ForeignKey("bookings.id"), unique=True, nullable=False)
    labour_charges = db.Column(db.Float, default=0.0, nullable=False)
    material_costs = db.Column(db.Float, default=0.0, nullable=False)
    additional_charges = db.Column(db.Float, default=0.0, nullable=False)
    platform_fee = db.Column(db.Float, default=30.0, nullable=False)
    tax_amount = db.Column(db.Float, default=0.0, nullable=False)
    discount_amount = db.Column(db.Float, default=0.0, nullable=False)
    total_amount = db.Column(db.Float, default=0.0, nullable=False)
    pdf_path = db.Column(db.String(255), default="")
    notes = db.Column(db.Text, default="")
    generated_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    booking = db.relationship("Booking", back_populates="invoice")


class Review(db.Model):
    __tablename__ = "reviews"

    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey("bookings.id"), nullable=True, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    helper_id = db.Column(db.Integer, db.ForeignKey("helper_profiles.id"), nullable=False)
    rating = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.Text, nullable=False)
    completion_photo = db.Column(db.String(255), default="")
    feedback_tags = db.Column(db.String(200), default="")
    is_flagged = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    booking = db.relationship("Booking", back_populates="review")
    customer = db.relationship("User", foreign_keys=[customer_id])
    helper = db.relationship("HelperProfile", back_populates="reviews")


class ChatMessage(db.Model):
    __tablename__ = "chat_messages"

    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey("bookings.id"), nullable=False, index=True)
    sender_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    receiver_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    message_text = db.Column(db.Text, default="")
    image_path = db.Column(db.String(255), default="")
    is_read = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    booking = db.relationship("Booking", back_populates="messages")
    sender = db.relationship("User", foreign_keys=[sender_id])
    receiver = db.relationship("User", foreign_keys=[receiver_id])


class Notification(db.Model):
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    booking_id = db.Column(db.Integer, db.ForeignKey("bookings.id"), nullable=True)
    notif_type = db.Column(db.String(40), nullable=False)
    title = db.Column(db.String(140), nullable=False)
    message = db.Column(db.Text, nullable=False)
    link_url = db.Column(db.String(255), default="/")
    is_read = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    user = db.relationship("User", back_populates="notifications")


class Complaint(db.Model):
    __tablename__ = "complaints"

    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey("bookings.id"), nullable=True)
    reporter_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    subject = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(30), default="Open", nullable=False)  # Open | In Review | Resolved
    admin_notes = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    resolved_at = db.Column(db.DateTime(timezone=True), nullable=True)

    booking = db.relationship("Booking")
    reporter = db.relationship("User")


class AIAnalysisLog(db.Model):
    __tablename__ = "ai_analysis_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    service_category_slug = db.Column(db.String(60), default="plumbing")
    problem_text = db.Column(db.Text, nullable=False)
    image_path = db.Column(db.String(255), default="")
    detected_problem = db.Column(db.String(200), nullable=False)
    recommended_service = db.Column(db.String(80), nullable=False)
    estimated_labour_min = db.Column(db.Float, default=300.0)
    estimated_labour_max = db.Column(db.Float, default=600.0)
    possible_materials = db.Column(db.Text, default="")
    estimated_total_min = db.Column(db.Float, default=400.0)
    estimated_total_max = db.Column(db.Float, default=900.0)
    analysis_mode = db.Column(db.String(30), default="rule_based_demo")
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
