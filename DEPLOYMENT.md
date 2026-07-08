# ╔══════════════════════════════════════════════════════════════════════════════╗
# ║           Smart Home Energy Advisor Agent — Deployment Guide               ║
# ╚══════════════════════════════════════════════════════════════════════════════╝

## OVERVIEW
An AI-powered Smart Home Energy Advisor built with:
  • Python Flask  (backend + REST API)
  • IBM Watsonx.ai  (Granite 13B Chat / Granite 3 8B Instruct)
  • Vanilla JS + custom CSS  (no build step required)
  • Responsive UI with dark mode, chat, dashboard, scheduler, ROI calc, carbon footprint

---

## 1 · PROJECT STRUCTURE

    Smart Home Energy Advisor Agent/
    ├── app.py                  ← Flask app + AGENT_INSTRUCTIONS + all API routes
    ├── requirements.txt        ← Python dependencies
    ├── .env.example            ← Copy to .env and fill in your keys
    ├── .env                    ← ⚠ NEVER commit this file
    ├── Procfile                ← Heroku / Railway / Render deployment
    ├── DEPLOYMENT.md           ← This file
    ├── templates/
    │   └── index.html          ← Single-page app shell
    └── static/
        ├── css/
        │   └── style.css       ← All styles (light + dark mode)
        └── js/
            ├── app.js          ← All frontend logic
            └── marked.min.js   ← Bundled Markdown renderer

---

## 2 · PREREQUISITES

  • Python 3.9 or higher
  • pip (comes with Python)
  • An IBM Cloud account (free tier available)
  • A Watsonx.ai project in your IBM Cloud account

---

## 3 · IBM CLOUD SETUP (Step-by-step)

  3.1  Create a free IBM Cloud account
       → https://cloud.ibm.com/registration

  3.2  Create a Watsonx.ai instance
       → https://cloud.ibm.com/catalog/services/watson-machine-learning

  3.3  Create a Watsonx.ai Project
       → https://dataplatform.cloud.ibm.com/  → New Project → Create an empty project

  3.4  Get your IBM API Key
       → IBM Cloud Console → Manage → Access (IAM) → API keys → Create

  3.5  Get your Project ID
       → Your project in Watsonx.ai → Manage tab → Copy Project ID

  3.6  Note your regional URL (default is us-south):
       us-south: https://us-south.ml.cloud.ibm.com
       eu-de:    https://eu-de.ml.cloud.ibm.com
       jp-tok:   https://jp-tok.ml.cloud.ibm.com

---

## 4 · LOCAL DEVELOPMENT

  4.1  Clone / download this project, then open a terminal in the project root.

  4.2  Create a virtual environment:
       python -m venv venv
       source venv/bin/activate          # Linux / macOS
       venv\Scripts\activate             # Windows PowerShell

  4.3  Install dependencies:
       pip install -r requirements.txt

  4.4  Configure environment variables:
       cp .env.example .env
       # Then edit .env with your IBM credentials:
       #   IBM_API_KEY=<your-key>
       #   IBM_PROJECT_ID=<your-project-id>
       #   IBM_WATSONX_URL=https://us-south.ml.cloud.ibm.com
       #   FLASK_SECRET_KEY=<any-random-string>

  4.5  Run the development server:
       python app.py

  4.6  Open your browser:
       http://localhost:5000

  ✅ Without IBM credentials the app runs in DEMO MODE with built-in
     responses. All features (dashboard, calculator, scheduler) work
     independently of the IBM API.

---

## 5 · CUSTOMISING THE AI AGENT

  Open app.py and find the AGENT_INSTRUCTIONS block (clearly marked with
  ╔══╗ borders). You can change:

    • PERSONA & TONE       — communication style and greeting behaviour
    • CORE SPECIALIZATIONS — areas of focus (add home battery, EV charging, etc.)
    • LOCAL GRID & CLIMATE — tariff rates, carbon intensity, peak hours,
                             renewable mix for your region
    • SAFETY RULES         — what the agent should/shouldn't recommend
    • RESPONSE FORMAT      — how answers are structured

  To switch to a different Granite model, edit the MODEL_ID variable:

    MODEL_ID = "ibm/granite-13b-chat-v2"          # default
    MODEL_ID = "ibm/granite-3-8b-instruct"        # smaller, faster
    MODEL_ID = "ibm/granite-13b-instruct-v2"      # instruction-tuned

---

