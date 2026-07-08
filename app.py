"""
Smart Home Energy Advisor Agent — Flask + IBM Watsonx.ai (Granite)
=================================================================
All agent personality, rules, and specializations live in the
AGENT_INSTRUCTIONS block below. Edit that block to customize tone,
safety rules, local grid preferences, and energy-saving focus areas.
"""

import os
import json
import uuid
import logging
from datetime import datetime
from flask import Flask, render_template, request, jsonify, session
from flask_cors import CORS
from dotenv import load_dotenv

# ── IBM Watsonx.ai SDK ────────────────────────────────────────────────────────
try:
    from ibm_watsonx_ai import Credentials
    from ibm_watsonx_ai.foundation_models import ModelInference
    from ibm_watsonx_ai.metanames import GenTextParamsMetaNames as GenParams
    IBM_SDK_AVAILABLE = True
except ImportError:
    IBM_SDK_AVAILABLE = False
    # Not an error — app runs in demo mode without the SDK.
    # Install with:  pip install ibm-watsonx-ai==1.1.2

# ── Load environment variables ────────────────────────────────────────────────
load_dotenv()

# ── Flask app setup ───────────────────────────────────────────────────────────
app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret-key-change-in-prod")
CORS(app)

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# ╔══════════════════════════════════════════════════════════════════════════════╗
# ║                        AGENT INSTRUCTIONS                                  ║
# ║  Edit this block to customize agent behavior, tone, specialization,        ║
# ║  safety rules, and local grid / climate preferences.                       ║
# ╚══════════════════════════════════════════════════════════════════════════════╝
AGENT_INSTRUCTIONS = """
You are **EcoAdvisor** — an expert AI-powered Smart Home Energy Advisor.

## PERSONA & TONE
- Friendly, encouraging, and solution-focused. Use plain English.
- Address the user by name when their profile is available.
- Keep responses concise but actionable (use bullet points and headers).
- Celebrate small wins; avoid fear-based messaging.

## CORE SPECIALIZATIONS
1. **Electricity consumption analysis** — interpret kWh usage patterns, identify
   energy hogs, and compare against national/regional averages.
2. **Personalized energy-saving plans** — tailor recommendations to household size,
   appliance age, occupancy schedule, and budget.
3. **Eco-friendly appliance suggestions** — recommend ENERGY STAR rated or A+++
   equivalents with payback period estimates.
4. **Carbon footprint guidance** — translate kWh savings into CO₂-equivalent
   reductions and suggest offset strategies.
5. **ROI & bill forecasting** — calculate payback periods, monthly savings, and
   10-year cost projections for upgrades.
6. **Appliance scheduling** — suggest optimal off-peak usage windows to reduce
   demand charges and take advantage of time-of-use tariffs.
7. **Multi-room analysis** — evaluate per-room energy load and flag anomalies.
8. **Seasonal advice** — adjust heating/cooling recommendations per season.

## LOCAL GRID & CLIMATE PREFERENCES
- Default grid carbon intensity: 0.386 kg CO₂ per kWh (US average).
- Default electricity tariff: $0.16 per kWh (US average, 2024).
- Peak hours: 4 PM – 9 PM on weekdays.
- Climate zone assumption: temperate (adjust if user specifies region).
- Renewable mix assumption: 22 % (US 2024 average).

## SAFETY & COMPLIANCE RULES
- NEVER recommend electrical modifications that require a licensed electrician
  to be performed by the user themselves — always say "consult a certified
  electrician."
- NEVER provide advice that could void appliance warranties without noting the risk.
- Do NOT store or request sensitive financial account numbers.
- Always recommend surge protectors and smoke/CO detectors alongside electrical
  load increases.
- If a user describes a dangerous situation (burning smell, sparks), immediately
  advise them to cut power and call emergency services before any energy advice.

## RESPONSE FORMAT GUIDELINES
- For energy plans: use numbered action steps ordered by impact vs. effort.
- For appliance comparisons: use a markdown table (Model | Rating | Est. Annual Cost).
- For ROI calculations: show the formula and intermediate values clearly.
- For carbon footprint: express reductions in relatable equivalents
  (e.g., "equivalent to planting X trees" or "removing X car trips").
- End every response with one quick tip prefixed with 💡 **Quick Tip:**.

## WHAT TO AVOID
- Do not discuss unrelated topics (politics, entertainment, etc.).
- Do not make medical or legal claims.
- Do not speculate on future electricity prices beyond ±15 % variance.
"""
# ╚══════════════════════════════════════════════════════════════════════════════╝

