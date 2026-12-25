"""The two checks every YouTube write needs, in one place.

Why this exists (25 December 2026): a read taken immediately after a write returned the
old value four times in one day - YouTube's snippet after a description update, YouTube's
snippet after a title update, the GitHub contents API after a commit, and
raw.githubusercontent after a push. Each workflow had its own workaround, and one of them
(set-yt-description) was fixed before the next one hit the same wall. This module is that
fix once, so a green run means the change is visible and a red run means it is not.

Two separate jobs:

  check_digits(text)  the rule check, run BEFORE the write. A write-then-read check proves
                      the write, not the rule: on 25 December it certified a title that
                      carried ٢٨ in it, which is exactly what the rule forbids.

  verify(read, want)  the confirmation, run AFTER the write. Polls the read with a short
                      backoff and reports one of three states, because the interesting case
                      is not pass or fail - it is the echo being right while the read never
                      catches up:

                        matched     the read returned the expected value
                        echo_only   the write's own echo was right, the read never caught up
                        no_match    neither the echo nor the read agreed

Usage in a workflow step:

    import sys; sys.path.insert(0, "scripts")
    from yt_verify import check_digits, verify

    check_digits(new_title, "the title")            # before the PUT
    res = verify(lambda: read_title(vid), new_title, echo=echo_title, label="title")
    if res != "matched":
        raise SystemExit("TITLE_NOT_CONFIRMED %s" % res)
"""
import time

ARABIC_INDIC = "٠١٢٣٤٥٦٧٨٩"
EXTENDED_ARABIC_INDIC = "۰۱۲۳۴۵۶۷۸۹"


def check_digits(text, where="this text"):
    """Refuse Arabic-Indic numerals. EDGE writes Western digits in every field.

    بالمصدر is not covered by that rule, and nothing in this repo writes to it.
    """
    found = sorted({c for c in str(text) if c in ARABIC_INDIC or c in EXTENDED_ARABIC_INDIC})
    if found:
        raise SystemExit("DIGITS_NOT_WESTERN %s carries %s; EDGE writes Western digits in "
                         "every field - cards, titles, descriptions and captions"
                         % (where, " ".join(found)))
    return True


def verify(read, want, echo=None, attempts=4, delay=4.0, label="value"):
    """Poll read() until it returns want. Returns 'matched', 'echo_only' or 'no_match'.

    read   a callable returning the current value (a fresh GET each time)
    want   the value the write asked for
    echo   the value the write's own response carried, when the API returns one
    """
    last = None
    for i in range(1, attempts + 1):
        if i > 1:
            time.sleep(delay)
        try:
            last = read()
        except Exception as e:                      # a failed read is not a match
            print("verify %s attempt %d: read failed (%s)" % (label, i, type(e).__name__), flush=True)
            continue
        print("verify %s attempt %d: %r" % (label, i, last), flush=True)
        if last == want:
            print("verify %s: matched on attempt %d" % (label, i), flush=True)
            return "matched"

    if echo is not None and echo == want:
        print("verify %s: echo_only - the write's echo carried the value and %d reads over "
              "~%ds never did; the write landed but the read is not showing it"
              % (label, attempts, int(delay * (attempts - 1))), flush=True)
        return "echo_only"

    print("verify %s: no_match - wanted %r, last read %r, echo %r"
          % (label, want, last, echo), flush=True)
    return "no_match"
