from datetime import datetime, timedelta, timezone
from models import (
    Booking,
    ChatMessage,
    Complaint,
    HelperProfile,
    Notification,
    Payment,
    Review,
    ServiceCategory,
    User,
    db,
)
from services.invoice_service import create_or_update_invoice_for_booking
from services.qr_service import generate_booking_payment_qr, generate_helper_qr


CATEGORIES_SEED = [
    {
        "slug": "plumbing",
        "name": "Plumbing",
        "description": "Pipe leak repairs, tap & mixer installations, drain unclogging, and bathroom fittings.",
        "icon_name": "droplet",
        "base_price_min": 299,
        "base_price_max": 900,
    },
    {
        "slug": "electrical",
        "name": "Electrical",
        "description": "Switchboard fixes, MCB/wiring troubleshooting, ceiling fans, lighting, and inverter setup.",
        "icon_name": "zap",
        "base_price_min": 299,
        "base_price_max": 1200,
    },
    {
        "slug": "cleaning",
        "name": "Cleaning",
        "description": "Deep home cleaning, kitchen degreasing, bathroom descaling, and sofa sanitization.",
        "icon_name": "sparkles",
        "base_price_min": 499,
        "base_price_max": 1800,
    },
    {
        "slug": "carpentry",
        "name": "Carpentry",
        "description": "Door alignment, cupboard hinges, furniture assembly, locks, and custom woodwork.",
        "icon_name": "hammer",
        "base_price_min": 349,
        "base_price_max": 1400,
    },
    {
        "slug": "ac-repair",
        "name": "AC Repair",
        "description": "Split & window AC jet servicing, gas refill checks, cooling diagnostics, and installation.",
        "icon_name": "wind",
        "base_price_min": 449,
        "base_price_max": 1800,
    },
    {
        "slug": "painting",
        "name": "Painting",
        "description": "Interior wall painting, damp-proof putty treatment, waterproofing, and texture touch-ups.",
        "icon_name": "paintbrush",
        "base_price_min": 599,
        "base_price_max": 2500,
    },
    {
        "slug": "appliance-repair",
        "name": "Appliance Repair",
        "description": "Washing machine, refrigerator, microwave, geyser, and RO water purifier repairs.",
        "icon_name": "cpu",
        "base_price_min": 399,
        "base_price_max": 1600,
    },
    {
        "slug": "pest-control",
        "name": "Pest Control",
        "description": "Cockroach, termite, mosquito, bed-bug, and rodent herbal & gel treatments.",
        "icon_name": "shield",
        "base_price_min": 599,
        "base_price_max": 2200,
    },
    {
        "slug": "waterproofing",
        "name": "Waterproofing & Masonry",
        "description": "Terrace leakage sealing, bathroom grouting, tile repair, and wall dampness treatment.",
        "icon_name": "layers",
        "base_price_min": 699,
        "base_price_max": 3000,
    },
    {
        "slug": "smart-home-cctv",
        "name": "Smart Home & CCTV",
        "description": "CCTV camera setup, video doorbells, Wi-Fi mesh, and smart door lock installation.",
        "icon_name": "camera",
        "base_price_min": 499,
        "base_price_max": 2000,
    },
    {
        "slug": "gardening",
        "name": "Gardening & Landscaping",
        "description": "Balcony garden setup, lawn trimming, plant care, and drip irrigation maintenance.",
        "icon_name": "leaf",
        "base_price_min": 399,
        "base_price_max": 1500,
    },
    {
        "slug": "chimney-hob",
        "name": "Chimney & Hob Repair",
        "description": "Kitchen chimney deep cleaning, suction motor fix, and gas stove/hob burner servicing.",
        "icon_name": "flame",
        "base_price_min": 449,
        "base_price_max": 1400,
    },
    {
        "slug": "sofa-carpet-spa",
        "name": "Sofa & Carpet Spa",
        "description": "Foam-extraction sofa shampooing, mattress sanitization, and carpet stain removal.",
        "icon_name": "sparkles",
        "base_price_min": 549,
        "base_price_max": 1900,
    },
    {
        "slug": "packers-movers",
        "name": "Packers & Movers",
        "description": "Local home shifting, furniture dismantling, bubble-wrap packing, and safe transport.",
        "icon_name": "truck",
        "base_price_min": 1499,
        "base_price_max": 5500,
    },
]


