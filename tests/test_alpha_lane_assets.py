from __future__ import annotations

import re
from pathlib import Path
from xml.etree import ElementTree  # nosec B405

ROOT = Path(__file__).resolve().parents[1]


def _xml_root(path: str) -> ElementTree.Element:
    return ElementTree.parse(ROOT / path).getroot()  # nosec B314


def _config_targets(root: ElementTree.Element) -> dict[str, ElementTree.Element]:
    return {
        str(config.get("Target")): config
        for config in root.findall("Config")
        if config.get("Target")
    }


def _host_paths(root: ElementTree.Element) -> set[str]:
    return {
        host_dir.text or ""
        for host_dir in root.findall("./Data/Volume/HostDir")
        if host_dir.text
    }


def test_alpha_template_has_separate_identity_and_storage() -> None:
    stable = _xml_root("sure-aio.xml")
    alpha = _xml_root("sure-aio-alpha.xml")

    assert stable.findtext("Name") == "sure-aio"  # nosec B101
    assert alpha.findtext("Name") == "sure-aio-alpha"  # nosec B101
    assert (  # nosec B101
        alpha.findtext("Repository") == "jsonbored/sure-aio-alpha:latest-alpha"
    )
    assert (  # nosec B101
        alpha.findtext("Registry")
        == "https://hub.docker.com/r/jsonbored/sure-aio-alpha"
    )
    assert alpha.findtext("TemplateURL", "").endswith(  # nosec B101
        "/sure-aio-alpha.xml"
    )
    assert stable.findtext("Beta") is None  # nosec B101
    assert alpha.findtext("Beta") == "True"  # nosec B101
    assert _host_paths(stable).isdisjoint(_host_paths(alpha))  # nosec B101
    assert all(  # nosec B101
        path.startswith("/mnt/user/appdata/sure-aio-alpha/")
        for path in _host_paths(alpha)
    )
    assert "Testing / Unstable" in alpha.findtext("Overview", "")  # nosec B101
    assert "stable [code]sure-aio[/code] appdata" in alpha.findtext(  # nosec B101
        "Overview", ""
    )


def test_stable_and_alpha_ca_metadata_is_complete() -> None:
    stable = _xml_root("sure-aio.xml")
    alpha = _xml_root("sure-aio-alpha.xml")

    assert stable.findtext("Category") == "Productivity Tools:Utilities"  # nosec B101
    assert alpha.findtext("Category") == "Productivity Tools:Utilities"  # nosec B101
    assert (
        stable.findtext("ReadMe") == "https://github.com/JSONbored/sure-aio#readme"
    )  # nosec B101
    assert alpha.findtext("ReadMe") == (  # nosec B101
        "https://github.com/JSONbored/sure-aio#alpha-testing-lane"
    )

    for root in (stable, alpha):
        assert root.findtext("Requires")  # nosec B101
        assert root.findtext("DonateText") == (  # nosec B101
            "Support JSONbored on GitHub Sponsors."
        )
        assert root.findtext("DonateLink") == (  # nosec B101
            "https://github.com/sponsors/JSONbored"
        )
        assert len(root.findall("Screenshot")) == 3  # nosec B101

    assert all(  # nosec B101
        "/screenshots/sure-aio/" in screenshot.text
        for screenshot in stable.findall("Screenshot")
    )
    assert all(  # nosec B101
        "/screenshots/sure-aio-alpha/" in screenshot.text
        for screenshot in alpha.findall("Screenshot")
    )


def test_alpha_template_declares_import_limit_controls() -> None:
    stable_targets = _config_targets(_xml_root("sure-aio.xml"))
    alpha_targets = _config_targets(_xml_root("sure-aio-alpha.xml"))
    ndjson = alpha_targets["SURE_IMPORT_MAX_NDJSON_SIZE_MB"]
    rows = alpha_targets["SURE_IMPORT_MAX_ROWS"]

    # Stable Sure reads both limits since 0.7.6; stable keeps upstream's defaults.
    for target in ("SURE_IMPORT_MAX_NDJSON_SIZE_MB", "SURE_IMPORT_MAX_ROWS"):
        stable = stable_targets[target]
        assert stable.get("Name", "").startswith("[Import] ")  # nosec B101
        assert stable.get("Default") == ""  # nosec B101
    assert ndjson.text == "250"  # nosec B101
    assert ndjson.get("Default") == "250"  # nosec B101
    assert ndjson.get("Display") == "always"  # nosec B101
    assert ndjson.get("Required") == "false"  # nosec B101
    assert ndjson.get("Mask") == "false"  # nosec B101
    assert "raises upstream's 10 to 250" in ndjson.get("Description", "")  # nosec B101
    assert rows.text == "1000000"  # nosec B101
    assert rows.get("Default") == "1000000"  # nosec B101
    assert rows.get("Display") == "always"  # nosec B101
    assert rows.get("Required") == "false"  # nosec B101
    assert rows.get("Mask") == "false"  # nosec B101
    assert "web, API, and preflight" in rows.get("Description", "")  # nosec B101
    assert alpha_targets["3000"].text == "3001"  # nosec B101