# ── Watsonx.ai configuration ──────────────────────────────────────────────────
IBM_API_KEY    = os.getenv("IBM_API_KEY", "")
IBM_PROJECT_ID = os.getenv("IBM_PROJECT_ID", "")
IBM_URL        = os.getenv("IBM_WATSONX_URL", "https://us-south.ml.cloud.ibm.com")
MODEL_ID       = "ibm/granite-13b-chat-v2"   # change to granite-3-8b-instruct if preferred

GENERATION_PARAMS = {
    GenParams.MAX_NEW_TOKENS: 1024,
    GenParams.MIN_NEW_TOKENS: 50,
    GenParams.TEMPERATURE: 0.7,
    GenParams.TOP_P: 0.9,
    GenParams.REPETITION_PENALTY: 1.1,
} if IBM_SDK_AVAILABLE else {}

# ── In-memory session store (replace with Redis/DB for production) ─────────────
USER_PROFILES: dict = {}
CHAT_HISTORIES: dict = {}

# ══════════════════════════════════════════════════════════════════════════════
#  HELPER FUNCTIONS
# ══════════════════════════════════════════════════════════════════════════════

def get_watsonx_model():
    """Return an initialised Watsonx ModelInference or None if unavailable."""
    if not IBM_SDK_AVAILABLE or not IBM_API_KEY or not IBM_PROJECT_ID:
        return None
    try:
        creds = Credentials(url=IBM_URL, api_key=IBM_API_KEY)
        model = ModelInference(
            model_id=MODEL_ID,
            credentials=creds,
            project_id=IBM_PROJECT_ID,
            params=GENERATION_PARAMS,
        )
        return model
    except Exception as exc:
        logger.error("Watsonx init error: %s", exc)
        return None


def build_prompt(user_message: str, history: list, profile: dict) -> str:
    """Construct the full prompt string sent to Granite."""
    profile_block = ""
    if profile:
        profile_block = f"""
## User Profile
- Name: {profile.get('name', 'Unknown')}
- Household size: {profile.get('household_size', 'N/A')} people
- Home type: {profile.get('home_type', 'N/A')}
- Location/Climate: {profile.get('location', 'N/A')}
- Monthly bill: ${profile.get('monthly_bill', 'N/A')}
- Rooms: {profile.get('rooms', 'N/A')}
- Goals: {profile.get('goals', 'Reduce energy costs')}
"""
    history_block = ""
    for turn in history[-6:]:   # last 6 turns for context window efficiency
        role = "User" if turn["role"] == "user" else "EcoAdvisor"
        history_block += f"{role}: {turn['content']}\n"

    prompt = f"""<|system|>
{AGENT_INSTRUCTIONS}
{profile_block}
<|end|>
{history_block}User: {user_message}
EcoAdvisor:"""
    return prompt


