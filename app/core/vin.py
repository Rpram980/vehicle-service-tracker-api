"""VIN normalisation and format validation."""

import re

_VIN_RE = re.compile(r"^[A-HJ-NPR-Z0-9]{17}$")  # I, O and Q are never used in VINs


def is_valid_vin(vin: str) -> bool:
    """Return True if ``vin`` is 17 characters of the allowed VIN alphabet."""
    return bool(_VIN_RE.match(vin))


def normalize_vin(vin: str) -> str:
    """Strip and upper-case a VIN; raise ``ValueError`` if its format is invalid."""
    cleaned = vin.strip().upper()
    if not is_valid_vin(cleaned):
        raise ValueError("VIN must be 17 characters (A-Z, 0-9, excluding I, O and Q)")
    return cleaned
