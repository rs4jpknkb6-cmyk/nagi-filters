# Nagi filter publishing

The public filter repository needs only `FilterSources`. Include these files and the supplemental filters, `NOTICE.txt`, and `GPL-3.0.txt`. These last two files and `nagi-site-ads.txt` are in the app's `Filters` directory in this workspace. Copy `publish-filters.yml` to `.github/workflows/publish-filters.yml` in the public filter repository. Enable GitHub Pages with **GitHub Actions** as its source.

Create a signing key outside any repository with `swift FilterSources/Distribution/ReleaseSigning.swift keygen /absolute/private-file /absolute/public-file`. The secret file is created with owner-only permissions. Register its contents as the Actions secret `NAGI_FILTER_SIGNING_KEY`. Set the Actions variable `NAGI_FILTER_PUBLIC_KEY` to the public file contents. The optional variable `NAGI_FILTER_MINIMUM_APP_VERSION` defaults to `1.0`. Run the workflow manually once to verify the publication. Subsequent runs use the daily schedule.

The workflow fetches all three upstreams, verifies the pinned converter, compiles the output with WebKit, compares counts with the previous release, and signs the manifest bytes. A failed step prevents deployment. It retains the latest three versioned rulesets and each published version’s source archive. The `filter-publication` branch records the verified feed and GitHub Pages serves the published artifact.

After validating the feed, set `NAGI_FILTER_FEED_URL` to its HTTPS GitHub Pages base URL and `NAGI_FILTER_PUBLIC_KEY` to the same public key in the app’s Xcode build settings. The app activates updating only when both values are supplied. Keep the signing key outside the app and source tree. The existing bundled filters serve offline and after a rejected update. The app’s license screen links to the installed release’s source archive.

The feed carries filter data plus a signature and includes the source snapshots and conversion recipes. The app’s update request goes only to its configured GitHub Pages feed. Public user-facing privacy copy should state that Nagi checks this feed once a day to update its filters without sending browsing information.
