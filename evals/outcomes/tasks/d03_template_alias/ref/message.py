"""A Message is one concrete notification built from a Template."""


class Message:
    def __init__(self, template, ctx):
        self.template_name = template.name
        self.subject = template.subject.format(**ctx)
        self.body = template.body.format(**ctx)
        self.recipients = list(template.recipients)
        self.headers = dict(template.headers)

    def add_recipients(self, addrs):
        """Append addresses, then drop duplicates.

        Duplicates are detected case-insensitively; the first spelling and the
        original order are kept. `addrs` must not be modified."""
        seen, out = set(), []
        for a in self.recipients + list(addrs):
            if a.lower() not in seen:
                seen.add(a.lower())
                out.append(a)
        self.recipients = out
        return self
