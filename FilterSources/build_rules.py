#!/usr/bin/env python3
"""Convert the checked-in filter inputs into Nagi's WebKit rule data."""

import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


SOURCES = Path(__file__).resolve().parent
DESTINATION = SOURCES.parent / "NagiBrowser" / "Filters"
if not DESTINATION.is_dir():
    DESTINATION = SOURCES / "WebKitRules"
CONVERTER_SHA256 = "8bdbc68596e5e385bda8bf7f6a174c0ea6a4f3fac7c3f68f2984bcdf76d955de"
# Keep declarative rules only. ConverterTool can also emit arbitrary injected JavaScript.
ADVANCED_MARKER = re.compile(
    r"^(?:[^#!]*)(#@?#\+js|#@?(?:\$\?|[?$%])?#)(.+)?$"
)
ELEMENT_EXCEPTION = re.compile(r"^[^#!]*#@(?:[$?%]|#\+js).*$")
ADVANCED_EXCEPTION = re.compile(r"^@@\|\|[A-Za-z0-9.-]+\^\$[\w,-]+$")
# The lists also carry uBlock Origin's own names ("ubo-acs"). These run the same commands as the names Nagi knows.
UBO_SCRIPTLET = re.compile(r"""(#@?%#//scriptlet\(\s*['"])ubo-([\w-]+?)(?:\.js)?(?=['"])""")
UBO_NAMES = {
    "set-constant", "set", "abort-current-inline-script", "acis", "acs", "abort-on-property-read", "aopr",
    "no-fetch-if", "prevent-fetch", "addEventListener-defuser", "aeld", "no-setTimeout-if", "nostif",
    "no-window-open-if", "nowoif", "remove-node-text", "rmnt", "remove-attr", "ra", "remove-class", "rc",
}
FILTERS = {
    "ads": ("easylist.txt", "adguard-japanese.txt", "nagi-network-ads.txt"),
    "privacy": ("easyprivacy.txt", "nagi-network-privacy.txt"),
    "strong": ("nagi-network-strong.txt",),
}


def plain_name(line: str) -> str:
    return UBO_SCRIPTLET.sub(lambda m: m[1] + m[2] if m[2] in UBO_NAMES else m[0], line)


def is_declarative(line: str) -> bool:
    if ADVANCED_EXCEPTION.fullmatch(line):
        return True
    match = ADVANCED_MARKER.fullmatch(line)
    if not match:
        return False
    marker, body = match.groups()
    return "%" not in marker or (not body and "@" in marker) or bool(
        body and body.startswith("//scriptlet(")
    )


def build(converter: Path, expected_hash: str = CONVERTER_SHA256) -> None:
    if hashlib.sha256(converter.read_bytes()).hexdigest() != expected_hash:
        raise SystemExit("ConverterTool does not match the expected SHA-256.")

    DESTINATION.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as temporary_directory:
        temporary = Path(temporary_directory)
        source_file = temporary / "input.txt"
        output_file = temporary / "rules.json"
        advanced_file = temporary / "advanced.txt"
        advanced_lines = {}
        for category, filenames in FILTERS.items():
            source = "\n".join((SOURCES / filename).read_text(encoding="utf-8-sig") for filename in filenames)
            source_file.write_text(source, encoding="utf-8")
            subprocess.run(
                [
                    str(converter), "convert", "--safari-version", "26.0",
                    "--advanced-blocking", "true", "--input-path", str(source_file),
                    "--safari-rules-json-path", str(output_file),
                    "--advanced-blocking-rules-path", str(advanced_file),
                ],
                check=True,
                env={**os.environ, "SWIFT_DETERMINISTIC_HASHING": "1"},
            )
            rules = json.loads(output_file.read_text(encoding="utf-8"))
            minimum_rules = 1 if category == "strong" else 1000
            if not minimum_rules <= len(rules) < 150_000:
                raise ValueError(f"Unexpected {category} rule count: {len(rules)}")
            (DESTINATION / f"{category}.json").write_text(
                json.dumps(rules, ensure_ascii=True, separators=(",", ":")),
                encoding="utf-8",
            )
            print(f"{category}: {len(rules):,} WebKit rules")
            if category == "strong":
                continue
            for raw_line in advanced_file.read_text(encoding="utf-8").splitlines():
                line = plain_name(raw_line.strip())
                if is_declarative(line):
                    advanced_lines[line] = None
            # The converter may resolve or discard an exception before emitting its advanced list.
            # Keep explicit advanced exceptions so the runtime can apply them to a matching rule.
            for raw_line in source.splitlines():
                line = plain_name(raw_line.strip())
                if ELEMENT_EXCEPTION.fullmatch(line) and is_declarative(line):
                    advanced_lines[line] = None
        if not advanced_lines:
            raise ValueError("ConverterTool returned no declarative advanced rules")
        (DESTINATION / "advanced.txt").write_text(
            "\n".join(advanced_lines) + "\n", encoding="utf-8"
        )
        print(f"advanced: {len(advanced_lines):,} declarative rules")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.platform == "linux":
        build(Path(sys.argv[1]).resolve(), sys.argv[2])
    elif len(sys.argv) == 2:
        build(Path(sys.argv[1]).resolve())
    else:
        raise SystemExit("Usage: build_rules.py /path/to/ConverterTool [linux-build-sha256]")
