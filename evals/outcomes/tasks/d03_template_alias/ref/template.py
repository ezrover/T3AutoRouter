"""Notification templates.

A Template is a value: once built, nothing a caller does to the lists/dicts it
passed in, or to a Message made from it, may change it. `recipients` and
`headers` are always stored as private copies (a plain list and a plain dict).

derive(name, **changes) builds a child template. Each given field replaces the
parent's value, except `headers`, which is merged key by key on top of the
parent's headers (child wins). The parent is never modified, and later changes
to the parent do not show up in an already-derived child.
Unknown field names raise TypeError.
"""


class Template:
    FIELDS = ("subject", "body", "recipients", "headers")

    def __init__(self, name, subject, body="", recipients=(), headers=None):
        self.name = name
        self.subject = subject
        self.body = body
        self.recipients = list(recipients)
        self.headers = dict(headers) if headers is not None else {}

    def derive(self, name, **changes):
        unknown = set(changes) - set(self.FIELDS)
        if unknown:
            raise TypeError(f"unknown fields: {sorted(unknown)}")
        headers = dict(self.headers)
        headers.update(changes.get("headers", {}))
        return Template(
            name,
            changes.get("subject", self.subject),
            changes.get("body", self.body),
            changes.get("recipients", self.recipients),
            headers,
        )