HELPERS_SEED = [
    {
        "full_name": "Rajesh Sharma",
        "email": "rajesh.plumber@helperhub.demo",
        "phone": "+91 98201 11001",
        "category": "plumbing",
        "additional": "appliance-repair",
        "skills": "Leak detection, concealed pipe repair, Jaquar & Kohler fittings, overhead tank plumbing",
        "experience": 9,
        "bio": "Certified master plumber with 9 years of residential and high-rise plumbing experience.",
        "location": "Andheri West, Mumbai",
        "lat": 19.1364,
        "lng": 72.8296,
        "charge_type": "fixed",
        "charge": 450,
        "is_online": True,
        "verification": "verified",
        "avg_rating": 4.9,
        "total_reviews": 2,
        "completed_jobs": 148,
        "completion_rate": 98.5,
        "avatar": "/static/images/cat-plumbing.png",
    },
    {
        "full_name": "Vikram Patil",
        "email": "vikram.electric@helperhub.demo",
        "phone": "+91 98201 11002",
        "category": "electrical",
        "additional": "appliance-repair",
        "skills": "MCB distribution board, short-circuit diagnostics, inverter wiring, smart switch installation",
        "experience": 7,
        "bio": "Government-licensed wireman specializing in safe residential diagnostics and earthing.",
        "location": "Bandra West, Mumbai",
        "lat": 19.0596,
        "lng": 72.8295,
        "charge_type": "hourly",
        "charge": 400,
        "is_online": True,
        "verification": "verified",
        "avg_rating": 4.8,
        "total_reviews": 1,
        "completed_jobs": 112,
        "completion_rate": 97.0,
        "avatar": "/static/images/cat-electrical.png",
    },
    {
        "full_name": "Sunita Deshmukh",
        "email": "sunita.clean@helperhub.demo",
        "phone": "+91 98201 11003",
        "category": "cleaning",
        "additional": "sofa-carpet-spa,pest-control",
        "skills": "Kitchen chimney degreasing, steam bathroom sanitization, upholstery shampooing",
        "experience": 6,
        "bio": "Eco-friendly deep cleaning specialist delivering spotless kitchens and allergen-free homes.",
        "location": "Dadar, Mumbai",
        "lat": 19.0178,
        "lng": 72.8478,
        "charge_type": "fixed",
        "charge": 650,
        "is_online": True,
        "verification": "verified",
        "avg_rating": 4.9,
        "total_reviews": 1,
        "completed_jobs": 94,
        "completion_rate": 99.0,
        "avatar": "/static/images/cat-cleaning.png",
    },
    {
        "full_name": "Imran Khan",
        "email": "imran.ac@helperhub.demo",
        "phone": "+91 98201 11004",
        "category": "ac-repair",
        "additional": "electrical,appliance-repair",
        "skills": "Inverter split AC PCB repair, foam-jet coil wash, R32/R410A pressure testing",
        "experience": 8,
        "bio": "HVAC technician trained on Daikin, LG, and Voltas inverter units.",
        "location": "Powai, Mumbai",
        "lat": 19.1176,
        "lng": 72.9060,
        "charge_type": "fixed",
        "charge": 550,
        "is_online": True,
        "verification": "verified",
        "avg_rating": 4.7,
        "total_reviews": 1,
        "completed_jobs": 126,
        "completion_rate": 96.2,
        "avatar": "/static/images/cat-ac-repair.png",
    },
    {
        "full_name": "Mahesh Vishwakarma",
        "email": "mahesh.carpenter@helperhub.demo",
        "phone": "+91 98201 11005",
        "category": "carpentry",
        "additional": "painting",
        "skills": "Modular kitchen hinges, sliding wardrobe channels, door planing, lock replacement",
        "experience": 11,
        "bio": "Precision carpenter for custom home repairs, door alignment, and hardware upgrades.",
        "location": "Kurla West, Mumbai",
        "lat": 19.0726,
        "lng": 72.8845,
        "charge_type": "hourly",
        "charge": 420,
        "is_online": True,
        "verification": "verified",
        "avg_rating": 4.6,
        "total_reviews": 0,
        "completed_jobs": 87,
        "completion_rate": 95.0,
        "avatar": "/static/images/cat-carpentry.png",
    },
    {
        "full_name": "Arjun Yadav",
        "email": "arjun.paint@helperhub.demo",
        "phone": "+91 98201 11006",
        "category": "painting",
        "additional": "carpentry,waterproofing",
        "skills": "Damp-shield waterproofing, Birla putty leveling, Royale emulsion & texture finishes",
        "experience": 5,
        "bio": "Interior painting and dampness remediation specialist with clean dust-free masking.",
        "location": "Ghatkopar East, Mumbai",
        "lat": 19.0860,
        "lng": 72.9090,
        "charge_type": "fixed",
        "charge": 700,
        "is_online": False,
        "verification": "verified",
        "avg_rating": 4.5,
        "total_reviews": 0,
        "completed_jobs": 44,
        "completion_rate": 94.0,
        "avatar": "/static/images/cat-painting.png",
    },
    {
        "full_name": "Deepak Nair",
        "email": "deepak.appliance@helperhub.demo",
        "phone": "+91 98201 11007",
        "category": "appliance-repair",
        "additional": "electrical,chimney-hob,smart-home-cctv",
        "skills": "Front-load washing machine drum & inlet valve, frost-free refrigerator thermostat, RO filters",
        "experience": 4,
        "bio": "Multi-brand home appliance technician with genuine spare diagnostics.",
        "location": "Lower Parel, Mumbai",
        "lat": 18.9977,
        "lng": 72.8376,
        "charge_type": "fixed",
        "charge": 480,
        "is_online": True,
        "verification": "pending",
        "avg_rating": 4.4,
        "total_reviews": 0,
        "completed_jobs": 19,
        "completion_rate": 92.0,
        "avatar": "/static/images/cat-appliance-repair.png",
    },
]


