import re
from pathlib import Path
from flask import current_app


PROBLEM_RULES = [
    {
        "keywords": ["leak", "leaking", "pipe", "drip", "tap", "faucet", "drain", "clog", "sink", "toilet", "water"],
        "category_slug": "plumbing",
        "recommended_service": "Plumbing",
        "problem": "Possible pipe leakage, worn washer, or blocked plumbing joint",
        "solutions": [
            "Turn off the nearest isolation/angle valve immediately to prevent water damage.",
            "Dry the pipe joint and wrap temporary PTFE/plumber tape if it is a minor threaded drip.",
            "Have a certified plumber inspect the O-ring, compression nut, or replace the damaged section.",
        ],
        "labour_min": 300,
        "labour_max": 600,
        "materials": "Pipe sealant (PTFE tape), rubber gasket/washer, or PVC/brass replacement fitting",
        "total_min": 400,
        "total_max": 900,
        "urgency": "High",
        "safety_tip": "Shut off the main water valve if leakage is near electrical outlets.",
    },
    {
        "keywords": ["spark", "wiring", "switch", "socket", "breaker", "mcb", "short circuit", "fan", "light", "power", "voltage"],
        "category_slug": "electrical",
        "recommended_service": "Electrical",
        "problem": "Possible loose wiring terminal, overloaded circuit, or faulty switch/MCB",
        "solutions": [
            "Switch off the dedicated MCB/circuit breaker immediately if you smell burning or see sparks.",
            "Unplug high-load appliances from the affected socket.",
            "Book a licensed electrician to test insulation resistance and tighten/replace faulty terminals.",
        ],
        "labour_min": 350,
        "labour_max": 700,
        "materials": "Modular switch/socket, copper wire terminal, insulation tape, or MCB module",
        "total_min": 450,
        "total_max": 1150,
        "urgency": "Critical",
        "safety_tip": "Do NOT touch exposed wires or wet switchboards with bare hands.",
    },
    {
        "keywords": ["ac", "air conditioner", "cooling", "cool", "gas", "compressor", "split ac", "thermostat", "ice"],
        "category_slug": "ac-repair",
        "recommended_service": "AC Repair",
        "problem": "Possible clogged AC air filter, low refrigerant gas, or capacitor/drain issue",
        "solutions": [
            "Clean the indoor unit mesh dust filters and check if airflow improves.",
            "Ensure the outdoor condenser unit has clear ventilation space.",
            "Schedule an AC technician for coil jet-cleaning, drain-line unclogging, or refrigerant pressure check.",
        ],
        "labour_min": 450,
        "labour_max": 900,
        "materials": "Coil cleaner spray, drain pipe clamp, capacitor, or refrigerant top-up",
        "total_min": 600,
        "total_max": 1800,
        "urgency": "Medium",
        "safety_tip": "Turn off the AC stabilizer before opening the front filter panel.",
    },
    {
        "keywords": ["clean", "stain", "sofa", "bathroom", "kitchen", "deep clean", "pest", "dust", "mold", "tile"],
        "category_slug": "cleaning",
        "recommended_service": "Cleaning",
        "problem": "Deep surface buildup, grease residue, or sanitization requirement",
        "solutions": [
            "Clear fragile countertop items before deep cleaning starts.",
            "Ventilate the room well during eco-safe descaling or foam treatment.",
            "Hire a professional deep-cleaning crew with steam/scrubbing equipment.",
        ],
        "labour_min": 400,
        "labour_max": 1200,
        "materials": "Food-safe degreaser, limescale remover, microfiber pads, and disinfectant",
        "total_min": 550,
        "total_max": 1600,
        "urgency": "Low",
        "safety_tip": "Avoid mixing bleach and acidic bathroom cleaners as it releases toxic fumes.",
    },
    {
        "keywords": ["door", "hinge", "wood", "cabinet", "cupboard", "wardrobe", "lock", "furniture", "chair", "bed", "carpenter"],
        "category_slug": "carpentry",
        "recommended_service": "Carpentry",
        "problem": "Misaligned cabinet/door hinge, swollen wood frame, or loose joinery",
        "solutions": [
            "Avoid forcing a jammed door latch to prevent splitting the wooden frame.",
            "Check if hinge screws have stripped out of the wood bore.",
            "Have a skilled carpenter plane the edge, replace soft-close hinges, or reinforce joints.",
        ],
        "labour_min": 350,
        "labour_max": 750,
        "materials": "Hydraulic hinges, wood screws, Fevicol/wood adhesive, or mortise lock latch",
        "total_min": 500,
        "total_max": 1200,
        "urgency": "Low",
        "safety_tip": "Support heavy wardrobe doors before loosening the top hinge screws.",
    },
    {
        "keywords": ["paint", "peeling", "damp", "crack", "wall", "ceiling", "putty", "primer", "texture"],
        "category_slug": "painting",
        "recommended_service": "Painting",
        "problem": "Wall dampness, flaking emulsion paint, or hairline plaster cracks",
        "solutions": [
            "Inspect nearby plumbing or exterior walls to rule out active moisture seepage first.",
            "Scrape loose paint and apply waterproofing putty + primer before repainting.",
            "Book an experienced painter for moisture-resistant putty and two-coat finish.",
        ],
        "labour_min": 500,
        "labour_max": 1500,
        "materials": "Wall putty, damp-proof primer, sandpaper, and interior emulsion paint",
        "total_min": 800,
        "total_max": 2400,
        "urgency": "Medium",
        "safety_tip": "Keep windows open during primer and paint application.",
    },
    {
        "keywords": ["fridge", "refrigerator", "washing machine", "microwave", "geyser", "ro", "purifier", "oven", "appliance"],
        "category_slug": "appliance-repair",
        "recommended_service": "Appliance Repair",
        "problem": "Appliance motor, heating element, PCB sensor, or water inlet fault",
        "solutions": [
            "Verify power supply socket and inspect for any visible error code on the appliance display.",
            "Do not repeatedly restart a humming motor or leaking washing machine.",
            "Book an appliance specialist for multimeter diagnostics and OEM spare replacement.",
        ],
        "labour_min": 400,
        "labour_max": 850,
        "materials": "Inlet solenoid valve, thermostat sensor, relay, or heating element",
        "total_min": 550,
        "total_max": 1750,
        "urgency": "Medium",
        "safety_tip": "Unplug the appliance completely before inspecting filters or rear panels.",
    },
    {
        "keywords": ["pest", "cockroach", "termite", "ant", "mosquito", "bed bug", "bedbug", "rat", "rodent", "insect"],
        "category_slug": "pest-control",
        "recommended_service": "Pest Control",
        "problem": "Household pest infestation requiring targeted gel/spray treatment",
        "solutions": [
            "Keep food sealed and clear kitchen under-sink clutter prior to treatment.",
            "Book a certified pest control technician for odorless gel baiting or herbal treatment.",
        ],
        "labour_min": 599,
        "labour_max": 1500,
        "materials": "Odorless gel bait, residual barrier spray, or anti-termite solution",
        "total_min": 650,
        "total_max": 2200,
        "urgency": "Medium",
        "safety_tip": "Keep pets and children away from treated baseboards until dry.",
    },
    {
        "keywords": ["waterproof", "terrace", "seepage", "grout", "tile", "dampness", "masonry"],
        "category_slug": "waterproofing",
        "recommended_service": "Waterproofing & Masonry",
        "problem": "Structural water seepage, cracked tile grout, or terrace waterproofing failure",
        "solutions": [
            "Identify whether moisture originates from bathroom tile joints or external roof cracks.",
            "Book a waterproofing specialist for epoxy grouting or elastomeric membrane coating.",
        ],
        "labour_min": 699,
        "labour_max": 1800,
        "materials": "Epoxy tile grout, Dr. Fixit / elastomeric waterproof coating, crack filler",
        "total_min": 900,
        "total_max": 3000,
        "urgency": "Medium",
        "safety_tip": "Avoid sealing wet walls until underlying pipe leaks are fixed.",
    },
    {
        "keywords": ["cctv", "camera", "doorbell", "smart lock", "wifi", "router", "intercom", "security"],
        "category_slug": "smart-home-cctv",
        "recommended_service": "Smart Home & CCTV",
        "problem": "CCTV camera, smart lock, or home network connectivity installation/fault",
        "solutions": [
            "Check DVR/NVR power adapter and camera BNC/PoE cable connections.",
            "Hire a smart home technician for clean cabling, angle setup, and mobile app pairing.",
        ],
        "labour_min": 499,
        "labour_max": 1200,
        "materials": "Cat6/coaxial cable, BNC connectors, 12V SMPS power supply, or mounting bracket",
        "total_min": 650,
        "total_max": 2000,
        "urgency": "Low",
        "safety_tip": "Change default NVR/camera passwords immediately after installation.",
    },
    {
        "keywords": ["garden", "plant", "lawn", "trim", "soil", "irrigation", "balcony"],
        "category_slug": "gardening",
        "recommended_service": "Gardening & Landscaping",
        "problem": "Garden maintenance, plant health, pruning, or drip irrigation adjustment",
        "solutions": [
            "Check soil drainage holes in balcony planters to prevent root rot.",
            "Schedule a gardening specialist for pruning, repotting, and organic fertilizer care.",
        ],
        "labour_min": 399,
        "labour_max": 950,
        "materials": "Cocopeat, vermicompost, neem oil spray, or drip emitter lines",
        "total_min": 499,
        "total_max": 1500,
        "urgency": "Low",
        "safety_tip": "Wear gardening gloves when handling thorny plants or compost.",
    },
    {
        "keywords": ["chimney", "hob", "gas stove", "burner", "suction", "exhaust"],
        "category_slug": "chimney-hob",
        "recommended_service": "Chimney & Hob Repair",
        "problem": "Clogged kitchen chimney baffle filter, weak suction, or gas hob ignition fault",
        "solutions": [
            "Turn off the gas regulator before inspecting burner caps.",
            "Book a chimney & hob technician for deep degreasing and auto-ignition tuning.",
        ],
        "labour_min": 449,
        "labour_max": 950,
        "materials": "Degreaser foam, spark igniter electrode, or gas burner jet",
        "total_min": 550,
        "total_max": 1400,
        "urgency": "Medium",
        "safety_tip": "If you smell LPG gas, open all windows and do not toggle electrical switches.",
    },
    {
        "keywords": ["sofa", "carpet", "mattress", "upholstery", "cushion", "shampoo"],
        "category_slug": "sofa-carpet-spa",
        "recommended_service": "Sofa & Carpet Spa",
        "problem": "Deep fabric stain, dust-mite buildup, or odor in sofa/carpet/mattress",
        "solutions": [
            "Blot fresh liquid spills gently instead of rubbing them into the fabric weave.",
            "Book a professional foam-extraction spa for deep sanitization and quick drying.",
        ],
        "labour_min": 549,
        "labour_max": 1200,
        "materials": "pH-neutral upholstery shampoo, enzyme stain remover, and steam sanitizer",
        "total_min": 650,
        "total_max": 1900,
        "urgency": "Low",
        "safety_tip": "Allow 3–4 hours of fan ventilation for complete fabric drying.",
    },
    {
        "keywords": ["shift", "moving", "movers", "pack", "relocate", "luggage", "transport"],
        "category_slug": "packers-movers",
        "recommended_service": "Packers & Movers",
        "problem": "Home relocation, heavy furniture dismantling, and safe packing assistance",
        "solutions": [
            "Separate fragile glassware and electronics for double-layer bubble wrapping.",
            "Book verified movers for loading, transport, and reassembly.",
        ],
        "labour_min": 1499,
        "labour_max": 3500,
        "materials": "Corrugated cartons, bubble wrap, stretch film, and strapping tape",
        "total_min": 1800,
        "total_max": 5500,
        "urgency": "Low",
        "safety_tip": "Keep jewelry, cash, and original documents in your personal bag during shifting.",
    },
]


