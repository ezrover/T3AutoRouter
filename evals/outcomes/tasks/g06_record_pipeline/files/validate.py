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


def validate(record, schema):
    raise NotImplementedError
