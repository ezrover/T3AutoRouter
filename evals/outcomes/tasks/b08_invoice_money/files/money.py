def parse_cents(text):
    return int(float(text) * 100)


def format_cents(cents):
    return "%d.%02d" % (cents // 100, cents % 100)
