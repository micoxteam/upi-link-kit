"""UPI link building, parsing and validation. Stdlib only, fully offline.

Validation is *format* validation: a well-formed VPA (payee@handle) is not
proof that the handle belongs to the person named in the link. The payee's
UPI app shows the registered name before a payment is confirmed — that
check stays with the payer.
"""

from __future__ import annotations

import re
import urllib.parse
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

# Handles in wide use across Indian PSP apps. Unknown handles are a warning,
# not an error: new PSPs appear, and rejecting them would make the tool stale.
KNOWN_HANDLES = {
    "ybl", "okaxis", "okhdfcbank", "okicici", "oksbi", "axl", "paytm",
    "upi", "sbi", "icici", "hdfcbank", "kotak", "axisbank", "cnrb",
    "idfcfirst", "freecharge", "waicici", "okbizaxis", "apl", "raeb",
    "sliceaxis", "sliceicici", "gpay", "yapl", "okhdfc", "rbl",
    "equitas", "indus", "federal", "jkb", "kvb", "sarswat",
}

_VPA_RE = re.compile(r"^([A-Za-z0-9._-]{2,64})@([A-Za-z][A-Za-z0-9]{1,31})$")
_TXN_REF_RE = re.compile(r"^[A-Za-z0-9]{1,35}$")

# Standard per-transaction UPI limit for most payers; specific merchant
# categories (hospitals, education, ...) may go higher inside the app.
STANDARD_LIMIT = Decimal("100000")
MAX_AMOUNT = Decimal("1000000")
MAX_NOTE_LEN = 80


@dataclass
class Validation:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors

    def extend(self, other: "Validation") -> None:
        self.errors += other.errors
        self.warnings += other.warnings


def validate_vpa(vpa: str) -> Validation:
    """Validate a Virtual Payment Address like `shop@okhdfcbank`."""
    result = Validation()
    vpa = (vpa or "").strip()
    match = _VPA_RE.match(vpa)
    if not match:
        result.errors.append(
            f"invalid VPA {vpa!r}: expected <letters-or-digits>@<bank-handle>, "
            "e.g. shop@okhdfcbank"
        )
        return result
    local, handle = match.groups()
    if local.startswith((".", "-", "_")) or local.endswith((".", "-", "_")):
        result.errors.append(f"invalid VPA {vpa!r}: local part must not start/end with . - _")
    if ".." in local:
        result.errors.append(f"invalid VPA {vpa!r}: local part must not contain '..'")
    if handle.lower() not in KNOWN_HANDLES:
        result.warnings.append(
            f"unknown handle @{handle.lower()} — not in the known-PSP list; "
            "verify it in your UPI app before paying"
        )
    return result


def validate_amount(amount: str | Decimal) -> Validation:
    """Validate a rupee amount: positive, max 2 decimal places, sane bounds."""
    result = Validation()
    try:
        value = Decimal(str(amount))
    except InvalidOperation:
        result.errors.append(f"invalid amount {amount!r}: not a number")
        return result
    if value <= 0:
        result.errors.append("invalid amount: must be greater than 0")
    if value > MAX_AMOUNT:
        result.errors.append(
            f"invalid amount: {value} exceeds the maximum this tool emits "
            f"(Rs {MAX_AMOUNT:,.0f})"
        )
    if -value.as_tuple().exponent > 2:
        result.errors.append(f"invalid amount {amount!r}: more than 2 decimal places")
    if value > STANDARD_LIMIT:
        result.warnings.append(
            f"amount Rs {value:,.0f} is above the standard Rs 1,00,000 "
            "per-transaction UPI limit; the payer's app may reject it "
            "(some merchant categories allow higher)"
        )
    return result


def _format_amount(amount: str | Decimal) -> str:
    return f"{Decimal(str(amount)):.2f}"


def check_txn_ref(txn_ref: str) -> Validation:
    result = Validation()
    if not _TXN_REF_RE.match(txn_ref or ""):
        result.errors.append(
            f"invalid transaction ref {txn_ref!r}: 1-35 letters/digits only"
        )
    return result