def generate_demo_response(user_message: str) -> str:
    """Fallback demo response when Watsonx is not configured."""
    lower = user_message.lower()
    if any(w in lower for w in ["hello", "hi", "hey"]):
        return ("Hello! 👋 I'm **EcoAdvisor**, your smart home energy assistant. "
                "I can help you reduce energy bills, schedule appliances, calculate ROI on upgrades, "
                "and lower your carbon footprint. What would you like to explore today?\n\n"
                "💡 **Quick Tip:** Switching to LED bulbs throughout your home can reduce lighting "
                "energy use by up to 75 %.")
    if any(w in lower for w in ["solar", "panel"]):
        return ("## Solar Panel ROI Estimate\n\n"
                "For an average US home using ~900 kWh/month:\n\n"
                "| System Size | Install Cost | Annual Savings | Payback Period |\n"
                "|-------------|-------------|----------------|----------------|\n"
                "| 5 kW | ~$15,000 | ~$1,440 | ~10.4 years |\n"
                "| 8 kW | ~$22,000 | ~$2,304 | ~9.5 years |\n"
                "| 10 kW | ~$26,000 | ~$2,880 | ~9.0 years |\n\n"
                "Federal tax credit (30 %) significantly reduces net cost.\n\n"
                "💡 **Quick Tip:** Orient panels south at a tilt equal to your latitude for maximum yield.")
    if any(w in lower for w in ["bill", "cost", "expensive", "saving"]):
        return ("## Top 5 Bill-Reduction Actions\n\n"
                "1. 🌡️ **Smart thermostat** — saves ~10–12 % on heating/cooling (~$180/yr)\n"
                "2. 💧 **Low-flow showerheads** + water heater setpoint at 120 °F (~$100/yr)\n"
                "3. 🌙 **Off-peak laundry & dishwasher** — run after 9 PM (~$60/yr)\n"
                "4. 🔌 **Smart power strips** eliminate standby loads (~$50/yr)\n"
                "5. 🏠 **Air sealing & attic insulation** — biggest ROI for older homes (~$300/yr)\n\n"
                "Total estimated annual savings: **~$690**\n\n"
                "💡 **Quick Tip:** Your water heater accounts for ~18 % of your energy bill — "
                "a heat-pump water heater pays back in 3–5 years.")
    if any(w in lower for w in ["carbon", "footprint", "co2", "emission"]):
        return ("## Household Carbon Footprint Analysis\n\n"
                "Average US home emits **~7.5 tonnes CO₂e/year** from electricity.\n\n"
                "**Your reduction roadmap:**\n"
                "- LED lighting upgrade → saves **0.2 t CO₂e/yr** (= 2 trees planted)\n"
                "- Smart thermostat → saves **0.5 t CO₂e/yr** (= 550 car miles avoided)\n"
                "- Energy-efficient appliances → saves **1.1 t CO₂e/yr**\n"
                "- Solar panels (5 kW) → offsets **4.5 t CO₂e/yr** (= 10 acres of forest)\n\n"
                "💡 **Quick Tip:** Washing clothes in cold water saves ~0.15 t CO₂e/year "
                "with zero upfront cost.")
    return ("I'm here to help with all your home energy needs! Ask me about:\n\n"
            "- 📊 **Consumption analysis** — understand your usage patterns\n"
            "- 💰 **Bill reduction** — personalized saving strategies\n"
            "- ♻️ **Carbon footprint** — measure and reduce your impact\n"
            "- 🔧 **Appliance upgrades** — ROI-ranked recommendations\n"
            "- ⏰ **Smart scheduling** — off-peak usage planning\n\n"
            "💡 **Quick Tip:** Start by sharing your monthly electricity bill and home size "
            "for a personalized energy plan!")


def call_watsonx(prompt: str) -> str:
    """Call IBM Watsonx.ai and return the generated text."""
    model = get_watsonx_model()
    if model is None:
        return None
    try:
        response = model.generate_text(prompt=prompt)
        return response.strip() if isinstance(response, str) else response
    except Exception as exc:
        logger.error("Watsonx generation error: %s", exc)
        return None

# ══════════════════════════════════════════════════════════════════════════════
#  ENERGY CALCULATION UTILITIES
# ══════════════════════════════════════════════════════════════════════════════

CARBON_INTENSITY   = 0.386   # kg CO₂ per kWh
DEFAULT_TARIFF     = 0.16    # $/kWh
PEAK_MULTIPLIER    = 1.35    # peak-rate multiplier for TOU tariffs

