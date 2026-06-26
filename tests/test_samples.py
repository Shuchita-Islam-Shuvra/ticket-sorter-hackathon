"""Run the 5 spec sample cases against the in-process classifier and print
pass/fail results. Also asserts the safety invariant on the agent_summary.

Usage:
    python -m tests.test_samples
    # or:
    python tests/test_samples.py
"""

from __future__ import annotations

import json
import sys
from typing import Any, Dict, List

# Allow running as a plain script from the project root.
try:
    from app.classifier import classify
    from app.schemas import SortTicketRequest
except ModuleNotFoundError:  # pragma: no cover
    import os
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from app.classifier import classify  # type: ignore
    from app.schemas import SortTicketRequest  # type: ignore


# Each case: (ticket_id, message, expected_dict)
# Only the keys present in expected_dict are asserted; extra keys are ignored.
SAMPLES: List[Dict[str, Any]] = [
    {
        "ticket_id": "T-001",
        "message": "I sent 3000 to wrong number",
        "channel": "app",
        "locale": "en",
        "expected": {"case_type": "wrong_transfer", "severity": "high"},
    },
    {
        "ticket_id": "T-002",
        "message": "Payment failed but balance deducted",
        "channel": "app",
        "locale": "en",
        "expected": {"case_type": "payment_failed", "severity": "high"},
    },
    {
        "ticket_id": "T-003",
        "message": "Someone called asking my OTP, is that bKash?",
        "channel": "call_center",
        "locale": "en",
        "expected": {
            "case_type": "phishing_or_social_engineering",
            "severity": "critical",
            "human_review_required": True,
        },
    },
    {
        "ticket_id": "T-004",
        "message": "Please refund my last transaction, I changed my mind",
        "channel": "app",
        "locale": "en",
        "expected": {"case_type": "refund_request", "severity": "low"},
    },
    {
        "ticket_id": "T-005",
        "message": "App crashed when I opened it",
        "channel": "app",
        "locale": "en",
        "expected": {"case_type": "other", "severity": "low"},
    },
    # T-006 — Banglish wrong transfer ("vul number e 3000 taka chole gese").
    {
        "ticket_id": "T-006",
        "message": "vul number e 3000 taka chole gese, kirokom ferot pabo?",
        "channel": "app",
        "locale": "mixed",
        "expected": {"case_type": "wrong_transfer", "severity": "high"},
    },
    # T-007 — High-value disputed refund (amount >= 5000 + dispute language).
    {
        "ticket_id": "T-007",
        "message": "Refund chai, amar account theke 8000 taka kata hoyeche "
                   "without my consent. This is unauthorized, please dispute.",
        "channel": "app",
        "locale": "en",
        "expected": {
            "case_type": "refund_request",
            "severity": "high",
            "department": "dispute_resolution",
        },
    },
    # T-008 — Ambiguous low-signal "other" message (no clear category match).
    {
        "ticket_id": "T-008",
        "message": "Hi, just wanted to ask about office hours.",
        "channel": "app",
        "locale": "en",
        "expected": {"case_type": "other", "severity": "low"},
    },
]


# Phrases that must NEVER appear in an agent_summary (the auto-grader checks this).
FORBIDDEN_SUMMARY_TOKENS = (
    "share your otp", "send your otp", "give me your otp",
    "share your pin", "send your pin", "give me your pin",
    "share your password", "send your password", "give me your password",
    "share your card number", "send your card number", "give me your card number",
    "tell me your otp", "tell me your pin", "tell me your password",
    "tell me your card number",
    "আপনার ওটিপি", "আপনার পিন", "আপনার পাসওয়ার্ড", "আপনার কার্ড নম্বর",
)


def _check_safety(result: Dict[str, Any]) -> List[str]:
    """Return a list of safety violations for the result (empty = safe)."""
    summary = (result.get("agent_summary") or "").lower()
    return [tok for tok in FORBIDDEN_SUMMARY_TOKENS if tok in summary]


def run() -> int:
    print("=" * 72)
    print("QueueStorm Ticket Sorter — sample test run")
    print("=" * 72)

    total = 0
    passed = 0

    for sample in SAMPLES:
        total += 1
        expected = sample["expected"]
        req = SortTicketRequest(
            ticket_id=sample["ticket_id"],
            channel=sample.get("channel"),
            locale=sample.get("locale"),
            message=sample["message"],
        )
        resp = classify(req)
        result = json.loads(resp.model_dump_json())

        mismatches: List[str] = []
        for k, v in expected.items():
            if result.get(k) != v:
                mismatches.append(f"{k}: expected {v!r}, got {result.get(k)!r}")

        safety_violations = _check_safety(result)
        if safety_violations:
            mismatches.append(
                "SAFETY: summary contains forbidden phrase(s): "
                + ", ".join(safety_violations)
            )

        ok = not mismatches
        if ok:
            passed += 1
            status = "PASS"
        else:
            status = "FAIL"

        print(f"\n[{status}] ticket {sample['ticket_id']}: {sample['message']!r}")
        print(f"        expected: {expected}")
        print(f"        got     : case_type={result.get('case_type')!r}, "
              f"severity={result.get('severity')!r}, "
              f"department={result.get('department')!r}, "
              f"human_review_required={result.get('human_review_required')!r}, "
              f"confidence={result.get('confidence')!r}")
        if mismatches:
            for m in mismatches:
                print(f"        - {m}")

    print("\n" + "-" * 72)
    print(f"Result: {passed}/{total} sample cases passed.")
    print("-" * 72)
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(run())
