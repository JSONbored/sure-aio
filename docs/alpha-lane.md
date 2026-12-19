# Sure AIO Alpha Lane

`sure-aio-alpha` is the testing lane for Sure prereleases and small wrapper-only experiments. It is separately installable from stable `sure-aio`, publishes to the dedicated `jsonbored/sure-aio-alpha` Docker Hub and GHCR packages, and uses separate Unraid appdata paths.

Alpha updates track upstream `we-promise/sure` alpha prereleases through `aio-fleet`, and follow each line into its release candidate (`v0.7.7-rc.1` after `v0.7.7-alpha.10`), since upstream publishes no further alphas on a line once it reaches its candidate. Each is named by its semver tag (`0.7.7-rc.1-aio.1`), never upstream's date-named alias. Routine alpha bumps publish images, update the alpha template, and create/update GitHub prereleases under the `sure-alpha/` tag namespace without creating stable Sure AIO release debt.

Release history for this lane lives in `CHANGELOG.alpha.md`. Image tags are intentionally limited to `latest-alpha` and the explicit alpha AIO revision tag, such as `0.7.1-alpha.7-aio.8`.

## Upstream Alpha Template Surface

The alpha Unraid template exposes upstream alpha-only self-hosting controls when they are useful for testing and documented upstream:

- `WEBAUTHN_RP_ID`
- `WEBAUTHN_ALLOWED_ORIGINS`

These are not wrapper patches. They belong to upstream Sure's passkey/WebAuthn MFA alpha work and are shown in the alpha template only until the feature stabilizes.

The WebAuthn values only configure browser trust for the relying party. Users still add passkeys inside Sure from Settings -> Security after authenticator-app 2FA is enabled.

The alpha XML changelog must call out exposed upstream alpha controls separately from wrapper patches so users can tell what came from Sure and what came from AIO.

## Patch Ledger

### import-limits-env

- Status: active alpha-only overlay.
- Overlay: `rootfs-alpha/rails/config/initializers/sure_aio_alpha_import_limits.rb`.
- Defaults: `SURE_IMPORT_MAX_NDJSON_SIZE_MB=250`, `SURE_IMPORT_MAX_ROWS=1000000`.
- Why: local alpha testing needs larger Sure NDJSON imports than upstream's current `10MB` upload limit and `100000` row/import limit.
- Upstream issue/PR: none yet.
- Promotion/removal path: keep alpha-only until the behavior is accepted upstream or we deliberately decide the raised/configurable limits are safe for stable Unraid users.

### import-preflight-strict

- Status: active alpha-only overlay.
- Overlay: `rootfs-alpha/rails/config/initializers/sure_aio_alpha_import_preflight.rb` and `rootfs-alpha/rails/app/views/imports/_failure.html.erb`.
- Defaults: strict clean-target validation before `SureImport#publish_later` and `SureImport#publish`.
- Why: alpha certification needs specific operator-visible failures for dirty taxonomy, missing required fields, unsupported record types, bad accountables, duplicate valuation rows, and missing references instead of the generic failure screen.
- Template/env surface: none. Dirty-target merge is not an Unraid variable and should remain explicit upstream/API behavior when separately proven.
- Upstream 0.7.7-alpha.9 (tagged 2026.11.23-alpha) supplies the preflight model, API errors and enqueue rollback. The wrapper promotes existing taxonomy collisions to blocking errors for this lane.
- Promotion/removal path: remove this overlay once the pinned upstream alpha image includes equivalent model/API/UI preflight behavior.

### route-parity-importer

