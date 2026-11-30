# Meta WhatsApp Cloud API Setup Guide (Development & Staging)

This guide documents how to configure and connect the Meta WhatsApp Business Cloud API with the Casagrand AI Sales Assistant.

> [!IMPORTANT]
> **Production Safety Rule**: Do not modify or point existing production WhatsApp webhooks to development environments. Always test on an isolated Meta Test WhatsApp Business Number or staging sandbox.

---

## 1. Prerequisites

1. A [Meta for Developers](https://developers.facebook.com/) account.
2. A WhatsApp Business App created in the Meta Developer Portal.
3. Access to a Meta Test Phone Number or dedicated staging number.

---

## 2. Environment Variables Configuration

Add the following credentials to your `.env` file:

```env
# Meta WhatsApp Cloud API Credentials
WHATSAPP_PHONE_NUMBER_ID=your_meta_phone_number_id_here
WHATSAPP_ACCESS_TOKEN=your_system_user_permanent_access_token_here
WHATSAPP_VERIFY_TOKEN=casagrand_webhook_secret_verify_token_2026
META_APP_SECRET=your_meta_app_secret_here
```

### Credential Explanations:
- **`WHATSAPP_PHONE_NUMBER_ID`**: Found in your Meta Developer App dashboard under **WhatsApp > API Setup > Phone number ID**.
- **`WHATSAPP_ACCESS_TOKEN`**: A permanent System User Access Token generated via Meta Business Manager (with permissions: `whatsapp_business_messaging`, `whatsapp_business_management`).
- **`WHATSAPP_VERIFY_TOKEN`**: A secure string you choose. It must match between your `.env` file and the Meta Developer Webhook configuration.
- **`META_APP_SECRET`**: Found in **App settings > Basic > App secret** in your Meta App dashboard. Used to validate `X-Hub-Signature-256` HMAC-SHA256 headers.

---

## 3. Local Development with ngrok

Since Meta requires an HTTPS callback URL:

1. Start the Casagrand FastAPI backend locally:
   ```powershell
   & "C:\Users\jagad\AppData\Roaming\uv\python\cpython-3.14-windows-x86_64-none\python.exe" -m uvicorn app.main:app --port 8000
   ```

2. Start an `ngrok` tunnel on port 8000:
   ```bash
   ngrok http 8000
   ```

3. In your Meta App Dashboard under **WhatsApp > Configuration**:
   - **Callback URL**: `https://<your-ngrok-subdomain>.ngrok-free.app/webhook`
   - **Verify token**: The value of `WHATSAPP_VERIFY_TOKEN` (e.g. `casagrand_webhook_secret_verify_token_2026`).
   - Click **Verify and Save**. Meta will issue a `GET /webhook` challenge.

4. Under **Webhook fields**, click **Manage** and subscribe to:
   - `messages`

---

## 4. Message Flow Architecture

```
[Customer on WhatsApp]
          │
          ▼
[Meta Cloud API Webhook]
          │  POST /webhook (X-Hub-Signature-256)
          ▼
[FastAPI /webhook endpoint] ──(Validates HMAC, acknowledges 200 OK <500ms)
          │
          ▼ (Background task)
[WhatsAppMessageHandler]
   ├─ wa_message_id Deduplication
   ├─ Multimodal Ingestion (Whisper for Voice, PyMuPDF for PDF)
   └─ 2–3s Debounce Buffer (Batches rapid multi-bubble messages)
          │
          ▼
[AI Orchestrator & Tool Calling Loop]
   ├─ Groq GPT-OSS-120B / FastEmbed Hybrid Search
   └─ Anti-hallucination Grounding
          │
          ▼
[WhatsAppClient Outbound]
   └─ Graph API POST /messages (3x retry with exponential backoff)
          │
          ▼
[Customer receives AI response on WhatsApp]
```
