from models import Notification, db


def create_notification(
    user_id: int,
    notif_type: str,
    title: str,
    message: str,
    link_url: str = "/",
    booking_id: int | None = None,
) -> Notification:
    notif = Notification(
        user_id=user_id,
        booking_id=booking_id,
        notif_type=notif_type,
        title=title,
        message=message,
        link_url=link_url,
        is_read=False,
    )
    db.session.add(notif)
    return notif


def notify_booking_event(booking, event_type: str, extra: str = "") -> None:
    customer_id = booking.customer_id
    helper_user_id = booking.helper.user_id
    code = booking.booking_code
    service_name = booking.service_category.name if booking.service_category else "Home Service"
    track_link = f"/bookings/{booking.id}/track"
    detail_link = f"/bookings/{booking.id}"

    events = {
        "booking_confirmed": [
            (
                customer_id,
                "Booking Confirmed",
                f"Your {service_name} booking ({code}) is confirmed and sent to {booking.helper.user.full_name}.",
                detail_link,
            ),
            (
                helper_user_id,
                "New Booking Request",
                f"New {service_name} request ({code}) from {booking.customer.full_name} on {booking.scheduled_date}.",
                "/helper/dashboard",
            ),
        ],
        "booking_accepted": [
            (
                customer_id,
                "Helper Accepted Booking",
                f"{booking.helper.user.full_name} accepted your booking ({code}).",
                detail_link,
            )
        ],
        "booking_rejected": [
            (
                customer_id,
                "Helper Rejected Booking",
                f"{booking.helper.user.full_name} could not take booking ({code}). {extra}".strip(),
                "/customer/dashboard",
            )
        ],
        "helper_on_the_way": [
            (
                customer_id,
                "Helper On the Way",
                f"{booking.helper.user.full_name} is on the way for booking ({code}). Track live on map.",
                track_link,
            )
        ],
        "helper_arriving": [
            (
                customer_id,
                "Helper Arriving Soon",
                f"{booking.helper.user.full_name} is arriving at your location for booking ({code}).",
                track_link,
            )
        ],
        "job_started": [
            (
                customer_id,
                "Job Started",
                f"Work has started on your {service_name} booking ({code}).",
                detail_link,
            )
        ],
        "job_completed": [
            (
                customer_id,
                "Job Completed & Invoice Ready",
                f"Your {service_name} booking ({code}) is completed. Your invoice is ready for payment and review.",
                f"/bookings/{booking.id}/pay",
            )
        ],
        "payment_successful": [
            (
                customer_id,
                "Payment Successful",
                f"Payment confirmed for booking ({code}). {extra}".strip(),
                detail_link,
            ),
            (
                helper_user_id,
                "Payment Received",
                f"Payment received for booking ({code}). {extra}".strip(),
                "/helper/dashboard",
            ),
        ],
        "payment_pending": [
            (
                customer_id,
                "Payment Pending Verification",
                f"Payment submitted for booking ({code}). {extra}".strip(),
                f"/bookings/{booking.id}/pay",
            ),
            (
                helper_user_id,
                "Payment Update",
                f"Customer submitted payment for booking ({code}). {extra}".strip(),
                "/helper/dashboard",
            ),
        ],
    }

    for uid, title, msg, url in events.get(event_type, []):
        create_notification(
            user_id=uid,
            notif_type=event_type,
            title=title,
            message=msg,
            link_url=url,
            booking_id=booking.id,
        )