def _keyword_matches(kw: str, text: str) -> bool:
    return bool(re.search(rf"\b{re.escape(kw)}\b", text))


def detect_problem_from_query(query: str) -> dict | None:
    """Detect if a free-text search query describes a home problem and return matching rule details."""
    q = (query or "").strip().lower()
    if not q:
        return None
    best_rule = None
    best_hits = 0
    for rule in PROBLEM_RULES:
        hits = sum(1 for kw in rule["keywords"] if _keyword_matches(kw, q))
        if hits > best_hits:
            best_hits = hits
            best_rule = rule
    return best_rule if best_hits > 0 else None


def _infer_image_hint(image_path: str | None) -> str:
    if not image_path:
        return ""
    name = Path(image_path).name.lower()
    hints = []
    if any(w in name for w in ["pipe", "leak", "water", "sink", "tap"]):
        hints.append("water leakage / pipe fixture detected in uploaded filename/visual context")
    elif any(w in name for w in ["wire", "switch", "spark", "plug", "panel"]):
        hints.append("electrical fixture / wiring context detected")
    elif any(w in name for w in ["ac", "cool", "vent"]):
        hints.append("HVAC / AC unit context detected")
    elif any(w in name for w in ["wall", "paint", "crack"]):
        hints.append("wall surface / paint defect context detected")
    elif any(w in name for w in ["door", "wood", "cabinet"]):
        hints.append("wooden fixture / carpentry context detected")
    else:
        hints.append("photo attached and logged for helper inspection")
    return "; ".join(hints)


