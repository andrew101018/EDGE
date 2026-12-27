# Backup and restore notes

Facts that cost a lane an hour to rediscover.

- **A file that exists only in `/downloads` or `/workspace` does not exist.** Anything built in a box is a single copy until it is pushed. On 27 Dec 2026 a reset left both directories empty, with no repos, no git config and no credentials; the only surviving copies were the ones already on GitHub.
- **Releases carry the load, not the tree.** Each release asset must be under 2 GiB, one release can hold up to 1,000 assets, and there is no total size limit and no bandwidth limit. In the repository itself a file warns at 50 MiB and is blocked at 100 MiB (browser uploads cap at 25 MiB), and repos are recommended under 1 GB and strongly under 5 GB. Anything large goes in a release.
- **Every release asset carries its sha256 and byte count in the release body.** That is what makes a restore checkable instead of assumed: download it, hash it, compare against the body, delete the local copy, download it again, compare the two.
- **Restore test, 27 Dec 2026:** release asset `fpl_gw17_20261225.mp4`, 4,297,334 bytes. Its sha256 matched the hash recorded in the body at upload (`95fa7ffbd04aeb3e38f2ce54569eed951a6f9a1ff2ed7143e24f4466235276ed`), the local copy was deleted, and the second download was byte-identical.
- **3-2-1 status as of 27 Dec 2026:** one copy, on one medium, off-device. That is not 3-2-1. The box is the copy that disappears; GitHub is the copy that survived.
