# Alpha Changelog

Alpha releases are testing builds for `sure-aio-alpha`. They track upstream Sure
alpha prereleases and may include wrapper-only experiments before those changes
are upstreamed or promoted to stable. Alpha uses the dedicated
`jsonbored/sure-aio-alpha` image repo so testing tags stay out of the stable
`jsonbored/sure-aio` package.

## v0.7.8-alpha.5-aio.1 - 2026-12-26

### Build

- Track upstream Sure Alpha 0.7.8-alpha.5.
- Publish Docker Hub and GHCR tags with the configured component revision tag.

### Component Customizations

- Preserve the Sure AIO alpha import-limit overlay documented in `docs/alpha-lane.md`.
- Preserve the strict SureImport preflight/failure overlay until the pinned upstream alpha includes equivalent behavior.
- Preserve the route-parity importer overlay for Enhanced NDJSON split/transfer proof packages until upstream carries it.
- Keep `SURE_IMPORT_MAX_NDJSON_SIZE_MB` and `SURE_IMPORT_MAX_ROWS` alpha-only.
- Do not add dirty-target taxonomy merge as a Unraid template or environment control.
- Keep alpha passkey/WebAuthn template controls separate from stable.

## v0.7.8-alpha.4-aio.2 - 2026-12-18

### Fixes

- Mercury records a sync's balance as the current anchor once the sync's transactions are imported, and after a clean import moves the previous anchor forward in place instead of keeping it as that day's balance, so a transaction Mercury posts later the same day no longer shows as a jump in the daily balances. After a partial import, or when the previous anchor carries notes or a statement match, its figure is still kept as a reconciliation.

## v0.7.8-alpha.4-aio.1 - 2026-12-18

### Build

- Track upstream Sure Alpha 0.7.8-alpha.4.
- Publish Docker Hub and GHCR tags with the configured component revision tag.
- Retire the overlays upstream 0.7.8-alpha.4 now covers itself: Brex's sync-complete event, Mercury's credit card listing and Mercury's transaction paging.
- Retire the alpha's copies of upstream's financial data reset service and its job: the Danger Zone reset and `sure:admin:reset_financial_data` now run upstream's own service, which also clears newer import, rule and provider data.
- Retire the alpha's copy of the Settings -> Security page: upstream's page asks for the password to turn 2FA off and for a one-time code to add a passkey, which the stale copy could not send.
- Rework the PDF vision fallback on `DocumentFile#text_pages` and the per-job AI models on upstream's per-feature routes (`CATEGORIZATION_MODEL` for the text jobs, `CHAT_MODEL` for new chats); the earlier versions hooked classes alpha.4 removed.
- Keep upstream's own Danger Zone actions, market data reset included, beside the financial data reset.
- Template: add `[AI] Local Chat First` (`AI_LOCAL_CHAT_FIRST`) and `[Sync] Plaid Transactions Refresh` (`PLAID_TRANSACTIONS_REFRESH_MODE`), the two settings alpha.4 newly reads from the environment; both stay blank so the Self-Hosting page keeps managing them.

### Fixes

- Mercury syncs honour the connection's start date and record each sync's balance as the account's current anchor; Kraken zeroes a position sold to an explicit zero balance.
- Mercury's stale-pending cleanup marks what it excludes, so a transaction Mercury later posts under the same id is booked again.
- A budget's transaction list and the report currencies count a closed account's history before it closed, as the totals do.
- Replayed import splits keep their `simpsplit_` source aliases.

### Component Customizations

- Preserve the Sure AIO alpha import-limit overlay documented in `docs/alpha-lane.md`.
- Preserve the strict SureImport preflight/failure overlay until the pinned upstream alpha includes equivalent behavior.
- Preserve the route-parity importer overlay for Enhanced NDJSON split/transfer proof packages until upstream carries it.
- Keep `SURE_IMPORT_MAX_NDJSON_SIZE_MB` and `SURE_IMPORT_MAX_ROWS` alpha-only.
- Do not add dirty-target taxonomy merge as a Unraid template or environment control.
- Keep alpha passkey/WebAuthn template controls separate from stable.

