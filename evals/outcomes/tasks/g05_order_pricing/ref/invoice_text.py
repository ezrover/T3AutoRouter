"""Plain-text invoice.

fmt_cents(cents) -> "$12.50" (negative: "-$1.00"; no thousands separator)

render_invoice(lines) -> str
  lines: list of (description, qty, unit_cents). One text line per entry, then a rule
  of dashes, then a TOTAL line, each ended by "\n". Layout (total width 51):
    description cut to 24 chars and left-aligned in 24, space, qty right-aligned in 3,
    " x ", unit price right-aligned in 8, " = ", line total right-aligned in 9.
    Rule: 51 dashes. TOTAL line: "TOTAL" left-aligned in 42, the grand total right-
    aligned in 9.

Required change: render_invoice(lines, width=51, currency="$"):
  * width is the total line width; the description column is width - 27 characters
    wide (so 24 at the default). width < 35 raises ValueError.
  * currency replaces "$" in every amount ("EUR 12.50", "-EUR 1.00").
  * With the defaults the output is byte-for-byte what it is today.
"""


def fmt_cents(cents, currency="$"):
    sign = "-" if cents < 0 else ""
    return f"{sign}{currency}{abs(cents) // 100}.{abs(cents) % 100:02d}"


def render_invoice(lines, width=51, currency="$"):
    if width < 35:
        raise ValueError("width must be at least 35")
    dw = width - 27
    out = []
    grand = 0
    for desc, qty, unit in lines:
        total = qty * unit
        grand += total
        out.append(f"{desc[:dw]:<{dw}} {qty:>3} x {fmt_cents(unit, currency):>8} = "
                   f"{fmt_cents(total, currency):>9}\n")
    out.append("-" * width + "\n")
    out.append(f"{'TOTAL':<{width - 9}}{fmt_cents(grand, currency):>9}\n")
    return "".join(out)