- Status: active alpha-only overlay.
- Overlay: `rootfs-alpha/rails/config/initializers/sure_aio_alpha_route_parity_importer.rb`.
- Upstream 0.7.7-alpha.9 (tagged 2026.11.23-alpha) creates split entries, import associations and transfer links. The wrapper preserves Enhanced NDJSON split source notes, generated IDs and the `simpsplit_` aliases used by older transfer records, including when a later import replays a split (upstream 0.7.8-alpha.4 then keeps, remaps or forgets the replayed lines' mappings, and the aliases follow).
- Template/env surface: none.
- Promotion/removal path: remove once the pinned upstream alpha image includes equivalent split-line and transfer ID mapping behavior.

### family-sync-single-refresh

- Status: active alpha-only overlay.
- Overlay: `rootfs-alpha/rails/config/initializers/sure_aio_alpha_family_sync_toast.rb`.
- Defaults: while a family's own sync is pending or syncing, the sync toast is held; the family sync's completion sends it once.
- Why: every account and provider sync completion broadcast the toast, whose controller refreshes the page 500 ms later. A family sync of 143 child syncs reloaded the page about once a second for two minutes, so the app was unusable during a sync.
- Template/env surface: none.
- Upstream issue/PR: we-promise/sure#5971.
- Promotion/removal path: remove once the pinned upstream alpha refreshes once per family sync.

### pdf-vision-fallback

- Status: active alpha-only overlay, narrowed in 0.7.8-alpha.4-aio.1.
- Overlay: `rootfs-alpha/rails/config/initializers/sure_aio_alpha_pdf_vision_fallback.rb`.
- Defaults: a PDF page whose text layer holds only whitespace and zero-width characters (U+200B, U+2060, U+FEFF) reads
  as a page without text (`DocumentFile#text_pages`), so `:auto` renders an image-only scan for a vision model, and a
  mixed PDF reports those pages as blank.
- Why: upstream 0.7.8-alpha.4 reads the text layer page by page without page markers and treats Unicode whitespace as
  blank, which retired the first version's marker handling (it hooked `Provider::Openai::PdfProcessor`, which alpha.4
  removed). Zero-width characters are whitespace to neither `String#strip` nor `blank?`, so a scan whose text layer
  held only those still counted as text, and `:auto` read its empty text instead of the page images.
- Template/env surface: none. The vision model is the one the AI configuration routes `extract_pdf` to, which must
  accept images.
- Upstream issue/PR: we-promise/sure#6645 (a text layer of only zero-width characters counts as text), following
  we-promise/sure#5972, which closed with upstream's page-by-page reading.
- Promotion/removal path: remove once the pinned upstream alpha treats a page of only zero-width characters as blank.

### reports-count-closed-accounts

