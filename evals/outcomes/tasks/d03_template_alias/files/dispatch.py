"""Send notifications through an outbox (any object with .append(message))."""
from message import Message


def send(registry, outbox, name, ctx, extra_recipients=()):
    """Build a Message from template `name`, add `extra_recipients`, append it
    to `outbox` and return it. The registered template stays unchanged."""
    msg = Message(registry.get(name), ctx)
    msg.add_recipients(extra_recipients)
    msg.headers["X-Template"] = name
    outbox.append(msg)
    return msg
