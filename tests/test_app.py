import sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import create_app
from models import Booking, HelperProfile, Invoice, Payment, User, db


@pytest.fixture
def client(tmp_path):
    db_file = tmp_path / "test_helperhub.db"
    app = create_app(
        {
            "TESTING": True,
            "WTF_CSRF_ENABLED": False,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file}",
            "UPLOAD_FOLDER": tmp_path / "uploads",
            "INVOICE_FOLDER": tmp_path / "invoices",
        }
    )
    with app.test_client() as test_client:
        with app.app_context():
            yield test_client, app


def login_as(client, email, password, role):
    return client.post(
        "/login",
        data={"email": email, "password": password, "expected_role": role},
        follow_redirects=True,
    )


def test_public_pages_and_ai_matching(client):
    c, _ = client
    home_res = c.get("/")
    assert home_res.status_code == 200
    assert b"Home" in home_res.data and b"Crew" in home_res.data
    assert b"Suggested Helpers" in home_res.data
    assert b"Verified Helpers" not in home_res.data
    assert b"Browse Service Categories" not in home_res.data
    assert b"Pest Control" in home_res.data
    assert b'<option value="other">Other</option>' in home_res.data
    assert b"homecrew-hero-themed.jpg" in home_res.data
    assert b"hero-visual-stage" in home_res.data
    assert b"hero-category-dock" in home_res.data
    assert b"hero-trust-strip" in home_res.data
    assert b"ai-hero-card" not in home_res.data
    assert b"hero-h1-gradient" in home_res.data
    assert b"homecrew-logo-mark.png" in home_res.data
    assert b"cat-" in home_res.data and b".png" in home_res.data
    assert b">AI Assist<" in home_res.data
    assert b"hero-time-greeting" in home_res.data
    assert b"Good Evening" not in home_res.data
    assert b"Hello!" not in home_res.data
    assert b"Welcome to <span>HomeCrew</span>" in home_res.data
    assert b"helper-showcase-card" in home_res.data
    assert b"hero-search-suggestions" in home_res.data

    sugg_res = c.get("/api/search/suggestions?q=leak")
    assert sugg_res.status_code == 200
    sugg_data = sugg_res.get_json()
    assert len(sugg_data["suggestions"]) >= 1
    assert any("leak" in s["label"].lower() for s in sugg_data["suggestions"])

    # Helper profile /helpers/2 and /helpers/5 show colored stars & comment box
    h2_res = c.get("/helpers/2")
    assert h2_res.status_code == 200
    assert b"Leave a Rating" in h2_res.data
    assert b"Vikram fixed our tripping MCB" in h2_res.data

    h5_res = c.get("/helpers/5")
    assert h5_res.status_code == 200
    assert b"hc-profile-hero-top" in h5_res.data
    assert b"star-rating-group" in h5_res.data
    assert b"Post Comment &amp; Rating" in h5_res.data

    # Brand check & login/registration field requirements
    login_page = c.get("/login")
    assert login_page.status_code == 200
    assert b"Sign In to HomeCrew" in login_page.data
    assert b"auth-showcase-card" in login_page.data
    assert b"auth-spotlight" in login_page.data
    assert b"Sign In to HelperHub" not in login_page.data

    reg_c = c.get("/register/customer")
    assert reg_c.status_code == 200
    assert b'<input type="text" id="cust-area"' in reg_c.data
    assert b"cust-area-suggestions" in reg_c.data

    # Helper registration uses empty exp/charge, Other category, and Depend on Work option
    reg_h = c.get("/register/helper")
    assert reg_h.status_code == 200
    assert b'<input type="text" id="h-loc"' in reg_h.data
    assert b'<option value="other">Other</option>' in reg_h.data
    assert b'<option value="depend_on_work">Depend on Work</option>' in reg_h.data
    assert b'id="h-exp" name="experience_years" value="3"' not in reg_h.data
    assert b'id="h-charge" name="service_charge" value="450"' not in reg_h.data

    srv_res = c.get("/services")
    assert srv_res.status_code == 200
    assert b"hc-page-banner" in srv_res.data
    assert b"helper-showcase-card" in srv_res.data
    assert c.get("/services?category=other&q=pipe").status_code == 200
    prob_search = c.get("/services?q=leaking+pipe")
    assert prob_search.status_code == 200
    assert b"Detected Problem:" in prob_search.data
    assert b"Rajesh Sharma" in prob_search.data

    ai_page = c.get("/ai-assistant")
    assert ai_page.status_code == 200
    assert b"Sample: Leaking Pipe" not in ai_page.data
    assert b"ai-chat-photo" in ai_page.data
    assert b"ai-chat-link" in ai_page.data
    assert b"ai-chat-mic" in ai_page.data

    res = c.get("/api/helpers/recommend?category=plumbing")
    assert res.status_code == 200
    data = res.get_json()
    assert len(data["helpers"]) >= 1
    assert data["helpers"][0]["match_score"] > 0

    lang_res = c.post("/api/language", json={"lang": "ar"})
    assert lang_res.status_code == 200
    assert lang_res.get_json()["lang"] == "ar"