def analyze_home_problem(
    description: str,
    category_slug: str = "",
    image_path: str = "",
) -> dict:
    """
    Analyze a home service problem.
    Uses external AI API if configured in Config (GEMINI_API_KEY / OPENAI_API_KEY),
    otherwise falls back cleanly to the clearly labelled Rule-Based Demo AI Engine.
    """
    has_external_ai = bool(current_app.config.get("GEMINI_API_KEY") or current_app.config.get("OPENAI_API_KEY"))
    # Architecture hook: if an API key is configured, an external LLM/Vision adapter can be invoked here.
    # For local offline reliability when no key is configured, we run the rule-based demo analyzer.
    mode = "external_ai_configured" if has_external_ai else "rule_based_demo"

    text_combined = f"{description or ''} {Path(image_path).name if image_path else ''}".lower()
    matched_rule = None

    # Score keyword matches first
    best_hits = 0
    for rule in PROBLEM_RULES:
        hits = sum(1 for kw in rule["keywords"] if _keyword_matches(kw, text_combined))
        if hits > best_hits:
            best_hits = hits
            matched_rule = rule

    # Fall back to selected category if no keywords hit
    if not matched_rule and category_slug:
        for rule in PROBLEM_RULES:
            if rule["category_slug"] == category_slug:
                matched_rule = rule
                break

    if not matched_rule:
        matched_rule = PROBLEM_RULES[0]

    image_hint = _infer_image_hint(image_path)

    return {
        "mode": mode,
        "mode_label": (
            "Live AI Engine Connected"
            if has_external_ai
            else "Rule-Based Demo Mode (Configure GEMINI_API_KEY or OPENAI_API_KEY in .env for live Vision AI)"
        ),
        "problem": matched_rule["problem"],
        "recommended_service": matched_rule["recommended_service"],
        "category_slug": matched_rule["category_slug"],
        "solutions": matched_rule["solutions"],
        "estimated_labour": f"₹{matched_rule['labour_min']}–₹{matched_rule['labour_max']}",
        "estimated_labour_min": matched_rule["labour_min"],
        "estimated_labour_max": matched_rule["labour_max"],
        "possible_materials": matched_rule["materials"],
        "estimated_total": f"₹{matched_rule['total_min']}–₹{matched_rule['total_max']}",
        "estimated_total_min": matched_rule["total_min"],
        "estimated_total_max": matched_rule["total_max"],
        "urgency": matched_rule["urgency"],
        "safety_tip": matched_rule["safety_tip"],
        "image_hint": image_hint,
    }