- Status: active alpha-only overlay.
- Overlay: `rootfs-alpha/rails/config/initializers/sure_aio_alpha_reportable_closed_accounts.rb`.
- Defaults: a disabled (closed) account's entries dated before the day it was disabled count in the income statement, budgets and dashboard totals, the same rule the net-worth series applies; `pending_deletion` accounts stay out. `IncomeStatement::Totals::CACHE_VERSION` gains `+closed-accounts`, so totals cached before the overlay are not served. Upstream 0.7.8-alpha.4's reportable transactions (a budget's transaction list and search filter) and report currencies follow the same rule, so they list the entries the totals count.
- Why: the report SQL kept only `draft` and `active` accounts, so a closed account's whole history vanished from every period. On an install whose history spans many closed accounts, a past year's income and spending showed only a small fraction of their totals across all accounts.
- Template/env surface: none.
- Upstream issue/PR: we-promise/sure#5973.
- Promotion/removal path: remove once the pinned upstream alpha's income statement counts a disabled account's history before `disabled_at`.

### closed-account-statements

- Status: active alpha-only overlay.
- Overlay: `rootfs-alpha/rails/config/initializers/sure_aio_alpha_closed_account_statements.rb`.
- Defaults: the statement upload, link and statement-page account pickers list `Account.historical` (draft, active, disabled; `pending_deletion` stays out). The statement matcher falls back to closed accounts only when no open account clears the minimum confidence (open accounts still win, and a tie still refuses to guess). A closed account's statement coverage expects months only up to its last transaction or statement.
- Why: Sure already reconciles a closed account's statements (`AccountStatement#reconciliation_status` reads its balances whatever its status), but the pickers and the matcher only saw `visible` accounts, so a closed account's statement could not be filed or suggested from the UI, and coverage marked every month since the account closed as missing. A long history keeps most of its bank statements on accounts that have since closed.
- Template/env surface: none.
- Upstream issue/PR: we-promise/sure#5974.
- Promotion/removal path: remove once the pinned upstream alpha lists and matches closed accounts for statements and ends a closed account's expected coverage at its last activity.

### ai-job-models

- Status: active alpha-only overlay, reworked in 0.7.8-alpha.4-aio.1 for upstream's per-feature routes.
- Overlay: `rootfs-alpha/rails/config/initializers/sure_aio_alpha_ai_job_models.rb`.
- Defaults: `CATEGORIZATION_MODEL` names the model of the `categorize`, `shadow_categorize`, `detect_merchants`,
  `enhance_merchants` and `bill_setup` routes on the OpenAI-compatible endpoint, as a text model (no vision or documents
  capability); `CHAT_MODEL` is the default model of new chats; `OPENAI_MODEL` keeps serving everything else, PDF import
  (vision) included. Unset variables leave upstream's single-model behaviour unchanged.
- Why: upstream 0.7.8-alpha.4 shipped the AI plumbing redesign (we-promise/sure#4440): every AI feature runs on a route,
  and the environment configuration (`Ai::LegacyEnvConfig`) still points every route but chat at one model. With a
  local OpenAI-compatible router that holds one chat model at a time, the vision model PDF import needs then serves the
  text jobs too, forcing model swaps that stall the router's other consumers; the template already exposed
  `CATEGORIZATION_MODEL` and `CHAT_MODEL`, which upstream never read. The first version wrapped `Provider::Openai`'s job
  methods, which alpha.4 removed.
- Template/env surface: `CATEGORIZATION_MODEL`, `CHAT_MODEL` (existing template fields). Pair a larger local model with
  `LLM_CONTEXT_WINDOW` set to the router's context size: Sure's default 2048-token window rejects a categorization prompt
  for a family with a few hundred categories before any call is made.
- Upstream issue/PR: we-promise/sure#4245 (separate chat and background-job models) was closed as not planned in favour
  of we-promise/sure#4440; alpha.4 ships its per-feature routes but builds every one but chat from one environment model.
  we-promise/sure#6646 asks for a model per route in the environment configuration until #4440 lands.
- Promotion/removal path: remove once the pinned upstream alpha lets the environment (or a supported configuration) name
  a model per route.

### admin-financial-reset

- Status: active alpha-only overlay, narrowed in 0.7.8-alpha.4-aio.1 to upstream's own reset service.
- Overlay: `rootfs-alpha/rails/config/initializers/sure_aio_alpha_admin_reset_ui.rb`,
  `rootfs-alpha/rails/app/views/settings/hostings/*`, and `rootfs-alpha/rails/lib/tasks/sure_admin.rake`.
- UI: Settings -> Self-Hosting -> Danger Zone -> Review reset, beside upstream's own Danger Zone actions (the Danger
  Zone partial is upstream's with the reset row added).
- Command: `bin/rails sure:admin:reset_financial_data USER_EMAIL="user@example.com"` for dry-run, or add
  `CONFIRM_RESET_FINANCIAL_DATA=yes` for destructive reset.
- Defaults: the UI shows a dry-run/count preview and requires server-validated typed confirmation; the task is dry-run
  unless the confirmation environment variable is set exactly to `yes`.
- Why: self-hosted alpha operators need a safe way to clear one selected family workspace before re-importing a complete
  Sure NDJSON package. Upstream ships the reset service (`Family::FinancialDataReset`, run by its profile and API
  resets) but no self-hosting admin UI or task for it.
- Retired in 0.7.8-alpha.4-aio.1: the overlay's own copies of `Family::FinancialDataReset` and `FamilyResetJob`. The
  model was an older fork that missed newer import, rule and provider data and replaced upstream's class for upstream's
  own resets too; the job matched upstream byte for byte.
- Template/env surface: none. This is an explicit in-app admin action or Rails task, not an Unraid form control.
- Upstream issue/PR: we-promise/sure#6647 (an operator task that resets one family with a dry run first).
- Promotion/removal path: remove once the pinned upstream alpha image includes equivalent self-hosted admin reset behavior.

### security-page-passkey-hint

- Status: retired in 0.7.8-alpha.4-aio.1. The overlay replaced the whole Settings -> Security page to show the passkey
  section with an "Enable 2FA before adding passkeys" hint while authenticator-app 2FA was off.
- Overlay: none (was `rootfs-alpha/rails/app/views/settings/securities/show.html.erb`).
- Why it retired: against upstream 0.7.8-alpha.4 the copy dropped the password confirmation upstream now requires to
  turn 2FA off, the one-time code upstream requires to add a passkey, and the encryption-key warnings, so both actions
  failed and the warnings never showed. Upstream's page shows the passkey section once 2FA is on.

## Governance

- Every alpha customization must be named here and covered by validation.
- Prefer environment-driven Rails initializers over direct source patches because they survive daily alpha image bumps better.
- Use `patches/sure-alpha/` only when an initializer cannot hook the behavior cleanly.
- If an upstream alpha bump breaks an overlay, validation should fail before the alpha image is published.

## Validation Expectations

- XML tests must keep stable `sure-aio` free of alpha-only variables.
- XML tests must verify the beta marker, separate tag/template identity, separate appdata paths, import controls, WebAuthn controls, and alpha changelog text.
- Runtime tests must boot the alpha image and verify `/up`, `/rails/.sure-version`, import limit defaults/overrides/fallback behavior, WebAuthn environment parsing, strict SureImport preflight behavior, and the admin reset task/UI surface inside Rails.
- Runtime tests must scan the alpha image's own Rails for every environment name it reads outside `lib/tasks` and find each one a `sure-aio-alpha.xml` field or a named exclusion with its reason (`ALPHA_ENV_EXCLUSIONS` in `tests/integration/test_container_runtime.py`). An upstream bump that reads a new name fails until the template exposes it with a sane default or the exclusion says why it should not; an exclusion that no longer excuses a read fails too. A rake task's arguments (`lib/tasks`) are given when the task runs and are not template fields.

## Settings that are not environment

The transaction classifier, the rule matcher and the AI prompts are per-family settings in Sure's own UI (Settings), stored in its database. No template field sets them.

### brex-sync-complete-event

- Status: retired in 0.7.8-alpha.4-aio.1. Upstream 0.7.8-alpha.4 ships `BrexItem::SyncCompleteEvent`, and
  `Sync#perform_post_sync` rescues a broadcast failure itself.
- Overlay: none (was `rootfs-alpha/rails/app/models/brex_item/sync_complete_event.rb`).
- Why it existed: upstream had a `SyncCompleteEvent` for every provider item except Brex, and
  `Syncable#broadcast_sync_complete` resolves it as `self.class::SyncCompleteEvent`, so each Brex sync ended with
  `uninitialized constant BrexItem::SyncCompleteEvent`.
- Coverage kept: the provider-sync integration probe still asserts the event class, now upstream's own.
- Upstream issue/PR: we-promise/sure#5516; Mercury and Brex coverage gaps are tracked in we-promise/sure#5981.

### brex-posted-at-start

- Status: retired in 0.7.8-alpha.1-aio.1. Upstream 0.7.8-alpha.1 formats `posted_at_start` as a zone-less UTC date-time
  itself (`Provider::Brex#zone_less_utc_start`), and the method this overlay wrapped no longer exists.
- Overlay: none (was `rootfs-alpha/rails/config/initializers/sure_aio_alpha_brex_posted_at_start.rb`).
- Why it existed: Brex answers 400 Bad request to `posted_at_start` with any zone designator, and upstream sent
  `time.utc.iso8601`, so a Brex sync imported accounts but no transactions.
- Coverage kept: the provider-sync integration probe still asserts `2025-09-01T00:00:00`, now from upstream's own code.
- Upstream issue/PR: we-promise/sure#5976.

### mercury-status-recovery

- Status: active alpha-only overlay.
- Overlay: `rootfs-alpha/rails/config/initializers/sure_aio_alpha_mercury_status_recovery.rb`.
- Defaults: a Mercury connection marked `requires_update` returns to `good` once a sync fetches its accounts.
- Why: `MercuryItem::Importer` sets `requires_update` when Mercury rejects the credentials but never clears it (Brex's importer and Kraken's syncer do), so a connection whose token was replaced kept showing "requires update" after every successful sync.
- Template/env surface: none.
- Upstream issue/PR: we-promise/sure#5979; Mercury and Brex coverage gaps are tracked in we-promise/sure#5981.
- Promotion/removal path: remove once the pinned upstream alpha's Mercury importer clears the status after a successful fetch.

### mercury-credit-accounts

- Status: retired in 0.7.8-alpha.4-aio.1. Upstream 0.7.8-alpha.4 lists `GET /credit` accounts beside `GET /accounts`
  (best effort, named "Mercury Credit" when Mercury gives no name), `Provider::MercuryAdapter` supports `CreditCard`,
  and `MercuryAccount#balance_for` negates a credit card's balance.
- Overlay: none (was `rootfs-alpha/rails/config/initializers/sure_aio_alpha_mercury_credit_accounts.rb`).
- Why it existed: Mercury's API lists credit accounts under `GET /credit`, never under `GET /accounts`, and the adapter
  was depository only, so the card appeared in no setup list and no credit card account offered a Mercury link.
- Coverage kept: the provider-sync integration probe still asserts the card's listing (with and without `/credit`) and
  the adapter's `CreditCard` support, now from upstream's own code.
- Upstream issue/PR: we-promise/sure#5978; Mercury and Brex coverage gaps are tracked in we-promise/sure#5981.

### brex-cash-sign

- Status: active alpha-only overlay.
- Overlay: `rootfs-alpha/rails/config/initializers/sure_aio_alpha_brex_cash_sign.rb`.
- Defaults: a Brex cash account's transactions are booked with Sure's sign convention (an outflow positive), so a deposit or dividend is income and a payment out is spending. Card transactions are unchanged.
- Why: Brex reports cash amounts from the account holder's view (incoming positive, outgoing negative), while its card amounts already match Sure's convention (a purchase positive). `BrexEntry::Processor#amount` used Brex's sign for both, so cash deposits were booked as spending and payments out as income. Observed on a live cash account: every `DIVIDEND` and `REWARDS_REDEMPTION` row positive, outgoing `PAYMENT` rows negative.
- Template/env surface: none.
- Upstream issue/PR: we-promise/sure#5977; Mercury and Brex coverage gaps are tracked in we-promise/sure#5981.
- Promotion/removal path: remove once the pinned upstream alpha negates Brex cash amounts.

### mercury-notes-without-details

- Status: active alpha-only overlay.
- Overlay: `rootfs-alpha/rails/config/initializers/sure_aio_alpha_mercury_notes.rb`.
- Defaults: a Mercury transaction's notes hold only Mercury's memo (`note`).
- Why: `MercuryEntry::Processor#notes` appended Mercury's raw `details` object, stringified as a Ruby hash: an internal card id for card transactions, and the counterparty's address and full routing and account numbers for ACH and wires, in plain text in a user-facing, exportable field.
- Template/env surface: none.
- Upstream issue/PR: we-promise/sure#5980; Mercury and Brex coverage gaps are tracked in we-promise/sure#5981.
- Promotion/removal path: remove once the pinned upstream alpha stops writing `details` into notes. Notes written before the overlay keep their text until edited.

### mercury-unsettled-transactions

- Status: active alpha-only overlay.
- Overlay: `rootfs-alpha/rails/config/initializers/sure_aio_alpha_mercury_unsettled.rb`.
- Defaults: a Mercury transaction that is `failed`, `cancelled`, `blocked` or `reversed` is never booked, and an entry imported for it earlier is removed (excluded instead when something else still references it). The importer refreshes a stored transaction whenever its status, amount, posted date, memo or names change, and each account's processing ends with the shared pending cleanup (`Entry.reconcile_pending_duplicates`, `Entry.auto_exclude_stale_pending(mark: true)`, as Enable Banking runs it, so a stale pending entry that Mercury later posts under the same id is re-activated rather than left excluded).
- Why: `MercuryEntry::Processor` skipped only `failed`, so cancelled, blocked and reversed transactions were booked as real money. The importer replaced its stored copy only on a pending-to-posted change, so later changes never reached the processor, and Mercury never ran the stale-pending cleanup the SimpleFIN and Enable Banking importers run.
- Template/env surface: none.
- Upstream issue/PR: we-promise/sure#5153 (existing report); coverage gaps tracked in we-promise/sure#5981.
- Promotion/removal path: remove once the pinned upstream alpha treats every non-pending, non-sent status as unsettled and refreshes changed transactions.

### mercury-transaction-pagination

- Status: retired in 0.7.8-alpha.4-aio.1. Upstream 0.7.8-alpha.4's `MercuryItem::Importer` pages each account's
  transactions itself (`fetch_transaction_pages`, 1000 per request, stopping on a short page and refusing a repeated
  full page).
- Overlay: none (was `rootfs-alpha/rails/config/initializers/sure_aio_alpha_mercury_pagination.rb`).
- Why it existed: `Provider::Mercury#get_account_transactions` made one request, so a window larger than one page
  silently lost its remaining transactions.
- Coverage kept: the Mercury correctness probe still asserts a 1200-transaction window arrives whole, now through
  upstream's importer.
- Upstream issue/PR: we-promise/sure#4557 and #5481; coverage gaps tracked in we-promise/sure#5981.

### mercury-sync-start-date

- Status: active alpha-only overlay.
- Overlay: `rootfs-alpha/rails/config/initializers/sure_aio_alpha_mercury_sync_window.rb`.
- Defaults: an account's first Mercury sync starts at the connection's `sync_start_date` when one is set; later syncs keep the stock incremental window.
- Why: `MercuryItem::Importer` ignored `sync_start_date`, so a first sync reached back at most 90 days. Brex's importer already honours the setting.
- Template/env surface: none.
- Upstream issue/PR: we-promise/sure#5155 (existing report).
- Promotion/removal path: remove once the pinned upstream alpha's Mercury importer honours `sync_start_date`.

### mercury-names-and-merchants

- Status: active alpha-only overlay.
- Overlay: `rootfs-alpha/rails/config/initializers/sure_aio_alpha_mercury_names.rb`.
- Defaults: money moving between the holder's own Mercury accounts (internal and treasury transfers, `Mercury Checking/Savings/Credit/Treasury` counterparties) creates no merchant, and a transaction whose counterparty is Mercury itself is named by its bank description.
- Why: every counterparty became a merchant, so the holder's own accounts filled the merchant list, and Mercury-issued credits (disputes, reversals, interest) were all named "Mercury".
- Template/env surface: none.
- Upstream issue/PR: coverage gaps tracked in we-promise/sure#5981.
- Promotion/removal path: remove once the pinned upstream alpha creates Mercury merchants only for third parties.

### provider-rate-limit-retry

- Status: active alpha-only overlay.
- Overlay: `rootfs-alpha/rails/config/initializers/sure_aio_alpha_provider_rate_limit_retry.rb`.
- Defaults: a Mercury or Brex GET answered 429 is retried up to twice, after the server's Retry-After (1-30 s) or an exponential backoff.
- Why: both providers raised on the first 429, failing that account's import for the whole sync cycle.
- Template/env surface: none.
- Upstream issue/PR: coverage gaps tracked in we-promise/sure#5981.
- Promotion/removal path: remove once the pinned upstream alpha retries rate-limited provider requests.

### mercury-archived-accounts

- Status: active alpha-only overlay.
- Overlay: `rootfs-alpha/rails/config/initializers/sure_aio_alpha_mercury_archived_accounts.rb`.
- Defaults: an archived Mercury account that is not linked is left out of the import, and unlinked archived records already stored are dropped; a linked archived account keeps updating.
- Why: `/accounts` lists archived accounts, and the importer created an unlinked record for each, so a connection with a closed account showed "accounts need setup" forever.
- Template/env surface: none.
- Upstream issue/PR: coverage gaps tracked in we-promise/sure#5981.
- Promotion/removal path: remove once the pinned upstream alpha skips archived Mercury accounts that are not linked.

### mercury-treasury-and-invest

- Status: active alpha-only overlay.
- Overlay: `rootfs-alpha/rails/config/initializers/sure_aio_alpha_mercury_treasury_invest.rb`.
- Defaults: a Mercury connection lists its Treasury accounts (named "Mercury Treasury", kind `treasury`, linked as depository accounts) and its Mercury Invest accounts (named "Mercury Invest", kind `investment`, linked as investment accounts) beside the depository and credit accounts. A Treasury account imports its whole ledger (dividends, fees, deposits, withdrawals, valuation changes, fund orders, credits, amendments) in Mercury's standard transaction shape, so the stock processor books it. An Invest account syncs its balance. An account Mercury lists under both (Mercury Personal's investment account has one id in each) is listed once, as Invest, and imports the ledger `/treasury` exposes for it.
- Why: Mercury lists these accounts only under `GET /treasury` and `GET /invest`, never under `GET /accounts`, so neither could be linked. A Treasury account's value changes are only in `GET /treasury/{id}/transactions`; `GET /account/{id}/transactions` returns its transfers alone. Checked against statement-reconciled Treasury history: 31 of 38 ledger entries matched one-for-one across every entry type, with Sure's amount the negated Mercury amount.
- Template/env surface: none.
- Upstream issue/PR: coverage gaps tracked in we-promise/sure#5981.
- Promotion/removal path: remove once the pinned upstream alpha lists and imports Mercury Treasury and Invest accounts. Invest activity (trades, dividends) is not imported yet: no account it can be measured against has any.

### mercury-balance-anchor

- Status: active alpha-only overlay.
- Overlay: `rootfs-alpha/rails/config/initializers/sure_aio_alpha_mercury_anchor.rb`.
- Defaults: each sync of a linked Mercury depository or credit card account records the fetched balance as the account's
  current anchor, dated today, once the sync's transactions are imported. After a clean import a previous anchor moves
  forward in place; after a partial import, or when the previous anchor carries notes or a statement match, it is kept
  as a reconciliation. A sync whose account Mercury returns without a balance fails instead of changing the balance.
- Why: `MercuryAccount::Processor` updated only the account's cached balance. A linked account's balances are rebuilt
  backwards from its current anchor, so the series kept ending at the previous anchor and the next sync purged every
  daily balance after it. The anchor is read part way through its day: kept as that day's balance (as
  0.7.8-alpha.4-aio.1 did, recording it before the sync's transactions), a transaction Mercury posted later the same day
  showed as a jump in the daily balances.
- Template/env surface: none.
- Upstream issue/PR: we-promise/sure#6644 (split from item 19 of the coverage gaps tracked in we-promise/sure#5981).
- Promotion/removal path: remove once the pinned upstream alpha's Mercury processor records the fetched balance as the
  account's current anchor.

### kraken-closed-positions

- Status: active alpha-only overlay.
- Overlay: `rootfs-alpha/rails/config/initializers/sure_aio_alpha_kraken_positions.rb`.
- Defaults: when a sync on the day of a sale finds an asset Kraken reports at an explicit zero balance, absent from its
  priced assets, and whose latest ledger row is a fee-free spot trade matching the imported trade, today's spot holding
  for that asset is set to zero. A trade pair the suffix fallback split at its separator (`PAXG/USDC` read as `PAXG/`
  and `USDC`) is normalized through Kraken's asset metadata.
- Why: Kraken leaves zero balances out of its priced assets, so a second sync on the day of a sale kept that morning's
  position, and the account showed an asset it no longer held.
- Template/env surface: none.
- Upstream issue/PR: we-promise/sure#6642 (a sold asset stays held until the day ends) and we-promise/sure#6643 (a
  slash-form pair resolves to the wrong base).
- Promotion/removal path: remove once the pinned upstream alpha zeroes a Kraken position sold to an explicit zero
  balance.
