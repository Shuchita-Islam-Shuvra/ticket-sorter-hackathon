from fastapi import FastAPI
from pydantic import BaseModel
from typing import Optional
import re

app = FastAPI()

class TicketRequest(BaseModel):

    ticket_id: str

    channel: Optional[str] = None

    locale: Optional[str] = None

    message: str

@app.get("/health")
def health():
    return {"status": "healthy"}

def classify(message: str):
    msg = message.lower()

    if any(k in msg for k in [
        "otp", "pin", "password",
        "verification code",
        "scam", "fraud",
        "someone called"
    ]):
        return "phishing_or_social_engineering"

    if any(k in msg for k in [
        "wrong number",
        "wrong recipient",
        "wrong account",
        "sent to wrong"
    ]):
        return "wrong_transfer"

    if any(k in msg for k in [
        "payment failed",
        "transaction failed",
        "balance deducted",
        "money deducted"
    ]):
        return "payment_failed"

    if any(k in msg for k in [
        "refund",
        "money back",
        "cancel transaction"
    ]):
        return "refund_request"

    return "other"

def get_severity(case_type, msg):
    if case_type == "phishing_or_social_engineering":
        return "critical"

    if case_type == "wrong_transfer":
        return "high"

    if case_type == "payment_failed":
        return "high"

    if case_type == "refund_request":
        return "low"

    return "low"

def get_department(case_type):
    mapping = {
        "wrong_transfer": "dispute_resolution",
        "payment_failed": "payments_ops",
        "refund_request": "customer_support",
        "phishing_or_social_engineering": "fraud_risk",
        "other": "customer_support"
    }
    return mapping[case_type]

def make_summary(case_type, message):
    if case_type == "wrong_transfer":
        return "Customer reports sending money to the wrong recipient and requests assistance."

    if case_type == "payment_failed":
        return "Customer reports a failed payment or transaction issue."

    if case_type == "refund_request":
        return "Customer is requesting a refund for a previous transaction."

    if case_type == "phishing_or_social_engineering":
        return "Customer reports a suspicious request involving account security information."

    return "Customer reports a general support issue."

@app.post("/sort-ticket")
def sort_ticket(ticket: TicketRequest):

    case_type = classify(ticket.message)
    severity = get_severity(case_type, ticket.message)
    department = get_department(case_type)

    response = {
        "ticket_id": ticket.ticket_id,
        "case_type": case_type,
        "severity": severity,
        "department": department,
        "agent_summary": make_summary(case_type, ticket.message),
        "human_review_required":
            severity == "critical"
            or case_type == "phishing_or_social_engineering",
        "confidence": 0.90
    }

    return response