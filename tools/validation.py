"""Shared validation utilities for ArchAI.

Centralizes dimension and filename validation logic to ensure consistency
across the registry and tool implementations.
"""

import math
import re
from pathlib import Path
from typing import Any, Dict

# Maximum dimension limit - software safety limit, not an architectural regulation
MAX_DIMENSION = 10000  # feet

# Windows reserved filenames (with or without extension)
WINDOWS_RESERVED = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


class ValidationError(ValueError):
    """Raised when validation fails."""
    pass


def validate_dimension(name: str, value: Any) -> float:
    """Validate a dimension value (width/length).

    Args:
        name: Parameter name for error messages
        value: Value to validate

    Returns:
        Validated float value

    Raises:
        ValidationError: If value is invalid
    """
    # Reject booleans explicitly (bool is subclass of int)
    if isinstance(value, bool):
        raise ValidationError(f"{name}: expected number, got boolean")

    # Must be numeric
    if not isinstance(value, (int, float)):
        raise ValidationError(f"{name}: expected number, got {type(value).__name__}")

    # Must be finite (rejects NaN, inf, -inf)
    if not math.isfinite(value):
        raise ValidationError(f"{name}: must be a finite number")

    # Must be positive
    if value <= 0:
        raise ValidationError(f"{name}: must be positive (got {value})")

    # Must not exceed maximum
    if value > MAX_DIMENSION:
        raise ValidationError(f"{name}: unreasonably large (max {MAX_DIMENSION} feet)")

    return float(value)


def validate_room_name(name: Any) -> str:
    """Validate a room name.

    Args:
        name: Name to validate

    Returns:
        Validated string (stripped)

    Raises:
        ValidationError: If name is invalid
    """
    if not isinstance(name, str):
        raise ValidationError(f"name: expected string, got {type(name).__name__}")

    if not name.strip():
        raise ValidationError("name: cannot be empty")

    if len(name) > 100:
        raise ValidationError("name: too long (max 100 chars)")

    return name.strip()


def sanitize_filename(name: str) -> str:
    """Sanitize room name for use as a filename.

    Handles:
    - Windows reserved names (CON, PRN, AUX, NUL, COM1-9, LPT1-9)
    - Invalid characters (< > : " / \ | ? * and control chars)
    - Trailing periods and spaces
    - Empty sanitized names
    - Directory traversal attempts

    Args:
        name: Room name to sanitize

    Returns:
        Sanitized filename (without extension)
    """
    # Replace invalid characters with underscore
    # Includes: < > : " / \ | ? * and control characters (0x00-0x1f)
    sanitized = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', name)

    # Strip whitespace and trailing periods (Windows doesn't allow trailing . or space)
    sanitized = sanitized.strip('. ')

    # Handle empty result
    if not sanitized:
        sanitized = "room"

    # Handle Windows reserved names (case-insensitive, with or without extension)
    # Check base name without extension
    base_name = sanitized.split('.')[0].upper()
    if base_name in WINDOWS_RESERVED:
        sanitized = f"_{sanitized}"

    # Limit length (leaving room for extension and counter suffix)
    if len(sanitized) > 50:
        sanitized = sanitized[:50]

    return sanitized


def validate_output_path(output_dir: Path, file_path: Path) -> None:
    """Ensure output path is within the designated output directory.

    Args:
        output_dir: Designated output directory
        file_path: Proposed file path

    Raises:
        ValidationError: If path attempts directory traversal
    """
    try:
        file_path.resolve().relative_to(output_dir.resolve())
    except ValueError:
        raise ValidationError("File path attempts directory traversal")