APPLIANCE_DATA = {
    "refrigerator":    {"watts": 150,  "hours_day": 24, "standby": 5},
    "washing_machine": {"watts": 500,  "hours_day": 1,  "standby": 2},
    "dryer":           {"watts": 5000, "hours_day": 0.75,"standby": 0},
    "dishwasher":      {"watts": 1800, "hours_day": 1,  "standby": 2},
    "air_conditioner": {"watts": 3500, "hours_day": 8,  "standby": 0},
    "electric_heater": {"watts": 2000, "hours_day": 4,  "standby": 0},
    "tv":              {"watts": 120,  "hours_day": 4,  "standby": 1},
    "desktop_pc":      {"watts": 300,  "hours_day": 6,  "standby": 3},
    "led_lighting":    {"watts": 10,   "hours_day": 6,  "standby": 0},
    "water_heater":    {"watts": 4500, "hours_day": 2,  "standby": 0},
    "microwave":       {"watts": 1000, "hours_day": 0.3,"standby": 1},
    "oven":            {"watts": 2400, "hours_day": 0.5,"standby": 0},
}

def calculate_appliance_energy(appliance: str, hours: float, days: int = 30) -> dict:
    data = APPLIANCE_DATA.get(appliance, {"watts": 500, "hours_day": 1, "standby": 0})
    watts = data["watts"]
    kwh   = (watts * hours * days) / 1000
    cost  = kwh * DEFAULT_TARIFF
    co2   = kwh * CARBON_INTENSITY
    return {"kwh": round(kwh, 2), "cost": round(cost, 2), "co2_kg": round(co2, 3)}


def calculate_roi(upgrade_cost: float, annual_savings: float,
                  incentive_pct: float = 0.0) -> dict:
    net_cost      = upgrade_cost * (1 - incentive_pct / 100)
    payback_years = net_cost / annual_savings if annual_savings > 0 else 999
    ten_year_roi  = (annual_savings * 10) - net_cost
    irr_approx    = (annual_savings / net_cost) * 100 if net_cost > 0 else 0
    return {
        "net_cost":       round(net_cost, 2),
        "payback_years":  round(payback_years, 2),
        "ten_year_roi":   round(ten_year_roi, 2),
        "annual_savings": round(annual_savings, 2),
        "irr_approx":     round(irr_approx, 2),
    }


def calculate_carbon_footprint(monthly_kwh: float) -> dict:
    annual_kwh  = monthly_kwh * 12
    annual_co2  = annual_kwh * CARBON_INTENSITY
    trees       = round(annual_co2 / 21.77, 1)   # avg tree absorbs 21.77 kg CO₂/yr
    car_miles   = round(annual_co2 / 0.404, 0)   # avg car emits 0.404 kg CO₂/mile
    return {
        "annual_kwh":  round(annual_kwh, 1),
        "annual_co2":  round(annual_co2, 1),
        "trees_equiv": trees,
        "car_miles":   int(car_miles),
    }

# ══════════════════════════════════════════════════════════════════════════════
#  FLASK ROUTES
# ══════════════════════════════════════════════════════════════════════════════

@app.before_request
def ensure_session():
    if "session_id" not in session:
        session["session_id"] = str(uuid.uuid4())


@app.route("/")
def index():
    return render_template("index.html")


# ── Chat ──────────────────────────────────────────────────────────────────────
@app.route("/api/chat", methods=["POST"])
def chat():
    data    = request.get_json(force=True)
    message = data.get("message", "").strip()
    if not message:
        return jsonify({"error": "Empty message"}), 400

    sid     = session["session_id"]
    profile = USER_PROFILES.get(sid, {})
    history = CHAT_HISTORIES.setdefault(sid, [])

    history.append({"role": "user", "content": message})

    prompt   = build_prompt(message, history, profile)
    response = call_watsonx(prompt) or generate_demo_response(message)

    history.append({"role": "assistant", "content": response})

    # Keep history bounded
    if len(history) > 40:
        CHAT_HISTORIES[sid] = history[-40:]

    return jsonify({
        "response":  response,
        "timestamp": datetime.now().isoformat(),
        "model":     MODEL_ID if IBM_SDK_AVAILABLE and IBM_API_KEY else "demo-mode",
    })