def test_stable_and_alpha_mask_secret_bearing_network_fields() -> None:
    for template in ("sure-aio.xml", "sure-aio-alpha.xml"):
        targets = _config_targets(_xml_root(template))

        assert targets["HTTPS_PROXY"].get("Mask") == "true"  # nosec B101
        assert targets["HTTP_PROXY"].get("Mask") == "true"  # nosec B101
        assert targets["NO_PROXY"].get("Mask") == "false"  # nosec B101
        assert (  # nosec B101
            targets["SURE_REFERRER_POLICY"].get("Default")
            == "strict-origin-when-cross-origin"
        )
        assert targets["SURE_REFERRER_POLICY"].text == (  # nosec B101
            "strict-origin-when-cross-origin"
        )
        assert "Origin: null" in targets["SURE_REFERRER_POLICY"].get(  # nosec B101
            "Description", ""
        )
        assert targets["SURE_CSRF_ORIGIN_CHECK"].get("Default") == "true"  # nosec B101
        assert targets["SURE_CSRF_ORIGIN_CHECK"].text == "true"  # nosec B101
        assert "Origin: null" in targets["SURE_CSRF_ORIGIN_CHECK"].get(  # nosec B101
            "Description", ""
        )
        assert "CSRF token validation remains enabled" in targets[  # nosec B101
            "SURE_CSRF_ORIGIN_CHECK"
        ].get("Description", "")
        assert targets["REDIS_URL"].get("Mask") == "true"  # nosec B101
        assert targets["REDIS_SENTINEL_HOSTS"].get("Mask") == "false"  # nosec B101
        assert (
            targets["EXTERNAL_ASSISTANT_SESSION_KEY"].get("Default") == ""
        )  # nosec B101
        assert targets["EXTERNAL_ASSISTANT_SESSION_KEY"].text in (
            None,
            "",
        )  # nosec B101
        assert "isolated per-chat" in targets[  # nosec B101
            "EXTERNAL_ASSISTANT_SESSION_KEY"
        ].get("Description", "")


def test_shared_product_feedback_is_off_by_default() -> None:
    for dockerfile in ("Dockerfile", "Dockerfile.alpha"):
        text = (ROOT / dockerfile).read_text()

        assert "ENV POSTHOG_FEEDBACK_ENABLED=false\n" in text  # nosec B101

    for template in ("sure-aio.xml", "sure-aio-alpha.xml"):
        feedback = _config_targets(_xml_root(template))["POSTHOG_FEEDBACK_ENABLED"]

        assert feedback.get("Default") == "false"  # nosec B101
        assert feedback.text == "false"  # nosec B101
        assert feedback.get("Display") == "advanced"  # nosec B101
        description = feedback.get("Description", "")
        assert "Sure's own PostHog project" in description  # nosec B101


def test_dockerfiles_do_not_mutate_upstream_bundle_resolution() -> None:
    bundle_assertion = (ROOT / "docker/assert-sure-bundle-versions.rb").read_text()

    for dockerfile in ("Dockerfile", "Dockerfile.alpha"):
        text = (ROOT / dockerfile).read_text()

        assert "bundle update" not in text  # nosec B101
        assert "bundle config set frozen false" not in text  # nosec B101
        assert "bundle check" in text  # nosec B101
        assert "COPY docker/assert-sure-bundle-versions.rb" in text  # nosec B101
        assert "ruby /tmp/assert-sure-bundle-versions.rb" in text  # nosec B101
    assert '"rack" => ["3.2.8", "3.2.9"]' in bundle_assertion  # nosec B101
    assert '"rack-session" => ["2.1.2"]' in bundle_assertion  # nosec B101
    addressable = '"addressable" => ["2.9.0", "2.9.1", "2.10.0"]'
    assert addressable in bundle_assertion  # nosec B101
    assert '"rexml" => ["3.4.2"]' in bundle_assertion  # nosec B101
    assert "unexpected upstream gem versions" in bundle_assertion  # nosec B101


def test_shared_runtime_waits_for_final_postgres_and_omits_init_db() -> None:
    web_run = (ROOT / "rootfs/etc/s6-overlay/s6-rc.d/web/run").read_text()
    external_session = (
        ROOT
        / "rootfs/rails/config/initializers/sure_aio_external_assistant_session_key.rb"
    ).read_text()
    referrer_policy = (
        ROOT / "rootfs/rails/config/initializers/sure_aio_referrer_policy.rb"
    ).read_text()
    csrf_origin_check = (
        ROOT / "rootfs/rails/config/initializers/sure_aio_csrf_origin_check.rb"
    ).read_text()
    service_worker_forgery = (
        ROOT / "rootfs/rails/config/initializers/sure_aio_pwa_service_worker_forgery.rb"
    ).read_text()

    assert (  # nosec B101
        ROOT / "rootfs/etc/s6-overlay/s6-rc.d/web/dependencies.d/postgres"
    ).exists()
    init_db_dir = ROOT / "rootfs/etc/s6-overlay/s6-rc.d/init-db"
    assert not any(path.is_file() for path in init_db_dir.rglob("*"))  # nosec B101
    assert not (ROOT / "rootfs/usr/local/bin/init-db.sh").exists()  # nosec B101
    assert 'PGPASSWORD="${POSTGRES_PASSWORD}" psql' in web_run  # nosec B101
    assert '-d "${POSTGRES_DB}"' in web_run  # nosec B101
    # Upstream's entrypoint runs db:prepare before it execs the server.
    assert "./bin/docker-entrypoint ./bin/rails server" in web_run  # nosec B101
    assert "SureAioExternalAssistantSessionKey" in external_session  # nosec B101
    assert (
        'ENV["EXTERNAL_ASSISTANT_SESSION_KEY"].to_s.strip' in external_session
    )  # nosec B101
    assert "sure-chat:" in external_session  # nosec B101
    assert "chat&.id" in external_session  # nosec B101
    assert 'ENV["SURE_REFERRER_POLICY"].to_s.strip' in referrer_policy  # nosec B101
    assert "strict-origin-when-cross-origin" in referrer_policy  # nosec B101
    assert 'default_headers["Referrer-Policy"]' in referrer_policy  # nosec B101
    assert (
        'ENV.fetch("SURE_CSRF_ORIGIN_CHECK", "true")' in csrf_origin_check
    )  # nosec B101
    assert "self.forgery_protection_origin_check = origin_check" in (
        csrf_origin_check
    )  # nosec B101
    assert "Rails CSRF token" in csrf_origin_check  # nosec B101
    assert "PwaController" in service_worker_forgery  # nosec B101
    assert "verify_same_origin_request" in service_worker_forgery  # nosec B101
    assert 'action_name == "service_worker"' in service_worker_forgery  # nosec B101


