"""FastAPI entrypoint for the QueueStorm Ticket Sorter service.

Exposes:
    GET  /health       -> liveness probe
    POST /sort-ticket  -> rule-based ticket classification
"""

from __future__ import annotations

from fastapi import FastAPI

from .classifier import classify
from .schemas import HealthResponse, SortTicketRequest, SortTicketResponse

app = FastAPI(
    title="QueueStorm Ticket Sorter",
    version="1.0.0",
    description=(
        "Rule-based, stateless ticket classification API for a digital finance "
        "company. No LLM, no GPU — just FastAPI + Pydantic + keyword rules."
    ),
)


@app.get("/health", response_model=HealthResponse, tags=["meta"])
def health() -> HealthResponse:
    """Liveness probe. Returns `{"status": "ok"}`."""
    return HealthResponse(status="ok")


@app.post(
    "/sort-ticket",
    response_model=SortTicketResponse,
    tags=["classifier"],
    summary="Classify a customer support ticket",
)
def sort_ticket(payload: SortTicketRequest) -> SortTicketResponse:
    """Classify a ticket and return the structured result."""
    return classify(payload)
