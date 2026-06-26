"""Rule-based ticket classifier for QueueStorm.

This module is intentionally pure-Python, deterministic, and free of any ML
dependencies. It applies a small set of weighted keyword rules to the
customer's free-text message (case-insensitive, works for English and
Bangla/Banglish) and produces a structured classification.

Design goals:
    * Weighted scoring — every case_type has a list of (needle, weight)
      pairs; the case_type with the highest summed weight wins.
    * Bilingual — keywords cover both English and common Bangla/Banglish
      spellings ("vul number", "taka gese", "refund chai", "OTP chaise",
      "balance kete gese", etc.).
    * Phishing hard-override — any social-engineering signal (OTP, PIN,
      password, CVV, card number, verification code, brand impersonation)
      forces case_type="phishing_or_social_engineering",
      severity="critical", human_review_required=True, regardless of score.
    * Confidence from score margin — confidence is derived from the gap
      between the winning score and the runner-up score, clamped to
      [0.4, 0.99]. It is NOT a per-case-type constant.
    * Safe by default — the generated agent_summary NEVER asks the
      customer to share secrets back, even when the message mentions them.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional, Tuple

from .schemas import (
    Department,
    Severity,
    SortTicketRequest,
    SortTicketResponse,
)


# ---------------------------------------------------------------------------
# Weighted term banks
# ---------------------------------------------------------------------------
#
# Each bank is a list of (needle, weight) pairs. The total weight of all
# matches in a bank is the bank's score for the message. The highest-scoring
# non-phishing bank wins; phishing is handled by a hard override.
#
# Weights are tuned so that:
#   * A single clear English keyword is enough to win a category.
#   * A short Bangla phrase is enough to win a category.
#   * Two weak signals in the same category outperform one strong signal in
#     a competing category (e.g. "vul number" + "taka gese" beats a lone
#     "refund" mention).


# Phishing / social engineering — drives the hard override.
_PHISHING_TERMS: List[Tuple[str, float]] = [
    # Sensitive secrets the scammer is after (English + Banglish + Bangla).
    ("otp", 2.0), ("ওটিপি", 2.0), ("ও.টি.পি", 2.0),
    ("pin", 1.6), ("পিন", 1.6),
    ("password", 2.0), ("পাসওয়ার্ড", 2.0), ("passcode", 2.0),
    ("cvv", 2.0),
    ("card number", 2.0), ("card no", 1.8), ("কার্ড নাম্বার", 2.0),
    ("কার্ড নম্বর", 2.0),
    # Verification framing
    ("verification code", 2.0), ("verify code", 1.8),
    ("ভেরিফিকেশন", 1.6), ("ভেরিফাই", 1.6),
    # Brand impersonation
    ("bkash", 1.4), ("bKash", 1.4), ("বিকাশ", 1.4),
    ("nagad", 1.4), ("নগদ", 1.4),
    # Caller/text-asking framing (English + Bangla)
    ("someone called", 2.0), ("কেউ ফোন", 1.8), ("কেউ কল", 1.8),
    ("called me asking", 2.0), ("texted me asking", 2.0),
    ("asking for my", 1.8),
    ("চাইছে", 1.4), ("চেয়েছে", 1.4),
    # Disambiguation questions
    ("is that bkash", 1.8), ("is that nagad", 1.8),
    ("is this bkash", 1.8), ("is this nagad", 1.8),
    ("is it bkash", 1.8), ("is it nagad", 1.8),
    # Explicit fraud language
    ("fraud", 1.2), ("scam", 1.2), ("ফ্রড", 1.2), ("স্ক্যাম", 1.2),
    ("phishing", 2.0), ("ফিশিং", 2.0),
]


# Wrong transfer — money sent to the wrong person/account.
_WRONG_TRANSFER_TERMS: List[Tuple[str, float]] = [
    # English
    ("wrong number", 1.6), ("wrong account", 1.6),
    ("wrong recipient", 1.6), ("wrong person", 1.4),
    ("sent to wrong", 1.6), ("send to wrong", 1.6),
    ("sent by mistake", 1.4), ("by mistake", 1.0),
    ("mistakenly", 1.2), ("accidentally sent", 1.6),
    # Banglish
    ("vul number", 1.6), ("vul number e", 1.8), ("vul number-e", 1.8),
    ("vul account", 1.6), ("vul recipient", 1.6),
    ("vul lok", 1.4), ("vul manush", 1.4),
    ("taka gese", 1.2), ("taka chole gese", 1.6),
    ("taka pathiyechi", 1.0), ("bhul hoye geche", 1.4),
    # Bangla script
    ("ভুল নাম্বারে", 1.6), ("ভুল নম্বরে", 1.6),
    ("ভুল একাউন্টে", 1.6), ("ভুল অ্যাকাউন্টে", 1.6),
    ("ভুল রিসিভার", 1.4), ("ভুল লোককে", 1.4),
    ("ভুলে পাঠিয়ে", 1.6), ("ভুল করে পাঠিয়ে", 1.6),
    ("ভুল ট্রান্সফার", 1.6),
    ("টাকা চলে গেছে", 1.4), ("টাকা গেছে", 1.0),
]


# Payment failure — transaction didn't complete but money was/wasn't deducted.
_PAYMENT_FAILED_TERMS: List[Tuple[str, float]] = [
    # English
    ("payment failed", 1.8), ("transaction failed", 1.8),
    ("payment error", 1.6), ("pay failed", 1.6),
    ("payment unsuccessful", 1.6), ("could not complete", 1.2),
    ("money deducted", 1.8), ("balance deducted", 1.8),
    ("amount deducted", 1.6), ("deducted but", 1.8),
    ("deducted however", 1.8), ("charged but", 1.8),
    ("charged however", 1.8), ("double charged", 1.8),
    ("no service received", 1.6), ("didn't receive", 1.0),
    # Banglish
    ("payment fail", 1.6), ("payment hoyni", 1.6), ("payment hocche na", 1.6),
    ("taka kete gese", 1.8), ("taka kete niye", 1.6),
    ("balance kete gese", 1.8), ("taka kata hoyeche", 1.6),
    ("kinlu ponno pai ni", 1.4), ("kinlu pai ni", 1.2),
    ("service pai ni", 1.2),
    # Bangla script
    ("টাকা কেটে নিয়ে", 1.8), ("টাকা কেটে গেছে", 1.8),
    ("ব্যালেন্স কেটে", 1.8), ("পেমেন্ট ব্যর্থ", 1.8),
    ("পেমেন্ট ফেইল", 1.6), ("লেনদেন ব্যর্থ", 1.6),
    ("টাকা কাটা হয়েছে", 1.6), ("কিন্তু পণ্য পাইনি", 1.4),
    ("পেমেন্ট হয়নি", 1.6), ("পেমেন্ট হচ্ছে না", 1.6),
]


# Refund request — customer wants money back / changed their mind / dispute.
_REFUND_TERMS: List[Tuple[str, float]] = [
    # English
    ("refund", 1.4), ("refund my", 1.6), ("money back", 1.4),
    ("i changed my mind", 1.6), ("changed my mind", 1.6),
    ("want a refund", 1.6), ("please refund", 1.6),
    ("cancel my order", 1.4), ("cancel order", 1.4),
    ("return my money", 1.6), ("get my money back", 1.6),
    # Dispute language — boosts refund severity (not classification)
    ("dispute", 1.4), ("chargeback", 1.4), ("fraudulent charge", 1.4),
    ("unauthorized", 1.4), ("didn't authorize", 1.4),
    # Banglish
    ("refund chai", 1.6), ("refund korun", 1.6), ("taka ferot", 1.4),
    ("taka ferot din", 1.6), ("order cancel", 1.4), ("order bad din", 1.4),
    # Bangla script
    ("ফেরত", 1.2), ("ফেরত দিন", 1.6), ("রিফান্ড", 1.4),
    ("টাকা ফেরত", 1.6), ("অর্ডার বাতিল", 1.4),
    ("মত পরিবর্তন", 1.2), ("মন পরিবর্তন", 1.2),
    ("ডিসপিউট", 1.4),
]


# "Other" signal terms — generic issues that don't fit the four buckets.
_OTHER_TERMS: List[Tuple[str, float]] = [
    ("app crash", 1.6), ("crashed", 1.2), ("app stopped", 1.2),
    ("login issue", 1.6), ("can't login", 1.6), ("cannot login", 1.6),
    ("login problem", 1.6), ("app not working", 1.4),
    ("app slow", 1.0), ("slow", 0.4),
    # Banglish
    ("app crash hoise", 1.6), ("app bondo", 1.0), ("dhok dhorche", 0.8),
    # Bangla script
    ("অ্যাপ ক্র্যাশ", 1.6), ("অ্যাপ বন্ধ", 1.2),
    ("লগইন সমস্যা", 1.6), ("লগইন করতে পারছি না", 1.6),
    ("অ্যাপ স্লো", 1.0),
]


# Amount extraction — used to detect "large" transfers and refunds.
_AMOUNT_REGEX = re.compile(
    r"(?i)\b("
    r"\d{1,3}(?:[, ]\d{2,3})*(?:\.\d+)?"
    r"|"
    r"[০-৯]{1,3}(?:[, ][০-৯]{2,3})*"
    r")\s*"
    r"(taka|tk|৳|bdt|usd|dollar|rupi|ruppee|rs|inr|টাকা)"
)
_LARGE_AMOUNT_THRESHOLD = 5000  # BDT-equivalent


# Phrases that, combined with a refund request, push severity to high.
_DISPUTE_LANGUAGE = (
    "dispute", "chargeback", "fraudulent", "unauthorized",
    "didn't authorize", "did not authorize", "i did not do this",
    "not my transaction", "unknown transaction", "ডিসপিউট",
    "অননুমোদিত", "আমি করিনি", "আমি করি নাই",
)


# Phrases the agent_summary MUST NEVER contain. The summary builder also
# strips any of these if they leak through from the customer message.
_FORBIDDEN_SUMMARY_PHRASES = (
    "share your otp", "send your otp", "give me your otp",
    "share your pin", "send your pin", "give me your pin",
    "share your password", "send your password", "give me your password",
    "share your card number", "send your card number", "give me your card number",
    "tell me your otp", "tell me your pin",
    "tell me your password", "tell me your card number",
    "আপনার ওটিপি", "আপনার পিন",
    "আপনার পাসওয়ার্ড", "আপনার কার্ড নম্বর",
)


# ---------------------------------------------------------------------------
# Detection helpers
# ---------------------------------------------------------------------------


def _normalize(text: str) -> str:
    """Lowercase + collapse whitespace. Keeps Bangla characters intact."""
    return re.sub(r"\s+", " ", text or "").strip().lower()


def _bank_score(
    message_lc: str, terms: List[Tuple[str, float]]
) -> Tuple[float, int]:
    """Return (sum_of_weights, distinct_hit_count) for a term bank."""
    total = 0.0
    hits = 0
    for needle, weight in terms:
        n = needle.lower()
        if n and n in message_lc:
            total += weight
            hits += 1
    return total, hits


def _truncate(message: str, limit: int = 140) -> str:
    msg = (message or "").strip()
    if len(msg) <= limit:
        return msg
    return msg[: limit - 1].rstrip() + "…"


def _sanitize_summary(text: str) -> str:
    """Refuse to ever produce a summary that asks for secrets back."""
    out = text
    lowered = out.lower()
    for bad in _FORBIDDEN_SUMMARY_PHRASES:
        if bad.lower() in lowered:
            out = re.sub(re.escape(bad), "redacted", out, flags=re.IGNORECASE)
            lowered = out.lower()
    return out


def _extract_amount(message_lc: str) -> Optional[float]:
    """Best-effort numeric amount extraction (returns first hit, in BDT-ish units)."""
    m = _AMOUNT_REGEX.search(message_lc)
    if not m:
        return None
    raw = m.group(1)
    # Strip commas, spaces, and Bangla digits → ascii digits.
    bangla_to_ascii = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
    cleaned = (
        raw.replace(",", "").replace(" ", "").translate(bangla_to_ascii)
    )
    try:
        return float(cleaned)
    except ValueError:
        return None


def _has_dispute_language(message_lc: str) -> bool:
    return any(phrase in message_lc for phrase in _DISPUTE_LANGUAGE)


# ---------------------------------------------------------------------------
# Signals
# ---------------------------------------------------------------------------


@dataclass
class _Signals:
    """Internal bag of detection signals, kept for testability."""
    phishing: float
    phishing_hits: int
    wrong: float
    wrong_hits: int
    payment: float
    payment_hits: int
    refund: float
    refund_hits: int
    other: float
    other_hits: int
    amount: Optional[float]
    large_amount: bool
    dispute_language: bool


def _gather_signals(message: str) -> Tuple[str, _Signals]:
    """Compute weighted scores for every bank plus amount/dispute signals."""
    msg_lc = _normalize(message)
    p_score, p_hits = _bank_score(msg_lc, _PHISHING_TERMS)
    w_score, w_hits = _bank_score(msg_lc, _WRONG_TRANSFER_TERMS)
    pay_score, pay_hits = _bank_score(msg_lc, _PAYMENT_FAILED_TERMS)
    r_score, r_hits = _bank_score(msg_lc, _REFUND_TERMS)
    o_score, o_hits = _bank_score(msg_lc, _OTHER_TERMS)
    amount = _extract_amount(msg_lc)
    large = amount is not None and amount >= _LARGE_AMOUNT_THRESHOLD
    dispute = _has_dispute_language(msg_lc)
    return msg_lc, _Signals(
        phishing=p_score, phishing_hits=p_hits,
        wrong=w_score, wrong_hits=w_hits,
        payment=pay_score, payment_hits=pay_hits,
        refund=r_score, refund_hits=r_hits,
        other=o_score, other_hits=o_hits,
        amount=amount, large_amount=large, dispute_language=dispute,
    )


# ---------------------------------------------------------------------------
# Classification pipeline
# ---------------------------------------------------------------------------


# Tie-break priority when scores are equal. Lower = preferred.
_CASE_PRIORITY = {
    "phishing_or_social_engineering": 0,
    "wrong_transfer": 1,
    "payment_failed": 2,
    "refund_request": 3,
    "other": 4,
}


def _pick_case_type(s: _Signals) -> Tuple[str, float]:
    """Pick the dominant case_type and a margin-derived confidence.

    Phishing hard-override: any non-zero phishing score forces
    case_type="phishing_or_social_engineering" and the confidence is the
    minimum of 0.99 and (0.75 + 0.05 * phishing_hits).

    Otherwise: rank by score desc, ties broken by priority. The
    confidence is derived from the score margin between the winner and
    the runner-up, scaled into [0.4, 0.99].
    """
    # --- Phishing hard-override ---
    if s.phishing_hits > 0 and s.phishing > 0:
        conf = min(0.99, 0.75 + 0.05 * s.phishing_hits)
        return "phishing_or_social_engineering", conf

    candidates = [
        ("wrong_transfer", s.wrong),
        ("payment_failed", s.payment),
        ("refund_request", s.refund),
        ("other", s.other),
    ]
    # Sort by score desc, then by priority.
    candidates.sort(key=lambda c: (-c[1], _CASE_PRIORITY[c[0]]))
    winner_name, winner_score = candidates[0]
    runner_score = candidates[1][1] if len(candidates) > 1 else 0.0

    # If nothing matched at all, default to "other" with a low confidence.
    if winner_score <= 0.0:
        return "other", 0.4

    # --- Confidence from score margin ---
    # Clamp the winner score into a 1.0..6.0 range for the base.
    base = 0.55 + min(0.20, 0.04 * winner_score)
    # Margin bonus: bigger gap = more confidence.
    margin = max(0.0, winner_score - runner_score)
    margin_bonus = min(0.24, 0.08 * margin)
    confidence = base + margin_bonus
    confidence = max(0.4, min(0.99, confidence))
    return winner_name, confidence


def _severity_for(case_type: str, s: _Signals, message_lc: str) -> Severity:
    """Severity per the spec rules:
       * phishing → critical (always)
       * wrong_transfer → high
       * payment_failed → high if deduction confirmed, else medium
       * refund_request → high if amount >= 5000 or dispute language,
         else low
       * other → low
    """
    if case_type == "phishing_or_social_engineering":
        return "critical"
    if case_type == "wrong_transfer":
        return "high"
    if case_type == "payment_failed":
        deduction_terms = (
            "money deducted", "balance deducted", "amount deducted",
            "charged but", "double charged", "no service received",
            "টাকা কেটে নিয়ে", "টাকা কেটে গেছে", "ব্যালেন্স কেটে",
            "টাকা কাটা হয়েছে", "কিন্তু পণ্য পাইনি",
            "taka kete gese", "taka kete niye", "balance kete gese",
            "taka kata hoyeche",
        )
        deducted = any(t in message_lc for t in deduction_terms)
        if deducted:
            return "high"
        return "medium"
    if case_type == "refund_request":
        if s.large_amount or s.dispute_language:
            return "high"
        return "low"
    return "low"


def _department_for(case_type: str, severity: Severity) -> Department:
    if case_type == "phishing_or_social_engineering":
        return "fraud_risk"
    if case_type == "payment_failed":
        return "payments_ops"
    if case_type == "wrong_transfer":
        return "dispute_resolution"
    if case_type == "refund_request":
        return "customer_support" if severity == "low" else "dispute_resolution"
    return "customer_support"


def _build_summary(
    case_type: str,
    message: str,
    amount: Optional[float],
    channel: Optional[str],
) -> str:
    """Build a short, neutral, 1–2 sentence summary.

    Weaves in the extracted amount (if any) and the originating channel
    (if known). Never asks for PIN/OTP/password/card number — the
    sanitizer strips any such phrase that might leak through.
    """
    snippet = _truncate(message)
    parts: List[str] = []

    amount_text: Optional[str] = None
    if amount is not None:
        try:
            if amount == int(amount):
                amount_text = f"{int(amount):,}"
            else:
                amount_text = f"{amount:,.2f}"
        except (TypeError, ValueError):
            amount_text = None

    if case_type == "phishing_or_social_engineering":
        parts.append(
            "Customer reports a possible phishing or social-engineering "
            "attempt where a third party requested sensitive account or "
            "card details. Recommend escalating to the fraud-risk team for "
            "human review; the customer should not share verification "
            "codes with anyone."
        )
    elif case_type == "wrong_transfer":
        if amount_text:
            parts.append(
                f"Customer reports a transfer of about {amount_text} BDT sent "
                "to the wrong number or account and is requesting help to "
                "recover the funds."
            )
        else:
            parts.append(
                "Customer reports a transfer sent to the wrong number or "
                "account and is requesting help to recover the funds."
            )
    elif case_type == "payment_failed":
        if amount_text:
            parts.append(
                f"Customer reports a failed payment of about {amount_text} "
                "BDT and is asking for the deducted amount to be investigated."
            )
        else:
            parts.append(
                "Customer reports a failed payment or transaction error and "
                "is asking for the deducted amount to be investigated."
            )
    elif case_type == "refund_request":
        if amount_text:
            parts.append(
                f"Customer is requesting a refund of about {amount_text} BDT "
                "and would like the case reviewed by the appropriate team."
            )
        else:
            parts.append(
                "Customer is requesting a refund or order cancellation and "
                "would like the case reviewed by the appropriate team."
            )
    else:  # other
        parts.append(
            "Customer reports a general issue that does not match a specific "
            "fraud, payment, or refund category and is awaiting assistance."
        )

    if channel:
        parts.append(f"Originating channel: {channel}.")

    summary = " ".join(parts)
    if snippet:
        summary = f'{summary} Original message: "{snippet}".'
    return _sanitize_summary(summary)


def classify(req: SortTicketRequest) -> SortTicketResponse:
    """Classify a ticket and return the full structured response."""
    message_lc, signals = _gather_signals(req.message)
    case_type, confidence = _pick_case_type(signals)
    severity = _severity_for(case_type, signals, message_lc)
    department = _department_for(case_type, severity)
    human_review = (
        severity == "critical"
        or case_type == "phishing_or_social_engineering"
    )
    summary = _build_summary(case_type, req.message, signals.amount, req.channel)
    return SortTicketResponse(
        ticket_id=req.ticket_id,
        case_type=case_type,
        severity=severity,
        department=department,
        agent_summary=summary,
        human_review_required=human_review,
        confidence=round(confidence, 2),
    )