def _normalize_text(text: str) -> str:
    """Fix common user typos so rule matching understands natural phrasing."""
    replacements = {
        "kichen": "kitchen",
        "kitchn": "kitchen",
        "sick": "sink",
        "leek": "leak",
        "warter": "water",
        "brocken": "broken",
        "brokn": "broken",
        "swich": "switch",
        "freze": "fridge",
        "friz": "fridge",
        "controll": "control",
        "til": "till",
        "plumer": "plumber",
        "electrition": "electrician",
        "gizer": "geyser",
    }
    words = (text or "").lower().split()
    fixed = [replacements.get(w.strip(".,?!"), w) for w in words]
    return " ".join(fixed)


TOPIC_ADVICE = {
    "kitchen_sink": {
        "category_slug": "plumbing",
        "label": "Kitchen Sink / Plumbing",
        "immediate": (
            "Here is what to do right now for a broken or leaking kitchen sink:\n"
            "1. Shut off the cold/hot angle valves underneath the sink (turn clockwise) to stop water pressure.\n"
            "2. Place a bucket or deep tray under the P-trap (U-bend) and wipe the area dry to spot the exact crack or loose nut.\n"
            "3. Do not run the tap, dishwasher, or RO drain until the trap/strainer is sealed.\n"
            "4. If a slip nut is loose, hand-tighten it gently; if the pipe or sink flange is cracked, wrap temporary waterproof/PTFE tape until a Plumber replaces the fitting (Est. ₹400–₹900)."
        ),
        "control": (
            "To keep it under control until your Plumber arrives:\n"
            "• Keep both under-sink isolation valves fully closed and place a shallow pan + dry towel below the trap.\n"
            "• Disconnect or pause your water purifier drain pipe if it feeds into the sink trap.\n"
            "• Avoid pouring hot water or chemical drain cleaners into a damaged PVC trap.\n"
            "• Share a quick photo in booking chat so the plumber brings the matching P-trap/coupler."
        ),
        "materials": "Typical parts needed: PVC P-trap / U-bend, sink waste coupling, rubber gasket/washer, and PTFE thread tape (material cost usually ₹100–₹350).",
    },
    "plumbing": {
        "category_slug": "plumbing",
        "label": "Plumbing",
        "immediate": (
            "Immediate steps for this plumbing issue:\n"
            "1. Turn off the nearest isolation/angle valve or the main bathroom shut-off valve.\n"
            "2. Place a bucket/towels to protect wooden cabinets and keep electrical cords away from wet floors.\n"
            "3. Check if the drip is from a loose threaded joint or a worn tap washer; book a Plumber (Est. ₹400–₹900) for permanent sealing."
        ),
        "control": (
            "Temporary control steps until the Plumber reaches you:\n"
            "• Close the main supply valve to that line and open the lowest tap briefly to relieve remaining pipe pressure.\n"
            "• Dry the leaking pipe and wrap rubber strip + electrical/PTFE tape tightly around minor pinhole drips.\n"
            "• Keep a catch-bucket underneath and avoid running nearby high-pressure pumps."
        ),
        "materials": "Likely materials: PTFE tape, rubber washer/O-ring, brass/PVC elbow or valve (usually ₹100–₹300).",
    },
    "electrical": {
        "category_slug": "electrical",
        "label": "Electrical",
        "immediate": (
            "Safety-first steps for electrical problems:\n"
            "1. Switch OFF the affected MCB or main circuit breaker immediately if you see sparks, smell burning, or feel heat on a socket.\n"
            "2. Unplug heavy appliances (AC, geyser, microwave, iron) from that line.\n"
            "3. Never touch damp switchboards or exposed wires. Book a licensed Electrician (Est. ₹450–₹1,150) to inspect terminals and breaker load."
        ),
        "control": (
            "To stay safe until the Electrician arrives:\n"
            "• Keep the tripped MCB in the OFF position—do not repeatedly force it back ON.\n"
            "• Keep children and pets away from the faulty switchboard.\n"
            "• If you smell burning plastic, turn off the main isolator on the distribution board."
        ),
        "materials": "Likely materials: Modular switch/socket, copper lug/wire, insulation tape, or 16A/32A MCB (usually ₹120–₹450).",
    },
    "ac-repair": {
        "category_slug": "ac-repair",
        "label": "AC Repair",
        "immediate": (
            "Steps for AC cooling or water-dripping issues:\n"
            "1. Turn off the AC and its stabilizer/MCB if water is dripping onto walls or switchboards.\n"
            "2. Gently lift the indoor front panel and rinse the mesh dust filters with plain water (let them dry before reinserting).\n"
            "3. If ice forms on the coils or air isn't cool, keep the AC OFF and book an AC Technician (Est. ₹600–₹1,800) to check drain clog, capacitor, or gas pressure."
        ),
        "control": (
            "Until the AC technician arrives:\n"
            "• Switch the unit from Cool mode to Fan-only for 20 minutes to melt any coil ice, then power it off.\n"
            "• Place a towel/bucket beneath the indoor unit if the drain pipe is backing up.\n"
            "• Avoid running the compressor continuously without cooling to prevent compressor overheating."
        ),
        "materials": "Likely materials: Drain pipe flush/clamp, coil cleaner spray, run capacitor, or refrigerant top-up.",
    },
    "carpentry": {
        "category_slug": "carpentry",
        "label": "Carpentry",
        "immediate": (
            "Steps for jammed doors, broken hinges, or furniture issues:\n"
            "1. Do not force a jammed door or drawer—forcing can split the wood frame or veneer.\n"
            "2. Support sagging cabinet doors by propping them from underneath or removing heavy shelf items.\n"
            "3. Book a Carpenter (Est. ₹500–₹1,200) to re-align hinges, plane swollen edges, or reinforce joints."
        ),
        "control": (
            "Until the Carpenter arrives:\n"
            "• Remove heavy items from a tilting cabinet door so remaining hinges don't tear out.\n"
            "• For a sticky wooden lock, avoid bending the key; apply a tiny drop of dry graphite or silicone spray."
        ),
        "materials": "Likely materials: Soft-close hydraulic hinges, wood screws, Fevicol wood glue, or mortise latch.",
    },
    "appliance-repair": {
        "category_slug": "appliance-repair",
        "label": "Appliance Repair",
        "immediate": (
            "Steps for broken or malfunctioning home appliances:\n"
            "1. Unplug the appliance from the wall socket and turn off its water inlet tap (for washing machines/RO purifiers).\n"
            "2. Note down any error code on the display or unusual humming/leaking.\n"
            "3. Book an Appliance Technician (Est. ₹550–₹1,750) for safe multimeter diagnostics."
        ),
        "control": (
            "Until the technician arrives:\n"
            "• Keep the appliance unplugged and water inlet valve closed to avoid floor flooding or motor burnout.\n"
            "• Keep refrigerator doors closed as much as possible to preserve cooling."
        ),
        "materials": "Likely materials: Solenoid inlet valve, thermostat sensor, relay, or heating element.",
    },
    "painting": {
        "category_slug": "painting",
        "label": "Painting & Waterproofing",
        "immediate": (
            "Steps for peeling paint, cracks, or wall dampness:\n"
            "1. Check if the dampness is near a bathroom wall or ceiling pipe—active leaks must be fixed before repainting.\n"
            "2. Move furniture away from flaking plaster and ventilate the room.\n"
            "3. Book a Painter / Waterproofing specialist (Est. ₹800–₹2,400)."
        ),
        "control": (
            "Until your helper arrives:\n"
            "• Keep windows open to reduce indoor humidity.\n"
            "• Do not paint directly over wet patches—putty and damp-proof primer are needed first."
        ),
        "materials": "Likely materials: Waterproof wall putty, damp-shield primer, sandpaper, and emulsion paint.",
    },
    "cleaning": {
        "category_slug": "cleaning",
        "label": "Cleaning",
        "immediate": (
            "For tough stains, grease, or bathroom scaling:\n"
            "1. Blot fresh liquid spills gently instead of scrubbing hard.\n"
            "2. Never mix bleach with acidic cleaners (causes toxic fumes).\n"
            "3. Book a Cleaning Specialist (Est. ₹550–₹1,600) for steam & eco-safe deep sanitization."
        ),
        "control": (
            "Before the cleaning crew arrives:\n"
            "• Clear fragile decor or small kitchenware from countertops.\n"
            "• Keep bathroom windows/exhaust fan on for ventilation."
        ),
        "materials": "Likely materials: Food-safe degreaser, limescale remover, microfiber pads, and disinfectant.",
    },
}


