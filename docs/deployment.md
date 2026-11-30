# Phase 14: Deployment & Cutover Guide

This guide documents the production deployment architecture, Railway setup, environment variables, pre-cutover verification procedures, and the explicit approval gate required for the Meta WhatsApp webhook cutover.

---

## 1. Hosting Architecture & Cost Overview

| Component | Provider / Plan | Purpose | Estimated Monthly Cost |
| :--- | :--- | :--- | :--- |
| **API & Background Workers** | Railway (Hobby Plan) | FastAPI container, webhook handling, Uvicorn ASGI server, recovery worker | ~$5.00 / month (~₹420) |
| **Database & Vector Store** | Supabase (Free / Pro Tier) | PostgreSQL 15, `pgvector`, 9 relational tables | ₹0 – ₹2,100 / month |
| **LLM Inference** | Groq / Gemini API | Ultra-low latency chat completion | Pay-as-you-go |
| **WhatsApp Business API** | Meta Cloud API | Inbound/outbound messaging | Free service tier / Meta rates |

---

## 2. Deployment Artifacts

The repository includes standard deployment files for Railway and containerized platforms:

- **`Procfile`**:
  ```text
  web: uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}
  ```
- **`runtime.txt`**:
  ```text
  python-3.12.8
  ```
- **`Dockerfile`**: Minimalist multi-stage Python 3.12 slim image with health checks.
- **`railway.json`**: Railway schema definition for zero-downtime deployment, restart policies, and `/health` probe path.
- **`.dockerignore`**: Excludes local virtual environments, test caches, and `.env` secrets.

---

## 3. Production Environment Variables

Configure the following secrets directly in the **Railway Project Dashboard** (`Variables` tab). Never commit secrets to source control.

| Variable Name | Required | Description | Example / Default |
| :--- | :--- | :--- | :--- |
| `ENVIRONMENT` | Yes | Runtime environment identifier | `production` |
| `DEBUG` | Yes | Verbose logging & debug mode | `False` |
| `ADMIN_API_KEY` | Yes | Key for `/admin/*` management routes | Random 32+ char hex string |
| `SECRET_KEY` | Yes | Key for cryptographic token validation | Random 64+ char hex string |
| `SUPABASE_URL` | Yes | Supabase project REST endpoint | `https://<ref>.supabase.co` |
| `SUPABASE_DB_URL` | Yes | Supabase PostgreSQL connection string | `postgresql://postgres:<pwd>@db.<ref>.supabase.co:5432/postgres` |
| `GROQ_API_KEY` | Yes | Groq LLM API Key | `gsk_...` |
| `GROQ_MODEL_PRIMARY` | Yes | Primary model name | `openai/gpt-oss-120b` |
| `GROQ_MODEL_FALLBACK` | Yes | Fallback model name | `openai/gpt-oss-20b` |
| `GEMINI_API_KEY` | Optional | Gemini embedding & fallback key | `AIzaSy...` |
| `WHATSAPP_ACCESS_TOKEN` | Yes | Meta System User permanent token | `EAAG...` |
| `WHATSAPP_PHONE_NUMBER_ID`| Yes | Production WhatsApp Phone Number ID | `1029384756...` |
| `WHATSAPP_VERIFY_TOKEN` | Yes | Shared secret for Meta webhook handshake | Configured in Meta App Dashboard |
| `META_APP_SECRET` | Yes | Meta App Secret for payload HMAC verification | App Secret from App Settings |

---

## 4. Pre-Cutover Verification Protocol

Before switching the live Meta WhatsApp webhook, run this step-by-step verification on the deployed Railway instance:

### Step 1: Health Probe Check
Ensure the Railway instance has started and connected to Supabase and AI providers:
```bash
curl -i https://<your-railway-domain>.up.railway.app/health
```
**Expected Response**:
```json
{
  "status": "healthy",
  "app_name": "Casagrand AI Sales Ecosystem",
  "version": "0.1.0",
  "environment": "production",
  "database": "connected",
  "ai_provider": "healthy"
}
```

### Step 2: Meta Webhook Handshake Verification (GET)
Simulate the Meta verification challenge using your configured `WHATSAPP_VERIFY_TOKEN`:
```bash
curl -G "https://<your-railway-domain>.up.railway.app/webhook" \
  --data-urlencode "hub.mode=subscribe" \
  --data-urlencode "hub.verify_token=<YOUR_VERIFY_TOKEN>" \
  --data-urlencode "hub.challenge=1158201444"
```
**Expected Response**: `1158201444` with HTTP status `200 OK`.

### Step 3: Admin API Authentication Check
Verify constant-time admin authentication:
```bash
curl -i -H "X-Admin-API-Key: <YOUR_ADMIN_KEY>" \
  https://<your-railway-domain>.up.railway.app/admin/stats
```
**Expected Response**: `200 OK` with JSON statistics on customers, messages, and appointments.

---

## 5. Explicit Approval Gate & Webhook Cutover Protocol

> [!CAUTION]
> **Strict Operational Rule**: Never switch the production WhatsApp webhook URL or touch the live bot without explicit user approval.

When pre-cutover testing passes:

1. **Present Pre-Cutover Validation Report**:
   Provide the user with:
   - Railway deployment status & HTTPS endpoint URL.
   - `/health` check payload.
   - Verification that database contains all 25 Casagrand properties and embeddings.
2. **Request User Approval**:
   Ask the user explicitly for authorization to update the webhook URL in Meta App Dashboard.
3. **Cutover Execution**:
   - Navigate to **Meta Developer Portal** → App → **WhatsApp** → **Configuration**.
   - Set **Callback URL**: `https://<your-railway-domain>.up.railway.app/webhook`.
   - Set **Verify Token**: `<YOUR_VERIFY_TOKEN>`.
   - Click **Verify and Save**.
   - Subscribe to the `messages` webhook field.
4. **Post-Cutover Smoke Test**:
   - Send test WhatsApp message *"Hi, looking for 3BHK in Chennai"* from an authorized test phone.
   - Verify reply from Casagrand AI within 3 seconds.
   - Confirm conversation entry created in Supabase `messages` table.
