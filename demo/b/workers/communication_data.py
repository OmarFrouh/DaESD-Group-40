"""Stable identities shared by communication, review and the simulator."""

import hashlib
from case_data import canonical_json


def reference(prefix, identity):
    digest = hashlib.sha256(canonical_json(identity).encode("utf-8")).hexdigest()
    return f"{prefix}-{digest}"


def order_links(links):
    unique = {}
    for link in links:
        key, status = link["orderId"], link["fulfilmentStatus"]
        if key in unique and unique[key] != status:
            raise ValueError("Conflicting duplicate order links.")
        unique[key] = status
    return [{"orderId": key, "fulfilmentStatus": unique[key]} for key in sorted(unique)]


def concern_key(handover):
    identity = {key: handover[key] for key in ("productId", "riskFinding", "findings")}
    for key in ("evidenceReferences", "uncertainties"):
        identity[key] = sorted(set(handover[key]))
    return reference("CONCERN", identity)
