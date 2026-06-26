# QueueStorm Ticket Sorter

A minimal, rule-based (no LLM, no GPU) ticket classification API for a digital
finance company. A customer support message comes in, the service classifies it
into a `case_type`, assigns a `severity`, routes it to a `department`, writes a
short neutral `agent_summary`, and decides whether human review is required.

> **No LLM, no ML model is used.** Classification is implemented with
> deterministic keyword/regex rules over English and Bangla/Banglish text.

## Project layout

```
queuestorm-ticket-sorter/
├── app/
│   ├── main.py            # FastAPI app: GET /health, POST /sort-ticket
│   ├── classifier.py      # Rule-based classification logic (extendable)
│   └── schemas.py         # Pydantic request/response models
├── tests/
│   └── test_samples.py    # Runs the 5 spec sample cases, prints pass/fail
├── Dockerfile
├── requirements.txt
└── README.md
```

## Run locally (pip + uvicorn)

```bash
# 1. Create a venv (optional but recommended)
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Start the API
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

The service is now available at <http://localhost:8000>.
Interactive docs (Swagger UI) are at <http://localhost:8000/docs>.

## Run locally (Docker)

```bash
docker build -t queuestorm-ticket-sorter .
docker run --rm -p 8000:8000 queuestorm-ticket-sorter
```

## API reference

### `GET /health`

Liveness probe.

**Response**
```json
{ "status": "ok" }
```

**curl**
```bash
curl -s http://localhost:8000/health
```

### `POST /sort-ticket`

Classify a customer support ticket.

**Request body**
```json
{
  "ticket_id": "T-001",
  "channel": "app",
  "locale": "en",
  "message": "I sent 3000 to wrong number"
}
```

| Field       | Type   | Required | Notes                                            |
|-------------|--------|----------|--------------------------------------------------|
| `ticket_id` | string | yes      | Echoed back verbatim.                            |
| `channel`   | string | no       | `app` \| `sms` \| `call_center` \| `merchant_portal` |
| `locale`    | string | no       | `bn` \| `en` \| `mixed`                          |
| `message`   | string | yes      | Free-text customer complaint.                    |

**Response**
```json
{
  "ticket_id": "T-001",
  "case_type": "wrong_transfer",
  "severity": "high",
  "department": "dispute_resolution",
  "agent_summary": "Customer reports that a transfer was sent to the wrong number or account and is requesting help to recover the funds. Original message: \"I sent 3000 to wrong number\".",
  "human_review_required": false,
  "confidence": 0.7
}
```

**curl**
```bash
curl -s -X POST http://localhost:8000/sort-ticket \
  -H "Content-Type: application/json" \
  -d '{
    "ticket_id": "T-001",
    "channel": "app",
    "locale": "en",
    "message": "I sent 3000 to wrong number"
  }'
```

**Enums**

* `case_type` — `phishing_or_social_engineering` | `wrong_transfer` | `payment_failed` | `refund_request` | `other`
* `severity`  — `low` | `medium` | `high` | `critical`
* `department` — `customer_support` | `dispute_resolution` | `payments_ops` | `fraud_risk`

> **Safety:** the returned `agent_summary` never asks the customer to share
> their OTP, PIN, password, or full card number.

## Run the sample tests

```bash
python tests/test_samples.py
```

This runs the 5 sample cases from the spec against the in-process classifier
and prints `PASS` / `FAIL` for each.

## Deployment

_TBD — to be filled in after we deploy (target environment, CI/CD, secrets,
observability, etc.)._
