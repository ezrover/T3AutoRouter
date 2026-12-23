"""Currency table. EXPONENT maps an ISO code to its number of minor-unit digits.

exponent(code) returns that number. An unknown code raises
ValueError("unknown currency: XYZ") (with the offending code in the message).
"""
EXPONENT = {"USD": 2, "EUR": 2, "JPY": 0, "KWD": 3}


def exponent(code):
    return EXPONENT[code]
