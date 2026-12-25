"""حارس المكتبة: بيفصل الصور عن الفجوات، وبيمنع أي صف صورة من غير ترخيص."""
import json, sys

IMAGE_ONLY = {"licence", "licence_url", "file", "local", "page", "author", "bytes", "width", "height"}
GAP_ONLY = {"queries", "reason", "answer", "decision"}

def check(path="index.json"):
    d = json.load(open(path, encoding="utf-8"))
    errors = []
    images, gaps = d.get("images", []), d.get("gaps", [])
    if d.get("count") != len(images):
        errors.append("count %s لا يساوي عدد الصور %d" % (d.get("count"), len(images)))
    for i, e in enumerate(images):
        if not e.get("licence"):
            errors.append("صورة بدون ترخيص: %s" % e.get("file", "#%d" % i))
        for k in ("file", "local", "page"):
            if not e.get(k):
                errors.append("صورة بدون %s: %s" % (k, e.get("file", "#%d" % i)))
        leaked = IMAGE_ONLY & set(e.keys()) - {"licence", "licence_url", "file", "local", "page", "author", "bytes", "width", "height"}
        if leaked:
            errors.append("مفاتيح مش متوقعة في صورة %s: %s" % (e.get("file", "#%d" % i), sorted(leaked)))
    for i, g in enumerate(gaps):
        bad = GAP_ONLY & set(g.keys())
        if not bad:
            errors.append("فجوة بدون سبب أو حل: %s" % g.get("subject", "#%d" % i))
        if IMAGE_ONLY & set(g.keys()):
            errors.append("فجوة شكلها صف صورة (فيها مفاتيح صورة): %s" % g.get("subject", "#%d" % i))
    # الفجوة والفهرس مالهمش يتلاقوا: موضوع الفجوة ممنوع يكون ليه صف صورة
    # موضوع ممكن يكون فجوة جزئية (فيه صور وبرضو ناقص). لازم يقول partial بنفسه،
    # وإلا يبقى الفهرس متناقض: بيقول مفيش صور وفيه صور.
    gap_subjects = {g.get("subject") for g in gaps if not g.get("partial")}
    clash = {e.get("subject") for e in images} & gap_subjects
    if clash:
        errors.append("موضوع متسجل فجوة وفيه صور في نفس الوقت: %s" % sorted(clash))
    return errors

if __name__ == "__main__":
    errs = check(sys.argv[1] if len(sys.argv) > 1 else "index.json")
    if errs:
        print("FAIL")
        for e in errs: print(" -", e)
        sys.exit(1)
    d = json.load(open(sys.argv[1] if len(sys.argv) > 1 else "index.json", encoding="utf-8"))
    print("OK · %d صورة · %d فجوة · كل صورة ليها ترخيص وملف، وكل فجوة مسجلة كفجوة" % (len(d["images"]), len(d["gaps"])))
