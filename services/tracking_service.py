import math
from services.matching_service import haversine_km


def build_route_points(
    start_lat: float,
    start_lng: float,
    end_lat: float,
    end_lng: float,
    optimized: bool = True,
) -> list[list[float]]:
    """
    Generate practical road-like waypoints between helper and customer.
    `optimized=True` yields the shortest practical corridor;
    `optimized=False` adds a realistic arterial detour for comparison.
    """
    steps = 8
    points = []
    detour_scale = 0.0012 if optimized else 0.0045
    for i in range(steps + 1):
        t = i / steps
        # Slight sinusoidal curve representing practical road turns
        wave = math.sin(t * math.pi) * detour_scale
        lat = round(start_lat + (end_lat - start_lat) * t + wave * 0.6, 6)
        lng = round(start_lng + (end_lng - start_lng) * t - wave * 0.4, 6)
        points.append([lat, lng])
    return points


def compute_tracking_snapshot(booking, optimized: bool = True) -> dict:
    h_lat = booking.helper_current_lat or booking.helper.latitude
    h_lng = booking.helper_current_lng or booking.helper.longitude
    c_lat = booking.customer_lat or booking.customer.latitude
    c_lng = booking.customer_lng or booking.customer.longitude

    straight_km = haversine_km(h_lat, h_lng, c_lat, c_lng)
    # Practical road factor: 1.18x for optimized route, 1.38x for standard unoptimized route
    factor = 1.18 if optimized else 1.38
    route_distance_km = round(straight_km * factor, 2)
    # Assume average urban speed ~24 km/h -> 2.5 mins per km
    eta_minutes = max(1, int(round(route_distance_km * 2.5))) if route_distance_km > 0.08 else 0

    route_points = build_route_points(h_lat, h_lng, c_lat, c_lng, optimized=optimized)
    alt_route_points = build_route_points(h_lat, h_lng, c_lat, c_lng, optimized=False)

    return {
        "booking_id": booking.id,
        "booking_code": booking.booking_code,
        "status": booking.status,
        "tracking_mode": booking.tracking_mode,
        "is_simulated": booking.tracking_mode == "simulated",
        "helper_name": booking.helper.user.full_name,
        "helper_phone": booking.helper.user.phone,
        "helper_avatar": booking.helper.user.profile_picture or "/static/images/default-avatar.svg",
        "customer_name": booking.customer.full_name,
        "customer_avatar": booking.customer.profile_picture or "/static/images/default-avatar.svg",
        "helper_lat": h_lat,
        "helper_lng": h_lng,
        "customer_lat": c_lat,
        "customer_lng": c_lng,
        "distance_km": route_distance_km,
        "straight_km": straight_km,
        "eta_minutes": eta_minutes,
        "optimized": optimized,
        "route_points": route_points,
        "alt_route_points": alt_route_points,
    }


def advance_simulated_helper_position(booking, step_fraction: float = 0.22) -> dict:
    """Move simulated helper coordinates closer to the customer location."""
    h_lat = booking.helper_current_lat or booking.helper.latitude
    h_lng = booking.helper_current_lng or booking.helper.longitude
    c_lat = booking.customer_lat or booking.customer.latitude
    c_lng = booking.customer_lng or booking.customer.longitude

    dist = haversine_km(h_lat, h_lng, c_lat, c_lng)
    if dist <= 0.12:
        booking.helper_current_lat = c_lat
        booking.helper_current_lng = c_lng
        if booking.status in ("Accepted", "On the Way"):
            booking.status = "Arriving"
    else:
        booking.helper_current_lat = round(h_lat + (c_lat - h_lat) * step_fraction, 6)
        booking.helper_current_lng = round(h_lng + (c_lng - h_lng) * step_fraction, 6)
        if booking.status == "Accepted":
            booking.status = "On the Way"
        elif haversine_km(booking.helper_current_lat, booking.helper_current_lng, c_lat, c_lng) <= 0.35:
            booking.status = "Arriving"

    return compute_tracking_snapshot(booking, optimized=True)
