"""Validate and copy the A-to-B handover contract and encode replay identities."""
import json
import math
import re
from decimal import Decimal

MAX_REVISION = 2**53 - 1


def nonblank(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a nonblank string.")


def revision(value):
    if type(value) is not int or not 1 <= value <= MAX_REVISION:
        raise ValueError("Revision must be a positive safe integer.")


def _choice(value, choices):
    if value not in choices:
        raise ValueError(f"Expected one of: {', '.join(choices)}.")
    return value


def _nullable_string(source, key):
    if key not in source or not isinstance(source[key], (str, type(None))):
        raise ValueError(f"{key} must be a string or null.")
    return source[key]


def parse_handover_input(value):
    if not isinstance(value, dict):
        raise ValueError("Expected an object.")
    nonblank(value.get("incidentId"), "incidentId")
    revision(value.get("incidentRevision"))
    mode = _choice(value.get("handoverMode"), ("communicationAndReview", "reviewOnly"))
    source = value.get("handover")
    if not isinstance(source, dict):
        raise ValueError("Expected an object.")
    handover = {k: _nullable_string(source, k)
                for k in ("productId", "producerId", "notificationResultsRef")}
    for key, choices in {
        "orderLookupStatus": ("matched", "noMatches", "failed", "notRun"),
        "riskFinding": ("confirmed", "noRisk", "undetermined"),
        "saleStatus": ("available", "suspended", "unknown"),
    }.items():
        handover[key] = _choice(source.get(key), choices)
    if not isinstance(source.get("findings"), str):
        raise ValueError("findings must be a string.")
    handover["findings"] = source["findings"]
    for key in ("evidenceReferences", "uncertainties", "outstandingActions"):
        items = source.get(key)
        if not isinstance(items, list) or not all(isinstance(item, str) for item in items):
            raise ValueError(f"{key} must be an array of strings.")
        handover[key] = list(items)
    links = source.get("orderLinks")
    if not isinstance(links, list):
        raise ValueError("orderLinks must be an array.")
    handover["orderLinks"] = []
    for link in links:
        if not isinstance(link, dict) or not isinstance(link.get("orderId"), str):
            raise ValueError("Invalid order link.")
        handover["orderLinks"].append({"orderId": link["orderId"],
                                      "fulfilmentStatus": _nullable_string(link, "fulfilmentStatus")})
    return {"incidentId": value["incidentId"], "incidentRevision": value["incidentRevision"],
            "handoverMode": mode, "handover": handover}


def _json_number(value):
    # Match JSON.stringify's IEEE-754 decimal representation for shared hashes.
    if type(value) is int and abs(value) <= MAX_REVISION:
        return str(value)
    try:
        number = float(value)
    except OverflowError as error:
        raise ValueError("Expected finite JSON data.") from error
    if not math.isfinite(number) or (type(value) is int and number != value):
        raise ValueError("Expected a finite representable JSON number.")
    if number == 0:
        return "0"
    shortest = Decimal(repr(number))
    if 1e-6 <= abs(number) < 1e21:
        fixed = format(shortest, "f")
        return fixed.rstrip("0").rstrip(".") if "." in fixed else fixed
    mantissa, exponent = format(shortest.normalize(), "e").split("e")
    return f"{mantissa}e{int(exponent):+d}"


def canonical_json(value):
    """Canonical JSON shared with the TypeScript operation IDs and persisted requests."""
    if value is None or type(value) is bool:
        return json.dumps(value)
    if type(value) is str:
        quoted = json.dumps(value, ensure_ascii=False)
        return re.sub(r"[\ud800-\udfff]", lambda m: f"\\u{ord(m[0]):04x}", quoted)
    if type(value) in (int, float):
        return _json_number(value)
    if type(value) is list:
        return "[" + ",".join(canonical_json(item) for item in value) + "]"
    if type(value) is dict and all(type(key) is str for key in value):
        keys = sorted(value, key=lambda key: key.encode("utf-16-be", "surrogatepass"))
        return "{" + ",".join(canonical_json(k) + ":" + canonical_json(value[k]) for k in keys) + "}"
    raise ValueError("Expected finite JSON data.")