def ensure_default_categories():
    """Idempotently add any new default categories to an existing database."""
    added = False
    for c in CATEGORIES_SEED:
        if not ServiceCategory.query.filter_by(slug=c["slug"]).first():
            db.session.add(
                ServiceCategory(
                    slug=c["slug"],
                    name=c["name"],
                    description=c["description"],
                    icon_name=c["icon_name"],
                    base_price_min=c["base_price_min"],
                    base_price_max=c["base_price_max"],
                    is_active=True,
                )
            )
            added = True
    if added:
        db.session.commit()
    ensure_sample_reviews()


def ensure_sample_reviews():
    """Ensure top seeded helpers have authentic sample customer reviews visible on their profiles."""
    customer1 = User.query.filter_by(email="customer@helperhub.demo").first()
    customer2 = User.query.filter_by(email="priya@helperhub.demo").first()
    if not customer1 or not customer2:
        return

    sample_reviews = [
        {
            "email": "vikram.electric@helperhub.demo",
            "customer": customer2,
            "code": "HH-2026-0902",
            "rating": 5,
            "comment": "Vikram fixed our tripping MCB and replaced a burnt modular socket neatly within 30 minutes.",
            "tags": "Punctual,Safe Work,Fair Pricing",
        },
        {
            "email": "sunita.clean@helperhub.demo",
            "customer": customer1,
            "code": "HH-2026-0903",
            "rating": 5,
            "comment": "Sunita did a thorough kitchen and chimney deep clean. Every tile and corner looks brand new.",
            "tags": "Spotless,Polite & Professional",
        },
        {
            "email": "imran.ac@helperhub.demo",
            "customer": customer2,
            "code": "HH-2026-0904",
            "rating": 5,
            "comment": "Imran cleaned our split AC coil and fixed the drain pipe leak quickly with zero mess.",
            "tags": "Problem Solved,Clean Work",
        },
    ]

    changed = False
    for item in sample_reviews:
        hu = User.query.filter_by(email=item["email"]).first()
        if not hu or not hu.helper_profile:
            continue
        hp = hu.helper_profile
        if Review.query.filter_by(helper_id=hp.id).count() == 0:
            bk = Booking.query.filter_by(booking_code=item["code"]).first()
            if not bk:
                bk = Booking(
                    booking_code=item["code"],
                    customer_id=item["customer"].id,
                    helper_id=hp.id,
                    service_category_id=hp.primary_category_id,
                    problem_description=f"Completed {hp.primary_category.name} service",
                    scheduled_date="2026-12-05",
                    scheduled_time="11:00 AM",
                    service_address=item["customer"].address,
                    customer_lat=item["customer"].latitude,
                    customer_lng=item["customer"].longitude,
                    helper_current_lat=item["customer"].latitude,
                    helper_current_lng=item["customer"].longitude,
                    status="Completed",
                    estimated_amount=hp.service_charge,
                    start_otp="7341",
                    tracking_mode="simulated",
                )
                db.session.add(bk)
                db.session.flush()
            rev = Review(
                booking_id=bk.id,
                customer_id=item["customer"].id,
                helper_id=hp.id,
                rating=item["rating"],
                comment=item["comment"],
                feedback_tags=item["tags"],
            )
            db.session.add(rev)
            hp.total_reviews = 1
            hp.avg_rating = float(item["rating"])
            changed = True
    if changed:
        db.session.commit()


