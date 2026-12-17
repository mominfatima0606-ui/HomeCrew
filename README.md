# HelperHub – AI-Powered Home Service Booking Website

HelperHub is a full-stack home services marketplace built exclusively with **HTML5, CSS3, JavaScript, Python, Flask, SQLite, and SQLAlchemy ORM**. It connects homeowners with verified local professionals across Plumbing, Electrical, Cleaning, Carpentry, AC Repair, Painting, and Appliance Repair.

## Key Features

- **Role-Based Authentication & OTP Verification**: Separate registration workflows for Customers and Helpers (with profile photo, Government ID & certificate uploads), password hashing (`Werkzeug`), CSRF protection (`Flask-WTF`), and OTP email verification.
- **Customer Dashboard**: Search services, browse categories, AI-recommended & nearby available helpers, active/past bookings, payment history, notifications, profile settings, and support tickets.
- **Helper Dashboard**: Online/offline availability toggle, incoming booking accept/reject, job status lifecycle (`Accepted` → `On the Way` → `Arriving` → `In Progress` → `Completed`), customer details, earnings, reviews, working hours, service charges, document uploads, and unique Helper QR code.
- **AI Problem Detection & Multilingual Chatbot**: Upload a photo or describe a home issue to get diagnosis, solutions, estimated labour & material costs, and top matched professionals, plus a follow-up chatbot supporting English, Hindi, and Marathi.
- **AI-Powered Helper Matching**: Weighted scoring across service category, Haversine distance, online availability & working hours, ratings, experience, price competitiveness, completion rate, and verification status.
- **In-App Instant Chat**: Booking-specific customer–helper chat with image sharing, timestamps, and live Server-Sent Events (SSE) updates.
- **Live Tracking & Route Optimization**: Interactive **Leaflet.js + OpenStreetMap** map showing customer location, helper location, shortest practical route vs. alternate route, ETA, distance remaining, and simulated/device GPS updates.
- **Payments, QR Codes & Automatic PDF Invoices**: Supports UPI, QR Code, Credit/Debit Card, Cash, and Net Banking. Generates unique Helper QR codes and booking payment QR codes (`qrcode`), automatic itemized invoices & downloadable PDFs (`fpdf2`), plus print-ready receipts.
- **Ratings & Reviews**: 1–5 star ratings, written reviews, feedback tags, and completion photo uploads restricted strictly to completed bookings.
- **Multilingual UI & Push Notifications**: Navbar switcher for **English**, **Hindi (हिन्दी)**, and **Marathi (मराठी)**, plus real-time SSE + browser Notification API alerts.
- **Admin Dashboard**: Platform KPIs, helper document verification queue, user suspension/activation, service category management, complaint resolution, transaction verification, and review moderation.

## Demo vs. External Integration Notes

HelperHub runs completely locally out-of-the-box using clearly labeled demo subsystems when external keys are omitted in `.env`:
- **AI Problem Detection**: Uses the built-in Rule-Based Demo Analyzer unless `GEMINI_API_KEY` or `OPENAI_API_KEY` is configured in `.env`.
- **Payments & QR Codes**: Generating or scanning a QR code displays payment details only and **never** counts as proof of payment. Without `RAZORPAY_KEY_ID`/`RAZORPAY_KEY_SECRET` configured in `.env`, online payments enter `Pending Gateway Verification` (test verification is available in the Admin Dashboard, and Cash payments are confirmed by the Helper).
- **OTP Email Delivery**: Displays the 6-digit OTP in a demo verification banner when `SMTP_HOST` is not set in `.env`.
- **Map Tracking**: Uses simulated periodic coordinate updates clearly badged as `Simulated Demo Tracking` unless the Helper shares real device GPS via `navigator.geolocation`.

## Project Structure

```text
HelperHub/
├── app.py                  # Flask application factory & blueprint registration
├── config.py               # App & optional external API configuration
├── models.py               # SQLAlchemy ORM models & relationships
├── seed.py                 # Sample data seeder (categories, users, helpers, bookings)
├── utils.py                # Auth decorators, upload sanitization, access guards
├── requirements.txt        # Python dependencies
├── routes/                 # Modular Flask blueprints (auth, main, customer, helper, booking, ai, chat, tracking, payment, admin, api)
├── services/               # AI, matching, QR generation, PDF invoicing, tracking, notifications
├── templates/              # Semantic HTML5 Jinja2 templates
├── static/                 # CSS3 stylesheets, modular JS, i18n dictionary, SVG assets
├── uploads/                # Uploaded profiles, docs, problem photos, chat images, reviews, QRs
├── invoices/               # Generated PDF invoices
├── database/               # SQLite database (helperhub.db)
└── tests/                  # Pytest integration suite
```

## Setup & Running Locally

1. **Create and activate a virtual environment**:
   ```bash
   cd /Users/fatima/.gemini/antigravity/scratch/HelperHub
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Run the Flask server**:
   ```bash
   python app.py
   ```
   Open **http://127.0.0.1:5050** in your browser. The SQLite database (`database/helperhub.db`) and sample data are created automatically on first run.

4. **Run automated tests**:
   ```bash
   pytest -v
   ```

## Demo Login Accounts

- **Customer**: `customer@helperhub.demo` / `Customer@123`
- **Helper (Plumber)**: `rajesh.plumber@helperhub.demo` / `Helper@123`
- **Helper (Electrician)**: `vikram.electric@helperhub.demo` / `Helper@123`
- **Admin**: `admin@helperhub.demo` / `Admin@123`
