"""Verify published days on a Mac, including releases pruned from the latest tree."""
import argparse
from datetime import date
import json
from pathlib import Path
import subprocess
import sys
import tempfile


RULES = ("ads.json", "privacy.json", "strong.json", "advanced.txt", "nagi-site-ads.txt")
REJECTED = 42  # VerifyWebKitRules.swift, returned only by the WebKit compiler


def git(repo, *args):
    return subprocess.check_output(["git", "-C", repo, *args])


def release_history(repo, ref):
    # Resolve once. No checkout, no execution of files taken from the data branch.
    head = git(repo, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode().strip()
    revisions = git(repo, "rev-list", "--first-parent", "--reverse", head, "--", "manifest.json")
    seen = set()
    for revision in revisions.decode().splitlines():
        if not git(repo, "ls-tree", "--name-only", revision, "--", "manifest.json").strip():
            continue  # The first publication may have been withdrawn.
        manifest = git(repo, "show", revision + ":manifest.json")
        day = date.fromisoformat(json.loads(manifest)["version"])
        if day in seen:
            continue  # A withdrawal may restore an earlier version.
        seen.add(day)
        yield revision, day, manifest


def check(repo, verifier, revision, day, manifest):
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        (root / "manifest.json").write_bytes(manifest)
        (root / "manifest.sig").write_bytes(git(repo, "show", revision + ":manifest.sig"))
        folder = root / "releases" / day.isoformat()
        folder.mkdir(parents=True)
        for name in RULES:
            item = folder / name
            item.write_bytes(git(repo, "show", revision + ":" + item.relative_to(root).as_posix()))
        return subprocess.run([verifier, "--signed", temp, day.isoformat()], timeout=300).returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--ref", default="origin/filter-publication")
    parser.add_argument("--since", type=date.fromisoformat, required=True, help="First date, inclusive")
    parser.add_argument("--until", type=date.fromisoformat, help="Last date, inclusive")
    args = parser.parse_args()
    if args.until and args.until < args.since:
        parser.error("--until must be on or after --since")
    if git(args.repo, "rev-parse", "--is-shallow-repository").strip() != b"false":
        parser.error("Use a full clone to recheck earlier days")
    results = []
    with tempfile.TemporaryDirectory() as temporary:
        verifier = Path(temporary) / "verify-webkit"
        source = Path(__file__).resolve().with_name("VerifyWebKitRules.swift")
        subprocess.run(["swiftc", "-parse-as-library", source, "-o", verifier], check=True)
        for revision, day, manifest in release_history(args.repo, args.ref):
            if day < args.since or (args.until and day > args.until):
                continue
            try:
                result = check(args.repo, verifier, revision, day, manifest)
            except (OSError, subprocess.SubprocessError) as error:
                print(f"{day}: {error}", file=sys.stderr)
                result = 1
            verdict = {0: "accepted", REJECTED: "rejected"}.get(result, "incomplete")
            print(day, revision, verdict, flush=True)
            results.append(result)
    if not results:
        parser.error("No published dates in the selected range")
    if REJECTED in results:
        return REJECTED
    return int(any(results))


if __name__ == "__main__":
    sys.exit(main())