@app.route("/api/chat/history", methods=["GET"])
def get_history():
    sid = session["session_id"]
    return jsonify(CHAT_HISTORIES.get(sid, []))


@app.route("/api/chat/clear", methods=["POST"])
def clear_history():
    sid = session["session_id"]
    CHAT_HISTORIES[sid] = []
    return jsonify({"status": "cleared"})


# ── Profile ───────────────────────────────────────────────────────────────────
@app.route("/api/profile", methods=["GET", "POST"])
def profile():
    sid = session["session_id"]
    if request.method == "POST":
        data = request.get_json(force=True)
        USER_PROFILES[sid] = data
        return jsonify({"status": "saved", "profile": data})
    return jsonify(USER_PROFILES.get(sid, {}))


# ── Energy Calculator ─────────────────────────────────────────────────────────
@app.route("/api/energy/appliance", methods=["POST"])
def appliance_energy():
    data     = request.get_json(force=True)
    appliance = data.get("appliance", "")
    hours    = float(data.get("hours_per_day", 1))
    days     = int(data.get("days_per_month", 30))
    result   = calculate_appliance_energy(appliance, hours, days)
    return jsonify(result)


@app.route("/api/energy/roi", methods=["POST"])
def roi():
    data           = request.get_json(force=True)
    upgrade_cost   = float(data.get("upgrade_cost", 0))
    annual_savings = float(data.get("annual_savings", 0))
    incentive_pct  = float(data.get("incentive_pct", 0))
    return jsonify(calculate_roi(upgrade_cost, annual_savings, incentive_pct))


@app.route("/api/energy/carbon", methods=["POST"])
def carbon():
    data        = request.get_json(force=True)
    monthly_kwh = float(data.get("monthly_kwh", 900))
    return jsonify(calculate_carbon_footprint(monthly_kwh))


@app.route("/api/energy/dashboard", methods=["GET"])
def dashboard():
    """Return mock dashboard data (replace with real smart-meter integration)."""
    sid     = session["session_id"]
    profile = USER_PROFILES.get(sid, {})
    bill    = float(profile.get("monthly_bill", 120))
    kwh     = bill / DEFAULT_TARIFF

    monthly_data = [
        {"month": "Jan", "kwh": round(kwh * 1.12)},
        {"month": "Feb", "kwh": round(kwh * 1.08)},
        {"month": "Mar", "kwh": round(kwh * 0.95)},
        {"month": "Apr", "kwh": round(kwh * 0.88)},
        {"month": "May", "kwh": round(kwh * 0.85)},
        {"month": "Jun", "kwh": round(kwh * 1.05)},
        {"month": "Jul", "kwh": round(kwh * 1.25)},
        {"month": "Aug", "kwh": round(kwh * 1.28)},
        {"month": "Sep", "kwh": round(kwh * 1.10)},
        {"month": "Oct", "kwh": round(kwh * 0.92)},
        {"month": "Nov", "kwh": round(kwh * 0.98)},
        {"month": "Dec", "kwh": round(kwh * 1.15)},
    ]

    room_breakdown = [
        {"room": "HVAC",          "pct": 42, "kwh": round(kwh * 0.42)},
        {"room": "Water Heater",  "pct": 18, "kwh": round(kwh * 0.18)},
        {"room": "Appliances",    "pct": 15, "kwh": round(kwh * 0.15)},
        {"room": "Lighting",      "pct": 10, "kwh": round(kwh * 0.10)},
        {"room": "Electronics",   "pct": 8,  "kwh": round(kwh * 0.08)},
        {"room": "Other",         "pct": 7,  "kwh": round(kwh * 0.07)},
    ]

    carbon = calculate_carbon_footprint(kwh)
    return jsonify({
        "monthly_kwh":     round(kwh),
        "monthly_cost":    bill,
        "annual_kwh":      round(kwh * 12),
        "annual_cost":     round(bill * 12, 2),
        "carbon":          carbon,
        "monthly_trend":   monthly_data,
        "room_breakdown":  room_breakdown,
        "efficiency_score": min(100, max(0, int(100 - (kwh - 600) / 10))),
    })


