"""Make a video public without dropping the fields nobody asked about.

Why this exists (25 December 2026): three upload workflows published a video with

    {"id": vid, "status": {"privacyStatus": "public"}}

and a status PUT replaces the status object, so every video they published came back with
embeddable, publicStatsViewable, publishAt and containsSyntheticMedia cleared. That is how 31
videos lost their flags for three weeks, and it is why the repair kept coming undone: the next
publish through one of those workflows wiped the fix.

The shape of the fix is the same one yt-status-whole.yml and yt-update.yml already use: read
the current status, keep every writable field it has, change only the one field you mean to
change, send the whole object, and fail when the echo disagrees.

Two functions, no I/O, so both can be tested without a network:

  merge(current, overrides)
      the status object to send: every writable field present in current, then the overrides.

  check_echo(sent, echo, fields=("embeddable", "publicStatsViewable", "publishAt"))
      the fields that must survive the write. Raises SystemExit naming the field that did not,
      because a silent drop is exactly the failure this module exists to stop.
"""

WRITABLE = ["privacyStatus", "license", "embeddable", "publicStatsViewable",
            "selfDeclaredMadeForKids", "madeForKids", "publishAt",
            "containsSyntheticMedia"]

# videos.list does not return these, so a polled read cannot confirm them; only the echo can.
WRITE_ONLY = ["containsSyntheticMedia"]

# The fields a caller is most likely to lose by sending a partial body.
KEEP = ["embeddable", "publicStatsViewable", "publishAt"]


def merge(current, overrides):
    """Every writable field the read returned, with the overrides applied on top."""
    send = {k: current[k] for k in WRITABLE if k in current}
    send.update(overrides)
    return send


def check_echo(sent, echo, fields=None):
    """Fail, naming the field, when the write's own echo lost something it was sent."""
    for k in (fields or KEEP):
        if k in sent and echo.get(k) != sent[k]:
            raise SystemExit("STATUS_DROPPED %s wanted %r got %r" % (k, sent[k], echo.get(k)))
    for k, v in sent.items():
        if k in WRITE_ONLY:
            if echo.get(k) != v:
                raise SystemExit("STATUS_DROPPED %s wanted %r got %r (write-only field, echo is "
                                 "the only evidence)" % (k, v, echo.get(k)))
    return True


def describe(sent):
    """The one line worth printing: what was kept alongside the change."""
    return ",".join(sorted(k for k in sent if k != "privacyStatus"))
