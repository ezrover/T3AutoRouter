"""Remove sensitive values from a log message.

redact(text) -> str. Three rules, applied in this order:

1. Secrets. A key (case-insensitive, whole word) of token, password, passwd,
   secret, api_key or apikey, then optional spaces, "=" or ":", optional spaces,
   then a value (the run of characters up to whitespace, "," or ";"). The value is
   replaced by "***"; the key and separator stay as written.
   "password=abc, user=bob" -> "password=***, user=bob". "access_token=x" and
   "mytoken=x" are NOT secrets (the key must be the whole word).
2. Emails. local@example.com, local made of letters, digits and . _ % + -, domain
   labels of letters, digits and "-", TLD of 2+ letters, becomes "<email>".
   A trailing "." that ends a sentence is left alone ("a@example.com." -> "<email>.").
3. IPv4 addresses: four dot-separated numbers 0 to 255 (1 to 3 digits each)
   become "<ip>". Not part of a longer dotted/digit run: "1.2.3.4.5", "256.1.1.1"
   and "11.22.33.444" are left alone; "203.0.113.1:8080" -> "<ip>:8080".
Text with none of these is returned unchanged.
"""


def redact(text):
    raise NotImplementedError
