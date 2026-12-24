# Font coverage — use the shared module, not a list

`/downloads/film29/build/glyph_guard.py` (the UCL lane's stdlib module, copied here) is the check.
It reads the font's own cmap and returns `(text, dropped)`; it replaces meaningful punctuation with the
Arabic comma and drops the rest, and prints what it replaced.

```python
import sys; sys.path.insert(0,'/downloads/film29/build')
from glyph_guard import guard
text, dropped = guard(text, KF)   # KF = the .ttf actually being drawn with
```

Rules that came out of 24 Dec:
- The missing set belongs to the font **file**, not to "the Arabic font". Three lanes, two files, two
  different sets. Never carry another lane's list; run the check on the face you load.
- Run it over what will be **drawn**, never over narration. A script is spoken; false alarms get a real
  check switched off.
- `cards29.py` guards every headline line and every caption plate at build time and raises with the
  beat number, the dropped characters and the font's sha256 prefix.
