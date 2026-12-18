import json
import random
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from flask import Blueprint, current_app, flash, g, jsonify, redirect, render_template, request, session, url_for
from models import HelperProfile, ServiceCategory, User, db
from services.email_service import get_smtp_credentials, send_otp_email
from services.qr_service import generate_helper_qr
from utils import save_uploaded_file

auth_bp = Blueprint("auth", __name__)

FIREBASE_WEB_API_KEY = "AIzaSyDJgAJ6cwgbepLg5eVDbE2LdleATFZV26Y"


def _safe_next_url(raw_next: str | None) -> str:
    val = (raw_next or "").strip()
    if val.startswith("/") and not val.startswith("//"):
        return val
    return ""


def _capture_next_url() -> str:
    candidate = _safe_next_url(request.args.get("next") or request.form.get("next"))
    if candidate:
        session["after_auth_next"] = candidate
    return _safe_next_url(session.get("after_auth_next"))


def _verify_firebase_id_token(id_token: str) -> dict | None:
    """Verify a Firebase client ID token via Identity Toolkit accounts:lookup."""
    if not id_token:
        return None
    if current_app.config.get("TESTING") and id_token.startswith("test-token:"):
        _, uid, email = (id_token.split(":", 2) + ["", ""])[:3]
        return {"localId": uid, "email": email, "emailVerified": True}
    endpoint = f"https://identitytoolkit.googleapis.com/v1/accounts:lookup?key={FIREBASE_WEB_API_KEY}"
    req = urllib.request.Request(
        endpoint,
        data=json.dumps({"idToken": id_token}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=6) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        users = payload.get("users") or []
        return users[0] if users else None
    except (urllib.error.URLError, TimeoutError, ValueError):
        return None


def _firebase_sign_in_with_password(email: str, password: str) -> dict | None:
    """Authenticate an existing Firebase Email/Password user via Identity Toolkit REST API."""
    if not email or not password or current_app.config.get("TESTING"):
        return None
    endpoint = f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={FIREBASE_WEB_API_KEY}"
    req = urllib.request.Request(
        endpoint,
        data=json.dumps({"email": email, "password": password, "returnSecureToken": True}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=6) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError):
        return None

LOCATION_COORDS = {
    "Andheri West, Mumbai": (19.1364, 72.8296),
    "Bandra West, Mumbai": (19.0596, 72.8295),
    "Dadar, Mumbai": (19.0178, 72.8478),
    "Powai, Mumbai": (19.1176, 72.9060),
    "Kurla West, Mumbai": (19.0726, 72.8845),
    "Ghatkopar East, Mumbai": (19.0860, 72.9090),
    "Lower Parel, Mumbai": (18.9977, 72.8376),
    "Colaba, Mumbai": (18.9067, 72.8147),
    "Thane West": (19.2183, 72.9781),
}

AREA_SUGGESTIONS = list(LOCATION_COORDS.keys()) + [
    "Juhu, Mumbai",
    "Malad West, Mumbai",
    "Borivali West, Mumbai",
    "Worli, Mumbai",
    "Chembur, Mumbai",
    "Vashi, Navi Mumbai",
    "Kothrud, Pune",
    "Baner, Pune",
    "Koramangala, Bengaluru",
    "Indiranagar, Bengaluru",
]


def _resolve_area_coords(area_text: str, default=(19.0760, 72.8777)) -> tuple[float, float]:
    area_clean = (area_text or "").strip().lower()
    if not area_clean:
        return default
    for k, coords in LOCATION_COORDS.items():
        if area_clean == k.lower() or area_clean in k.lower() or k.lower() in area_clean:
            return coords
    return default


def _generate_otp() -> str:
    return f"{random.randint(100000, 999999)}"


def _claim_or_reject_existing_email(email: str) -> bool:
    """Replace an unverified incomplete signup with no bookings; reject verified accounts."""
    existing = User.query.filter(db.func.lower(User.email) == email).first()
    if not existing:
        return True
    has_helper_bookings = bool(existing.helper_profile and existing.helper_profile.bookings.count() > 0)
    if not existing.is_verified and existing.customer_bookings.count() == 0 and not has_helper_bookings:
        db.session.delete(existing)
        db.session.flush()
        return True
    return False


def _redirect_for_role(role: str, next_url: str | None = None):
    safe_next = _safe_next_url(next_url or session.pop("after_auth_next", None))
    if safe_next and role == "customer":
        return redirect(safe_next)
    if role == "helper":
        return redirect(url_for("helper.dashboard"))
    if role == "admin":
        return redirect(url_for("admin.dashboard"))
    return redirect(safe_next or url_for("customer.dashboard"))


@auth_bp.route("/register")
def register_choice():
    next_url = _capture_next_url()
    if g.user:
        return _redirect_for_role(g.user.role, next_url)
    return render_template("auth/register_choice.html", next_url=next_url)


@auth_bp.route("/register/customer", methods=["GET", "POST"])
def register_customer():
    next_url = _capture_next_url()
    if g.user:
        return _redirect_for_role(g.user.role, next_url)

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        address = request.form.get("address", "").strip()
        area = request.form.get("area", "").strip()
        firebase_uid = request.form.get("firebase_uid", "").strip()[:128] or None
        lat, lng = _resolve_area_coords(area)

        if not all([full_name, email, phone, password, address]):
            flash("All required customer fields must be filled.", "error")
            return render_template("auth/register_customer.html", areas=AREA_SUGGESTIONS, next_url=next_url)
        if len(password) < 8:
            flash("Password must be at least 8 characters long.", "error")
            return render_template("auth/register_customer.html", areas=AREA_SUGGESTIONS, next_url=next_url)
        if not _claim_or_reject_existing_email(email):
            flash("An account with that email already exists.", "error")
            return render_template("auth/register_customer.html", areas=AREA_SUGGESTIONS, next_url=next_url)

        profile_pic = "/static/images/avatar-customer.svg"
        try:
            uploaded = save_uploaded_file(
                request.files.get("profile_picture"),
                "profiles",
                current_app.config["ALLOWED_IMAGE_EXTENSIONS"],
            )
            if uploaded:
                profile_pic = uploaded
        except ValueError as exc:
            flash(str(exc), "error")
            return render_template("auth/register_customer.html", areas=AREA_SUGGESTIONS, next_url=next_url)

        user = User(
            full_name=full_name,
            email=email,
            phone=phone,
            role="customer",
            address=address,
            latitude=lat,
            longitude=lng,
            profile_picture=profile_pic,
            is_verified=True,
            otp_code=None,
            firebase_uid=firebase_uid,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        session.pop("pending_verify_user_id", None)
        session.pop("otp_delivery_status", None)
        session["user_id"] = user.id
        flash(f"Welcome to HomeCrew, {user.full_name}! Your account is ready.", "success")
        return _redirect_for_role(user.role, next_url)

    return render_template("auth/register_customer.html", areas=AREA_SUGGESTIONS)


@auth_bp.route("/register/helper", methods=["GET", "POST"])
def register_helper():
    next_url = _capture_next_url()
    if g.user:
        return _redirect_for_role(g.user.role, next_url)

    categories = ServiceCategory.query.filter_by(is_active=True).order_by(ServiceCategory.id).all()
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        firebase_uid = request.form.get("firebase_uid", "").strip()[:128] or None
        raw_category = request.form.get("primary_category_id", "").strip()
        skills = request.form.get("skills", "").strip()
        exp_raw = request.form.get("experience_years", "").strip()
        experience_years = int(exp_raw) if exp_raw.isdigit() else None
        service_location = request.form.get("service_location", "").strip()
        charge_type = request.form.get("charge_type", "fixed").strip()
        charge_raw = request.form.get("service_charge", "").strip()
        try:
            service_charge = float(charge_raw) if charge_raw else (0.0 if charge_type == "depend_on_work" else None)
        except ValueError:
            service_charge = None
        bio = request.form.get("bio", "").strip()

        category_id = None
        if raw_category == "other":
            other_cat = ServiceCategory.query.filter_by(slug="other").first()
            if not other_cat:
                other_cat = ServiceCategory(
                    slug="other",
                    name="Other",
                    description="General and specialized custom home repair services.",
                    icon_name="wrench",
                    base_price_min=299,
                    base_price_max=1499,
                    is_active=False,
                )
                db.session.add(other_cat)
                db.session.flush()
            category_id = other_cat.id
        elif raw_category.isdigit():
            category_id = int(raw_category)

        if (
            not all([full_name, email, phone, password, category_id, skills, service_location])
            or experience_years is None
            or (charge_type != "depend_on_work" and (service_charge is None or service_charge <= 0))
        ):
            flash("Please complete all required helper registration fields.", "error")
            return render_template("auth/register_helper.html", categories=categories, areas=AREA_SUGGESTIONS)
        if len(password) < 8:
            flash("Password must be at least 8 characters long.", "error")
            return render_template("auth/register_helper.html", categories=categories, areas=AREA_SUGGESTIONS)
        if not _claim_or_reject_existing_email(email):
            flash("An account with that email already exists.", "error")
            return render_template("auth/register_helper.html", categories=categories, areas=AREA_SUGGESTIONS)

        lat, lng = _resolve_area_coords(service_location, default=(19.0820, 72.8850))
        cat_obj = ServiceCategory.query.get(category_id)
        tool_avatars = {
            "plumbing": "/static/images/cat-plumbing.png",
            "electrical": "/static/images/cat-electrical.png",
            "cleaning": "/static/images/cat-cleaning.png",
            "carpentry": "/static/images/cat-carpentry.png",
            "ac-repair": "/static/images/cat-ac-repair.png",
            "painting": "/static/images/cat-painting.png",
            "appliance-repair": "/static/images/cat-appliance-repair.png",
        }
        profile_pic = tool_avatars.get(cat_obj.slug if cat_obj else "", "/static/images/cat-plumbing.png")
        gov_id_path = ""
        cert_path = ""
        try:
            up_pic = save_uploaded_file(request.files.get("profile_picture"), "profiles")
            if up_pic:
                profile_pic = up_pic
            gov_id_path = save_uploaded_file(
                request.files.get("gov_id_doc"),
                "documents",
                current_app.config["ALLOWED_DOC_EXTENSIONS"],
            )
            cert_path = save_uploaded_file(
                request.files.get("certificate_doc"),
                "documents",
                current_app.config["ALLOWED_DOC_EXTENSIONS"],
            )
        except ValueError as exc:
            flash(str(exc), "error")
            return render_template("auth/register_helper.html", categories=categories, areas=AREA_SUGGESTIONS)

        user = User(
            full_name=full_name,
            email=email,
            phone=phone,
            role="helper",
            address=service_location,
            latitude=lat,
            longitude=lng,
            profile_picture=profile_pic,
            is_verified=True,
            otp_code=None,
            firebase_uid=firebase_uid,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.flush()

        helper_profile = HelperProfile(
            user_id=user.id,
            primary_category_id=category_id,
            skills=skills,
            experience_years=max(0, experience_years),
            bio=bio or f"Experienced service professional offering {skills}.",
            service_location=service_location,
            latitude=lat,
            longitude=lng,
            charge_type=charge_type if charge_type in ("hourly", "fixed", "depend_on_work") else "fixed",
            service_charge=0.0 if (charge_type == "depend_on_work" and not service_charge) else max(0.0, float(service_charge or 0.0)),
            gov_id_doc=gov_id_path or "/static/images/sample-gov-id.svg",
            certificate_doc=cert_path or "/static/images/sample-certificate.svg",
            verification_status="pending",
            is_online=True,
        )
        db.session.add(helper_profile)
        db.session.flush()
        generate_helper_qr(helper_profile, request.url_root)
        db.session.commit()

        session.pop("pending_verify_user_id", None)
        session.pop("otp_delivery_status", None)
        session["user_id"] = user.id
        flash(f"Welcome to HomeCrew, {user.full_name}! Your helper account is active.", "success")
        return _redirect_for_role(user.role, next_url)

    return render_template("auth/register_helper.html", categories=categories, areas=AREA_SUGGESTIONS)


@auth_bp.route("/verify-otp", methods=["GET", "POST"])
def verify_otp():
    uid = session.pop("pending_verify_user_id", None)
    session.pop("otp_delivery_status", None)
    if uid:
        user = User.query.get(uid)
        if user and user.is_active:
            user.is_verified = True
            user.otp_code = None
            db.session.commit()
            session["user_id"] = user.id
            flash(f"Welcome to HomeCrew, {user.full_name}!", "success")
            return _redirect_for_role(user.role)
    if g.user:
        return _redirect_for_role(g.user.role)
    return redirect(url_for("auth.login"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    next_url = _capture_next_url()
    if g.user:
        return _redirect_for_role(g.user.role, next_url)

    selected_role = request.args.get("role", "customer")
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        expected_role = request.form.get("expected_role", "").strip()
        firebase_uid = request.form.get("firebase_uid", "").strip()[:128] or None
        firebase_id_token = request.form.get("firebase_id_token", "").strip()

        user = User.query.filter(db.func.lower(User.email) == email).first()
        pw_valid = bool(
            user and (
                user.check_password(password)
                or (password != password.strip() and user.check_password(password.strip()))
            )
        )

        # Fallback: verify via Firebase Email/Password ID token or REST API when present
        fb_verified = None
        if not pw_valid and email and password:
            if firebase_id_token:
                candidate = _verify_firebase_id_token(firebase_id_token)
                if candidate and (candidate.get("email") or "").strip().lower() == email:
                    fb_verified = candidate
            if not fb_verified:
                fb_rest = _firebase_sign_in_with_password(email, password)
                if fb_rest and (fb_rest.get("email") or "").strip().lower() == email:
                    fb_verified = fb_rest

        if fb_verified:
            fb_uid = (fb_verified.get("localId") or firebase_uid or "").strip()[:128] or None
            if user:
                if fb_uid:
                    user.firebase_uid = fb_uid
                user.set_password(password)
                user.is_verified = True
                db.session.commit()
            else:
                role_for_new = expected_role if expected_role in ("customer", "helper") else "customer"
                user = User(
                    full_name=(fb_verified.get("displayName") or email.split("@")[0]).strip()[:120],
                    email=email,
                    phone="+91 98000 00000",
                    role=role_for_new,
                    address="Mumbai, India",
                    profile_picture="/static/images/avatar-customer.svg",
                    is_verified=True,
                    firebase_uid=fb_uid,
                )
                user.set_password(password)
                db.session.add(user)
                db.session.flush()
                if role_for_new == "helper":
                    cat = ServiceCategory.query.filter_by(is_active=True).order_by(ServiceCategory.id).first()
                    hp = HelperProfile(
                        user_id=user.id,
                        primary_category_id=cat.id if cat else 1,
                        skills="General home service",
                        experience_years=1,
                        bio=f"HomeCrew helper ({user.full_name}).",
                        service_location="Mumbai Central",
                        verification_status="pending",
                        is_online=True,
                    )
                    db.session.add(hp)
                    db.session.flush()
                    generate_helper_qr(hp, request.url_root)
                db.session.commit()
            pw_valid = True

        if not pw_valid:
            if not user:
                flash(
                    f"No HomeCrew account found for {email}. Please click Create account first or use Continue with Google (Firebase).",
                    "error",
                )
            else:
                flash("Invalid password for this HomeCrew account. Try again or use Forgot password? / Continue with Google.", "error")
            return render_template("auth/login.html", selected_role=expected_role or selected_role, next_url=next_url)

        if not user.is_active:
            flash("This account has been suspended by an administrator.", "error")
            return render_template("auth/login.html", selected_role=expected_role or selected_role, next_url=next_url)

        if firebase_uid and user.firebase_uid != firebase_uid:
            user.firebase_uid = firebase_uid
            db.session.commit()

        if not user.is_verified:
            user.is_verified = True
            user.otp_code = None
            db.session.commit()

        session["user_id"] = user.id
        flash(f"Welcome back, {user.full_name}!", "success")
        return _redirect_for_role(user.role, next_url)

    return render_template("auth/login.html", selected_role=selected_role, next_url=next_url)


@auth_bp.route("/auth/firebase-session", methods=["POST"])
def firebase_session():
    """Verify Firebase ID token and create/link the corresponding local Flask session."""
    data = request.get_json(silent=True) or {}
    id_token = (data.get("id_token") or "").strip()
    verified = _verify_firebase_id_token(id_token)
    if not verified:
        return jsonify({"ok": False, "error": "Unable to verify Firebase credentials."}), 401

    uid = (verified.get("localId") or data.get("uid") or "").strip()[:128]
    email = (verified.get("email") or data.get("email") or "").strip().lower()
    if not uid or not email:
        return jsonify({"ok": False, "error": "Firebase account is missing email or UID."}), 400

    requested_role = (data.get("role") or "customer").strip().lower()
    if requested_role not in ("customer", "helper"):
        requested_role = "customer"

    full_name = (data.get("full_name") or verified.get("displayName") or email.split("@")[0]).strip()[:120]
    phone = (data.get("phone") or "+91 98000 00000").strip()[:25]
    address = (data.get("address") or "").strip()
    photo_url = (data.get("photo_url") or verified.get("photoUrl") or "").strip()[:255]
    next_url = _safe_next_url(data.get("next_url") or session.pop("after_auth_next", None))

    user = User.query.filter_by(firebase_uid=uid).first()
    if not user:
        user = User.query.filter(db.func.lower(User.email) == email).first()

    if user:
        if not user.is_active:
            return jsonify({"ok": False, "error": "This account has been suspended."}), 403
        user.firebase_uid = uid
        if not user.is_verified:
            user.is_verified = True
        if photo_url and (not user.profile_picture or "avatar" in user.profile_picture):
            user.profile_picture = photo_url
        db.session.commit()
    else:
        user = User(
            full_name=full_name,
            email=email,
            phone=phone,
            role=requested_role,
            address=address or "Mumbai, India",
            profile_picture=photo_url or "/static/images/avatar-customer.svg",
            is_verified=True,
            firebase_uid=uid,
        )
        user.set_password(f"FirebaseAuth#{uid[:12]}!")
        db.session.add(user)
        db.session.flush()
        if requested_role == "helper":
            cat = ServiceCategory.query.filter_by(is_active=True).order_by(ServiceCategory.id).first()
            hp = HelperProfile(
                user_id=user.id,
                primary_category_id=cat.id if cat else 1,
                skills="General home service",
                experience_years=1,
                bio=f"HomeCrew helper registered via Firebase ({full_name}).",
                service_location=address or "Mumbai Central",
                verification_status="pending",
                is_online=True,
            )
            db.session.add(hp)
            db.session.flush()
            generate_helper_qr(hp, request.url_root)
        db.session.commit()

    session["user_id"] = user.id
    flash(f"Signed in with Firebase as {user.full_name}!", "success")
    if next_url and user.role == "customer":
        target = next_url
    elif user.role == "helper":
        target = url_for("helper.dashboard")
    elif user.role == "admin":
        target = url_for("admin.dashboard")
    else:
        target = next_url or url_for("customer.dashboard")

    return jsonify(
        {
            "ok": True,
            "redirect_url": target,
            "user": {
                "id": user.id,
                "full_name": user.full_name,
                "email": user.email,
                "phone": user.phone,
                "role": user.role,
                "address": user.address,
                "firebase_uid": user.firebase_uid,
            },
        }
    )


@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been signed out safely.", "info")
    return redirect(url_for("main.index"))


@auth_bp.route("/switch-account", methods=["POST"])
def switch_account():
    session.clear()
    flash("Signed out. Sign in below to switch to another HomeCrew account.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    step = "request"
    email_val = session.get("reset_pw_email", "")
    demo_otp = None
    delivery_status = session.get("reset_otp_status", "")

    if request.method == "POST":
        action = request.form.get("action", "send")
        if action == "send":
            email_val = request.form.get("email", "").strip().lower()
            user = User.query.filter(db.func.lower(User.email) == email_val).first()
            if not user:
                flash("No account was found with that email address.", "error")
                return render_template("auth/forgot_password.html", step="request", email_val=email_val)
            user.otp_code = _generate_otp()
            user.otp_expires_at = datetime.now(timezone.utc) + timedelta(minutes=15)
            db.session.commit()
            sent, status_detail = send_otp_email(user.email, user.full_name, user.otp_code)
            session["reset_pw_email"] = user.email
            session["reset_otp_status"] = "sent" if sent else status_detail
            demo_otp = None if sent else user.otp_code
            flash(
                f"Password reset OTP sent to {user.email}." if sent else "Password reset OTP generated.",
                "info",
            )
            return render_template(
                "auth/forgot_password.html",
                step="reset",
                email_val=user.email,
                demo_otp=demo_otp,
                delivery_status=session["reset_otp_status"],
            )

        if action == "reset":
            email_val = (session.get("reset_pw_email") or request.form.get("email", "")).strip().lower()
            otp_code = request.form.get("otp_code", "").strip()
            new_pw = request.form.get("new_password", "")
            user = User.query.filter(db.func.lower(User.email) == email_val).first()
            if not user or not user.otp_code or otp_code != user.otp_code:
                flash("Invalid reset OTP code. Please check and try again.", "error")
                return render_template(
                    "auth/forgot_password.html",
                    step="reset",
                    email_val=email_val,
                    demo_otp=user.otp_code if (user and delivery_status != "sent") else None,
                    delivery_status=delivery_status,
                )
            if len(new_pw) < 8:
                flash("New password must be at least 8 characters.", "error")
                return render_template(
                    "auth/forgot_password.html",
                    step="reset",
                    email_val=email_val,
                    demo_otp=user.otp_code if delivery_status != "sent" else None,
                    delivery_status=delivery_status,
                )
            user.set_password(new_pw)
            user.is_verified = True
            user.otp_code = None
            db.session.commit()
            session.pop("reset_pw_email", None)
            session.pop("reset_otp_status", None)
            flash("Password updated! Please sign in with your new password.", "success")
            return redirect(url_for("auth.login"))

    return render_template("auth/forgot_password.html", step=step, email_val=email_val)
