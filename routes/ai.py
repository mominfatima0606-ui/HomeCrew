from flask import Blueprint, g, jsonify, render_template, request
from models import AIAnalysisLog, ServiceCategory, db
from services.ai_service import analyze_home_problem, answer_followup_question
from services.matching_service import recommend_helpers
from utils import save_uploaded_file

ai_bp = Blueprint("ai", __name__)


@ai_bp.route("/ai-assistant")
def assistant():
    categories = ServiceCategory.query.filter_by(is_active=True).order_by(ServiceCategory.id).all()
    return render_template("ai_assistant.html", categories=categories)


@ai_bp.route("/api/ai/analyze", methods=["POST"])
def api_analyze():
    description = request.form.get("description", "").strip()
    category_slug = request.form.get("category_slug", "").strip()

    if not description and not request.files.get("problem_photo"):
        return jsonify({"error": "Please describe your home issue or upload a photo."}), 400

    image_path = ""
    if request.files.get("problem_photo"):
        try:
            image_path = save_uploaded_file(request.files.get("problem_photo"), "problems")
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    analysis = analyze_home_problem(description or "Uploaded home problem photo", category_slug, image_path)

    # Log analysis in SQLite
    log = AIAnalysisLog(
        user_id=g.user.id if g.user else None,
        service_category_slug=analysis["category_slug"],
        problem_text=description or "Image-only query",
        image_path=image_path,
        detected_problem=analysis["problem"],
        recommended_service=analysis["recommended_service"],
        estimated_labour_min=analysis["estimated_labour_min"],
        estimated_labour_max=analysis["estimated_labour_max"],
        possible_materials=analysis["possible_materials"],
        estimated_total_min=analysis["estimated_total_min"],
        estimated_total_max=analysis["estimated_total_max"],
        analysis_mode=analysis["mode"],
    )
    db.session.add(log)
    db.session.commit()

    c_lat = g.user.latitude if g.user else 19.0760
    c_lng = g.user.longitude if g.user else 72.8777
    recs = recommend_helpers(
        category_slug=analysis["category_slug"],
        customer_lat=c_lat,
        customer_lng=c_lng,
        limit=3,
    )
    recommended_helpers = [
        {
            "id": r["helper"].id,
            "name": r["user"].full_name,
            "avatar": r["user"].profile_picture,
            "rating": r["helper"].avg_rating,
            "experience": r["helper"].experience_years,
            "distance_km": r["distance_km"],
            "charge": r["helper"].service_charge,
            "charge_type": r["helper"].charge_type,
            "match_score": r["match_score"],
            "is_online": r["helper"].is_online,
            "verified": r["helper"].verification_status == "verified",
        }
        for r in recs
    ]

    return jsonify(
        {
            "analysis": analysis,
            "image_path": image_path,
            "recommended_helpers": recommended_helpers,
        }
    )


@ai_bp.route("/api/ai/chat", methods=["POST"])
def api_chat():
    if request.is_json:
        data = request.get_json(silent=True) or {}
        question = data.get("question", "").strip()
        category_slug = data.get("category_slug", "").strip()
        topic = data.get("topic", "").strip()
        link_url = data.get("link_url", "").strip()
        lang = data.get("lang", "en").strip()
        image_path = ""
    else:
        question = request.form.get("question", "").strip()
        category_slug = request.form.get("category_slug", "").strip()
        topic = request.form.get("topic", "").strip()
        link_url = request.form.get("link_url", "").strip()
        lang = request.form.get("lang", "en").strip()
        image_path = ""
        if request.files.get("image"):
            try:
                image_path = save_uploaded_file(request.files.get("image"), "problems")
            except ValueError as exc:
                return jsonify({"error": str(exc)}), 400

    if not question and not image_path and not link_url:
        return jsonify({"error": "Please enter a question, upload a photo, or attach a link."}), 400

    res = answer_followup_question(
        question or "Please inspect this attached photo/link.",
        context_category=category_slug,
        context_topic=topic,
        image_path=image_path,
        link_url=link_url,
        lang=lang,
    )
    res["image_path"] = image_path
    res["link_url"] = link_url
    return jsonify(res)