def test_templates_expose_upstream_webauthn_controls() -> None:
    stable_targets = _config_targets(_xml_root("sure-aio.xml"))
    alpha_targets = _config_targets(_xml_root("sure-aio-alpha.xml"))
    rp_id = alpha_targets["WEBAUTHN_RP_ID"]
    origins = alpha_targets["WEBAUTHN_ALLOWED_ORIGINS"]

    # Stable Sure ships passkeys since 0.7.6, so stable carries them too.
    for target in ("WEBAUTHN_RP_ID", "WEBAUTHN_ALLOWED_ORIGINS"):
        stable = stable_targets[target]
        assert stable.get("Name", "").startswith("[Auth] ")  # nosec B101
        assert "Alpha-only" not in stable.get("Description", "")  # nosec B101
        assert stable.get("Default") == ""  # nosec B101
        assert stable.get("Display") == "advanced"  # nosec B101
    assert rp_id.get("Default") == ""  # nosec B101
    assert rp_id.text in (None, "")  # nosec B101
    assert rp_id.get("Display") == "advanced"  # nosec B101
    assert rp_id.get("Required") == "false"  # nosec B101
    assert rp_id.get("Mask") == "false"  # nosec B101
    assert "passkey/WebAuthn relying party ID" in rp_id.get(  # nosec B101
        "Description", ""
    )
    assert "browser trust" in rp_id.get("Description", "")  # nosec B101
    assert "Settings > Security" in rp_id.get("Description", "")  # nosec B101
    assert "authenticator-app 2FA" in rp_id.get("Description", "")  # nosec B101
    assert origins.get("Default") == ""  # nosec B101
    assert origins.text in (None, "")  # nosec B101
    assert origins.get("Display") == "advanced"  # nosec B101
    assert origins.get("Required") == "false"  # nosec B101
    assert origins.get("Mask") == "false"  # nosec B101
    assert "comma-separated WebAuthn origins" in origins.get(  # nosec B101
        "Description", ""
    )
    assert "browser trust" in origins.get("Description", "")  # nosec B101
    assert "Settings > Security" in origins.get("Description", "")  # nosec B101
    assert "authenticator-app 2FA" in origins.get("Description", "")  # nosec B101


# These show upstream's default in the template. Any field left blank is dropped before
# Sure starts (rootfs/etc/sure-aio/unset-blank-env.sh), so blank also means upstream's.
UPSTREAM_FETCH_DEFAULTS = {
    "ASSISTANT_MAX_TOOL_CALL_ITERATIONS": "5",
    "ANTHROPIC_MAX_TOKENS": "4096",
    "ANTHROPIC_REQUEST_TIMEOUT": "600",
    "AI_HEALTH_PROBE_CACHE_TTL": "60",
    "MARKET_DATA_SYNC_ENABLED": "1",
    "MARKET_DATA_SYNC_TIME": "22:00",
    "MARKET_DATA_SYNC_TIMEZONE": "UTC",
    "CHIMNIE_MAX_REQUESTS_PER_MONTH": "1000",
    "AUTH_PASSKEY_LOGIN_ENABLED": "true",
}
ALPHA_FETCH_DEFAULTS = {
    "SIDEKIQ_CRON_GRACE_PERIOD_SECONDS": "600",
    "CSP_REPORT_ONLY": "false",
}
NEW_SECRET_TARGETS = (
    "ANTHROPIC_API_KEY",
    "JEV_API_KEY",
    "APNS_PRIVATE_KEY_BASE64",
    "CHIMNIE_API_KEY",
    "SNAPTRADE_OAUTH_CLIENT_SECRET",
    "RENTCAST_API_KEY",
    "REALIE_API_KEY",
    "MANSA_API_KEY",
    "TINKOFF_INVEST_API_KEY",
    "TRADE_REPUBLIC_WAF_TOKEN",
)
ALPHA_SECRET_TARGETS = ("TERRASCOUTX_API_KEY", "WEB_PUSH_VAPID_PRIVATE_KEY")


def test_new_upstream_settings_keep_upstream_defaults_and_masks() -> None:
    for template, extra in (
        ("sure-aio.xml", {}),
        ("sure-aio-alpha.xml", ALPHA_FETCH_DEFAULTS),
    ):
        targets = _config_targets(_xml_root(template))
        for target, default in {**UPSTREAM_FETCH_DEFAULTS, **extra}.items():
            assert targets[target].get("Default") == default, target  # nosec B101
            assert targets[target].text == default, target  # nosec B101
        secrets = NEW_SECRET_TARGETS + (
            ALPHA_SECRET_TARGETS if template == "sure-aio-alpha.xml" else ()
        )
        for target in secrets:
            assert targets[target].get("Mask") == "true", target  # nosec B101
        assert targets["LLM_PROVIDER"].get("Default") == ""  # nosec B101