def test_customer_registration_otp_and_role_guards(client):
    c, app = client
    reg_page = c.get("/register/customer")
    assert reg_page.status_code == 200
    assert b"photo_editor.js" in reg_page.data
    assert b'data-photo-editor="true"' in reg_page.data

    res = c.post(
        "/register/customer",
        data={
            "full_name": "Neha Joshi",
            "email": "neha@test.com",
            "phone": "9820012345",
            "password": "Password@123",
            "address": "14 Carter Road, Bandra West",
            "area": "Bandra West, Mumbai",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Verify Your Email" not in res.data
    assert b"Welcome, Neha Joshi" in res.data

    with app.app_context():
        user = User.query.filter_by(email="neha@test.com").first()
        assert user is not None
        assert user.is_verified is True

    # Direct redirect to ?next=/book/2 right after registration
    c.post("/logout")
    next_reg = c.post(
        "/register/customer",
        data={
            "full_name": "Direct Book User",
            "email": "directbook@test.com",
            "phone": "9820012349",
            "password": "Password@123",
            "address": "10 Hill Road",
            "area": "Bandra West, Mumbai",
            "next": "/book/2",
        },
        follow_redirects=False,
    )
    assert next_reg.status_code == 302
    assert "/book/2" in next_reg.location

    # Duplicate registered email is rejected cleanly
    c.post("/logout")
    dup_res = c.post(
        "/register/customer",
        data={
            "full_name": "Neha Duplicate",
            "email": "neha@test.com",
            "phone": "9820012346",
            "password": "Password@123",
            "address": "10 Hill Road",
            "area": "Bandra West, Mumbai",
        },
        follow_redirects=True,
    )
    assert b"An account with that email already exists" in dup_res.data
    login_as(c, "neha@test.com", "Password@123", "customer")

    # Customer cannot access helper or admin dashboards
    assert c.get("/helper/dashboard", follow_redirects=False).status_code == 302
    assert c.get("/admin/dashboard", follow_redirects=False).status_code == 302

    # Greeting shows only Hello + user name after login (without Welcome to HomeCrew)
    greet_home = c.get("/")
    assert b"Hello, <span>Neha Joshi</span>!" in greet_home.data
    assert b"Hello, <span>Neha Joshi</span>! Welcome to HomeCrew" not in greet_home.data
    assert b"Good Evening" not in greet_home.data
    assert b"user-menu-btn" in greet_home.data
    assert b"Switch Account" in greet_home.data
    sw_res = c.post("/switch-account", follow_redirects=True)
    assert sw_res.status_code == 200
    assert b"Sign In to HomeCrew" in sw_res.data

    # Forgot password OTP reset flow works cleanly
    c.post("/forgot-password", data={"action": "send", "email": "neha@test.com"}, follow_redirects=True)
    with app.app_context():
        neha = User.query.filter_by(email="neha@test.com").first()
        reset_otp = neha.otp_code
    reset_res = c.post(
        "/forgot-password",
        data={"action": "reset", "email": "neha@test.com", "otp_code": reset_otp, "new_password": "NewPassword@123"},
        follow_redirects=True,
    )
    assert b"Password updated" in reset_res.data
    assert b"Welcome, Neha Joshi" in login_as(c, "neha@test.com", "NewPassword@123", "customer").data

    # Helper registration with "other" category + "depend_on_work" + empty service_charge
    c.post("/logout")
    reg_other_res = c.post(
        "/register/helper",
        data={
            "full_name": "Karan Patel",
            "email": "karan@test.com",
            "phone": "9820099988",
            "password": "Password@123",
            "primary_category_id": "other",
            "experience_years": "4",
            "skills": "Custom solar water heater setup",
            "service_location": "Powai, Mumbai",
            "charge_type": "depend_on_work",
            "service_charge": "",
        },
        follow_redirects=True,
    )
    assert reg_other_res.status_code == 200
    assert b"Verify Your Email" not in reg_other_res.data
    assert b"Helper Operations Center" in reg_other_res.data
    with app.app_context():
        karan = User.query.filter_by(email="karan@test.com").first()
        assert karan is not None and karan.helper_profile.charge_type == "depend_on_work"
        assert karan.is_verified is True
    c.post("/logout")

    # Login succeeds even when role tab differs from account's actual role (and tolerates whitespace around password)
    role_login = login_as(c, "karan@test.com", " Password@123 ", "customer")
    assert role_login.status_code == 200
    assert b"Helper Operations Center" in role_login.data


def test_ai_problem_detection_and_multilingual_chat(client):
    c, _ = client
    res = c.post(
        "/api/ai/analyze",
        data={"description": "My kitchen sink pipe is leaking badly", "category_slug": ""},
    )
    assert res.status_code == 200
    payload = res.get_json()
    assert payload["analysis"]["category_slug"] == "plumbing"
    assert "Rule-Based Demo" in payload["analysis"]["mode_label"]
    assert payload["analysis"]["estimated_total_min"] == 400

    # Conversational typo-tolerant sink advice + context-aware temporary control follow-up
    sink_chat = c.post("/api/ai/chat", data={"question": "what to do if my kichen sick is broken"})
    assert sink_chat.status_code == 200
    sink_json = sink_chat.get_json()
    assert "angle valves" in sink_json["reply"]
    assert sink_json["detected_topic"] == "kitchen_sink"

    ctrl_chat = c.post(
        "/api/ai/chat",
        data={
            "question": "so what can i do till then to control",
            "category_slug": sink_json["detected_category"],
            "topic": sink_json["detected_topic"],
            "link_url": "https://example.com/sink-pipe",
        },
    )
    assert ctrl_chat.status_code == 200
    assert "isolation valves" in ctrl_chat.get_json()["reply"]
    assert "https://example.com/sink-pipe" in ctrl_chat.get_json()["reply"]

    chat_hi = c.post("/api/ai/chat", json={"question": "kitna time lagega?", "lang": "hi"})
    assert chat_hi.status_code == 200
    assert "मिनट" in chat_hi.get_json()["reply"]

    chat_mr = c.post("/api/ai/chat", json={"question": "किती वेळ लागेल?", "lang": "mr"})
    assert chat_mr.status_code == 200
    assert "मिनिटांत" in chat_mr.get_json()["reply"]


def test_end_to_end_booking_tracking_chat_invoice_payment_and_review(client):
    c, app = client

    # 1. Customer logs in & creates booking (without #bk-helper select dropdown)
    login_as(c, "customer@helperhub.demo", "Customer@123", "customer")
    book_page = c.get("/book/2")
    assert book_page.status_code == 200
    assert b'<select id="bk-helper"' not in book_page.data
    assert b"hc-calendar-popover" in book_page.data
    assert b"hc-clock-popover" in book_page.data
    assert b"clock-all-mins-grid" not in book_page.data
    with app.app_context():
        hp = HelperProfile.query.first()
        cat_id = hp.primary_category_id
        helper_id = hp.id

    bk_res = c.post(
        "/book",
        data={
            "service_category_id": cat_id,
            "helper_id": helper_id,
            "budget_min": "350",
            "budget_max": "650",
            "problem_description": "Bathroom tap leaking steadily",
            "scheduled_date": "20/12/2026",
            "time_hour": "05",
            "time_minute": "30",
            "time_ampm": "PM",
            "service_address": "Flat 101, Palm Grove, Near City Park, Bandra West, Mumbai, 400050",
            "confirm_terms_required": "1",
            "confirm_terms": "1",
        },
        follow_redirects=True,
    )
    assert bk_res.status_code == 200
    assert b"Booking Confirmed" in bk_res.data
    assert b"hc-otp-vault" in bk_res.data
    assert b"SERVICE VERIFICATION OTP" in bk_res.data
    assert b"20/12/2026" in bk_res.data
    assert b"05:30 PM" in bk_res.data
    assert b"Proceed to Payment" in bk_res.data
    assert b"Palm Grove" in bk_res.data

    with app.app_context():
        booking = Booking.query.order_by(Booking.id.desc()).first()
        booking_id = booking.id
        assert booking.status == "Pending"
        assert len(booking.start_otp) == 4
        assert booking.budget_min == 350.0
        assert booking.budget_max == 650.0

    # 2. Direct rating & comment works anytime on helper profile and shows below in reviews list
    direct_rev = c.post(
        f"/helpers/{helper_id}/review",
        data={"rating": 4, "comment": "Very responsive before arrival!"},
        follow_redirects=True,
    )
    assert direct_rev.status_code == 200
    assert b"only allowed after the job is completed" not in direct_rev.data
    assert b"Very responsive before arrival!" in direct_rev.data
    assert b"All Customer Comments &amp; Ratings" in direct_rev.data

    # Booking detail page removes review-section & Download PDF, adds Track Details + cancel modal
    detail_page = c.get(f"/bookings/{booking_id}")
    assert detail_page.status_code == 200
    assert b"hc-page-banner" in detail_page.data
    assert b'id="btn-track-details"' in detail_page.data
    assert b'id="review-section"' not in detail_page.data
    assert b"Download PDF" not in detail_page.data
    assert b'id="cancel-booking-dialog"' in detail_page.data
    assert b'name="cancellation_reason"' in detail_page.data

    track_det = c.get(f"/bookings/{booking_id}/track-details")
    assert track_det.status_code == 200
    assert b"Track Details" in track_det.data
    assert b"Booking Placed" in track_det.data
    assert b"track-desc-card" in track_det.data

    # Tracking page puts Open in Google Maps beside Use My Real-Life Location (and removes it from top header)
    track_page = c.get(f"/bookings/{booking_id}/track").data.decode("utf-8")
    assert track_page.count("Open in Google Maps") == 1
    assert track_page.index("id=\"btn-customer-gps\"") < track_page.index("id=\"gmaps-external-link\"") < track_page.index("id=\"btn-sim-step\"")

    # 3. Chat & Tracking endpoints work
    chat_page = c.get(f"/chat/{booking_id}")
    assert chat_page.status_code == 200
    assert b"Booking Conversations" not in chat_page.data
    assert b"wa-chat-messages" in chat_page.data
    assert b"chat-call-btn" in chat_page.data
    assert b"chat-call-dialog" in chat_page.data
    assert b"chat-mic-btn" in chat_page.data
    assert b"tel:" in chat_page.data
    msg_res = c.post(f"/api/chat/{booking_id}/messages", data={"message_text": "Please bring PTFE tape."})
    assert msg_res.status_code == 201
    sim_res = c.post(f"/api/tracking/{booking_id}/simulate")
    assert sim_res.status_code == 200
    snap = sim_res.get_json()
    assert snap["is_simulated"] is True
    assert "customer_avatar" in snap and "helper_avatar" in snap

    # 4. Helper accepts & completes job -> auto-generates invoice & PDF
    c.post("/logout")
    login_as(c, "rajesh.plumber@helperhub.demo", "Helper@123", "helper")
    c.post(f"/helper/bookings/{booking_id}/action", data={"action": "accept"})
    c.post(
        f"/helper/bookings/{booking_id}/status",
        data={
            "status": "Completed",
            "labour_charges": "500",
            "material_costs": "200",
            "additional_charges": "50",
            "discount_amount": "0",
        },
    )

    with app.app_context():
        inv = Invoice.query.filter_by(booking_id=booking_id).first()
        assert inv is not None
        assert inv.total_amount == 785.4  # 500 + 200 + 50 + 30 + 5.40 GST
        inv_id = inv.id

    pdf_res = c.get(f"/invoices/{inv_id}/pdf")
    assert pdf_res.status_code == 200
    assert pdf_res.mimetype == "application/pdf"

    # 5. Customer selects QR Code payment -> MUST NOT fake Paid status!
    c.post("/logout")
    login_as(c, "customer@helperhub.demo", "Customer@123", "customer")
    pay_res = c.post(
        f"/bookings/{booking_id}/pay",
        data={"payment_mode": "QR Code"},
        follow_redirects=True,
    )
    assert pay_res.status_code == 200
    assert b"Pending Gateway Verification" in pay_res.data
    with app.app_context():
        pay = Payment.query.filter_by(booking_id=booking_id).first()
        assert pay.payment_status == "Pending Gateway Verification"
        pay_id = pay.id

    # 6. Customer submits 5-star review now that booking is Completed
    rev_res = c.post(
        f"/bookings/{booking_id}/review",
        data={"rating": 5, "comment": "Excellent plumbing work!"},
        follow_redirects=True,
    )
    assert rev_res.status_code == 200
    assert b"Excellent plumbing work!" in rev_res.data

    # 7. Admin verifies test-mode payment
    c.post("/logout")
    login_as(c, "admin@helperhub.demo", "Admin@123", "admin")
    adm_pay = c.post(f"/admin/payments/{pay_id}/verify", follow_redirects=True)
    assert adm_pay.status_code == 200
    with app.app_context():
        pay = Payment.query.get(pay_id)
        assert pay.payment_status == "Paid"


def test_dashboards_qr_history_and_cash_flow(client):
    c, app = client

    # Customer dashboard tabs/slides & booking history filters
    login_as(c, "customer@helperhub.demo", "Customer@123", "customer")
    cd_res = c.get("/customer/dashboard")
    assert cd_res.status_code == 200
    assert b"data-customer-tab=" in cd_res.data
    assert b"data-customer-panel=" in cd_res.data
    hist_res = c.get("/bookings/history?status=Completed")
    assert hist_res.status_code == 200
    assert b"hc-page-banner" in hist_res.data
    assert c.get("/transactions").status_code == 200

    # Cancel active booking belonging to this customer with mandatory reason
    with app.app_context():
        cust = User.query.filter_by(email="customer@helperhub.demo").first()
        b_active = Booking.query.filter(
            Booking.customer_id == cust.id,
            Booking.status.in_(["Pending", "Accepted", "On the Way"]),
        ).first()
        b_active_id = b_active.id
    no_check = c.post(
        f"/bookings/{b_active_id}/cancel",
        data={"confirm_cancel_required": "1", "cancellation_reason": "Schedule changed"},
        follow_redirects=True,
    )
    assert b"tick the confirmation checkbox" in no_check.data
    no_reason = c.post(
        f"/bookings/{b_active_id}/cancel",
        data={"confirm_cancel_required": "1", "confirm_cancel": "1", "cancellation_reason": ""},
        follow_redirects=True,
    )
    assert b"Please provide a reason before cancelling" in no_reason.data
    cancel_res = c.post(
        f"/bookings/{b_active_id}/cancel",
        data={"confirm_cancel_required": "1", "confirm_cancel": "1", "cancellation_reason": "Schedule changed by family"},
        follow_redirects=True,
    )
    assert cancel_res.status_code == 200
    assert b"Schedule changed by family" in cancel_res.data

    # Select Cash on seeded unpaid completed booking HH-2026-1004
    with app.app_context():
        b4 = Booking.query.filter_by(booking_code="HH-2026-1004").first()
        b4_id = b4.id
    cash_res = c.post(f"/bookings/{b4_id}/pay", data={"payment_mode": "Cash"}, follow_redirects=True)
    assert cash_res.status_code == 200
    assert b"Cash Pending Confirmation" in cash_res.data
    assert c.get(f"/qr/booking/{b4_id}").status_code == 200
    assert c.get("/qr/helper/1").status_code == 200

    # Helper dashboard tabs, toggle online, confirm cash
    c.post("/logout")
    login_as(c, "imran.ac@helperhub.demo", "Helper@123", "helper")
    hd_res = c.get("/helper/dashboard")
    assert hd_res.status_code == 200
    assert b"data-helper-tab=" in hd_res.data
    assert b"data-helper-panel=" in hd_res.data
    assert c.post("/helper/toggle-online", follow_redirects=True).status_code == 200
    confirm_res = c.post(f"/helper/bookings/{b4_id}/confirm-cash", follow_redirects=True)
    assert confirm_res.status_code == 200
    assert b"Cash payment confirmed as Paid" in confirm_res.data

    # Admin dashboard
    c.post("/logout")
    login_as(c, "admin@helperhub.demo", "Admin@123", "admin")
    assert c.get("/admin/dashboard").status_code == 200


def test_firebase_auth_and_booking_sync(client):
    c, app = client
    # Unauthenticated booking attempt redirects to sign-in preserving ?next=/book/2
    book_redirect = c.get("/book/2", follow_redirects=False)
    assert book_redirect.status_code == 302
    assert "/login?next=/book/2" in book_redirect.location

    login_page = c.get("/login?next=/book/2")
    assert login_page.status_code == 200
    assert b"firebase_sync.js" in login_page.data
    assert b"Continue with Google" in login_page.data
    assert b"(Firebase)" not in login_page.data

    reg_page = c.get("/register/customer?next=/book/2")
    assert reg_page.status_code == 200
    assert b"Sign Up with Google" in reg_page.data
    assert b"(Firebase)" not in reg_page.data

    # Firebase session exchange links user and redirects directly to /book/2
    fb_res = c.post(
        "/auth/firebase-session",
        json={
            "id_token": "test-token:fb_uid_123:fbuser@example.com",
            "uid": "fb_uid_123",
            "email": "fbuser@example.com",
            "full_name": "Firebase Customer",
            "role": "customer",
            "next_url": "/book/2",
        },
    )
    assert fb_res.status_code == 200
    fb_data = fb_res.get_json()
    assert fb_data["ok"] is True
    assert fb_data["redirect_url"] == "/book/2"

    with app.app_context():
        fb_user = User.query.filter_by(firebase_uid="fb_uid_123").first()
        assert fb_user is not None
        assert fb_user.email == "fbuser@example.com"
        assert fb_user.is_verified is True

    # Creating a booking embeds Firebase booking payload on confirmation page
    book_res = c.post(
        "/book/2",
        data={
            "service_category_id": "2",
            "helper_id": "2",
            "budget_min": "350",
            "budget_max": "700",
            "problem_description": "Switchboard sparking",
            "scheduled_date": "20/12/2026",
            "time_hour": "11",
            "time_minute": "00",
            "time_ampm": "AM",
            "service_address": "Flat 101, Palm Grove, Bandra West, Mumbai",
            "confirm_terms_required": "1",
            "confirm_terms": "1",
        },
        follow_redirects=True,
    )
    assert book_res.status_code == 200
    assert b"firebase-booking-payload" in book_res.data
    assert b"Switchboard sparking" in book_res.data

    # Email/password login via Firebase ID token fallback works even if local SQLite row did not exist yet
    c.post("/logout")
    fb_pw_login = c.post(
        "/login?next=/book/2",
        data={
            "email": "newfirebase@gmail.com",
            "password": "AnyFirebasePassword123",
            "expected_role": "customer",
            "firebase_uid": "fb_uid_new_999",
            "firebase_id_token": "test-token:fb_uid_new_999:newfirebase@gmail.com",
        },
        follow_redirects=False,
    )
    assert fb_pw_login.status_code == 302
    assert "/book/2" in fb_pw_login.location

    # Unregistered email without Firebase match shows helpful Create account / Google Sign-In prompt
    c.post("/logout")
    unknown_login = c.post(
        "/login",
        data={"email": "notcreated@gmail.com", "password": "SomePassword123", "expected_role": "customer"},
        follow_redirects=True,
    )
    assert unknown_login.status_code == 200
    assert b"No HomeCrew account found for notcreated@gmail.com" in unknown_login.data


