#!/bin/bash
set -euo pipefail

output=$1
mkdir -p "$output"
version=4.3.2
bundle="$output/swift-psl_PublicSuffixList.bundle/Contents"
resources="$bundle/Resources"
mkdir -p "$resources"
curl --proto '=https' --proto-redir '=https' -fLsS --max-time 90 \
    "https://github.com/AdguardTeam/SafariConverterLib/releases/download/v$version/ConverterTool" -o "$output/ConverterTool"
expected=8bdbc68596e5e385bda8bf7f6a174c0ea6a4f3fac7c3f68f2984bcdf76d955de
actual=$(shasum -a 256 "$output/ConverterTool" | cut -d' ' -f1)
[[ "$actual" == "$expected" ]]
chmod 700 "$output/ConverterTool"
revision=7ccee9d576d4ca45219440e346f61117f44c816f
for file in asterisk.bin common.bin negated.bin version.txt; do
    curl --proto '=https' --proto-redir '=https' -fLsS --max-time 90 \
        "https://raw.githubusercontent.com/ameshkov/swift-psl/$revision/Sources/PublicSuffixList/Resources/$file" -o "$resources/$file"
done
cat > "$bundle/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict><key>CFBundleIdentifier</key><string>org.swift-psl.PublicSuffixList</string><key>CFBundleName</key><string>swift-psl_PublicSuffixList</string><key>CFBundlePackageType</key><string>BNDL</string></dict></plist>
PLIST