def test_services_drop_blank_variables_before_sure_starts() -> None:
    scrub = (ROOT / "rootfs/etc/sure-aio/unset-blank-env.sh").read_text()
    assert "value.empty?" in scrub  # nosec B101
    assert 'unset "${sure_aio_blank}"' in scrub  # nosec B101
    for service in ("web", "worker"):
        run = (ROOT / f"rootfs/etc/s6-overlay/s6-rc.d/{service}/run").read_text()
        hook = run.index(". /etc/sure-aio/unset-blank-env.sh")
        assert hook < run.index('"${DB_HOST:=127.0.0.1}"')  # nosec B101


def test_alpha_template_does_not_expose_dirty_merge_controls() -> None:
    stable_targets = _config_targets(_xml_root("sure-aio.xml"))
    alpha_targets = _config_targets(_xml_root("sure-aio-alpha.xml"))

    forbidden_targets = {
        "CONFIRM_RESET_FINANCIAL_DATA",
        "DRY_RUN",
        "MERGE_EXISTING_TAXONOMY",
        "SURE_IMPORT_MERGE_EXISTING_TAXONOMY",
        "SURE_IMPORT_MERGE_EXISTING_TAXONOMY_DEFAULT",
        "USER_EMAIL",
    }

    assert forbidden_targets.isdisjoint(stable_targets)  # nosec B101
    assert forbidden_targets.isdisjoint(alpha_targets)  # nosec B101


def test_alpha_overlay_is_documented_and_copied() -> None:
    dockerfile = (ROOT / "Dockerfile.alpha").read_text()
    import_limits = (
        ROOT / "rootfs-alpha/rails/config/initializers/sure_aio_alpha_import_limits.rb"
    )
    import_preflight = (
        ROOT
        / "rootfs-alpha/rails/config/initializers/sure_aio_alpha_import_preflight.rb"
    )
    route_parity = (
        ROOT
        / "rootfs-alpha/rails/config/initializers/sure_aio_alpha_route_parity_importer.rb"
    )
    admin_reset_ui = (
        ROOT / "rootfs-alpha/rails/config/initializers/sure_aio_alpha_admin_reset_ui.rb"
    )
    admin_reset_danger_view = (
        ROOT
        / "rootfs-alpha/rails/app/views/settings/hostings/_danger_zone_settings.html.erb"
    )
    admin_reset_preview_view = (
        ROOT
        / "rootfs-alpha/rails/app/views/settings/hostings/financial_data_reset.html.erb"
    )
    admin_reset_complete_view = (
        ROOT
        / "rootfs-alpha/rails/app/views/settings/hostings/financial_data_reset_complete.html.erb"
    )
    admin_reset_task = ROOT / "rootfs-alpha/rails/lib/tasks/sure_admin.rake"
    failure_view = ROOT / "rootfs-alpha/rails/app/views/imports/_failure.html.erb"
    ledger = (ROOT / "docs/alpha-lane.md").read_text()

    assert "COPY rootfs-alpha/ /" in dockerfile  # nosec B101
    assert import_limits.exists()  # nosec B101
    assert import_preflight.exists()  # nosec B101
    assert route_parity.exists()  # nosec B101
    assert admin_reset_ui.exists()  # nosec B101
    assert admin_reset_danger_view.exists()  # nosec B101
    assert admin_reset_preview_view.exists()  # nosec B101
    assert admin_reset_complete_view.exists()  # nosec B101
    assert admin_reset_task.exists()  # nosec B101
    assert failure_view.exists()  # nosec B101
    import_limits_text = import_limits.read_text()
    import_preflight_text = import_preflight.read_text()
    admin_reset_ui_text = admin_reset_ui.read_text()
    admin_reset_danger_view_text = admin_reset_danger_view.read_text()
    admin_reset_preview_view_text = admin_reset_preview_view.read_text()
    admin_reset_task_text = admin_reset_task.read_text()
    failure_view_text = failure_view.read_text()
    assert "SURE_IMPORT_MAX_NDJSON_SIZE_MB" in import_limits_text  # nosec B101
    assert "SURE_IMPORT_MAX_ROWS" in import_limits_text  # nosec B101
    assert "MAX_NDJSON_SIZE_MB = 250" in import_limits_text  # nosec B101
    assert "MAX_ROWS = 1_000_000" in import_limits_text  # nosec B101
    assert "capped_positive_integer_env" in import_limits_text  # nosec B101
    assert "SureImport.const_set(:MAX_NDJSON_SIZE" in import_limits_text  # nosec B101
    assert "SureImport::Preflight" in import_preflight_text  # nosec B101
    assert ":existing_taxonomy_collision" in import_preflight_text  # nosec B101
    assert "financial_data_reset" in admin_reset_ui_text  # nosec B101
    assert "destroy_financial_data_reset" in admin_reset_ui_text  # nosec B101
    assert "ensure_financial_data_reset_admin" in admin_reset_ui_text  # nosec B101
    assert "review_financial_data_reset" in admin_reset_danger_view_text  # nosec B101
    # The reset joins upstream's danger zone; it never replaces upstream's own actions.
    assert (  # nosec B101
        "reset_market_data_settings_hosting_path" in admin_reset_danger_view_text
    )
    assert "@market_data_refreshable" in admin_reset_danger_view_text  # nosec B101
    assert (  # nosec B101
        "financial-data-reset-confirmation-help" in admin_reset_preview_view_text
    )
    assert (  # nosec B101
        "task reset_financial_data: :environment" in admin_reset_task_text
    )
    assert "USER_EMAIL is required" in admin_reset_task_text  # nosec B101
    assert (  # nosec B101
        "Set CONFIRM_RESET_FINANCIAL_DATA=yes to delete financial data."
        in admin_reset_task_text
    )
    # Upstream's own reset model, job and security page serve the alpha image.
    for retired in (
        "rootfs-alpha/rails/app/models/family/financial_data_reset.rb",
        "rootfs-alpha/rails/app/jobs/family_reset_job.rb",
        "rootfs-alpha/rails/app/views/settings/securities/show.html.erb",
    ):
        assert not (ROOT / retired).exists(), retired  # nosec B101
    assert "import.error" in failure_view_text  # nosec B101
    assert "import-limits-env" in ledger  # nosec B101
    assert "import-preflight-strict" in ledger  # nosec B101
    assert "route-parity-importer" in ledger  # nosec B101
    assert "admin-financial-reset" in ledger  # nosec B101
    assert "Settings -> Self-Hosting -> Danger Zone" in ledger  # nosec B101
    assert "browser trust" in ledger  # nosec B101


