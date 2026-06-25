

## Ticket Sorter API

### Overview
Ticket Sorter API is a FastAPI-based web service developed for the QueueStorm Warmup preliminary task. The service accepts customer support tickets and automatically classifies them into predefined categories, assigns severity levels, routes them to the appropriate department, generates a short agent-friendly summary, and flags cases requiring human review.

### Features
- Health check endpoint (GET /health)
- Ticket classification endpoint (POST /sort-ticket)
- Automatic case type detection
- Severity assessment
- Department routing
- Agent summary generation
- Human review flagging for phishing and critical cases
- Lightweight rule-based implementation (no GPU required)

### Supported Case Types

| Case Type | Description |
|-----------|-------------|
| wrong_transfer | Money sent to the wrong recipient |
| payment_failed | Transaction failed or balance deducted unexpectedly |
| refund_request | Customer requests a refund |
| phishing_or_social_engineering | Suspicious requests for OTP, PIN, or password |
| other | Any issue not matching the above categories |

### Severity Levels
- low
- medium
- high
- critical

### Department Routing

| Department | Typical Cases |
|------------|---------------|
| customer_support | General support requests |
| dispute_resolution | Wrong transfers and disputes |
| payments_ops | Payment failures |
| fraud_risk | Phishing and fraud-related incidents |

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

### Sort Ticket

**Request**
```
POST /sort-ticket
Content-Type: application/json
```

**Example request:**
```json
{
  "ticket_id": "T-001",
  "channel": "app",
  "locale": "en",
  "message": "I sent 5000 taka to a wrong number this morning, please help me get it back"
}
```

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

---

## Installation

### Clone the Repository
```bash
git clone https://github.com/Shuchita-Islam-Shuvra/ticket-sorter-hackathon.git
cd ticket-sorter-hackathon
```

### Create Virtual Environment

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

### Install Dependencies
```bash
pip install -r requirements.txt
```

---

## Running Locally

Start the FastAPI server:
```bash
uvicorn main:app --host 0.0.0.0 --port 8000
```

Or with auto reload:
```bash
uvicorn main:app --reload
```

The API will be available at:
```
http://localhost:8000
```

Interactive API documentation:
```
http://localhost:8000/docs
```

---

## Deployment

The application can be deployed on:
- Render
- Railway
- Fly.io
- EC2
- Vercel (with appropriate configuration)

**Render Start Command:**
```bash
uvicorn main:app --host 0.0.0.0 --port $PORT
```

No secrets or API keys are required for the rule-based implementation.

**Live Deployment:**
```
https://ticket-sorter-hackathon-2.onrender.com
```

**Live API Docs:**
```
https://ticket-sorter-hackathon-2.onrender.com/docs
```

---

## Technology Stack
- Python
- FastAPI
- Uvicorn
- Pydantic

---

## Safety Considerations

The generated `agent_summary` never requests or instructs customers to share:
- OTPs
- PINs
- Passwords
- Full card numbers

Phishing-related cases are automatically marked for human review.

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

## Assumptions
- Classification is performed using keyword-based rules.
- English-language support is implemented.
- The system is designed to be lightweight, fast, and easily deployable within hackathon constraints.

---

## LLM Usage

**No.**
This solution uses a deterministic rule-based classifier and does not require any external AI or GPU resources.
