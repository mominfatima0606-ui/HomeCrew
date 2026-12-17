import math
from datetime import datetime
from models import HelperProfile, ServiceCategory, User
from services.ai_service import detect_problem_from_query


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance in kilometers between two coordinates."""
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


def _is_within_working_hours(helper: HelperProfile, now_hhmm: str | None = None) -> bool:
    if not helper.working_hours_start or not helper.working_hours_end:
        return True
    current = now_hhmm or datetime.now().strftime("%H:%M")
    return helper.working_hours_start <= current <= helper.working_hours_end


def recommend_helpers(
    category_slug: str | None = None,
    customer_lat: float = 19.0760,
    customer_lng: float = 72.8777,
    max_price: float | None = None,
    only_online: bool = False,
    search_query: str = "",
    limit: int = 20,
):
    """
    AI-Powered Helper Matching Algorithm.
    Scores helpers across 8 weighted factors:
      1. Service category relevance (primary vs additional)
      2. Availability (online toggle + working hours)
      3. Proximity / distance from customer
      4. Customer ratings & review volume
      5. Years of experience
      6. Service charge competitiveness
      7. Previous performance (completion rate & completed jobs)
      8. Verification status
    """
    query = HelperProfile.query.join(User, HelperProfile.user_id == User.id).filter(
        User.is_active.is_(True)
    )
    if only_online:
        query = query.filter(HelperProfile.is_online.is_(True))
    if max_price is not None and max_price > 0:
        query = query.filter(HelperProfile.service_charge <= max_price)

    helpers = query.all()
    q_lower = (search_query or "").strip().lower()
    q_tokens = [tok for tok in q_lower.replace(",", " ").split() if len(tok) >= 2]
    detected_problem = detect_problem_from_query(q_lower) if q_lower else None
    problem_cat_slug = detected_problem["category_slug"] if detected_problem else None

    effective_category_slug = category_slug or None

    category_obj = None
    if effective_category_slug:
        category_obj = ServiceCategory.query.filter_by(slug=effective_category_slug).first()

    # Compute baseline category price for price competitiveness scoring
    avg_charge = 500.0
    if helpers:
        avg_charge = sum(h.service_charge for h in helpers) / len(helpers)

    results = []
    for h in helpers:
        primary_slug = h.primary_category.slug if h.primary_category else ""
        additional_slugs = [s.strip() for s in (h.additional_services or "").split(",") if s.strip()]

        # Category filter / relevance
        category_score = 0.0
        if effective_category_slug:
            if primary_slug == effective_category_slug:
                category_score = 26.0
            elif effective_category_slug in additional_slugs:
                category_score = 18.0
            else:
                continue
        else:
            category_score = 20.0

        # Text & Problem search filter
        if q_lower:
            haystack = " ".join(
                [
                    h.user.full_name or "",
                    h.skills or "",
                    h.bio or "",
                    h.service_location or "",
                    h.primary_category.name if h.primary_category else "",
                    h.additional_services or "",
                ]
            ).lower()
            text_match = q_lower in haystack or any(tok in haystack for tok in q_tokens)
            problem_match = bool(
                problem_cat_slug and (primary_slug == problem_cat_slug or problem_cat_slug in additional_slugs)
            )
            if not text_match and not problem_match:
                continue
            if problem_match and primary_slug == problem_cat_slug:
                category_score = max(category_score, 26.0)

        distance_km = haversine_km(customer_lat, customer_lng, h.latitude, h.longitude)
        within_hours = _is_within_working_hours(h)

        # Availability score (max 18)
        avail_score = (13.0 if h.is_online else 2.0) + (5.0 if within_hours else 1.0)

        # Distance score (max 18): 0km -> 18, >= 20km -> 1
        distance_score = max(1.0, 18.0 * (1.0 - min(distance_km, 20.0) / 22.0))

        # Rating score (max 16)
        rating_score = (h.avg_rating / 5.0) * 13.0 + min(h.total_reviews, 30) / 30.0 * 3.0

        # Experience score (max 8)
        exp_score = min(h.experience_years, 12) / 12.0 * 8.0

        # Price competitiveness (max 6)
        ratio = h.service_charge / max(avg_charge, 1.0)
        price_score = max(1.0, min(6.0, 6.0 * (1.4 - min(ratio, 1.3))))

        # Previous performance (max 8)
        perf_score = (h.completion_rate / 100.0) * 5.0 + min(h.completed_jobs, 80) / 80.0 * 3.0

        # Verification bonus (up to +5)
        verif_bonus = 5.0 if h.verification_status == "verified" else 0.0

        total_score = round(
            min(
                99.5,
                category_score
                + avail_score
                + distance_score
                + rating_score
                + exp_score
                + price_score
                + perf_score
                + verif_bonus,
            ),
            1,
        )

        reasons = []
        if h.verification_status == "verified":
            reasons.append("Verified Pro")
        if h.is_online:
            reasons.append("Available Now")
        if distance_km <= 4.0:
            reasons.append(f"Nearby ({distance_km} km)")
        if h.avg_rating >= 4.5:
            reasons.append(f"Top Rated ({h.avg_rating:.1f}★)")
        if h.experience_years >= 5:
            reasons.append(f"{h.experience_years}+ yrs exp")
        if h.service_charge <= avg_charge:
            reasons.append("Competitive Rate")

        results.append(
            {
                "helper": h,
                "user": h.user,
                "category": h.primary_category,
                "distance_km": distance_km,
                "within_hours": within_hours,
                "match_score": total_score,
                "reasons": reasons[:4],
                "matched_category": category_obj.name if category_obj else (h.primary_category.name if h.primary_category else ""),
            }
        )

    results.sort(key=lambda item: (item["helper"].is_online, item["match_score"], -item["distance_km"]), reverse=True)
    return results[:limit]
