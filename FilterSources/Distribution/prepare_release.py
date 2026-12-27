#!/usr/bin/env python3
"""Build, validate, and stage a signed Nagi filter release without publishing it."""

import argparse
import base64
import sys
from datetime import date
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile


SCRIPTS = Path(__file__).resolve().parent
SOURCES = SCRIPTS.parent
UPSTREAM = {
    "easylist.txt": "https://easylist.to/easylist/easylist.txt",
    "easyprivacy.txt": "https://easylist.to/easylist/easyprivacy.txt",
    "adguard-japanese.txt": "https://filters.adtidy.org/extension/safari/filters/7.txt",
}
SUPPLEMENTAL = ("nagi-network-ads.txt", "nagi-network-privacy.txt", "nagi-network-strong.txt", "nagi-site-ads.txt")
LIMITS = {"ads.json": 24 << 20, "privacy.json": 24 << 20, "strong.json": 512 << 10,
          "advanced.txt": 8 << 20, "nagi-site-ads.txt": 512 << 10}
BASE_COUNTS = {"ads.json": 67821, "privacy.json": 56918, "strong.json": 30}
ACTIONS = {"block", "css-display-none", "ignore-previous-rules"}
SCRIPTLETS = {
    "set-constant", "abort-current-inline-script", "prevent-fetch", "prevent-setTimeout",
    "prevent-addEventListener", "remove-node-text", "remove-attr", "json-prune", "href-sanitizer",
    "prevent-window-open", "remove-class", "abort-on-property-read",
    "set", "aopr", "acis", "acs", "no-fetch-if", "aeld", "addEventListener-defuser", "no-setTimeout-if",
    "nostif", "no-window-open-if", "nowoif", "rmnt", "ra", "rc",
}
RULE = re.compile(r"^(?P<domain>[^#]*?)(?P<marker>#@?#\+js|#@?(?:\$\?|[?$%])?#)(?P<body>.*)$")
DOMAIN = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*(?:\.\*)?", re.IGNORECASE)
SCRIPTLET_NAME = re.compile(r'''^\(\s*(?:['"](?P<quoted>[\w.-]+)['"]|(?P<bare>[\w.-]+))\s*(?:,|\))''')
ALLOW = re.compile(r"^@@\|\|([A-Za-z0-9.-]+)\^\$([\w,-]+)$")
ALLOW_MODIFIERS = {"document", "extension", "jsinject", "elemhide", "generichide", "specifichide", "content"}


def supported_advanced(line):
    if len(line.encode()) > 32768:
        return False
    if allow := ALLOW.fullmatch(line):
        return bool(DOMAIN.fullmatch(allow[1])) and set(allow[2].split(",")) <= ALLOW_MODIFIERS
    if not (rule := RULE.fullmatch(line)):
        return False
    condition, marker, body = rule.groups()
    if condition.startswith("[$"):
        options, marker_end, condition = condition[2:].rpartition("]")
        if not marker_end:
            return False
        domain_option = options.split(",path", 1)[0]
        if domain_option.startswith("domain="):
            condition = domain_option.removeprefix("domain=")
        elif not (options.startswith("path=") or options == "path"):
            return False
    if any(not DOMAIN.fullmatch(part.strip().removeprefix("~")) for part in re.split(r"[|,]", condition) if part.strip()):
        return False
    if "%" not in marker and not marker.endswith("+js"):
        if ("$" in marker or "?" in marker and "{" in body) and re.search(r"@import|url\s*\(|image-set\s*\(", body, re.I):
            return False
        return bool(body.strip() or "@" in marker)
    if "@" in marker and (not body.strip() or body.strip() in {"()", "//scriptlet()"}):
        return True
    invocation = body.strip() if marker.endswith("+js") else body.strip().removeprefix("//scriptlet")
    if not marker.endswith("+js") and invocation == body.strip():
        return False
    name = SCRIPTLET_NAME.match(invocation)
    return bool(name and (name["quoted"] or name["bare"]).removesuffix(".js") in SCRIPTLETS and invocation.endswith(")"))


def convert(args, input_dir):
    input_dir.mkdir()
    for name, url in UPSTREAM.items():
        target = input_dir / name
        if args.offline:
            shutil.copyfile(SOURCES / name, target)
        else:
            subprocess.run(["curl", "--proto", "=https", "--proto-redir", "=https", "-fLsS", "--max-time", "90",
                            "--max-filesize", str(12 << 20), url, "-o", target], check=True)
            if len(target.read_text(encoding="utf-8-sig").splitlines()) < 1_000:
                raise ValueError(f"Missing or incomplete source: {name}")
    for name in ["build_rules.py", "README.md", *SUPPLEMENTAL]:
        source = SOURCES / name
        if name == "nagi-site-ads.txt" and not source.is_file():
            source = SOURCES.parent / "NagiBrowser" / "Filters" / name
        shutil.copyfile(source, input_dir / name)
    output = input_dir / "WebKitRules"
    command = ["python3", input_dir / "build_rules.py", args.converter]
    if sys.platform == "linux":
        command.append(hashlib.sha256(args.converter.read_bytes()).hexdigest())
    subprocess.run(command, check=True)
    shutil.copyfile(input_dir / "nagi-site-ads.txt", output / "nagi-site-ads.txt")
    advanced = output / "advanced.txt"
    all_lines = advanced.read_text(encoding="utf-8").splitlines()
    kept = [line for line in all_lines if supported_advanced(line)]
    if not kept:
        raise ValueError("No supported advanced rules")
    advanced.write_text("\n".join(kept) + "\n", encoding="utf-8")
    print(f"Advanced: {len(kept)} supported rules, {len(all_lines) - len(kept)} excluded by the supported syntax/name list")


