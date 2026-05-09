"""CQL filter-condition generation with proper escaping."""

from typing import Any

from core.exceptions import ValidationError

_VALID_OPERATORS: set[str] = {
    "eq",
    "ne",
    "lt",
    "less",
    "lte",
    "le",
    "gt",
    "greater",
    "gte",
    "ge",
    "in",
    "contains",
    "not_contains",
}

_COMPARISON_SYMBOLS: dict[str, str] = {
    "eq": "=",
    "ne": "!=",
    "lt": "<",
    "less": "<",
    "lte": "<=",
    "le": "<=",
    "gt": ">",
    "greater": ">",
    "gte": ">=",
    "ge": ">=",
}


def escape_cql_string(value: str) -> str:
    """Escape single quotes for safe inclusion in CQL string literals."""
    return value.replace("'", "''")


def _validate_column_name(name: str) -> str:
    """Reject empty names and names containing double-quote characters."""
    if not name or '"' in name:
        raise ValidationError(detail=f"Invalid filter property name: '{name}'")
    return name


def generate_filter_condition(
    prop_name: str, operator: str, prop_value: Any
) -> str:
    """Build a single CQL WHERE-clause condition.

    Parameters
    ----------
    prop_name:
        The column / property name to filter on.
    operator:
        One of the supported operators (eq, ne, lt, …, in, contains, not_contains).
    prop_value:
        The value (or list of values for ``in``) to compare against.

    Returns
    -------
    str
        A CQL condition string, or an empty string if the operator is unknown.
    """
    if operator not in _VALID_OPERATORS:
        return ""

    _validate_column_name(prop_name)
    quoted_name = f'"{prop_name}"'

    # --- simple comparison operators ---
    if operator in _COMPARISON_SYMBOLS:
        symbol = _COMPARISON_SYMBOLS[operator]
        if isinstance(prop_value, (int, float)):
            return f"{quoted_name} {symbol} {prop_value}"
        return f"{quoted_name} {symbol} '{escape_cql_string(str(prop_value))}'"

    # --- IN operator ---
    if operator == "in":
        if all(isinstance(v, (int, float)) for v in prop_value):
            values = ", ".join(str(v) for v in prop_value)
        else:
            values = ", ".join(
                f"'{escape_cql_string(str(v))}'" for v in prop_value
            )
        return f"{quoted_name} IN ({values})"

    # --- CONTAINS / NOT CONTAINS ---
    if operator == "contains":
        return f"{quoted_name} CONTAINS '{escape_cql_string(str(prop_value))}'"

    if operator == "not_contains":
        return f"{quoted_name} NOT CONTAINS '{escape_cql_string(str(prop_value))}'"

    return ""