def test_alpha_tracks_the_upstream_semver_prerelease_name() -> None:
    # Upstream tags each prerelease twice (v0.7.7-alpha.N or v0.7.7-rc.N, and a
    # vYYYY.MM.DD name); Sure AIO names its alpha releases by the semver one, as
    # <upstream>-aio.<revision>, and follows the line from alphas into its release
    # candidate.
    alpha = (ROOT / "Dockerfile.alpha").read_text()

    version = re.search(r"^ARG UPSTREAM_VERSION=(.+)$", alpha, re.M).group(1)
    prerelease = r"\d+\.\d+\.\d+-(alpha|rc)\.\d+"
    assert re.fullmatch(prerelease, version), version  # nosec B101


def test_alpha_dockerfile_declares_revision_and_repo_metadata() -> None:
    alpha = (ROOT / "Dockerfile.alpha").read_text()

    # release prepare raises AIO_REVISION on every alpha re-release.
    assert re.search(r"^ARG AIO_REVISION=[1-9][0-9]*$", alpha, re.M)  # nosec B101
    assert (  # nosec B101
        'org.opencontainers.image.source="https://github.com/JSONbored/sure-aio"'
        in alpha
    )
    assert 'org.opencontainers.image.title="Sure AIO Alpha"' in alpha  # nosec B101


def test_alpha_release_history_is_separate_from_stable_changelog() -> None:
    alpha_changelog = (ROOT / "CHANGELOG.alpha.md").read_text()
    stable_changelog = (ROOT / "CHANGELOG.md").read_text()

    assert "0.7.1-alpha.10-aio.1" in alpha_changelog  # nosec B101
    assert "docs/alpha-lane.md" in alpha_changelog  # nosec B101
    assert "0.7.1-alpha.9-aio.1" not in stable_changelog  # nosec B101


def test_alpha_changelog_documents_runtime_differences() -> None:
    alpha = _xml_root("sure-aio-alpha.xml")
    overview = alpha.findtext("Overview", "")
    changes = alpha.findtext("Changes", "")

    assert "upstream" in overview  # nosec B101
    assert "alpha prereleases" in overview  # nosec B101
    assert (  # nosec B101
        alpha.findtext("Repository", "") == "jsonbored/sure-aio-alpha:latest-alpha"
    )
    assert "sha-alpha-<commit>" not in changes  # nosec B101
    assert "Testing / Unstable" in overview  # nosec B101
    assert "separate alpha tag namespace" in overview  # nosec B101
    assert "SURE_IMPORT_MAX_NDJSON_SIZE_MB" in overview  # nosec B101
    assert "SURE_IMPORT_MAX_ROWS" in overview  # nosec B101
    assert "strict SureImport preflight" in overview  # nosec B101
    assert "admin reset UI/task" in overview  # nosec B101
    assert "Generated from CHANGELOG.alpha.md" in changes  # nosec B101
    release_bullets = {
        line.strip()
        for line in (ROOT / "CHANGELOG.alpha.md").read_text().splitlines()
        if line.startswith("- ")
    }
    assert release_bullets.intersection(changes.splitlines())  # nosec B101
    assert "split-line and transfer route-parity" in overview  # nosec B101


def test_alpha_docs_use_dedicated_package_and_trimmed_tags() -> None:
    docs = "\n".join(
        [
            (ROOT / "README.md").read_text(),
            (ROOT / "docs/alpha-lane.md").read_text(),
            (ROOT / "docs/releases.md").read_text(),
        ]
    )

    assert "jsonbored/sure-aio-alpha" in docs  # nosec B101
    assert "latest-alpha" in docs  # nosec B101
    assert "0.7.1-alpha.7-aio.8" in docs  # nosec B101
    assert "self-hosted admin reset UI/task" in docs  # nosec B101
    assert "authenticator-app 2FA" in docs  # nosec B101
    assert "publishes to the shared `jsonbored/sure-aio`" not in docs  # nosec B101
    assert "shares the same `jsonbored/sure-aio` image repo" not in docs  # nosec B101
    assert "sha-alpha-<commit>" not in docs  # nosec B101
    assert "the upstream alpha version tag" not in docs  # nosec B101


BACKUP_TARGETS = {
    "/backups",
    "SURE_BACKUP_ENABLED",
    "BACKUP_SCHEDULE",
    "BACKUP_KEEP_DAYS",
    "INSTANCE_ID",
    "BACKUP_DESTINATION",
    "RCLONE_CONFIG_S3_TYPE",
    "RCLONE_CONFIG_S3_PROVIDER",
    "RCLONE_CONFIG_S3_ACCESS_KEY_ID",
    "RCLONE_CONFIG_S3_SECRET_ACCESS_KEY",
    "RCLONE_CONFIG_S3_ENDPOINT",
}
BACKUP_SECRETS = (
    "RCLONE_CONFIG_S3_ACCESS_KEY_ID",
    "RCLONE_CONFIG_S3_SECRET_ACCESS_KEY",
)
TEMPLATES = (
    ("sure-aio.xml", "sure-aio"),
    ("sure-aio-alpha.xml", "sure-aio-alpha"),
)