def stage(args, temporary, input_dir, secret):
    output = input_dir / "WebKitRules"
    if output.is_symlink() or {p.name for p in output.iterdir()} != set(LIMITS):
        raise ValueError("Unexpected output files")
    source_names = [*UPSTREAM, *SUPPLEMENTAL, "build_rules.py", "README.md"]
    for path in [*(input_dir / name for name in source_names), *(output / name for name in LIMITS)]:
        name = path.name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Invalid input path: {name}")
    last_manifest = args.pages / "manifest.json"
    previous = json.loads(last_manifest.read_bytes()) if last_manifest.is_file() else None
    if previous and previous["version"] >= args.date:
        raise ValueError("A daily release is immutable; its version must increase")
    counts = BASE_COUNTS if previous is None else {item["name"]: item["ruleCount"] for item in previous["files"]}
    files = []
    for name, limit in LIMITS.items():
        data = (output / name).read_bytes()
        if not 0 < len(data) <= limit:
            raise ValueError(f"Unexpected size: {name}")
        if name.endswith(".json"):
            rules = json.loads(data)
            if not isinstance(rules, list) or not 0 < len(rules) < 150_000 or any(rule["action"]["type"] not in ACTIONS for rule in rules):
                raise ValueError(f"Invalid native rule list: {name}")
            count = len(rules)
        else:
            lines = [line for line in data.decode().splitlines() if line.strip() and not line.startswith("!")]
            if not lines or any(not supported_advanced(line) for line in lines):
                raise ValueError(f"Unsupported advanced rule: {name}")
            count = len(lines)
        if count * 5 <= counts.get(name, 0) * 4:
            raise ValueError(f"Rule count dropped 20% or more: {name} ({counts[name]} → {count})")
        files.append({"name": name, "byteCount": len(data), "sha256": hashlib.sha256(data).hexdigest(), "ruleCount": count})

    if sys.platform == "darwin":
        verifier = temporary / "verify-webkit"
        subprocess.run(["swiftc", "-parse-as-library", SCRIPTS / "VerifyWebKitRules.swift", "-o", verifier], check=True)
        subprocess.run([verifier, *[output / name for name in LIMITS if name.endswith(".json")]], check=True)
    manifest = temporary / "manifest.json"
    manifest.write_text(json.dumps({"format": 1, "version": args.date, "minimumAppVersion": args.minimum_app_version,
                                    "files": files}, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")
    signature = temporary / "manifest.sig"
    if sys.platform == "linux":
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        key = Ed25519PrivateKey.from_private_bytes(base64.b64decode(secret.strip(), validate=True))
        expected = base64.b64decode(os.environ["NAGI_FILTER_PUBLIC_KEY"].strip(), validate=True)
        public = key.public_key()
        if public.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw) != expected:
            raise ValueError("Signing key does not match the public key")
        data = manifest.read_bytes()
        signed = key.sign(data)
        public.verify(signed, data)
        signature.write_bytes(signed)
    else:
        subprocess.run(["swift", SCRIPTS / "ReleaseSigning.swift", "sign", manifest, signature], check=True,
                       env={**os.environ, "NAGI_FILTER_SIGNING_KEY": secret})

    archived = temporary / "sources.zip"
    with ZipFile(archived, "w", compression=ZIP_DEFLATED) as archive:
        for name in source_names:
            archive.write(input_dir / name, f"FilterSources/{name}")
        for name in ["NOTICE.txt", "GPL-3.0.txt"]:
            source = SOURCES / name
            if not source.is_file():
                source = SOURCES.parent / "NagiBrowser" / "Filters" / name
            archive.write(source, f"FilterSources/{name}")
        for source in sorted(SCRIPTS.iterdir()):
            if source.is_file():
                archive.write(source, f"FilterSources/Distribution/{source.name}")
        archive.write(manifest, "manifest.json")
        archive.write(signature, "manifest.sig")

    release = args.pages / "releases" / args.date
    release.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(output, release)
    archive_dir = args.pages / "sources"
    archive_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(archived, archive_dir / f"{args.date}.zip")
    shutil.copyfile(signature, args.pages / "manifest.sig")
    shutil.copyfile(manifest, last_manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--converter", type=lambda value: Path(value).resolve())
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--prepare-only", type=Path)
    modes.add_argument("--sign-only", type=Path)
    parser.add_argument("--pages", type=Path)
    parser.add_argument("--date", type=lambda value: date.fromisoformat(value).isoformat())
    parser.add_argument("--minimum-app-version", default="1.0")
    parser.add_argument("--offline", action="store_true", help="Use checked-in upstream snapshots for local verification.")
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9]{1,6}(\.[0-9]{1,6}){0,2}", args.minimum_app_version):
        parser.error("Invalid minimum app version")
    secret = os.environ.pop("NAGI_FILTER_SIGNING_KEY", None)
    if not args.sign_only and not args.converter:
        parser.error("--converter is required for conversion")
    if args.prepare_only:
        convert(args, args.prepare_only)
        return
    if not args.pages or not args.date or not secret:
        parser.error("Publication requires --pages, --date and a signing key")
    with TemporaryDirectory() as name:
        temporary = Path(name)
        input_dir = args.sign_only or temporary / "FilterSources"
        if not args.sign_only:
            convert(args, input_dir)
        stage(args, temporary, input_dir, secret)


if __name__ == "__main__":
    main()
