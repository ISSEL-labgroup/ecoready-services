"""CQL identifier validation and password strength checking."""

import re

from core.exceptions import ValidationError

MIN_PASSWORD_LENGTH = 8


def validate_cql_identifier(name: str, label: str = "identifier") -> str:
    """Ensure *name* contains only alphanumeric characters, underscores, and hyphens.

    Parameters
    ----------
    name:
        The identifier string to validate.
    label:
        A human-readable label used in error messages (e.g. ``"table"``, ``"keyspace"``).

    Returns
    -------
    str
        The validated *name*, unchanged.

    Raises
    ------
    ValidationError
        If *name* is empty or contains disallowed characters.
    """
    if not name or not name.strip():
        raise ValidationError(detail=f"Empty {label} name is not allowed")
    if not re.fullmatch(r"[a-zA-Z0-9_\-]+", name):
        raise ValidationError(
            detail=(
                f"Invalid {label} name '{name}': only alphanumeric characters, "
                "underscores, and hyphens are allowed"
            )
        )
    return name


def validate_password_strength(password: str) -> str:
    """Check that *password* meets minimum complexity requirements.

    The password must contain at least:
    - 8 characters
    - one uppercase letter
    - one lowercase letter
    - one digit
    - one special character

    Returns
    -------
    str
        The validated *password*, unchanged.

    Raises
    ------
    ValidationError
        If one or more requirements are not met.
    """
    errors: list[str] = []
    if len(password) < MIN_PASSWORD_LENGTH:
        errors.append(f"at least {MIN_PASSWORD_LENGTH} characters")
    if not re.search(r"[A-Z]", password):
        errors.append("an uppercase letter")
    if not re.search(r"[a-z]", password):
        errors.append("a lowercase letter")
    if not re.search(r"\d", password):
        errors.append("a digit")
    if not re.search(r'[!@#$%^&*(),.?\":{}|<>\-_=+\[\]\\;\'/`~]', password):
        errors.append("a special character")
    if errors:
        raise ValidationError(
            detail=f"Password must contain {', '.join(errors)}"
        )
    return password


def contains_special_characters(
    s: str,
    allow_spaces: bool = True,
    allow_underscores: bool = True,
    allow_special_chars: bool = True,
) -> bool:
    """Return ``True`` if *s* contains characters outside the allowed set.

    Parameters
    ----------
    s:
        The string to inspect.
    allow_spaces:
        Whether spaces are considered acceptable.
    allow_underscores:
        Whether underscores are considered acceptable.
    allow_special_chars:
        When ``True`` the only character explicitly rejected is ``$``.

    Returns
    -------
    bool
        ``True`` if disallowed characters are found (or the string is blank).
    """
    if s.strip() == "":
        return True
    if "$" in s:
        return True
    if allow_special_chars:
        return False

    if allow_underscores:
        pattern = r"[^a-zA-Z0-9_ ]" if allow_spaces else r"[^a-zA-Z0-9_]"
    else:
        pattern = r"[^a-zA-Z0-9 ]" if allow_spaces else r"[^a-zA-Z0-9]"

    return bool(re.search(pattern, s))
