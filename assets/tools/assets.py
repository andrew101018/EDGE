"""Loader for the EDGE assets, repo layout.

كل أصل بيتحمّل من مساره جوه الريبو، ولو مش موجود البناء بيقف ويقول اسم الملف.
مفيش سكيب صامت.
"""
import json, os

class AssetMissing(Exception):
    """الأصل مش موجود أو ناقص. البناء بيتوقف."""

ROOT = os.environ.get("EDGE_ASSETS", os.getcwd())
PATHS = {
    "hooks": os.path.join(ROOT, "assets", "hooks", "hooks.json"),
    "stills": os.path.join(ROOT, "assets", "stills", "index.json"),
    "moves": os.path.join(ROOT, "assets", "motion", "moves.json"),
}
CANVASES = ("16x9", "9x16")

def _load(kind):
    p = PATHS[kind]
    if not os.path.exists(p):
        raise AssetMissing("%s: الأصل مش موجود على المسار %s" % (kind, p))
    with open(p, encoding="utf-8") as f:
        return json.load(f)

def load_hooks():
    d = _load("hooks")
    hooks = d.get("hooks") or []
    if not hooks:
        raise AssetMissing("hooks: الملف موجود ومفيهوش ولا هوك")
    for h in hooks:
        if not (h.get("id") and h.get("type") and h.get("line")):
            raise AssetMissing("hooks: هوك ناقص الحقول: %r" % (h,))
    return d

def load_stills():
    d = _load("stills")
    images = d.get("images") or []
    if not images:
        raise AssetMissing("stills: الملف موجود ومفيهوش ولا صورة")
    for e in images:
        if not e.get("licence") or not e.get("file") or not e.get("release_asset"):
            raise AssetMissing("stills: صورة بدون ترخيص أو ملف أو أصل في الريلز: %s" % e.get("file", "?"))
    return d

EASTERN = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")

def western(s):
    """كل رقم على أي سطح EDGE غربي. التحويل هنا مش في اللي فاكره."""
    return str(s).translate(EASTERN)

def has_eastern(s):
    return any(ch in "٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹" for ch in str(s))

def resolve_still(row, stills_dir=None):
    """مسار الصورة بعد التنزيل. لو مش موجودة، البناء بيقف هنا مش بيكمّل بكارت."""
    stills_dir = stills_dir or os.environ.get("EDGE_STILLS_DIR") or os.path.join(
        ROOT, "assets", "stills", "files", row["subject"])
    if not stills_dir:
        raise AssetMissing("stills: EDGE_STILLS_DIR مش متحدد، فمفيش مكان للصور")
    p = os.path.join(stills_dir, row["release_asset"])
    if not os.path.exists(p):
        raise AssetMissing("stills: الأصل %s مش متنزّل في %s" % (row["release_asset"], stills_dir))
    return p

def load_moves():
    d = _load("moves")
    ids = {m["id"] for m in d.get("moves") or []}
    for need in ("photo-mark-16x9", "photo-mark-9x16"):
        if need not in ids:
            raise AssetMissing("moves: الحركة %s مش موجودة" % need)
    if not d.get("anchors"):
        raise AssetMissing("moves: مفيش مراسي، والشورت ممكن ياخد مرساة الفيلم")
    return d

def motion(canvas):
    """مرساة الحركة للكانفاس المطلوب. الكانفاس إجباري، والمرساة الغايبة خطأ مش افتراضي."""
    if canvas not in CANVASES:
        raise AssetMissing("moves: كانفاس غير معروف %r، لازم واحد من %s" % (canvas, CANVASES))
    anchors = load_moves().get("anchors") or {}
    if canvas not in anchors:
        raise AssetMissing("moves: مفيش مرساة للكانفاس %s في جدول الحركات" % canvas)
    a = anchors[canvas]
    for k in ("x", "y", "mark_w"):
        if k not in a:
            raise AssetMissing("moves: مرساة %s ناقصة %s" % (canvas, k))
    return a
