# Ticket Sorter API

**SUST CSE Carnival 2026 — Codex Community Hackathon**
**QueueStorm Warmup: Mock Preliminary Task**

## Overview

Ticket Sorter API is a FastAPI-based web service built for the QueueStorm Warmup preliminary task. The service reads a single customer support message and answers four questions about it:

1. What kind of problem is this?
2. How serious is it?
3. Which team should handle it?
4. What is a one-sentence summary an agent can read in two seconds?

The service also flags phishing or critical cases so a human reviews them immediately.

The service receives a JSON request and returns a JSON response — no GPU, no external API keys, and no secrets are required.

---

## Features

- Health check endpoint (`GET /health`)
- Ticket classification endpoint (`POST /sort-ticket`)
- Automatic case type detection
- Severity assessment
- Department routing
- Agent summary generation
- Human review flagging for phishing and critical cases
- Lightweight, deterministic rule-based implementation (no GPU required)

---

## Supported Case Types (`case_type`)

| Value | When to use it |
|---|---|
| `wrong_transfer` | Money sent to the wrong recipient |
| `payment_failed` | Transaction failed but balance may be deducted |
| `refund_request` | Customer is asking for a refund |
| `phishing_or_social_engineering` | Suspicious calls, SMS, or someone asking for PIN, OTP, or password |
| `other` | Anything not covered above |

## Severity Levels (`severity`)

`low` · `medium` · `high` · `critical`

## Department Routing (`department`)

| Value | Typical `case_type` |
|---|---|
| `customer_support` | `other`, low severity `refund_request` |
| `dispute_resolution` | `wrong_transfer`, contested `refund_request` |
| `payments_ops` | `payment_failed` |
| `fraud_risk` | `phishing_or_social_engineering` |

---

## API Endpoints

### Health Check

**Request**
```
GET /health
```

**Response**
```json
{
  "status": "healthy"
}
```

Responds within 10 seconds.

### Sort Ticket

**Request**
```
POST /sort-ticket
Content-Type: application/json
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `ticket_id` | string | Yes | Echoed back in the response |
| `channel` | string | Optional | One of: `app`, `sms`, `call_center`, `merchant_portal` |
| `locale` | string | Optional | One of: `bn`, `en`, `mixed` |
| `message` | string | Yes | Free text customer complaint |

**Example request:**
```json
{
  "ticket_id": "T-001",
  "channel": "app",
  "locale": "en",
  "message": "I sent 5000 taka to a wrong number this morning, please help me get it back"
}
```

**Response**

| Field | Type | Notes |
|---|---|---|
| `ticket_id` | string | Must match the value sent in the request |
| `case_type` | enum | See enum table above |
| `severity` | enum | One of: `low`, `medium`, `high`, `critical` |
| `department` | enum | See enum table above |
| `agent_summary` | string | One or two neutral sentences describing the ticket |
| `human_review_required` | boolean | `true` for critical severity or phishing cases |
| `confidence` | number | Float between 0 and 1 |

**Example response:**
```json
{
  "ticket_id": "T-001",
  "case_type": "wrong_transfer",
  "severity": "high",
  "department": "dispute_resolution",
  "agent_summary": "Customer reports sending money to the wrong recipient and requests assistance.",
  "human_review_required": false,
  "confidence": 0.90
}
```

Responds within 30 seconds.

---

## Safety Rule

The `agent_summary` field never asks the customer to share an OTP, PIN, password, or full card number. Phishing-related cases are automatically marked for human review (`human_review_required: true`).

---

## Technology Stack

- Python
- FastAPI
- Uvicorn
- Pydantic

---

## Project Structure

```
ticket-sorter-hackathon/
│
├── main.py
├── requirements.txt
├── README.md
└── .gitignore
```

---

## Deployment Runbook (Local Replication Guide)

This section documents the exact steps to deploy this service from scratch, in case the live URL below is unavailable.

### 1. Clone the Repository

```bash
git clone https://github.com/Shuchita-Islam-Shuvra/ticket-sorter-hackathon.git
cd ticket-sorter-hackathon
```

### 2. Create a Virtual Environment

**macOS/Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Windows:**
```bash
python -m venv .venv
.venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Run Locally

```bash
uvicorn main:app --host 0.0.0.0 --port 8000
```

Or with auto-reload during development:
```bash
uvicorn main:app --reload
```

The API will be available at:
```
http://localhost:8000
```

Interactive API documentation (Swagger UI):
```
http://localhost:8000/docs
```

### 5. Verify Locally

```bash
curl http://localhost:8000/health
```
Expected response: `{"status":"healthy"}`

### 6. Deploy to Render (platform used for this submission)

1. Push this repository to GitHub.
2. Create a new **Web Service** on [Render](https://render.com) and connect this GitHub repository.
3. Set the following:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`
4. No environment variables or secrets are required.
5. Click **Deploy Web Service**. Render automatically assigns a public HTTPS URL.

This service can also be deployed on Railway, Fly.io, EC2, Poridhi Lab, or Vercel (with appropriate configuration) using the same Build/Start commands.

---

## Live Deployment

**Live API base URL:**
```
https://ticket-sorter-hackathon-2.onrender.com
```

**Health check:**
```
https://ticket-sorter-hackathon-2.onrender.com/health
```

**Interactive API docs:**
```
https://ticket-sorter-hackathon-2.onrender.com/docs
```

**Deployment platform:** Render

---

## Assumptions

- Classification is performed using keyword-based rules.
- English-language support is implemented.
- The system is designed to be lightweight, fast, and easily deployable within hackathon constraints.

---

## LLM Usage

**No.**
This solution uses a deterministic rule-based classifier and does not require any external AI or GPU resources.

---

## Known Issues / Blockers

None at this time.
