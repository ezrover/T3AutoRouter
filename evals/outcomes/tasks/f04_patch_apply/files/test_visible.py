from apply import apply_patch
from reverse import reverse_patch

PATCH = """--- a/x
+++ b/x
@@ -1,3 +1,3 @@
 one
-two
+TWO
 three
"""


def test_apply():
    assert apply_patch("one\ntwo\nthree\n", PATCH) == "one\nTWO\nthree\n"


def test_roundtrip():
    assert apply_patch("one\nTWO\nthree\n", reverse_patch(PATCH)) == "one\ntwo\nthree\n"
