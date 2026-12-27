#!/bin/bash
set -euo pipefail
# Build the same convert implementation tested against the v4.3.2 macOS executable.
source_dir=$1
git clone --quiet --depth 1 --branch v4.3.2 https://github.com/AdguardTeam/SafariConverterLib.git "$source_dir"
cd "$source_dir"
test "$(git rev-parse HEAD)" = 175c4b8136d07567b1ea2ca007b1002981db807c
# Only the unused buildengine command requires the Apple App Group API.
sed -i 's/^                "FilterEngine",$/                "ContentBlockerConverter",/' Package.swift
sed -i '/BuildEngineCommand.self,/d' Sources/CommandLineWrapper/main.swift
rm Sources/CommandLineWrapper/BuildEngineCommand.swift
swift build --disable-automatic-resolution -c release --product ConverterTool
