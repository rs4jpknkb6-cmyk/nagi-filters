# Nagi filter publishing

The public filter repository needs only `FilterSources`. Include these files and the supplemental filters, `NOTICE.txt`, and `GPL-3.0.txt`. These last two files and `nagi-site-ads.txt` are in the app's `Filters` directory in this workspace. Copy `publish-filters.yml` to `.github/workflows/publish-filters.yml` in the public filter repository. Enable GitHub Pages with **GitHub Actions** as its source.

Create a signing key outside any repository with `swift FilterSources/Distribution/ReleaseSigning.swift keygen /absolute/private-file /absolute/public-file`. The secret file is created with owner-only permissions. Register its contents as the Actions secret `NAGI_FILTER_SIGNING_KEY`. Set the Actions variable `NAGI_FILTER_PUBLIC_KEY` to the public file contents. The optional variable `NAGI_FILTER_MINIMUM_APP_VERSION` defaults to `1.0`. Run the workflow manually once to verify the publication. Subsequent runs use the daily schedule.

Linux builds the pinned v4.3.2 converter from source, excluding only the Apple-specific extension engine. The conversion job fetches the three upstreams and has no signing key. A separate Linux job validates the files and counts, signs the manifest with Ed25519 and stages the latest three versions and all source archives. GitHub Pages serves the signed data from the filter-publication branch. The scheduled runs start at 03:17 JST, then retry hourly until 06:17 if today's release is missing.

## Verification and recovery

The macOS job reads the exact publication revision after deployment. It validates the signed manifest and all five file hashes, then compiles the three native lists with WebKit. Only a WebKit compiler rejection (verifier exit 42) sets `rejected=true`. The rollback job checks that the rejected commit is still current, restores its signed predecessor or withdraws a first release, and marks the date as rejected. A separate job reports failure after the rollback attempt. A scheduled retry skips a withdrawn date. The app independently compiles all native lists before replacing its current rules.

The default verification job uses an Intel Mac. An unavailable worker, interrupted job, missing input or setup error must not withdraw published rules. Treat a verification-pending warning as an open check, never as an acceptance. Choose `verify` (Intel) or `verify-arm64` in Run workflow to recheck the current signed revision without signing, deploying or reverting. Only `publish` on the main branch can update the site.

To recheck **earlier releases**, use a full Git clone on a Mac with Xcode. Export `NAGI_FILTER_PUBLIC_KEY` with the public value from the app or repository variables. Do not use the signing secret.

```sh
git fetch origin refs/heads/filter-publication:refs/remotes/origin/filter-publication
python3 FilterSources/Distribution/recheck_filters.py --since 2026-12-27 --until 2027-01-01
```

Omit `--until` to check through the newest publication. The tool reads the original Git trees even if the current site no longer includes those lists. It verifies the published dates in the interval and reports the exact commit and verdict per day. No matching day or an incomplete check returns a nonzero exit status. The tool never signs, edits or deploys data.

After validating the feed, set `NAGI_FILTER_FEED_URL` to its HTTPS GitHub Pages base URL and `NAGI_FILTER_PUBLIC_KEY` to the same public key in the app’s Xcode build settings. The app activates updating only when both values are supplied. Keep the signing key outside the app and source tree. The existing bundled filters serve offline and after a rejected update. The app’s license screen links to the installed release’s source archive.

The feed carries filter data plus a signature and includes the source snapshots and conversion recipes. The app’s update request goes only to its configured GitHub Pages feed. Public user-facing privacy copy should state that Nagi checks this feed once a day to update its filters without sending browsing information.