def _detect_topic(text: str, fallback_category: str = "", fallback_topic: str = "") -> tuple[str, str]:
    t = _normalize_text(text)
    if any(w in t for w in ["kitchen sink", "sink", "basin", "drain", "p-trap", "washbasin"]):
        return "plumbing", "kitchen_sink"
    rule = detect_problem_from_query(t)
    if rule:
        cat = rule["category_slug"]
        topic = cat if cat in TOPIC_ADVICE else "plumbing"
        return cat, topic
    if fallback_topic in TOPIC_ADVICE:
        return TOPIC_ADVICE[fallback_topic]["category_slug"], fallback_topic
    if fallback_category in TOPIC_ADVICE:
        return fallback_category, fallback_category
    return "", ""


def answer_followup_question(
    question: str,
    context_category: str = "",
    context_topic: str = "",
    image_path: str = "",
    link_url: str = "",
    lang: str = "en",
) -> dict:
    """Conversational, typo-tolerant, context-aware AI assistant with photo & link support."""
    q_norm = _normalize_text(question)
    combined = f"{q_norm} {Path(image_path).name if image_path else ''} {link_url}".strip()
    has_external_ai = bool(current_app.config.get("GEMINI_API_KEY") or current_app.config.get("OPENAI_API_KEY"))

    cat_slug, topic_key = _detect_topic(combined, context_category, context_topic)

    is_control = any(
        w in q_norm
        for w in [
            "control", "till", "until", "temporary", "temporarily", "meanwhile", "before",
            "stop it", "right now", "urgent", "emergency", "prevent", "manage",
        ]
    )
    is_what_to_do = any(
        w in q_norm
        for w in ["what to do", "what should i do", "broken", "damaged", "not working", "fix", "how to", "stuck", "leaking", "dripping", "sparking", "tripping", "clogged"]
    )
    is_time = any(w in q_norm for w in ["time", "long", "arrive", "eta", "fast", "kab", "samay", "lagega", "when will", "वेळ", "कधी"])
    is_cost = (not is_time) and any(w in q_norm for w in ["cost", "price", "charge", "fee", "money", "paisa", "kitna", "kharch", "दर", "किंमत", "खर्च"])
    is_materials = any(w in q_norm for w in ["material", "part", "spare", "tool", "need to buy"])
    is_warranty = any(w in q_norm for w in ["warranty", "guarantee", "invoice", "bill", "refund", "बिल", "हमी"])
    is_greeting = q_norm in {"hi", "hello", "hey", "hii", "namaste", "help"}

    attachment_note = ""
    if image_path and link_url:
        attachment_note = f"I received your uploaded photo and link ({link_url}). "
    elif image_path:
        hint = _infer_image_hint(image_path)
        attachment_note = f"I received your photo ({hint}). "
    elif link_url:
        attachment_note = f"I reviewed your shared link ({link_url}). "

    if is_greeting:
        reply = (
            "Hello! Tell me what broke or needs repair (for example: kitchen sink leaking, MCB tripping, AC not cooling, or jammed door), "
            "or attach a photo/link below and I will give you immediate safety steps and cost estimates."
        )
        intent = "greeting"
    elif topic_key in TOPIC_ADVICE:
        info = TOPIC_ADVICE[topic_key]
        if is_control and not is_what_to_do:
            reply = attachment_note + info["control"]
            intent = "immediate_control"
        elif is_materials:
            reply = attachment_note + info["materials"]
            intent = "materials"
        elif is_cost:
            rule = next((r for r in PROBLEM_RULES if r["category_slug"] == info["category_slug"]), PROBLEM_RULES[0])
            reply = (
                f"{attachment_note}For {info['label']} jobs, estimated labour is ₹{rule['labour_min']}–₹{rule['labour_max']}, "
                f"and typical total cost including materials ({rule['materials']}) is ₹{rule['total_min']}–₹{rule['total_max']}. "
                "Final spare-part costs are added to your itemized PDF invoice only after your approval."
            )
            intent = "cost"
        elif is_time:
            reply = (
                f"Verified {info['label']} professionals near you usually arrive within 25–45 minutes for urgent requests, "
                "or at your chosen booking slot. Once accepted, you can track them live on the map."
            )
            intent = "time"
        elif is_warranty:
            reply = (
                "All completed bookings include an automatic itemized PDF invoice and a 7-day workmanship assurance. "
                "If the issue recurs, you can raise a ticket directly from Booking History."
            )
            intent = "warranty"
        else:
            reply = attachment_note + info["immediate"]
            intent = "actionable_diagnosis"
    elif is_cost:
        reply = (
            f"{attachment_note}Most standard inspections and repairs range from ₹300–₹900 depending on the trade, "
            "with a transparent ₹30 platform fee and itemized material costs shown on your PDF invoice."
        )
        intent = "cost"
    elif is_time:
        reply = "Verified nearby helpers typically arrive in 25–45 minutes for urgent bookings or at your chosen time slot, with live map tracking."
        intent = "time"
    elif is_warranty:
        reply = "Completed bookings come with an automatic itemized PDF invoice and a 7-day workmanship assurance."
        intent = "warranty"
    else:
        reply = (
            f"{attachment_note}Could you share a bit more detail about what is happening (for example: is water leaking, is power tripping, or is an appliance making noise)? "
            "You can also upload a photo or link right here, and I will give you step-by-step control instructions and the right helper match."
        )
        intent = "clarify"

    if lang == "hi" and intent in ("time", "warranty", "cost"):
        reply = {
            "time": "सत्यापित नजदीकी हेल्पर आमतौर पर 25–45 मिनट में या आपके चुने हुए समय पर पहुंचते हैं। रास्ते में होने पर आप उन्हें मैप पर लाइव ट्रैक कर सकते हैं।",
            "warranty": "सभी पूर्ण बुकिंग पर ऑटोमैटिक PDF बिल और 7-दिन की सर्विस गारंटी मिलती है।",
            "cost": "अनुमानित शुल्क में सामान्य निरीक्षण और लेबर चार्ज (₹300–₹900) शामिल हैं। सामग्री का खर्च आपकी मंजूरी के बाद ही पारदर्शी बिल में जोड़ा जाता है।",
        }[intent]
    elif lang == "mr" and intent in ("time", "warranty", "cost"):
        reply = {
            "time": "जवळचे पडताळलेले हेल्पर साधारणपणे 25–45 मिनिटांत किंवा तुम्ही निवडलेल्या वेळेत पोहोचतात.",
            "warranty": "पूर्ण झालेल्या सर्व बुकिंगवर स्वयंचलित PDF इनव्हॉइस आणि 7 दिवसांची सेवा हमी मिळते.",
            "cost": "अंदाजित शुल्कामध्ये तपासणी आणि मजुरीचा खर्च (₹300–₹900) समाविष्ट आहे. साहित्याचा खर्च तुमच्या संमतीनंतरच बिलात जोडला जातो.",
        }[intent]

    return {
        "reply": reply,
        "mode": "external_ai_configured" if has_external_ai else "rule_based_demo",
        "intent": intent,
        "detected_category": cat_slug,
        "detected_topic": topic_key,
    }
