# 🌿 Smart Home Energy Advisor Agent

> An AI-powered smart home energy advisor built with **Python Flask** and **IBM Watsonx.ai (Granite models)**.  
> Features a responsive single-page app with chat UI, energy dashboard, appliance scheduling, ROI calculator, carbon footprint analysis, and multi-room / family profile support.

---

## ✨ Features

| Feature | Description |
|---|---|
| 🤖 **AI Chat Advisor** | Conversational energy advisor powered by IBM Granite via Watsonx.ai |
| ⚡ **Energy Dashboard** | Monthly kWh trend chart, usage donut, efficiency score gauge |
| ⏰ **Appliance Scheduler** | Off-peak scheduling recommendations with savings percentages |
| 💰 **ROI Calculator** | Payback period, 10-year ROI, and IRR for any home upgrade |
| 🌿 **Carbon Footprint** | CO₂ analysis with tree/car-mile equivalents and reduction roadmap |
| 🔌 **Appliance Calculator** | Per-appliance kWh, cost, and CO₂ estimates |
| 🏠 **Room & Family Profiles** | Per-room energy breakdown + profile-aware AI personalisation |
| 🌙 **Dark Mode** | Full light/dark theme toggle, persisted in localStorage |
| 📱 **Mobile Responsive** | Collapsible sidebar, touch-friendly on all screen sizes |
| 🎛️ **AGENT_INSTRUCTIONS** | Plain-English block in `app.py` to customise AI tone, rules, and tariffs |

---

## 🗂️ Project Structure

```
Smart Home Energy Advisor Agent/
├── app.py                  ← Flask backend + AGENT_INSTRUCTIONS + all API routes
├── requirements.txt        ← Python dependencies
├── .env.example            ← Copy → .env and fill in IBM credentials
├── Procfile                ← Heroku / Render / Railway deployment
├── DEPLOYMENT.md           ← Full deployment & customisation guide
├── README.md               ← This file
├── templates/
│   └── index.html          ← Single-page app shell
└── static/
    ├── css/
    │   └── style.css       ← All styles (light + dark mode, responsive)
    └── js/
        ├── app.js          ← All frontend logic (dashboard, chat, calculators)
        └── marked.min.js   ← Bundled Markdown renderer
```

---

## 🚀 Quick Start

### 1 · Clone / download the project

```bash
git clone <your-repo-url>
cd "Smart Home Energy Advisor Agent"
```

### 2 · Create a virtual environment

```bash
python -m venv venv
source venv/bin/activate        # macOS / Linux
venv\Scripts\activate           # Windows PowerShell
```

### 3 · Install dependencies

```bash
pip install -r requirements.txt
```

### 4 · Configure environment variables

```bash
cp .env.example .env
```

Then open `.env` and fill in your values:

```env
IBM_API_KEY=your_ibm_cloud_api_key_here
IBM_PROJECT_ID=your_watsonx_project_id_here
IBM_WATSONX_URL=https://us-south.ml.cloud.ibm.com
FLASK_SECRET_KEY=any-random-secret-string
```

> **No IBM credentials?** The app runs in **Demo Mode** with built-in responses.  
> All dashboard, calculator, and scheduler features work without any API key.

### 5 · Run the development server

```bash
python app.py
```

Open your browser at **http://localhost:5000**

---

## 🔑 IBM Cloud Setup

| Step | Action |
|---|---|
| 1 | Create a free account → [cloud.ibm.com/registration](https://cloud.ibm.com/registration) |
| 2 | Create a Watsonx.ai service instance → IBM Cloud Catalog → Watson Machine Learning |
| 3 | Create a project → [dataplatform.cloud.ibm.com](https://dataplatform.cloud.ibm.com) |
| 4 | Get your **API Key** → Manage → Access (IAM) → API keys → Create |
| 5 | Get your **Project ID** → Your project → Manage tab → Copy Project ID |

---

## 🎛️ Customising the AI Agent

Open [`app.py`](app.py) and find the `AGENT_INSTRUCTIONS` block (clearly marked with `╔══╗` borders).  
Edit it in plain English — no ML knowledge needed:

```python
AGENT_INSTRUCTIONS = """
## PERSONA & TONE
- Friendly, encouraging ...

## LOCAL GRID & CLIMATE PREFERENCES
- Default tariff: $0.16 per kWh        ← change to your local rate
- Carbon intensity: 0.386 kg CO₂/kWh  ← change to your grid's value
- Peak hours: 4 PM – 9 PM             ← change to your utility's schedule

## SAFETY RULES
- Never recommend electrical work without a certified electrician ...
"""
```

To switch the Granite model, edit `MODEL_ID` in `app.py`:

```python
MODEL_ID = "ibm/granite-13b-chat-v2"      # default — balanced
MODEL_ID = "ibm/granite-3-8b-instruct"    # faster, smaller
MODEL_ID = "ibm/granite-13b-instruct-v2"  # instruction-tuned
```

---

## 📡 API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/` | Main app (SPA shell) |
| `POST` | `/api/chat` | Send message → AI response |
| `GET` | `/api/chat/history` | Get session chat history |
| `POST` | `/api/chat/clear` | Clear chat history |
| `GET` | `/api/profile` | Get user profile |
| `POST` | `/api/profile` | Save user profile |
| `POST` | `/api/energy/appliance` | Appliance kWh / cost / CO₂ |
| `POST` | `/api/energy/roi` | Upgrade ROI calculation |
| `POST` | `/api/energy/carbon` | Carbon footprint calculation |
| `GET` | `/api/energy/dashboard` | Dashboard summary data |
| `GET` | `/api/schedule` | Off-peak appliance schedule |
| `GET` | `/api/health` | Health check + Watsonx status |

---

## ☁️ Deployment

### Heroku

```bash
heroku create my-eco-advisor
heroku config:set IBM_API_KEY=xxx IBM_PROJECT_ID=yyy FLASK_SECRET_KEY=zzz
git push heroku main
```

### Render / Railway

1. Push to GitHub  
2. Connect repo → set environment variables in dashboard  
3. Build: `pip install -r requirements.txt`  
4. Start: `gunicorn app:app --bind 0.0.0.0:$PORT`

### Docker

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 5000
CMD ["gunicorn", "app:app", "--bind", "0.0.0.0:5000", "--workers", "2"]
```

```bash
docker build -t eco-advisor .
docker run -p 5000:5000 --env-file .env eco-advisor
```

---

## 🛡️ Security Notes

- **Never commit `.env`** — it is listed in `.gitignore`
- Set `FLASK_DEBUG=False` in production
- Use HTTPS (Heroku/Render provide this automatically)
- Rotate your IBM API key if accidentally exposed
- For multi-instance deployments, replace in-memory session store with Redis

---

## 🧰 Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.9+, Flask 3.0, Flask-CORS |
| AI Model | IBM Watsonx.ai — Granite 13B Chat v2 |
| Frontend | Vanilla JS (ES6+), custom CSS (no build step) |
| Icons | Bootstrap Icons CDN |
| Fonts | Inter (Google Fonts CDN) |
| Deployment | Gunicorn, Heroku / Render / Docker compatible |

---

## 📄 License

MIT — free to use, modify, and deploy.

---

*Made with 🌿 and IBM Watsonx.ai*
