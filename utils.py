import uuid
from functools import wraps
from pathlib import Path
from flask import abort, current_app, flash, g, redirect, request, session, url_for
from werkzeug.utils import secure_filename
from models import User


def get_current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    user = User.query.get(uid)
    if not user or not user.is_active:
        session.pop("user_id", None)
        return None
    return user


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not g.user:
            flash("Please sign in to continue.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        return fn(*args, **kwargs)
    return wrapper


def role_required(*roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not g.user:
                flash("Please sign in to continue.", "warning")
                return redirect(url_for("auth.login", next=request.path))
            if g.user.role not in roles:
                flash("You do not have permission to access that section.", "error")
                if g.user.role == "helper":
                    return redirect(url_for("helper.dashboard"))
                if g.user.role == "admin":
                    return redirect(url_for("admin.dashboard"))
                return redirect(url_for("customer.dashboard"))
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def save_uploaded_file(file_storage, subfolder: str, allowed_extensions: set[str] | None = None) -> str:
    if not file_storage or not file_storage.filename:
        return ""
    filename = secure_filename(file_storage.filename)
    if "." not in filename:
        return ""
    ext = filename.rsplit(".", 1)[1].lower()
    allowed = allowed_extensions or current_app.config["ALLOWED_IMAGE_EXTENSIONS"]
    if ext not in allowed:
        raise ValueError(f"Unsupported file type .{ext}. Allowed: {', '.join(sorted(allowed))}")

    unique_name = f"{uuid.uuid4().hex[:12]}_{filename}"
    dest_dir = Path(current_app.config["UPLOAD_FOLDER"]) / subfolder
    dest_dir.mkdir(parents=True, exist_ok=True)
    file_storage.save(dest_dir / unique_name)
    return f"/uploads/{subfolder}/{unique_name}"


def verify_booking_participant(booking, user):
    if not user:
        abort(401)
    if user.role == "admin":
        return
    if user.role == "customer" and booking.customer_id == user.id:
        return
    if user.role == "helper" and booking.helper and booking.helper.user_id == user.id:
        return
    abort(403)
