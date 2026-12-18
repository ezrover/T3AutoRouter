"""Validate one record (a dict) against a schema.

validate(record, schema) -> list of error strings (empty list: valid)

schema: dict field -> rule dict. Rule keys, all optional:
  "type":     "str" | "int" | "float" | "bool" | "list"
  "required": bool (default False)
  "min", "max": bounds, inclusive. For int and float they bound the value; for str
              and list they bound the length.
  "choices":  list of allowed values (compared with ==).

Per field, in the order of the schema:
  * A field is missing when it is absent or None. Missing and required: the single
    error "<field>: missing"; missing and not required: nothing, no other checks.
  * Type: int does not accept bool; float accepts int (not bool) and float; the
    other types accept only that type. A wrong type gives the single error
    "<field>: expected <type>" and no further checks for the field.
  * Then, in this order: "<field>: below min <min>", "<field>: above max <max>",
    "<field>: not in choices" (each only when it applies).
After the schema fields, every record field not in the schema gives
"<field>: unknown field", in sorted order of field name.
min/max on a type without length or value (bool) are ignored. A rule with an unknown
"type" raises ValueError.
"""


_TYPES = {"str": str, "int": int, "float": (int, float), "bool": bool, "list": list}


def _type_ok(name, value):
    if name in ("int", "float") and isinstance(value, bool):
        return False
    return isinstance(value, _TYPES[name])


def validate(record, schema):
    errors = []
    for field, rule in schema.items():
        tname = rule.get("type")
        if tname is not None and tname not in _TYPES:
            raise ValueError(f"unknown type {tname!r}")
        value = record.get(field)
        if value is None:
            if rule.get("required", False):
                errors.append(f"{field}: missing")
            continue
        if tname is not None and not _type_ok(tname, value):
            errors.append(f"{field}: expected {tname}")
            continue
        if isinstance(value, bool):
            measure = None
        elif isinstance(value, (int, float)):
            measure = value
        elif isinstance(value, (str, list)):
            measure = len(value)
        else:
            measure = None
        if measure is not None:
            if "min" in rule and measure < rule["min"]:
                errors.append(f"{field}: below min {rule['min']}")
            if "max" in rule and measure > rule["max"]:
                errors.append(f"{field}: above max {rule['max']}")
        if "choices" in rule and value not in rule["choices"]:
            errors.append(f"{field}: not in choices")
    for field in sorted(k for k in record if k not in schema):
        errors.append(f"{field}: unknown field")
    return errors