def test_sure_runs_through_upstreams_entrypoint() -> None:
    # bin/docker-entrypoint prepares the database, writes the storage/.sure-runtime
    # stamp bin/sure-backup names bundles by, and preloads jemalloc.
    services = ROOT / "rootfs/etc/s6-overlay/s6-rc.d"
    web = (services / "web/run").read_text()
    worker = (services / "worker/run").read_text()

    assert (  # nosec B101
        "exec ./bin/docker-entrypoint ./bin/rails server -b 0.0.0.0" in web
    )
    assert "rails db:prepare" not in web  # nosec B101
    assert "exec ./bin/docker-entrypoint bundle exec sidekiq" in worker  # nosec B101


def test_scheduled_backups_are_upstreams_and_opt_in() -> None:
    services = ROOT / "rootfs/etc/s6-overlay/s6-rc.d"
    backup = (services / "backup/run").read_text()
    offsite = (services / "backup-offsite/run").read_text()
    helper = (ROOT / "rootfs/usr/local/bin/sure-aio-backup").read_text()
    contents = {path.name for path in (services / "user/contents.d").iterdir()}

    assert {"backup", "backup-offsite"} <= contents  # nosec B101
    assert '"${SURE_BACKUP_ENABLED:-false}"' in backup  # nosec B101
    assert "exec ./bin/sure-backup daemon" in backup  # nosec B101
    assert 'if [ -z "${BACKUP_DESTINATION:-}" ]; then' in offsite  # nosec B101
    assert "rclone copy /backups" in offsite  # nosec B101
    assert helper.startswith("#!/bin/sh\n")  # nosec B101
    services_arg = "/run/service/web /run/service/worker"
    assert f"/command/s6-svc -d {services_arg}" in helper  # nosec B101
    assert f"/command/s6-svc -u {services_arg}" in helper  # nosec B101


def test_both_templates_offer_the_same_backup_settings() -> None:
    for path, app in TEMPLATES:
        targets = _config_targets(_xml_root(path))
        assert BACKUP_TARGETS <= set(targets), path  # nosec B101
        enabled = targets["SURE_BACKUP_ENABLED"].get("Default")
        assert enabled == "false|true", path  # nosec B101
        assert (  # nosec B101
            targets["/backups"].get("Default") == f"/mnt/user/appdata/{app}/backups"
        )
        for secret in BACKUP_SECRETS:
            assert targets[secret].get("Mask") == "true", (path, secret)  # nosec B101
        assert targets["ANTHROPIC_ACCESS_TOKEN"].get("Mask") == "true"  # nosec B101
    alpha = _config_targets(_xml_root("sure-aio-alpha.xml"))
    assert "ALLOWED_ORIGINS" in alpha  # nosec B101


def test_both_images_ship_rclone_and_the_backup_volume() -> None:
    for dockerfile in ("Dockerfile", "Dockerfile.alpha"):
        text = (ROOT / dockerfile).read_text()
        assert "rclone=" in text, dockerfile  # nosec B101
        assert '"/backups"]' in text, dockerfile  # nosec B101


def test_alpha_holds_the_sync_toast_until_the_family_sync_finishes() -> None:
    overlay = (
        ROOT
        / "rootfs-alpha/rails/config/initializers/sure_aio_alpha_family_sync_toast.rb"
    ).read_text()
    ledger = (ROOT / "docs/alpha-lane.md").read_text()

    assert 'rendering[:target] == "sync-toast"' in overlay  # nosec B101
    assert "syncs.incomplete.exists?" in overlay  # nosec B101
    assert "Family.prepend(SureAioAlphaFamilySyncToast)" in overlay  # nosec B101
    assert "### family-sync-single-refresh" in ledger  # nosec B101


def test_alpha_sends_text_less_pdfs_to_vision() -> None:
    overlay = (
        ROOT
        / "rootfs-alpha/rails/config/initializers/sure_aio_alpha_pdf_vision_fallback.rb"
    ).read_text()
    ledger = (ROOT / "docs/alpha-lane.md").read_text()

    assert "def text_pages" in overlay  # nosec B101
    assert r"[[:space:]\u200B\u2060\uFEFF]" in overlay  # nosec B101
    assert (  # nosec B101
        "DocumentFile.prepend(SureAioAlphaPdfVisionFallback)" in overlay
    )
    # Upstream 0.7.8-alpha.4 removed the processor the first version hooked.
    assert "Provider::Openai::PdfProcessor" not in overlay  # nosec B101
    assert "### pdf-vision-fallback" in ledger  # nosec B101


def test_alpha_reports_count_closed_accounts_before_they_closed() -> None:
    overlay = (
        ROOT
        / "rootfs-alpha/rails/config/initializers/sure_aio_alpha_reportable_closed_accounts.rb"
    ).read_text()
    ledger = (ROOT / "docs/alpha-lane.md").read_text()

    assert (  # nosec B101
        "COALESCE(#{accounts}.disabled_at, #{accounts}.updated_at)::date" in overlay
    )
    assert (  # nosec B101
        "IncomeStatement::Totals, IncomeStatement::DailyExpenseTotals" in overlay
    )
    assert '"+closed-accounts"' in overlay  # nosec B101
    assert (  # nosec B101
        "IncomeStatement::Totals.prepend(SureAioAlphaReportableClosedAccounts::Listing)"
        in overlay
    )
    assert "def reportable_transactions" in overlay  # nosec B101
    assert "### reports-count-closed-accounts" in ledger  # nosec B101