## v0.7.8-alpha.1-aio.2 - 2026-12-07

### Fixes

- Hand the bundled data directory to a moved postgres uid on boot (#200)

## v0.7.8-alpha.1-aio.1 - 2026-12-06

### Build

- Track upstream Sure Alpha 0.7.8-alpha.1.
- Publish Docker Hub and GHCR tags with the configured component revision tag.
- Accept upstream's rack 3.2.9 and addressable 2.10.0 in the bundle-version guard; both are the gems' current releases.
- Keep the bundled database on PostgreSQL 17: the new upstream base adds the PGDG apt repository, where the unversioned package is PostgreSQL 19, which cannot start an existing 17 data directory. The server now starts the version its data directory names.
- Retire the Brex `posted_at_start` overlay: upstream 0.7.8-alpha.1 sends it zone-less itself.

### Component Customizations

- Preserve the Sure AIO alpha import-limit overlay documented in `docs/alpha-lane.md`.
- Preserve the strict SureImport preflight/failure overlay until the pinned upstream alpha includes equivalent behavior.
- Preserve the route-parity importer overlay for Enhanced NDJSON split/transfer proof packages until upstream carries it.
- Keep `SURE_IMPORT_MAX_NDJSON_SIZE_MB` and `SURE_IMPORT_MAX_ROWS` alpha-only.
- Do not add dirty-target taxonomy merge as a Unraid template or environment control.
- Keep alpha passkey/WebAuthn template controls separate from stable.

## 0.7.7-rc.1-aio.9 - 2026-12-04

### Fixes

- A PDF page of Unicode spaces alone counts as blank for the vision fallback (#196)

### Maintenance

- Bump sure to 0.7.7 (#195)

## 0.7.7-rc.1-aio.8 - 2026-11-30

### Features

- Mercury Treasury and Invest accounts list and sync (#187)

### Fixes

- List a Mercury account under both /treasury and /invest once (#188)

- An account under both /invest and /treasury is Mercury Invest (#189)

## 0.7.7-rc.1-aio.7 - 2026-11-30

### Fixes

- Mercury syncs drop unsettled transactions, page, honour the start date and report failures (#185)

## 0.7.7-rc.1-aio.6 - 2026-11-30

### Fixes

- Brex syncs import with the right signs and finish cleanly; Mercury status recovers, credit cards link, notes drop raw details (#183)

## 0.7.7-rc.1-aio.5 - 2026-11-30

### Features

- Statements for closed accounts, and per-job AI models (#181)

## 0.7.7-rc.1-aio.4 - 2026-11-29

### Fixes

- Reports count a closed account's history before it closed (#177)

### Tests

- Every environment read has a template field or a named exclusion (#176)

## 0.7.7-rc.1-aio.3 - 2026-11-29

### Fixes

- A scanned PDF falls back to the vision model

## 0.7.7-rc.1-aio.2 - 2026-11-29

### Documentation

- The full notes for 0.7.7-rc.1-aio.1 (#171)

### Fixes

- A family sync refreshes the page once, not once per account sync (#172)

## 0.7.7-rc.1-aio.1 - 2026-11-29

### Build

- Track upstream Sure 0.7.7-rc.1, the 0.7.7 release candidate (upstream also tags it v2026.11.30-rc.1); the alpha lane follows upstream's prereleases from alphas into their candidate, named by the semver tag (#168).
- Run Sure through upstream's entrypoint, which records the version stamp backups name their bundles by and preloads jemalloc for lower memory use (#168).
- Ship rclone for off-site backup copies (#168).

### Features

- Upstream's scheduled full-instance backups: set `SURE_BACKUP_ENABLED=true` for a daily bundle of the database, uploaded files and a manifest in `/backups`, pruned after `BACKUP_KEEP_DAYS` (#168).
- Manual backups, listing and restore with `sure-aio-backup` create, list and restore (#168).
- Hourly off-site copies to any rclone remote with `BACKUP_DESTINATION` and the `RCLONE_CONFIG_*` variables (#168).
- Offer `ALLOWED_ORIGINS` (the CORS allow-list) and `ANTHROPIC_ACCESS_TOKEN` in the template (#168).

### Upstream 0.7.7-rc.1

- A merchant page with its transactions across accounts, and logos for family merchants.
- Category suggestions from past transaction names, and category colors that carry to subcategories.
- An opt-in cashflow preview chart, a faster transactions list, and Bills counting the next 7 days across month boundaries.
- Crypto accounts can fund goals; vehicles take a purchase price and date.
- MCP discovery advertises its read_write scope and supports path-scoped protected resources.
- Ed25519 Coinbase CDP API keys, OpenRouter usage costs, and SSO providers on the mobile login.

## 0.7.7-alpha.10-aio.1 - 2026-11-28

### Build

- Track upstream Sure alpha 0.7.7-alpha.10 (upstream also tags it v2026.11.25-alpha), named by Sure's semver alpha (#164).
- Pin the upstream amd64 and arm64 image index and verify its Rack 3.2.8 and Addressable 2.9.1 bundle versions.
- Move to the shared aio-base s6-overlay 3.2.3.2.

### Features

- Expose the settings Sure added through 0.7.6 and the 2026.11 alphas (#160).
- Offer every runtime setting Sure reads, blank meaning upstream's default (#161).
- Block imports into existing categories, tags or merchants during preflight.
- Preserve split source IDs, notes and transfer links with the upstream importer, including its import history and session handling.

### Fixes

- Keep Sure's shared product feedback off by default (#158).
- Name the Sure alpha by its upstream semver alpha again (#164).

### Component Customizations

- Preserve the Sure AIO alpha import-limit overlay documented in `docs/alpha-lane.md`.
- Preserve the strict SureImport preflight/failure overlay until the pinned upstream alpha includes equivalent behavior.
- Preserve the route-parity importer overlay for Enhanced NDJSON split/transfer proof packages until upstream carries it.
- Keep `SURE_IMPORT_MAX_NDJSON_SIZE_MB` and `SURE_IMPORT_MAX_ROWS` alpha-only.
- Do not add dirty-target taxonomy merge as a Unraid template or environment control.
- Keep alpha passkey/WebAuthn template controls separate from stable.

## 0.7.3-alpha.6-aio.1 - 2026-07-27

### Build

- Track upstream Sure Alpha 0.7.3-alpha.6.
- Publish Docker Hub and GHCR tags with the configured component revision tag.

### Component Customizations

- Preserve the Sure AIO alpha import-limit overlay documented in `docs/alpha-lane.md`.
- Preserve the strict SureImport preflight/failure overlay until the pinned upstream alpha includes equivalent behavior.
- Preserve the route-parity importer overlay for Enhanced NDJSON split/transfer proof packages until upstream carries it.
- Keep `SURE_IMPORT_MAX_NDJSON_SIZE_MB` and `SURE_IMPORT_MAX_ROWS` alpha-only.
- Do not add dirty-target taxonomy merge as a Unraid template or environment control.
- Keep alpha passkey/WebAuthn template controls separate from stable.

## 0.7.2-alpha.7-aio.2 - 2026-06-18

### Maintenance

- Enable alpha published smoke target

### Refactors

- Migrate to the shared aio-base s6 overlay (#140)

## 0.7.2-alpha.7-aio.1 - 2026-06-17

### Build

- Track upstream Sure Alpha 0.7.2-alpha.7.
- Publish Docker Hub and GHCR tags with the configured component revision tag.

### Component Customizations

- Preserve the Sure AIO alpha import-limit overlay documented in `docs/alpha-lane.md`.
- Preserve the strict SureImport preflight/failure overlay until the pinned upstream alpha includes equivalent behavior.
- Preserve the route-parity importer overlay for Enhanced NDJSON split/transfer proof packages until upstream carries it.
- Keep `SURE_IMPORT_MAX_NDJSON_SIZE_MB` and `SURE_IMPORT_MAX_ROWS` alpha-only.
- Do not add dirty-target taxonomy merge as a Unraid template or environment control.
- Keep alpha passkey/WebAuthn template controls separate from stable.

## 0.7.2-alpha.5-aio.1 - 2026-06-12

### Build

- Track upstream Sure Alpha 0.7.2-alpha.5.
- Publish Docker Hub and GHCR tags with the configured component revision tag.

### Component Customizations

- Preserve the Sure AIO alpha import-limit overlay documented in `docs/alpha-lane.md`.
- Preserve the strict SureImport preflight/failure overlay until the pinned upstream alpha includes equivalent behavior.
- Preserve the route-parity importer overlay for Enhanced NDJSON split/transfer proof packages until upstream carries it.
- Keep `SURE_IMPORT_MAX_NDJSON_SIZE_MB` and `SURE_IMPORT_MAX_ROWS` alpha-only.
- Do not add dirty-target taxonomy merge as a Unraid template or environment control.
- Keep alpha passkey/WebAuthn template controls separate from stable.

## 0.7.2-alpha.2-aio.1 - 2026-06-02

### Build

- Track upstream Sure Alpha 0.7.2-alpha.2.
- Publish Docker Hub and GHCR tags with the configured component revision tag.

### Component Customizations

- Preserve the Sure AIO alpha import-limit overlay documented in `docs/alpha-lane.md`.
- Preserve the strict SureImport preflight/failure overlay until the pinned upstream alpha includes equivalent behavior.
- Preserve the route-parity importer overlay for Enhanced NDJSON split/transfer proof packages until upstream carries it.
- Keep `SURE_IMPORT_MAX_NDJSON_SIZE_MB` and `SURE_IMPORT_MAX_ROWS` alpha-only.
- Do not add dirty-target taxonomy merge as a Unraid template or environment control.
- Keep alpha passkey/WebAuthn template controls separate from stable.

## 0.7.2-alpha.1-aio.1 - 2026-06-02

### Build

- Track upstream Sure Alpha 0.7.2-alpha.1.
- Publish Docker Hub and GHCR tags with the configured component revision tag.

### Component Customizations

- Preserve the Sure AIO alpha import-limit overlay documented in `docs/alpha-lane.md`.
- Preserve the strict SureImport preflight/failure overlay until the pinned upstream alpha includes equivalent behavior.
- Preserve the route-parity importer overlay for Enhanced NDJSON split/transfer proof packages until upstream carries it.
- Keep `SURE_IMPORT_MAX_NDJSON_SIZE_MB` and `SURE_IMPORT_MAX_ROWS` alpha-only.
- Do not add dirty-target taxonomy merge as a Unraid template or environment control.
- Keep alpha passkey/WebAuthn template controls separate from stable.

## 0.7.1-alpha.11-aio.2 - 2026-06-01

### Fixes

- Preserve Rails origin checks behind reverse proxies.
- Add null-origin compatibility for Sure 0.7.1 alpha proxy login paths.
- Allow the browser service worker behind reverse proxies without triggering Rails cross-origin JavaScript protection.

### Component Customizations

- Preserve the Sure AIO alpha import-limit overlay documented in `docs/alpha-lane.md`.
- Preserve the strict SureImport preflight/failure overlay until the pinned upstream alpha includes equivalent behavior.
- Preserve the route-parity importer overlay for Enhanced NDJSON split/transfer proof packages until upstream carries it.
- Keep `SURE_IMPORT_MAX_NDJSON_SIZE_MB` and `SURE_IMPORT_MAX_ROWS` alpha-only.
- Do not add dirty-target taxonomy merge as a Unraid template or environment control.
- Keep alpha passkey/WebAuthn template controls separate from stable.

## 0.7.1-alpha.11-aio.1 - 2026-05-25

### Build

- Track upstream Sure Alpha 0.7.1-alpha.11.
- Publish Docker Hub and GHCR tags with the configured component revision tag.

### Component Customizations

- Preserve the Sure AIO alpha import-limit overlay documented in `docs/alpha-lane.md`.
- Preserve the strict SureImport preflight/failure overlay until the pinned upstream alpha includes equivalent behavior.
- Preserve the route-parity importer overlay for Enhanced NDJSON split/transfer proof packages until upstream carries it.
- Keep `SURE_IMPORT_MAX_NDJSON_SIZE_MB` and `SURE_IMPORT_MAX_ROWS` alpha-only.
- Do not add dirty-target taxonomy merge as a Unraid template or environment control.
- Keep alpha passkey/WebAuthn template controls separate from stable.

## 0.7.1-alpha.10-aio.1 - 2026-05-22

### Build

- Track upstream Sure Alpha 0.7.1-alpha.10.
- Publish Docker Hub and GHCR tags with the configured component revision tag.

### Component Customizations

- Preserve the Sure AIO alpha import-limit overlay documented in `docs/alpha-lane.md`.
- Preserve the strict SureImport preflight/failure overlay until the pinned upstream alpha includes equivalent behavior.
- Preserve the route-parity importer overlay for Enhanced NDJSON split/transfer proof packages until upstream carries it.
- Keep `SURE_IMPORT_MAX_NDJSON_SIZE_MB` and `SURE_IMPORT_MAX_ROWS` alpha-only.
- Do not add dirty-target taxonomy merge as a Unraid template or environment control.
- Keep alpha passkey/WebAuthn template controls separate from stable.

## 0.7.1-alpha.9-aio.2 - 2026-05-19

### Fixes

- Harden Sure runtime, alpha import preflight, template secret masking, and release paths.
- Enforce capped alpha import limits and structured malformed Account preflight errors.
- Derive external assistant session keys when operators leave the shared key blank.
- Tighten first-boot database readiness so Rails waits for authenticated PostgreSQL access.

## 0.7.1-alpha.9-aio.1 - 2026-05-19

### Build

- Track upstream Sure Alpha 0.7.1-alpha.9.
- Publish Docker Hub and GHCR tags with the configured component revision tag.

### Component Customizations

- Preserve the Sure AIO alpha import-limit overlay documented in `docs/alpha-lane.md`.
- Preserve the strict SureImport preflight/failure overlay until the pinned upstream alpha includes equivalent behavior.
- Preserve the route-parity importer overlay for Enhanced NDJSON split/transfer proof packages until upstream carries it.
- Keep `SURE_IMPORT_MAX_NDJSON_SIZE_MB` and `SURE_IMPORT_MAX_ROWS` alpha-only.
- Do not add dirty-target taxonomy merge as a Unraid template or environment control.
- Keep alpha passkey/WebAuthn template controls separate from stable.

## 0.7.1-alpha.7-aio.8 - 2026-05-19

### Alpha Customizations

- Add the self-hosted admin financial reset UI under Settings -> Self-Hosting -> Danger Zone, backed by the same dry-run/destructive reset service as the Rails task.
- Keep admin reset out of the Unraid template/env surface; operators review scope and counts in the app UI or run the explicit Rails task.
- Clarify that WebAuthn env vars only configure browser trust, and passkeys are added inside Sure from Settings -> Security after authenticator-app 2FA is enabled.
- Keep stable `sure-aio` unchanged; this release history applies only to `sure-aio-alpha`.

## 0.7.1-alpha.7-aio.7 - 2026-05-19

### Alpha Customizations

- Add a self-hosted admin reset task for clearing one selected user's family financial/import data before a fresh import while preserving user/auth records.
- Keep the reset task dry-run by default and require `CONFIRM_RESET_FINANCIAL_DATA=yes` for destructive use.
- Keep reset controls out of the Unraid template/env surface; run the task explicitly inside the Rails container.
- Keep stable `sure-aio` unchanged; this release history applies only to `sure-aio-alpha`.

## 0.7.1-alpha.7-aio.6 - 2026-05-18

### Alpha Customizations

- Add a strict alpha-only SureImport preflight overlay so bad Sure NDJSON fails before publish/enqueue with specific blocking errors instead of the generic failure path.
- Show the persisted `import.error` details on the SureImport failure page so operators can see the actual preflight/import error list.
- Keep the dirty-target merge option out of Unraid template/env controls; alpha certification remains strict unless upstream/API support explicitly proves merge mode.
- Keep stable `sure-aio` unchanged; this release history applies only to `sure-aio-alpha`.

## 0.7.1-alpha.7-aio.5 - 2026-05-18

### Build

- Reissue the current Sure alpha package to the dedicated `jsonbored/sure-aio-alpha` Docker Hub and GHCR packages after `0.7.1-alpha.7-aio.4` was published under the shared stable package path.
- Keep the alpha registry tag set intentionally small: `latest-alpha` plus the explicit `0.7.1-alpha.7-aio.5` package tag.
- Keep runtime behavior aligned with the prior alpha lane builds: upstream Sure alpha 0.7.1-alpha.7, the alpha-only import-limit overlay, and alpha WebAuthn template controls.
- Keep stable `sure-aio` unchanged; this release history applies only to `sure-aio-alpha`.

## 0.7.1-alpha.7-aio.4 - 2026-05-18

### Build

- Reissue the current Sure alpha package with registry tags and GitHub prerelease history aligned after `0.7.1-alpha.7-aio.3` was created while the alpha Dockerfile still declared AIO revision 2.
- Keep runtime behavior aligned with the prior alpha lane builds: upstream Sure alpha 0.7.1-alpha.7, the alpha-only import-limit overlay, the alpha registry tags configured for that revision, and alpha WebAuthn template controls.
- Keep stable `sure-aio` unchanged; this release history applies only to `sure-aio-alpha`.

## 0.7.1-alpha.7-aio.3 - 2026-05-18

### Build

- Reissue the current Sure alpha package from the latest main commit after the immutable `0.7.1-alpha.7-aio.2` prerelease was already published from an older commit.
- Keep runtime behavior aligned with `0.7.1-alpha.7-aio.2`: upstream Sure alpha 0.7.1-alpha.7, the alpha-only import-limit overlay, the alpha registry tags configured for that revision, and alpha WebAuthn template controls.
- Keep stable `sure-aio` unchanged; this release history applies only to `sure-aio-alpha`.

## 0.7.1-alpha.7-aio.2 - 2026-05-18

### Build

- Reissue the current Sure alpha package with a new AIO revision after fleet release-history isolation fixes.
- Publish the alpha lane with alpha-only registry tags for this revision.
- Keep runtime behavior aligned with `0.7.1-alpha.7-aio.1`: upstream Sure alpha 0.7.1-alpha.7, the alpha-only import-limit overlay, and the alpha WebAuthn template controls.
- Keep stable `sure-aio` unchanged; this release history applies only to `sure-aio-alpha`.

## 0.7.1-alpha.7-aio.1 - 2026-05-18

### Build

- Track upstream Sure alpha 0.7.1-alpha.7.
- Publish alpha Docker Hub and GHCR tags with a distinct AIO revision tag.

### Alpha Customizations

- Keep stable `sure-aio` unchanged; this release history applies only to `sure-aio-alpha`.
- Add the alpha-only import-limit overlay documented in `docs/alpha-lane.md`.
- Expose `SURE_IMPORT_MAX_NDJSON_SIZE_MB` with a raised default of `250`.
- Expose `SURE_IMPORT_MAX_ROWS` with a raised default of `1000000`.
- Expose upstream alpha passkey/WebAuthn controls in the alpha Unraid template:
  `WEBAUTHN_RP_ID` and `WEBAUTHN_ALLOWED_ORIGINS`.