## 6 · DEPLOYMENT OPTIONS

  ── 6A: HEROKU ──────────────────────────────────────────────────────────────

  Prerequisites: Heroku CLI installed, logged in.

    git init
    git add .
    git commit -m "initial commit"
    heroku create my-eco-advisor
    heroku config:set IBM_API_KEY=xxx IBM_PROJECT_ID=yyy IBM_WATSONX_URL=https://us-south.ml.cloud.ibm.com FLASK_SECRET_KEY=random-string
    git push heroku main

  ── 6B: RENDER (free tier) ──────────────────────────────────────────────────

  1. Push code to GitHub
  2. New Web Service → connect repo
  3. Build Command:   pip install -r requirements.txt
  4. Start Command:   gunicorn app:app --bind 0.0.0.0:$PORT
  5. Add environment variables in Render dashboard

  ── 6C: RAILWAY ────────────────────────────────────────────────────────────

  1. railway login
  2. railway init
  3. railway up
  4. railway env set IBM_API_KEY=xxx ...

  ── 6D: DOCKER ─────────────────────────────────────────────────────────────

    Create Dockerfile:
    ────────────────────
    FROM python:3.11-slim
    WORKDIR /app
    COPY requirements.txt .
    RUN pip install --no-cache-dir -r requirements.txt
    COPY . .
    EXPOSE 5000
    CMD ["gunicorn","app:app","--bind","0.0.0.0:5000","--workers","2"]
    ────────────────────

    docker build -t eco-advisor .
    docker run -p 5000:5000 --env-file .env eco-advisor

  ── 6E: IBM CODE ENGINE ────────────────────────────────────────────────────

  1. Build and push Docker image to IBM Container Registry
  2. Create a Code Engine project
  3. Deploy image as a Code Engine application
  4. Set environment variables in Code Engine configuration

---

## 7 · ENVIRONMENT VARIABLES REFERENCE

  Variable              Required   Description
  ─────────────────── ──────────  ────────────────────────────────────────────
  IBM_API_KEY            Yes*      IBM Cloud API key for Watsonx.ai
  IBM_PROJECT_ID         Yes*      Watsonx.ai project ID
  IBM_WATSONX_URL        No        Regional URL (default: us-south)
  FLASK_SECRET_KEY       Yes       Flask session secret (any random string)
  FLASK_ENV              No        development | production
  FLASK_DEBUG            No        True | False
  APP_PORT               No        Server port (default 5000)
  APP_HOST               No        Bind host (default 0.0.0.0)

  * Without IBM credentials the app runs in DEMO mode.

---

## 8 · API ENDPOINTS

  Method  Path                       Description
  ──────  ─────────────────────────  ─────────────────────────────────────────
  GET     /                          Main app (serves index.html)
  POST    /api/chat                  Send message → AI response
  GET     /api/chat/history          Get session chat history
  POST    /api/chat/clear            Clear chat history
  GET     /api/profile               Get user profile
  POST    /api/profile               Save user profile
  POST    /api/energy/appliance      Calculate appliance energy usage
  POST    /api/energy/roi            Calculate upgrade ROI
  POST    /api/energy/carbon         Calculate carbon footprint
  GET     /api/energy/dashboard      Get dashboard data
  GET     /api/schedule              Get off-peak appliance schedule
  GET     /api/health                Health check + Watsonx status

---

## 9 · SECURITY CHECKLIST

  [ ] Copy .env.example → .env and fill in real values
  [ ] Add .env to .gitignore (already included if using Git)
  [ ] Change FLASK_SECRET_KEY to a unique random string
  [ ] Set FLASK_DEBUG=False in production
  [ ] Use HTTPS in production (Heroku/Render provide this automatically)
  [ ] Rotate IBM API key if accidentally exposed
  [ ] Consider Redis for session storage in multi-instance deployments

---

## 10 · TROUBLESHOOTING

  Problem: "ibm-watsonx-ai SDK not installed"
  Solution: pip install ibm-watsonx-ai==1.1.2

  Problem: "Invalid API key" or 403 errors from Watsonx
  Solution: Check IBM_API_KEY and IBM_PROJECT_ID in .env; ensure the key
            has "Viewer" access to the Watsonx.ai service.

  Problem: App starts but chat returns demo responses
  Solution: Verify both IBM_API_KEY and IBM_PROJECT_ID are set in .env
            and the file is loaded (python-dotenv must be installed).

  Problem: Static files (CSS/JS) not loading
  Solution: Run from the project root; Flask serves /static from ./static/

  Problem: Charts not rendering
  Solution: Check browser console for JS errors; ensure app.js loaded.

---

## 11 · DEVELOPMENT TIPS

  • The AGENT_INSTRUCTIONS block in app.py is the main customisation point.
    No ML knowledge required — it's plain English text.

  • To add a new room type, add it to the ROOMS array in static/js/app.js.

  • To change the electricity tariff or carbon intensity used in calculations,
    edit the constants at the top of the calculation section in app.py:
      CARBON_INTENSITY = 0.386   # kg CO₂ per kWh
      DEFAULT_TARIFF   = 0.16    # $/kWh

  • Generation parameters (temperature, max tokens) are in GENERATION_PARAMS
    in app.py — lower temperature (0.3–0.5) for more factual responses,
    higher (0.7–0.9) for more creative suggestions.

---

Happy saving energy! 🌿