def test_alpha_statements_cover_closed_accounts() -> None:
    overlay = (
        ROOT
        / "rootfs-alpha/rails/config/initializers/sure_aio_alpha_closed_account_statements.rb"
    ).read_text()
    ledger = (ROOT / "docs/alpha-lane.md").read_text()

    assert "accessible_accounts.historical.alphabetically" in overlay  # nosec B101
    assert 'where(status: "disabled")' in overlay  # nosec B101
    assert "MINIMUM_CONFIDENCE" in overlay  # nosec B101
    assert "closed_expected_end_month" in overlay  # nosec B101
    assert "AccountStatementsController.prepend" in overlay  # nosec B101
    assert (
        "AccountStatement::AccountMatcher.singleton_class.prepend" in overlay
    )  # nosec B101
    assert "AccountStatement::Coverage.singleton_class.prepend" in overlay  # nosec B101
    assert "### closed-account-statements" in ledger  # nosec B101


def test_alpha_ai_jobs_route_by_model() -> None:
    overlay = (
        ROOT / "rootfs-alpha/rails/config/initializers/sure_aio_alpha_ai_job_models.rb"
    ).read_text()
    ledger = (ROOT / "docs/alpha-lane.md").read_text()

    assert 'ENV["CATEGORIZATION_MODEL"]' in overlay  # nosec B101
    assert 'ENV["CHAT_MODEL"]' in overlay  # nosec B101
    features = overlay.split("FEATURES = %i[", 1)[1].split("]", 1)[0].split()
    assert features == [  # nosec B101
        "categorize",
        "shadow_categorize",
        "detect_merchants",
        "enhance_merchants",
        "bill_setup",
    ]
    assert "TEXT_ONLY = %w[vision documents]" in overlay  # nosec B101
    assert (  # nosec B101
        "Ai::LegacyEnvConfig.prepend(SureAioAlphaAiJobModels::TextRoutes)" in overlay
    )
    assert "Chat.singleton_class.prepend" in overlay  # nosec B101
    # Upstream 0.7.8-alpha.4 routes AI jobs by feature; Provider::Openai's job methods are gone.
    assert "Provider::Openai.prepend" not in overlay  # nosec B101
    assert "### ai-job-models" in ledger  # nosec B101


def test_alpha_brex_posted_at_start_overlay_is_retired() -> None:
    ledger = (ROOT / "docs/alpha-lane.md").read_text()

    assert not (
        ROOT
        / "rootfs-alpha/rails/config/initializers/sure_aio_alpha_brex_posted_at_start.rb"
    ).exists()  # nosec B101
    assert "### brex-posted-at-start" in ledger  # nosec B101
    section = ledger.split("### brex-posted-at-start", 1)[1].split("###", 1)[0]
    assert "Status: retired" in section  # nosec B101


RETIRED_BY_UPSTREAM_ALPHA_4 = {
    "brex-sync-complete-event": "rootfs-alpha/rails/app/models/brex_item/sync_complete_event.rb",
    "mercury-credit-accounts": "rootfs-alpha/rails/config/initializers/sure_aio_alpha_mercury_credit_accounts.rb",
    "mercury-transaction-pagination": "rootfs-alpha/rails/config/initializers/sure_aio_alpha_mercury_pagination.rb",
}


def test_alpha_overlays_retired_by_upstream_alpha_4() -> None:
    ledger = (ROOT / "docs/alpha-lane.md").read_text()

    for entry, path in RETIRED_BY_UPSTREAM_ALPHA_4.items():
        assert not (ROOT / path).exists(), path  # nosec B101
        assert f"### {entry}" in ledger, entry  # nosec B101
        section = ledger.split(f"### {entry}", 1)[1].split("###", 1)[0]
        assert "Status: retired" in section, entry  # nosec B101
        assert f"(was `{path}`)" in section, entry  # nosec B101


def test_alpha_mercury_status_recovers_after_a_good_sync() -> None:
    overlay = (
        ROOT
        / "rootfs-alpha/rails/config/initializers/sure_aio_alpha_mercury_status_recovery.rb"
    ).read_text()
    ledger = (ROOT / "docs/alpha-lane.md").read_text()

    assert (
        "!result.key?(:error) && mercury_item.requires_update?" in overlay
    )  # nosec B101
    assert "mercury_item.update!(status: :good)" in overlay  # nosec B101
    assert (  # nosec B101
        "MercuryItem::Importer.prepend(SureAioAlphaMercuryStatusRecovery)" in overlay
    )
    assert "### mercury-status-recovery" in ledger  # nosec B101


def test_alpha_brex_cash_amounts_use_sures_sign() -> None:
    overlay = (
        ROOT / "rootfs-alpha/rails/config/initializers/sure_aio_alpha_brex_cash_sign.rb"
    ).read_text()
    ledger = (ROOT / "docs/alpha-lane.md").read_text()

    assert "brex_account.cash? ? -value : value" in overlay  # nosec B101
    assert (  # nosec B101
        "BrexEntry::Processor.prepend(SureAioAlphaBrexCashSign)" in overlay
    )
    assert "### brex-cash-sign" in ledger  # nosec B101


