#!/usr/bin/env python3
"""Join a release's split parts back into the film, and prove it before anything uses it.

A release asset upload stops at 25 MiB, so a 50 MB master arrives as X.part1, X.part2, ... . This
finds those parts when X itself is not on the release, joins them in NUMERIC order (part2 before
part10 - alphabetical order puts part10 first and makes a film that plays backwards), and refuses
the result unless its sha256 is the one MANIFEST.txt names for X. A joined file that is not proven
is worse than no file: YouTube accepts it and the film is silently cut.

    python3 scripts/rejoin_parts.py --repo O/R --tag T --want X --out video.mp4 --token T
    python3 scripts/rejoin_parts.py --assets-dir DIR --want X --out video.mp4     # no network

Exit 0 and one of:
    SINGLE_ASSET_PRESENT   X is on the release; nothing joined, the output file is not touched
    JOINED_OK sha256=...   the output file is X, joined and proven
Exit 1 and one of these, because a guess here costs a published film:
    NO_ASSET               neither X nor any X.partN
    PART_MISSING           parts exist but do not run 1..N without a hole
    PART_SIZE_MISMATCH     a part's bytes differ from the size the release declares
    NO_MANIFEST            the release has no MANIFEST.txt to prove the joined file against
    MANIFEST_NO_ENTRY      MANIFEST.txt says nothing about X
    SHA_MISMATCH           the joined file is not the sha256 MANIFEST.txt names for X

MANIFEST.txt format (sha256sum's own, one line per file):

    9f2c...  master_20270101.mp4
    a1b4...  master_20270101.mp4.part1
    a1b4...  master_20270101.mp4.part2

The line naming X is the one that decides; per-part lines are checked too when present, because a
truncated part is cheaper to catch there than after 50 MB of joining.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import urllib.request

CHUNK = 8 * 1024 * 1024
HEX64 = re.compile(r"^[0-9a-f]{64}$")


class Refusal(Exception):
    """A reason to stop, printed as its code and message. Never caught into a success."""

    def __init__(self, code, message):
        Exception.__init__(self, message)
        self.code = code
        self.message = message


def part_index(name, want):
    """The N of 'X.partN', or None when the name is not a part of X."""
    prefix = want + ".part"
    if not name.startswith(prefix):
        return None
    rest = name[len(prefix):]
    return int(rest) if rest.isdigit() else None


def plan(want, names):
    """Which assets to fetch, and whether they are the film itself or its parts."""
    if want in names:
        return "single", [want]
    parts = sorted((part_index(n, want), n) for n in names if part_index(n, want) is not None)
    if not parts:
        raise Refusal("NO_ASSET", "%s is not on the release and there is no %s.partN" % (want, want))
    nums = [i for i, _ in parts]
    missing = [n for n in range(1, max(nums) + 1) if n not in nums]
    if missing:
        raise Refusal("PART_MISSING", "%s has parts %s but no part%s - a film with a hole in it"
                      % (want, nums, missing[0]))
    return "parts", [n for _, n in parts]


def parse_manifest(text, want, part_names=()):
    """The sha256 MANIFEST.txt names for the whole file, and any it names for the parts.

    Two shapes are read, because the release's own MANIFEST.txt is written for a person:

        master_20270101.mp4  ->  3 parts
          master_20270101.mp4.part1      20971520 bytes  sha256 087da997...
          join:  cat master_20270101.mp4.part1 ...
          joined 50279939 bytes  sha256 b88d691d...

    and sha256sum's own, `<hex>  <name>`, which is what anyone else would write.
    """
    whole = None
    per_part = {}
    bare = []
    current = None
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        header = re.match(r"^(\S+)\s*->\s*\d+\s*parts", line)
        if header:
            current = header.group(1)
            continue
        named = re.search(r"sha256\s+([0-9a-fA-F]{64})", line)
        if named:
            digest = named.group(1).lower()
            first = line.split()[0]
            if first == "joined":
                if current == want:
                    whole = digest
            elif first == want:
                whole = digest
            elif first in part_names:
                per_part[first] = digest
            continue
        fields = line.split()
        if len(fields) >= 2 and HEX64.match(fields[0].lower()):
            digest, name = fields[0].lower(), fields[-1].lstrip("*./")
            if name == want:
                whole = digest
            elif name in part_names:
                per_part[name] = digest
            continue
        if len(fields) == 1 and HEX64.match(fields[0].lower()):
            bare.append(fields[0].lower())
    if whole is None and len(bare) == 1 and not per_part:
        whole = bare[0]
    return whole, per_part


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(CHUNK), b""):
            h.update(block)
    return h.hexdigest()


def join(paths, out):
    """Write the parts into one file, in the order given. Returns (bytes, sha256)."""
    total = 0
    h = hashlib.sha256()
    with open(out, "wb") as f:
        for path in paths:
            with open(path, "rb") as src:
                for block in iter(lambda: src.read(CHUNK), b""):
                    f.write(block)
                    h.update(block)
                    total += len(block)
    return total, h.hexdigest()


def prove(joined_sha, joined_bytes, manifest_text, want, part_names, part_hashes, expect_sha, expect_bytes):
    """Refuse unless the joined file is the one MANIFEST.txt (and the caller) says it is."""
    whole, per_part = parse_manifest(manifest_text, want, part_names) if manifest_text is not None else (None, {})
    if manifest_text is None:
        raise Refusal("NO_MANIFEST", "no MANIFEST.txt on the release, so the joined %s cannot be proven" % want)
    if whole is None and not expect_sha:
        raise Refusal("MANIFEST_NO_ENTRY", "MANIFEST.txt names no sha256 for %s" % want)
    for name, digest in per_part.items():
        got = part_hashes.get(name)
        if got and got != digest:
            raise Refusal("SHA_MISMATCH", "part %s is %s, MANIFEST.txt says %s" % (name, got, digest))
    for label, expected in (("MANIFEST.txt", whole), ("--expect-sha256", expect_sha)):
        if expected and joined_sha != expected.lower():
            raise Refusal("SHA_MISMATCH", "the joined %s is %s, %s says %s"
                          % (want, joined_sha, label, expected.lower()))
    if expect_bytes and str(joined_bytes) != str(expect_bytes):
        raise Refusal("PART_SIZE_MISMATCH", "the joined %s is %d bytes, --expect-bytes says %s"
                      % (want, joined_bytes, expect_bytes))
    return whole


# ---- the two ways to reach the bytes: a release over the API, or a directory of already-fetched files

def gh_open(url, accept, token, data=None):
    headers = {"Accept": accept, "User-Agent": "edge-rejoin"}
    if token:
        headers["Authorization"] = "Bearer " + token
    request = urllib.request.Request(url, headers=headers, data=data,
                                     method="POST" if data is not None else "GET")
    return urllib.request.urlopen(request, timeout=600)


def find_release(repo, tag, token):
    for page in range(1, 6):
        url = "https://api.github.com/repos/%s/releases?per_page=100&page=%d" % (repo, page)
        releases = json.loads(gh_open(url, "application/vnd.github+json", token).read().decode())
        for release in releases:
            if tag in ((release.get("name") or ""), (release.get("tag_name") or "")):
                found = release
                return found
        if not releases:
            break
    raise Refusal("NO_ASSET", "no release named %s" % tag)


def save(response, path):
    total = 0
    with open(path, "wb") as f:
        while True:
            block = response.read(CHUNK)
            if not block:
                break
            f.write(block)
            total += len(block)
    return total


def from_release(args):
    release = find_release(args.repo, args.tag, args.token)
    assets = {a["name"]: a for a in (release.get("assets") or [])}
    kind, names = plan(args.want, list(assets))
    print("release_draft=%s assets=%s" % (release.get("draft"), [(n, assets[n].get("size")) for n in assets]))
    if kind == "single":
        print("SINGLE_ASSET_PRESENT %s is on the release, %d bytes; nothing to join" % (args.want, assets[args.want].get("size") or 0))
        return "single", None, None
    if "MANIFEST.txt" not in assets:
        raise Refusal("NO_MANIFEST", "%s is split into %d parts and the release has no MANIFEST.txt to prove the join against"
                      % (args.want, len(names)))
    manifest_text = gh_open(assets["MANIFEST.txt"]["url"], "application/octet-stream", args.token).read().decode("utf-8", "replace")
    work = args.workdir or os.path.dirname(os.path.abspath(args.out))
    fetched, part_hashes = [], {}
    for name in names:
        path = os.path.join(work, name)
        got = save(gh_open(assets[name]["url"], "application/octet-stream", args.token), path)
        declared = assets[name].get("size")
        print("part=%s declared=%s got=%d" % (name, declared, got))
        if declared and got != declared:
            raise Refusal("PART_SIZE_MISMATCH", "%s downloaded %d bytes, the release declares %d" % (name, got, declared))
        part_hashes[name] = sha256_of(path)
        fetched.append(path)
    return "parts", (fetched, part_hashes), manifest_text


def from_dir(args):
    directory = args.assets_dir
    names = sorted(os.listdir(directory))
    kind, names = plan(args.want, names)
    if kind == "single":
        print("SINGLE_ASSET_PRESENT %s is in %s; nothing to join" % (args.want, directory))
        return "single", None, None
    manifest_path = os.path.join(directory, "MANIFEST.txt")
    manifest_text = open(manifest_path, encoding="utf-8").read() if os.path.exists(manifest_path) else None
    paths = [os.path.join(directory, n) for n in names]
    part_hashes = {n: sha256_of(os.path.join(directory, n)) for n in names}
    return "parts", (paths, part_hashes), manifest_text


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--want", required=True, help="the film's asset name, e.g. master_20270101.mp4")
    parser.add_argument("--out", required=True, help="where the joined film is written")
    parser.add_argument("--repo", help="owner/repo, for the release mode")
    parser.add_argument("--tag", help="release name or tag, for the release mode")
    parser.add_argument("--token", default=os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or "")
    parser.add_argument("--assets-dir", help="a directory of already-downloaded assets, no network")
    parser.add_argument("--workdir", help="where parts are written while fetching (default: the --out directory)")
    parser.add_argument("--expect-sha256", default="")
    parser.add_argument("--expect-bytes", default="")
    parser.add_argument("--probe", action="store_true", help="after joining, print the first bytes and stop")
    parser.add_argument("--github-output", default=os.environ.get("GITHUB_OUTPUT", ""),
                        help="file to write joined=true/false for the next workflow step")
    args = parser.parse_args(argv)

    def announce(joined):
        if args.github_output:
            with open(args.github_output, "a", encoding="utf-8") as f:
                f.write("joined=%s\n" % ("true" if joined else "false"))

    try:
        if args.assets_dir:
            kind, payload, manifest_text = from_dir(args)
        elif args.repo and args.tag:
            kind, payload, manifest_text = from_release(args)
        else:
            raise Refusal("NO_ASSET", "give --assets-dir, or --repo and --tag")
        if kind == "single":
            announce(False)
            return 0
        paths, part_hashes = payload
        size, digest = join(paths, args.out)
        try:
            prove(digest, size, manifest_text, args.want, [os.path.basename(p) for p in paths],
                  part_hashes, args.expect_sha256, args.expect_bytes)
        except Refusal:
            # A joined file that failed its proof is not left where the next step can pick it up.
            if os.path.exists(args.out):
                os.remove(args.out)
            raise
        announce(True)
        print("JOINED_OK bytes=%d sha256=%s parts=%d" % (size, digest, len(paths)))
        if args.probe:
            with open(args.out, "rb") as f:
                print("PROBE_OK joined_bytes=%d head=%s" % (size, f.read(16)))
        return 0
    except Refusal as refusal:
        announce(False)
        print("%s %s" % (refusal.code, refusal.message))
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