def seed_database():
    """Populate initial demo data if the database is empty."""
    ensure_default_categories()
    if User.query.first() is not None:
        ensure_sample_reviews()
        return

    # 1. Service categories (already ensured by ensure_default_categories)
    cat_map = {cat.slug: cat for cat in ServiceCategory.query.all()}

    # 2. Admin user
    admin = User(
        full_name="HelperHub Admin",
        email="admin@helperhub.demo",
        phone="+91 90000 00001",
        role="admin",
        address="HelperHub Operations Center, BKC, Mumbai",
        latitude=19.0653,
        longitude=72.8681,
        profile_picture="/static/images/avatar-admin.svg",
        is_verified=True,
        is_active=True,
    )
    admin.set_password("Admin@123")
    db.session.add(admin)

    # 3. Demo Customer users
    customer1 = User(
        full_name="Aarav Mehta",
        email="customer@helperhub.demo",
        phone="+91 98111 22334",
        role="customer",
        address="Flat 402, Sea Breeze Residency, Bandra West, Mumbai 400050",
        latitude=19.0607,
        longitude=72.8362,
        profile_picture="/static/images/avatar-customer.svg",
        is_verified=True,
        is_active=True,
    )
    customer1.set_password("Customer@123")
    db.session.add(customer1)

    customer2 = User(
        full_name="Priya Kulkarni",
        email="priya@helperhub.demo",
        phone="+91 98111 55667",
        role="customer",
        address="B-12, Lakeview Towers, Powai, Mumbai 400076",
        latitude=19.1197,
        longitude=72.9051,
        profile_picture="/static/images/avatar-customer.svg",
        is_verified=True,
        is_active=True,
    )
    customer2.set_password("Customer@123")
    db.session.add(customer2)
    db.session.flush()

    # 4. Helpers
    helper_profiles = []
    for hdata in HELPERS_SEED:
        u = User(
            full_name=hdata["full_name"],
            email=hdata["email"],
            phone=hdata["phone"],
            role="helper",
            address=hdata["location"],
            latitude=hdata["lat"],
            longitude=hdata["lng"],
            profile_picture=hdata["avatar"],
            is_verified=True,
            is_active=True,
        )
        u.set_password("Helper@123")
        db.session.add(u)
        db.session.flush()

        hp = HelperProfile(
            user_id=u.id,
            primary_category_id=cat_map[hdata["category"]].id,
            additional_services=hdata["additional"],
            skills=hdata["skills"],
            experience_years=hdata["experience"],
            bio=hdata["bio"],
            service_location=hdata["location"],
            latitude=hdata["lat"],
            longitude=hdata["lng"],
            charge_type=hdata["charge_type"],
            service_charge=hdata["charge"],
            working_hours_start="08:00",
            working_hours_end="21:00",
            working_days="Mon,Tue,Wed,Thu,Fri,Sat,Sun",
            is_online=hdata["is_online"],
            verification_status=hdata["verification"],
            verification_notes="Documents checked during onboarding." if hdata["verification"] == "verified" else "Awaiting admin ID review.",
            gov_id_doc="/static/images/sample-gov-id.svg",
            certificate_doc="/static/images/sample-certificate.svg",
            avg_rating=hdata["avg_rating"],
            total_reviews=hdata["total_reviews"],
            completed_jobs=hdata["completed_jobs"],
            completion_rate=hdata["completion_rate"],
        )
        db.session.add(hp)
        db.session.flush()
        generate_helper_qr(hp)
        helper_profiles.append(hp)

    # 5. Sample Bookings (Completed, On the Way, Pending)
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    yesterday_str = (datetime.now(timezone.utc) - timedelta(days=2)).strftime("%Y-%m-%d")
    tomorrow_str = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%d")

    # Completed booking 1 (with invoice, payment, review, chat)
    b1 = Booking(
        booking_code="HH-2026-1001",
        customer_id=customer1.id,
        helper_id=helper_profiles[0].id,  # Rajesh Sharma (Plumber)
        service_category_id=cat_map["plumbing"].id,
        problem_description="Kitchen sink pipe leaking continuously under the P-trap joint.",
        scheduled_date=yesterday_str,
        scheduled_time="10:30",
        service_address=customer1.address,
        customer_lat=customer1.latitude,
        customer_lng=customer1.longitude,
        helper_current_lat=customer1.latitude,
        helper_current_lng=customer1.longitude,
        status="Completed",
        estimated_amount=500.0,
        tracking_mode="simulated",
    )
    db.session.add(b1)
    db.session.flush()

    inv1 = create_or_update_invoice_for_booking(
        b1, labour_charges=500.0, material_costs=200.0, additional_charges=50.0, discount_amount=0.0,
        notes="Replaced worn PVC P-trap washer and sealed compression joint."
    )
    p1 = Payment(
        booking_id=b1.id,
        customer_id=customer1.id,
        helper_id=helper_profiles[0].id,
        amount=inv1.total_amount,
        payment_mode="UPI",
        payment_status="Paid",
        transaction_ref="TXN-HH-1001-UPI",
        gateway_mode="demo",
        payment_details_masked="aarav@okaxis",
        paid_at=datetime.now(timezone.utc) - timedelta(days=2),
    )
    p1.qr_code_path = generate_booking_payment_qr(b1, inv1.total_amount)
    db.session.add(p1)

    r1 = Review(
        booking_id=b1.id,
        customer_id=customer1.id,
        helper_id=helper_profiles[0].id,
        rating=5,
        comment="Rajesh arrived right on time, diagnosed the sink leak in minutes, and left the cabinet spotless.",
        feedback_tags="Punctual,Clean Work,Fair Pricing",
    )
    db.session.add(r1)

    # Active booking 2 (On the Way - great for testing Tracking & Chat immediately!)
    b2 = Booking(
        booking_code="HH-2026-1002",
        customer_id=customer1.id,
        helper_id=helper_profiles[1].id,  # Vikram Patil (Electrician)
        service_category_id=cat_map["electrical"].id,
        problem_description="Living room MCB trips whenever AC and geyser run simultaneously.",
        scheduled_date=today_str,
        scheduled_time="16:30",
        service_address=customer1.address,
        customer_lat=customer1.latitude,
        customer_lng=customer1.longitude,
        helper_current_lat=19.0765,
        helper_current_lng=72.8482,
        status="On the Way",
        estimated_amount=400.0,
        tracking_mode="simulated",
    )
    db.session.add(b2)
    db.session.flush()

    p2 = Payment(
        booking_id=b2.id,
        customer_id=customer1.id,
        helper_id=helper_profiles[1].id,
        amount=400.0,
        payment_mode="QR Code",
        payment_status="Unpaid",
        transaction_ref="TXN-HH-1002-INIT",
        gateway_mode="demo",
    )
    p2.qr_code_path = generate_booking_payment_qr(b2, 400.0)
    db.session.add(p2)

    # Pending booking 3 (great for testing Helper Accept/Reject!)
    b3 = Booking(
        booking_code="HH-2026-1003",
        customer_id=customer2.id,
        helper_id=helper_profiles[0].id,
        service_category_id=cat_map["plumbing"].id,
        problem_description="Bathroom shower mixer tap handle is stiff and dripping cold water.",
        scheduled_date=tomorrow_str,
        scheduled_time="11:00",
        service_address=customer2.address,
        customer_lat=customer2.latitude,
        customer_lng=customer2.longitude,
        helper_current_lat=helper_profiles[0].latitude,
        helper_current_lng=helper_profiles[0].longitude,
        status="Pending",
        estimated_amount=450.0,
        tracking_mode="simulated",
    )
    db.session.add(b3)
    db.session.flush()

    # Completed booking 4 awaiting payment (great for testing Payment Flow right away!)
    b4 = Booking(
        booking_code="HH-2026-1004",
        customer_id=customer1.id,
        helper_id=helper_profiles[3].id,  # Imran Khan (AC Repair)
        service_category_id=cat_map["ac-repair"].id,
        problem_description="Master bedroom split AC low cooling and indoor water drip.",
        scheduled_date=today_str,
        scheduled_time="12:00",
        service_address=customer1.address,
        customer_lat=customer1.latitude,
        customer_lng=customer1.longitude,
        helper_current_lat=customer1.latitude,
        helper_current_lng=customer1.longitude,
        status="Completed",
        estimated_amount=550.0,
        tracking_mode="simulated",
    )
    db.session.add(b4)
    db.session.flush()
    inv4 = create_or_update_invoice_for_booking(
        b4, labour_charges=550.0, material_costs=150.0, additional_charges=0.0, discount_amount=50.0,
        notes="Jet coil cleaning and drain pipe flushing completed."
    )
    p4 = Payment(
        booking_id=b4.id,
        customer_id=customer1.id,
        helper_id=helper_profiles[3].id,
        amount=inv4.total_amount,
        payment_mode="UPI",
        payment_status="Unpaid",
        transaction_ref="TXN-HH-1004-INIT",
        gateway_mode="demo",
    )
    p4.qr_code_path = generate_booking_payment_qr(b4, inv4.total_amount)
    db.session.add(p4)

    # Chat messages for b2
    db.session.add_all([
        ChatMessage(
            booking_id=b2.id,
            sender_id=customer1.id,
            receiver_id=helper_profiles[1].user_id,
            message_text="Hi Vikram, please bring a 32A MCB just in case the main breaker needs replacement.",
        ),
        ChatMessage(
            booking_id=b2.id,
            sender_id=helper_profiles[1].user_id,
            receiver_id=customer1.id,
            message_text="Sure Aarav! I have 25A and 32A Havells MCBs in my toolkit. On my way now.",
        ),
    ])

    # Notifications
    db.session.add_all([
        Notification(
            user_id=customer1.id,
            booking_id=b2.id,
            notif_type="helper_on_the_way",
            title="Helper On the Way",
            message="Vikram Patil is on the way for booking (HH-2026-1002). Track live on map.",
            link_url=f"/bookings/{b2.id}/track",
        ),
        Notification(
            user_id=customer1.id,
            booking_id=b4.id,
            notif_type="job_completed",
            title="Job Completed & Invoice Ready",
            message="Your AC Repair booking (HH-2026-1004) is completed. Review invoice and complete payment.",
            link_url=f"/bookings/{b4.id}/pay",
        ),
        Notification(
            user_id=helper_profiles[0].user_id,
            booking_id=b3.id,
            notif_type="booking_confirmed",
            title="New Booking Request",
            message="New Plumbing request (HH-2026-1003) from Priya Kulkarni.",
            link_url="/helper/dashboard",
        ),
    ])

    # Sample complaint for Admin dashboard
    db.session.add(
        Complaint(
            booking_id=b1.id,
            reporter_id=customer1.id,
            subject="Delay in SMS receipt notification",
            description="Service work was excellent, only the email/SMS receipt took an extra minute to appear.",
            status="Open",
        )
    )

    db.session.commit()
    ensure_sample_reviews()
