#!/usr/bin/env python3
"""Tests for scripts/rejoin_parts.py, on real bytes rather than on a mocked idea of them.

The failure this guards is a published film that is quietly cut: part10 joined before part2, a hole
in the middle, a part the release declares bigger than what arrived, or a join that nobody proved.
Each of those is a case here, and the end-to-end cases write actual parts and check the actual
sha256 of the result.

    python3 scripts/tests/test_rejoin_parts.py
"""
import hashlib
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(os.path.dirname(HERE), "rejoin_parts.py")
sys.path.insert(0, os.path.dirname(HERE))

import rejoin_parts as rp  # noqa: E402


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Plan(unittest.TestCase):
    def test_the_film_itself_wins_over_its_parts(self):
        kind, names = rp.plan("master.mp4", ["master.mp4", "master.mp4.part1", "master.mp4.part2"])
        self.assertEqual((kind, names), ("single", ["master.mp4"]))

    def test_parts_join_in_numeric_order_not_alphabetical(self):
        given = ["master.mp4.part%d" % n for n in (10, 2, 1, 3, 4, 5, 6, 7, 8, 9)]
        kind, names = rp.plan("master.mp4", given)
        self.assertEqual(kind, "parts")
        self.assertEqual(names, ["master.mp4.part%d" % n for n in range(1, 11)])

    def test_a_hole_in_the_parts_is_refused(self):
        with self.assertRaises(rp.Refusal) as caught:
            rp.plan("master.mp4", ["master.mp4.part1", "master.mp4.part3"])
        self.assertEqual(caught.exception.code, "PART_MISSING")
        self.assertIn("part2", caught.exception.message)

    def test_no_asset_and_no_parts_is_refused(self):
        with self.assertRaises(rp.Refusal) as caught:
            rp.plan("master.mp4", ["other.mp4", "master-720.mp4"])
        self.assertEqual(caught.exception.code, "NO_ASSET")

    def test_a_lookalike_name_is_not_a_part(self):
        # master.mp4.parts and master.mp4.partX are not parts; only .partN with digits is.
        with self.assertRaises(rp.Refusal) as caught:
            rp.plan("master.mp4", ["master.mp4.parts", "master.mp4.partX"])
        self.assertEqual(caught.exception.code, "NO_ASSET")


class Manifest(unittest.TestCase):
    def test_the_line_naming_the_film_decides(self):
        whole, per_part = rp.parse_manifest(
            "%s  master.mp4\n%s  master.mp4.part1\n" % ("a" * 64, "b" * 64),
            "master.mp4", ["master.mp4.part1"])
        self.assertEqual(whole, "a" * 64)
        self.assertEqual(per_part, {"master.mp4.part1": "b" * 64})

    def test_a_bare_sha_is_the_whole_file(self):
        whole, per_part = rp.parse_manifest("c" * 64 + "\n", "master.mp4", [])
        self.assertEqual((whole, per_part), ("c" * 64, {}))

    def test_a_manifest_that_never_names_the_film_has_no_entry(self):
        whole, _ = rp.parse_manifest("%s  other.mp4\n" % ("d" * 64), "master.mp4", [])
        self.assertIsNone(whole)


class EndToEnd(unittest.TestCase):
    """Real parts, a real join, the real sha256 of the result."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="rejoin-")
        self.want = "master_20270101.mp4"
        self.out = os.path.join(self.dir, "video.mp4")
        # Ten contiguous parts, each with its own bytes, so alphabetical order (part10 first) gives a
        # different film than numeric order and the sha256 notices.
        self.parts = {n: (b"part%02d-" % n) * (500 + 37 * n) for n in range(1, 11)}
        self.film = b"".join(self.parts[n] for n in sorted(self.parts))

    def write_parts(self, numbers=None, manifest=None, names=None):
        for n in (numbers or sorted(self.parts)):
            name = names[n] if names else "%s.part%d" % (self.want, n)
            with open(os.path.join(self.dir, name), "wb") as f:
                f.write(self.parts[n])
        if manifest is not None:
            with open(os.path.join(self.dir, "MANIFEST.txt"), "w", encoding="utf-8") as f:
                f.write(manifest)

    def run_script(self, *extra):
        return subprocess.run([sys.executable, SCRIPT, "--want", self.want, "--out", self.out,
                               "--assets-dir", self.dir] + list(extra),
                              capture_output=True, text=True)

    def test_ten_parts_join_in_order_and_the_sha_matches(self):
        self.write_parts(manifest="%s  %s\n" % (sha(self.film), self.want))
        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("JOINED_OK", result.stdout)
        self.assertIn(sha(self.film), result.stdout)
        with open(self.out, "rb") as f:
            self.assertEqual(f.read(), self.film)

    def test_a_part_shas_are_checked_when_the_manifest_lists_them(self):
        self.write_parts(manifest="%s  %s\n%s  %s.part1\n" % (sha(self.film), self.want, "e" * 64, self.want))
        result = self.run_script()
        self.assertEqual(result.returncode, 1)
        self.assertIn("SHA_MISMATCH", result.stdout)
        self.assertIn("part1", result.stdout)
        self.assertFalse(os.path.exists(self.out), "a join that failed its proof must not be left behind")

    def test_a_wrong_sha_for_the_film_stops_and_leaves_no_file(self):
        self.write_parts(manifest="%s  %s\n" % ("f" * 64, self.want))
        result = self.run_script()
        self.assertEqual(result.returncode, 1)
        self.assertIn("SHA_MISMATCH", result.stdout)
        self.assertFalse(os.path.exists(self.out))

    def test_no_manifest_stops_before_anything_is_used(self):
        self.write_parts()
        result = self.run_script()
        self.assertEqual(result.returncode, 1)
        self.assertIn("NO_MANIFEST", result.stdout)
        self.assertFalse(os.path.exists(self.out))

    def test_the_single_asset_short_circuits_and_writes_nothing(self):
        with open(os.path.join(self.dir, self.want), "wb") as f:
            f.write(self.film)
        self.write_parts()
        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("SINGLE_ASSET_PRESENT", result.stdout)
        self.assertFalse(os.path.exists(self.out))

    def test_expect_bytes_catches_a_short_film_even_when_the_sha_is_right(self):
        self.write_parts(manifest="%s  %s\n" % (sha(self.film), self.want))
        result = self.run_script("--expect-bytes", str(len(self.film) + 1))
        self.assertEqual(result.returncode, 1)
        self.assertIn("PART_SIZE_MISMATCH", result.stdout)
        self.assertFalse(os.path.exists(self.out))

    def test_github_output_says_whether_a_join_happened(self):
        self.write_parts(manifest="%s  %s\n" % (sha(self.film), self.want))
        output = os.path.join(self.dir, "gh_output")
        self.run_script("--github-output", output)
        with open(output, encoding="utf-8") as f:
            self.assertEqual(f.read().strip(), "joined=true")


if __name__ == "__main__":
    unittest.main(verbosity=2)