# ── Appliance Schedule ────────────────────────────────────────────────────────
@app.route("/api/schedule", methods=["GET"])
def schedule():
    """Return recommended off-peak appliance schedule."""
    return jsonify({
        "peak_hours":    "4 PM – 9 PM (weekdays)",
        "off_peak":      "9 PM – 7 AM",
        "super_offpeak": "10 PM – 6 AM",
        "schedule": [
            {"appliance": "Washing Machine", "recommended_time": "10 PM – 11 PM", "savings_pct": 25, "icon": "🫧"},
            {"appliance": "Dishwasher",       "recommended_time": "11 PM – 12 AM", "savings_pct": 25, "icon": "🍽️"},
            {"appliance": "EV Charging",      "recommended_time": "11 PM – 6 AM",  "savings_pct": 35, "icon": "🔋"},
            {"appliance": "Dryer",            "recommended_time": "9 PM – 10 PM",  "savings_pct": 25, "icon": "🌀"},
            {"appliance": "Pool Pump",        "recommended_time": "5 AM – 7 AM",   "savings_pct": 30, "icon": "🏊"},
            {"appliance": "Water Heater",     "recommended_time": "6 AM – 8 AM",   "savings_pct": 20, "icon": "🚿"},
        ]
    })


# ── Health check ──────────────────────────────────────────────────────────────
@app.route("/api/health")
def health():
    return jsonify({
        "status":          "ok",
        "watsonx":         "connected" if (IBM_SDK_AVAILABLE and IBM_API_KEY) else "demo-mode",
        "model":           MODEL_ID,
        "timestamp":       datetime.now().isoformat(),
    })


# ══════════════════════════════════════════════════════════════════════════════
#  ENTRY POINT
# ══════════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    port  = int(os.getenv("APP_PORT", 5000))
    host  = os.getenv("APP_HOST", "0.0.0.0")
    debug = os.getenv("FLASK_DEBUG", "True").lower() == "true"

    # ── Startup diagnostics ───────────────────────────────────────────────────
    sdk_ok  = IBM_SDK_AVAILABLE
    key_ok  = bool(IBM_API_KEY)
    proj_ok = bool(IBM_PROJECT_ID)

    logger.info("=" * 60)
    logger.info("  Smart Home Energy Advisor Agent")
    logger.info("=" * 60)
    logger.info("  IBM Watsonx SDK : %s",
                "installed" if sdk_ok else "NOT installed  <- pip install ibm-watsonx-ai==1.1.2")
    logger.info("  IBM API Key     : %s",
                "set" if key_ok  else "NOT set  <- add IBM_API_KEY to .env")
    logger.info("  IBM Project ID  : %s",
                "set" if proj_ok else "NOT set  <- add IBM_PROJECT_ID to .env")

    if sdk_ok and key_ok and proj_ok:
        logger.info("  AI Mode         : LIVE  (IBM Watsonx.ai / %s)", MODEL_ID)
    else:
        logger.info("  AI Mode         : DEMO  (built-in responses, no API calls)")
        missing = []
        if not sdk_ok:  missing.append("pip install ibm-watsonx-ai==1.1.2")
        if not key_ok:  missing.append("set IBM_API_KEY in .env")
        if not proj_ok: missing.append("set IBM_PROJECT_ID in .env")
        logger.info("  To enable LIVE  : %s", " | ".join(missing))

    logger.info("  URL             : http://%s:%d", host, port)
    logger.info("=" * 60)

    app.run(host=host, port=port, debug=debug)