def build_upi_link(
    payee_vpa: str,
    payee_name: str | None = None,
    amount: str | Decimal | None = None,
    note: str | None = None,
    txn_ref: str | None = None,
    currency: str = "INR",
) -> tuple[str, Validation]:
    """Build a `upi://pay?...` link. Raises ValueError on invalid input.

    Returns (link, validation) — warnings (unknown handle, amount above
    the standard limit) ride along instead of failing the build.
    """
    validation = validate_vpa(payee_vpa)
    if currency.upper() != "INR":
        validation.errors.append(f"unsupported currency {currency!r}: UPI links use INR")
    if payee_name is not None and not payee_name.strip():
        validation.errors.append("payee name must not be blank")
    if note is not None and len(note) > MAX_NOTE_LEN:
        validation.errors.append(f"note is longer than {MAX_NOTE_LEN} characters")
    if amount is not None:
        validation.extend(validate_amount(amount))
    if txn_ref is not None:
        validation.extend(check_txn_ref(txn_ref))
    if not validation.ok:
        raise ValueError("; ".join(validation.errors))

    params = [("pa", payee_vpa.strip().lower())]
    if payee_name:
        params.append(("pn", payee_name.strip()))
    if amount is not None:
        params.append(("am", _format_amount(amount)))
    params.append(("cu", "INR"))
    if note:
        params.append(("tn", note.strip()))
    if txn_ref:
        params.append(("tr", txn_ref.strip()))
    query = urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
    return f"upi://pay?{query}", validation


@dataclass
class ParsedLink:
    payee_vpa: str | None = None
    payee_name: str | None = None
    amount: str | None = None
    currency: str | None = None
    note: str | None = None
    txn_ref: str | None = None
    extras: dict = field(default_factory=dict)
    validation: Validation = field(default_factory=Validation)

    @property
    def ok(self) -> bool:
        return self.validation.ok

    def to_dict(self) -> dict:
        return {
            "payee_vpa": self.payee_vpa,
            "payee_name": self.payee_name,
            "amount": self.amount,
            "currency": self.currency,
            "note": self.note,
            "txn_ref": self.txn_ref,
            "extras": self.extras,
            "valid": self.ok,
            "errors": self.validation.errors,
            "warnings": self.validation.warnings,
        }


_KNOWN_PARAMS = {"pa", "pn", "am", "cu", "tn", "tr"}


def parse_upi_link(text: str) -> ParsedLink:
    """Parse and validate a UPI link. Never raises; problems land in .validation.

    Duplicate parameters (e.g. two `pa=`) are an error — that is how a
    tampered link tries to point one QR at two different payees.
    """
    parsed = ParsedLink()
    raw = (text or "").strip()
    if not raw:
        parsed.validation.errors.append("empty link")
        return parsed
    if "://" in raw and not raw.lower().startswith("upi://pay"):
        parsed.validation.errors.append(
            "not a UPI payment link: scheme must be upi://pay"
        )
        return parsed
    if raw.lower().startswith("upi://pay"):
        raw = raw[len("upi://pay"):]
    query = raw[1:] if raw.startswith("?") else raw
    if not query:
        parsed.validation.errors.append("UPI link has no parameters")
        return parsed

    seen: dict[str, str] = {}
    for key, value in urllib.parse.parse_qsl(query, keep_blank_values=True):
        key = key.lower()
        if key in seen:
            parsed.validation.errors.append(f"duplicate parameter {key!r} in UPI link")
            continue
        seen[key] = value

    parsed.payee_vpa = seen.get("pa")
    parsed.payee_name = seen.get("pn")
    parsed.amount = seen.get("am")
    parsed.currency = seen.get("cu")
    parsed.note = seen.get("tn")
    parsed.txn_ref = seen.get("tr")
    parsed.extras = {k: v for k, v in seen.items() if k not in _KNOWN_PARAMS}

    if not parsed.payee_vpa:
        parsed.validation.errors.append("missing payee VPA (pa=...) in UPI link")
    else:
        parsed.validation.extend(validate_vpa(parsed.payee_vpa))
    if parsed.amount is not None:
        parsed.validation.extend(validate_amount(parsed.amount))
    if parsed.currency is not None and parsed.currency.upper() != "INR":
        parsed.validation.errors.append(
            f"unsupported currency {parsed.currency!r}: UPI links use INR"
        )
    if parsed.txn_ref is not None:
        parsed.validation.extend(check_txn_ref(parsed.txn_ref))
    if not parsed.payee_name:
        parsed.validation.warnings.append(
            "no payee name (pn=...) — the payer cannot verify who they are paying"
        )
    return parsed
