import json
import time
from flask import Blueprint, Response, g, jsonify, request, stream_with_context
from models import HelperProfile, Notification, ServiceCategory, User, db
from services.matching_service import recommend_helpers
from utils import login_required

api_bp = Blueprint("api", __name__, url_prefix="/api")


def _serialize_notif(n: Notification) -> dict:
    return {
        "id": n.id,
        "type": n.notif_type,
        "title": n.title,
        "message": n.message,
        "link_url": n.link_url,
        "is_read": n.is_read,
        "created_at": n.created_at.strftime("%d %b, %I:%M %p") if n.created_at else "",
    }


@api_bp.route("/notifications")
@login_required
def get_notifications():
    notifs = (
        Notification.query.filter_by(user_id=g.user.id)
        .order_by(Notification.created_at.desc())
        .limit(20)
        .all()
    )
    unread_count = Notification.query.filter_by(user_id=g.user.id, is_read=False).count()
    return jsonify({
        "unread_count": unread_count,
        "notifications": [_serialize_notif(n) for n in notifs],
    })


@api_bp.route("/notifications/read", methods=["POST"])
@login_required
def mark_notifications_read():
    data = request.get_json(silent=True) or {}
    notif_id = data.get("id")
    if notif_id:
        n = Notification.query.filter_by(id=notif_id, user_id=g.user.id).first()
        if n:
            n.is_read = True
    else:
        Notification.query.filter_by(user_id=g.user.id, is_read=False).update({"is_read": True})
    db.session.commit()
    return jsonify({"ok": True})


@api_bp.route("/notifications/stream")
@login_required
def notifications_stream():
    last_id = request.args.get("last_id", 0, type=int)
    user_id = g.user.id

    @stream_with_context
    def event_stream():
        nonlocal last_id
        for _ in range(8):
            db.session.expire_all()
            new_items = (
                Notification.query.filter(Notification.user_id == user_id, Notification.id > last_id)
                .order_by(Notification.id.asc())
                .all()
            )
            if new_items:
                last_id = new_items[-1].id
                yield f"data: {json.dumps([_serialize_notif(n) for n in new_items])}\n\n"
            else:
                yield ": keepalive\n\n"
            time.sleep(2.0)

    return Response(event_stream(), mimetype="text/event-stream", headers={"Cache-Control": "no-cache"})


@api_bp.route("/helpers/recommend")
def api_recommend_helpers():
    category = request.args.get("category", "").strip()
    q = request.args.get("q", "").strip()
    max_price = request.args.get("max_price", type=float)
    only_online = request.args.get("online") == "1"
    c_lat = g.user.latitude if g.user else 19.0760
    c_lng = g.user.longitude if g.user else 72.8777

    recs = recommend_helpers(
        category_slug=category or None,
        customer_lat=c_lat,
        customer_lng=c_lng,
        max_price=max_price,
        only_online=only_online,
        search_query=q,
        limit=12,
    )
    return jsonify({
        "helpers": [
            {
                "id": r["helper"].id,
                "name": r["user"].full_name,
                "category": r["category"].name if r["category"] else "",
                "rating": r["helper"].avg_rating,
                "experience": r["helper"].experience_years,
                "distance_km": r["distance_km"],
                "charge": r["helper"].service_charge,
                "charge_type": r["helper"].charge_type,
                "is_online": r["helper"].is_online,
                "verified": r["helper"].verification_status == "verified",
                "match_score": r["match_score"],
                "reasons": r["reasons"],
            }
            for r in recs
        ]
    })


COMMON_PROBLEM_SUGGESTIONS = [
    {"label": "Leaking kitchen sink or pipe", "query": "leaking pipe", "category": "plumbing", "kind": "Problem"},
    {"label": "Clogged drain or bathroom tap drip", "query": "clogged drain", "category": "plumbing", "kind": "Problem"},
    {"label": "MCB tripping or switchboard spark", "query": "mcb tripping", "category": "electrical", "kind": "Problem"},
    {"label": "Ceiling fan not working or loose wiring", "query": "fan wiring", "category": "electrical", "kind": "Problem"},
    {"label": "AC not cooling or gas refill needed", "query": "ac not cooling", "category": "ac-repair", "kind": "Problem"},
    {"label": "Deep kitchen & bathroom cleaning", "query": "deep cleaning", "category": "cleaning", "kind": "Problem"},
    {"label": "Jamming wooden door or cupboard hinge", "query": "door hinge", "category": "carpentry", "kind": "Problem"},
    {"label": "Wall dampness & peeling paint", "query": "wall dampness", "category": "painting", "kind": "Problem"},
    {"label": "Washing machine or fridge repair", "query": "washing machine repair", "category": "appliance-repair", "kind": "Problem"},
    {"label": "Cockroach or termite pest control", "query": "cockroach pest control", "category": "pest-control", "kind": "Problem"},
    {"label": "Terrace leakage & waterproofing", "query": "terrace waterproofing", "category": "waterproofing", "kind": "Problem"},
    {"label": "CCTV camera or smart lock setup", "query": "cctv setup", "category": "smart-home", "kind": "Problem"},
]


@api_bp.route("/search/suggestions")
def search_suggestions():
    q = request.args.get("q", "").strip().lower()
    suggestions = []
    seen = set()

    def add_item(label: str, query: str, category: str, kind: str):
        key = (label.lower(), category)
        if key in seen:
            return
        seen.add(key)
        suggestions.append({"label": label, "query": query, "category": category, "kind": kind})

    categories = ServiceCategory.query.filter_by(is_active=True).order_by(ServiceCategory.id).all()
    for cat in categories:
        if not q or q in cat.name.lower() or q in (cat.description or "").lower():
            add_item(cat.name, cat.name, cat.slug, "Service")

    for prob in COMMON_PROBLEM_SUGGESTIONS:
        if not q or q in prob["label"].lower() or q in prob["query"].lower():
            add_item(prob["label"], prob["query"], prob["category"], prob["kind"])

    if q:
        helpers = (
            HelperProfile.query.join(User, HelperProfile.user_id == User.id)
            .filter(HelperProfile.verification_status == "verified")
            .all()
        )
        for hp in helpers:
            if q in hp.user.full_name.lower() or q in (hp.skills or "").lower():
                cat_slug = hp.primary_category.slug if hp.primary_category else ""
                add_item(f"{hp.user.full_name} ({hp.primary_category.name if hp.primary_category else 'Helper'})", hp.user.full_name, cat_slug, "Helper")

    return jsonify({"suggestions": suggestions[:8]})


SUPPORTED_LANGUAGES = {
    "en", "hi", "mr", "es", "fr", "de", "ar", "zh", "ja", "ko", "pt", "ru",
    "it", "ta", "te", "bn", "gu", "kn", "ml", "pa", "ur", "tr", "id", "vi",
    "th", "nl", "pl", "uk", "sw", "fa", "he", "ms", "el", "sv", "no", "da",
    "fi", "cs", "ro", "hu", "fil",
}


@api_bp.route("/language", methods=["POST"])
def set_language():
    data = request.get_json(silent=True) or {}
    lang = data.get("lang", "en")
    if lang not in SUPPORTED_LANGUAGES:
        return jsonify({"error": "Unsupported language"}), 400
    if g.user:
        g.user.preferred_language = lang
        db.session.commit()
    return jsonify({"lang": lang})