def test_alpha_mercury_notes_drop_raw_details() -> None:
    overlay = (
        ROOT / "rootfs-alpha/rails/config/initializers/sure_aio_alpha_mercury_notes.rb"
    ).read_text()
    ledger = (ROOT / "docs/alpha-lane.md").read_text()

    assert "data[:note].presence" in overlay  # nosec B101
    assert "details]" not in overlay.split("module", 1)[1]  # nosec B101
    assert (  # nosec B101
        "MercuryEntry::Processor.prepend(SureAioAlphaMercuryNotes)" in overlay
    )
    assert "### mercury-notes-without-details" in ledger  # nosec B101


MERCURY_CORRECTNESS_OVERLAYS = {
    "sure_aio_alpha_mercury_unsettled.rb": (
        "mercury-unsettled-transactions",
        "UNSETTLED = %w[failed cancelled blocked reversed]",
    ),
    "sure_aio_alpha_mercury_sync_window.rb": (
        "mercury-sync-start-date",
        "mercury_item.sync_start_date",
    ),
    "sure_aio_alpha_mercury_names.rb": (
        "mercury-names-and-merchants",
        'counterparty.casecmp?("Mercury")',
    ),
    "sure_aio_alpha_provider_rate_limit_retry.rb": (
        "provider-rate-limit-retry",
        "response.code.to_i == 429",
    ),
    "sure_aio_alpha_mercury_archived_accounts.rb": (
        "mercury-archived-accounts",
        'account[:status].to_s == "archived"',
    ),
}


def test_alpha_mercury_correctness_overlays_are_ledgered() -> None:
    ledger = (ROOT / "docs/alpha-lane.md").read_text()
    initializers = ROOT / "rootfs-alpha/rails/config/initializers"

    for filename, (entry, marker) in MERCURY_CORRECTNESS_OVERLAYS.items():
        overlay = (initializers / filename).read_text()
        assert marker in overlay, filename  # nosec B101
        assert "Rails.application.config.to_prepare do" in overlay  # nosec B101
        assert f"### {entry}" in ledger, entry  # nosec B101
        assert (
            f"`rootfs-alpha/rails/config/initializers/{filename}`" in ledger
        )  # nosec B101


def test_alpha_mercury_treasury_and_invest() -> None:
    overlay = (
        ROOT
        / "rootfs-alpha/rails/config/initializers/sure_aio_alpha_mercury_treasury_invest.rb"
    ).read_text()
    ledger = (ROOT / "docs/alpha-lane.md").read_text()

    assert 'sure_aio_list("/treasury")' in overlay  # nosec B101
    assert 'sure_aio_list("/invest")' in overlay  # nosec B101
    assert "/transactions?" in overlay  # nosec B101
    assert "(super + %w[Investment]).uniq" in overlay  # nosec B101
    assert "### mercury-treasury-and-invest" in ledger  # nosec B101


def test_alpha_mercury_pending_cleanup_marks_its_exclusions() -> None:
    overlay = (
        ROOT
        / "rootfs-alpha/rails/config/initializers/sure_aio_alpha_mercury_unsettled.rb"
    ).read_text()

    assert (  # nosec B101
        "Entry.auto_exclude_stale_pending(account: account, mark: true)" in overlay
    )


def test_alpha_mercury_records_its_balance_anchor() -> None:
    overlay = (
        ROOT / "rootfs-alpha/rails/config/initializers/sure_aio_alpha_mercury_anchor.rb"
    ).read_text()
    ledger = (ROOT / "docs/alpha-lane.md").read_text()

    assert 'raise "Mercury returned no balance"' in overlay  # nosec B101
    assert "reuse_explained_anchor: false" in overlay  # nosec B101
    # The anchor follows the sync's transactions and moves in place after a clean import.
    assert "record_balance_anchor!" in overlay  # nosec B101
    assert "outcome[:success] == true" in overlay  # nosec B101
    assert "movable_anchor?(anchor)" in overlay  # nosec B101
    assert (  # nosec B101
        "MercuryAccount::Processor.prepend(SureAioAlphaMercuryAnchor)" in overlay
    )
    assert "### mercury-balance-anchor" in ledger  # nosec B101
    assert (  # nosec B101
        "`rootfs-alpha/rails/config/initializers/sure_aio_alpha_mercury_anchor.rb`"
        in ledger
    )


def test_alpha_kraken_zeroes_sold_positions() -> None:
    overlay = (
        ROOT
        / "rootfs-alpha/rails/config/initializers/sure_aio_alpha_kraken_positions.rb"
    ).read_text()
    ledger = (ROOT / "docs/alpha-lane.md").read_text()

    assert "def reconcile_closed_spot_sales" in overlay  # nosec B101
    assert "holding.update!(qty: 0, amount: 0)" in overlay  # nosec B101
    assert (  # nosec B101
        "KrakenAccount::Processor.prepend(SureAioAlphaKrakenPositions)" in overlay
    )
    assert "### kraken-closed-positions" in ledger  # nosec B101
    assert (  # nosec B101
        "`rootfs-alpha/rails/config/initializers/sure_aio_alpha_kraken_positions.rb`"
        in ledger
    )


def test_alpha_route_parity_follows_replayed_splits() -> None:
    overlay = (
        ROOT
        / "rootfs-alpha/rails/config/initializers/sure_aio_alpha_route_parity_importer.rb"
    ).read_text()

    for hook in (
        "def import_split_lines!",
        "def map_replayed_split_lines",
        "def map_source!",
        "def forget_source!",
    ):
        assert hook in overlay, hook  # nosec B101
    assert 'super(mapping_key, "simpsplit_#{source_id}")' in overlay  # nosec B101
