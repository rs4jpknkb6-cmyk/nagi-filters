# Content filter sources

The source files here are the exact inputs for the rule data shipped in
`NagiBrowser/Filters`. Their attribution, source URLs and license are in that
directory. The app bundles native WebKit rules and the declarative rules in
`advanced.txt`. The app reads them locally when browsing. ConverterTool is used
only to generate the filter data. Nagi implements the runtime independently.

The three `nagi-network-*.txt` files define Nagi’s supplemental, third-party
network rules. The advertising and tracking additions build into `ads.json`
and `privacy.json`. The opt-in rules build into the separate `strong.json`.
`nagi-site-ads.txt` contains Nagi’s additional site-specific cosmetic rules.

Rebuild with the macOS arm64 ConverterTool from
[SafariConverterLib v4.3.2](https://github.com/AdguardTeam/SafariConverterLib/releases/tag/v4.3.2).
The release binary expects the `swift-psl_PublicSuffixList.bundle` resources
next to it for the Japanese list. These come from
[the pinned swift-psl revision](https://github.com/ameshkov/swift-psl/tree/7ccee9d576d4ca45219440e346f61117f44c816f/Sources/PublicSuffixList/Resources)
and belong in the bundle's `Contents/Resources` directory. The bundle's
`Contents/Info.plist` identifies it as a resource bundle with package type
`BNDL`.

Run `python3 FilterSources/build_rules.py /path/to/ConverterTool` from the
project folder. From a standalone archive, run `python3 build_rules.py /path/to/ConverterTool`
inside `FilterSources`; it writes to `WebKitRules` there. Review updated upstream
versions, WebKit rule counts, and the notice together when replacing snapshots.
