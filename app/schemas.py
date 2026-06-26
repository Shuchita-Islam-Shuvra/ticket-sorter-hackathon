"""Pydantic schemas for the QueueStorm Ticket Sorter API.

These models define the exact request/response shape that the API exposes.
Keeping them in a separate module makes it easy to evolve the wire format
without touching classification or routing logic.
"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


# --- Allowed enum values ----------------------------------------------------

# Where the ticket originated. The spec lists the four supported channels.
Channel = Literal["app", "sms", "call_center", "merchant_portal"]

# Customer locale. "mixed" covers messages that mix Bangla/Banglish and English.
Locale = Literal["bn", "en", "mixed"]

# Output classification labels. Must match the values used by the classifier.
CaseType = Literal[
    "phishing_or_social_engineering",
    "wrong_transfer",
    "payment_failed",
    "refund_request",
    "other",
]

Severity = Literal["low", "medium", "high", "critical"]
Department = Literal[
    "customer_support",
    "dispute_resolution",
    "payments_ops",
    "fraud_risk",
]


# --- Request ----------------------------------------------------------------


class SortTicketRequest(BaseModel):
    """Payload accepted by POST /sort-ticket."""

    ticket_id: str = Field(..., description="Unique ticket identifier; echoed back verbatim.")
    channel: Optional[Channel] = Field(
        default=None, description="Originating channel: app, sms, call_center, merchant_portal."
    )
    locale: Optional[Locale] = Field(
        default=None, description="Customer locale: bn, en, or mixed."
    )
    message: str = Field(..., min_length=1, description="Free-text customer complaint.")


# --- Response ---------------------------------------------------------------


class SortTicketResponse(BaseModel):
    """Structured classification result returned by POST /sort-ticket."""

    ticket_id: str
    case_type: CaseType
    severity: Severity
    department: Department
    agent_summary: str
    human_review_required: bool
    confidence: float = Field(..., ge=0.0, le=1.0)


class HealthResponse(BaseModel):
    """Payload returned by GET /health."""

    status: Literal["ok"] = "ok"
