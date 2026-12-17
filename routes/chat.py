import json
import time
from flask import Blueprint, Response, g, jsonify, render_template, request, stream_with_context
from models import Booking, ChatMessage, db
from services.notification_service import create_notification
from utils import login_required, save_uploaded_file, verify_booking_participant

chat_bp = Blueprint("chat", __name__)


def _serialize_message(msg: ChatMessage) -> dict:
    return {
        "id": msg.id,
        "booking_id": msg.booking_id,
        "sender_id": msg.sender_id,
        "sender_name": msg.sender.full_name,
        "sender_avatar": msg.sender.profile_picture,
        "receiver_id": msg.receiver_id,
        "message_text": msg.message_text,
        "image_path": msg.image_path,
        "is_read": msg.is_read,
        "created_at": msg.created_at.strftime("%d %b, %I:%M %p") if msg.created_at else "",
    }


@chat_bp.route("/chat")
@chat_bp.route("/chat/<int:booking_id>")
@login_required
def chat_view(booking_id: int | None = None):
    if g.user.role == "customer":
        conversations = Booking.query.filter_by(customer_id=g.user.id).order_by(Booking.updated_at.desc()).all()
    elif g.user.role == "helper":
        conversations = Booking.query.filter_by(helper_id=g.user.helper_profile.id).order_by(Booking.updated_at.desc()).all()
    else:
        conversations = Booking.query.order_by(Booking.updated_at.desc()).all()

    active_booking = None
    if booking_id:
        active_booking = Booking.query.get_or_404(booking_id)
        verify_booking_participant(active_booking, g.user)
    elif conversations:
        active_booking = conversations[0]

    messages = []
    if active_booking:
        messages = (
            ChatMessage.query.filter_by(booking_id=active_booking.id)
            .order_by(ChatMessage.created_at.asc())
            .all()
        )
        # Mark incoming messages read
        for m in messages:
            if m.receiver_id == g.user.id and not m.is_read:
                m.is_read = True
        db.session.commit()

    return render_template(
        "chat.html",
        conversations=conversations,
        active_booking=active_booking,
        messages=messages,
    )


@chat_bp.route("/api/chat/<int:booking_id>/messages", methods=["GET", "POST"])
@login_required
def chat_messages_api(booking_id: int):
    booking = Booking.query.get_or_404(booking_id)
    verify_booking_participant(booking, g.user)

    if request.method == "GET":
        after_id = request.args.get("after_id", 0, type=int)
        msgs = (
            ChatMessage.query.filter(ChatMessage.booking_id == booking.id, ChatMessage.id > after_id)
            .order_by(ChatMessage.created_at.asc())
            .all()
        )
        for m in msgs:
            if m.receiver_id == g.user.id and not m.is_read:
                m.is_read = True
        db.session.commit()
        return jsonify({"messages": [_serialize_message(m) for m in msgs]})

    text = (request.form.get("message_text") or (request.json.get("message_text") if request.is_json else "") or "").strip()
    image_path = ""
    if request.files.get("image"):
        try:
            image_path = save_uploaded_file(request.files.get("image"), "chat")
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    if not text and not image_path:
        return jsonify({"error": "Message text or image is required."}), 400

    receiver_id = booking.helper.user_id if g.user.id == booking.customer_id else booking.customer_id
    msg = ChatMessage(
        booking_id=booking.id,
        sender_id=g.user.id,
        receiver_id=receiver_id,
        message_text=text,
        image_path=image_path,
    )
    db.session.add(msg)
    create_notification(
        user_id=receiver_id,
        notif_type="new_message",
        title=f"New message from {g.user.full_name}",
        message=text[:100] if text else "Sent an image in booking chat.",
        link_url=f"/chat/{booking.id}",
        booking_id=booking.id,
    )
    db.session.commit()
    return jsonify({"message": _serialize_message(msg)}), 201


@chat_bp.route("/api/chat/<int:booking_id>/stream")
@login_required
def chat_stream(booking_id: int):
    """Server-Sent Events stream for real-time chat updates."""
    booking = Booking.query.get_or_404(booking_id)
    verify_booking_participant(booking, g.user)
    last_id = request.args.get("last_id", 0, type=int)

    @stream_with_context
    def event_stream():
        nonlocal last_id
        # Bounded 12-second stream window so WSGI workers stay responsive; EventSource auto-reconnects cleanly
        for _ in range(8):
            db.session.expire_all()
            new_msgs = (
                ChatMessage.query.filter(ChatMessage.booking_id == booking_id, ChatMessage.id > last_id)
                .order_by(ChatMessage.id.asc())
                .all()
            )
            if new_msgs:
                payload = [_serialize_message(m) for m in new_msgs]
                last_id = new_msgs[-1].id
                yield f"data: {json.dumps(payload)}\n\n"
            else:
                yield ": keepalive\n\n"
            time.sleep(1.5)

    return Response(event_stream(), mimetype="text/event-stream", headers={"Cache-Control": "no-cache"})
