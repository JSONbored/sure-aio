from __future__ import annotations

import re
import time
import uuid
from contextlib import contextmanager

import pytest

from tests.helpers import (
    REPO_ROOT,
    container_path_exists,
    docker_available,
    docker_exec,
    docker_volume,
    ensure_pytest_image,
    reserve_host_port,
    run_command,
)

IMAGE_TAG = "sure-aio:pytest"
ALPHA_IMAGE_TAG = "sure-aio-alpha:pytest"
pytestmark = pytest.mark.integration
SECRET_KEY_BASE = (
    "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"  # nosec B105
)


def pinned_upstream_version(dockerfile_name: str = "Dockerfile") -> str:
    dockerfile = (REPO_ROOT / dockerfile_name).read_text()
    match = re.search(r"^ARG UPSTREAM_VERSION=(?P<version>\S+)$", dockerfile, re.M)
    assert match is not None  # nosec B101
    return match.group("version")


def logs(name: str) -> str:
    result = run_command(["docker", "logs", name], check=False)
    return result.stdout + result.stderr


def wait_for_http(name: str, host_port: int, timeout: int = 420) -> None:
    deadline = time.time() + timeout
    url = f"http://127.0.0.1:{host_port}/up"

    while time.time() < deadline:
        status = run_command(
            ["docker", "inspect", "-f", "{{.State.Status}}", name],
            check=False,
        ).stdout.strip()
        if status != "running":
            raise AssertionError(f"{name} stopped before becoming ready.\n{logs(name)}")

        if run_command(["curl", "-fsS", url], check=False).returncode == 0:
            return
        time.sleep(2)

    raise AssertionError(f"{name} did not become ready.\n{logs(name)}")


def assert_no_https_redirect(host_port: int) -> None:
    result = run_command(
        [
            "curl",
            "-sS",
            "-D",
            "-",
            "-o",
            "/dev/null",
            f"http://127.0.0.1:{host_port}/",
        ]
    )
    assert "location: https://" not in result.stdout.lower()  # nosec B101


def rails_runner_output(container_name: str, code: str) -> str:
    result = run_command(
        ["docker", "exec", container_name, "bin/rails", "runner", code], check=False
    )
    assert result.returncode == 0, result.stderr  # nosec B101
    lines = result.stdout.strip().splitlines()
    return lines[-1] if lines else ""


def login_form_token(host_port: int, cookie_path: str) -> str:
    # Rails sets a Secure session cookie behind the simulated HTTPS proxy.
    # curl treats localhost as a secure cookie context on a loopback HTTP hop.
    result = run_command(
        [
            "curl",
            "-fsS",
            "-c",
            cookie_path,
            "-b",
            cookie_path,
            "-H",
            "Host: localhost",
            "-H",
            "X-Forwarded-Host: localhost",
            "-H",
            "X-Forwarded-Port: 443",
            "-H",
            "X-Forwarded-Proto: https",
            "-H",
            "X-Forwarded-Ssl: on",
            f"http://localhost:{host_port}/sessions/new",
        ]
    )
    with open(cookie_path, encoding="utf-8") as cookies:
        assert any("\t_sure_session\t" in line for line in cookies)  # nosec B101
    # Rails issues per-form tokens. The login page can also contain forms
    # for other actions, so select the token belonging to POST /sessions.
    form = re.search(
        r'<form\b[^>]*\baction="/sessions"[^>]*>(.*?)</form>', result.stdout, re.S
    )
    assert form is not None  # nosec B101
    match = re.search(r'name="authenticity_token" value="([^"]+)"', form.group(1))
    assert match is not None  # nosec B101
    return match.group(1)


def post_login_with_null_origin(host_port: int, cookie_path: str, token: str):
    return run_command(
        [
            "curl",
            "-sS",
            "-D",
            "-",
            "-o",
            "-",
            "-c",
            cookie_path,
            "-b",
            cookie_path,
            "-H",
            "Host: localhost",
            "-H",
            "X-Forwarded-Host: localhost",
            "-H",
            "X-Forwarded-Port: 443",
            "-H",
            "X-Forwarded-Proto: https",
            "-H",
            "X-Forwarded-Ssl: on",
            "-H",
            "Origin: null",
            "-H",
            "Content-Type: application/x-www-form-urlencoded",
            "--data-urlencode",
            f"authenticity_token={token}",
            "--data-urlencode",
            "email=missing@example.com",
            "--data-urlencode",
            "password=bad-password",
            f"http://localhost:{host_port}/sessions",
        ],
        check=False,
    )


def get_service_worker(host_port: int):
    return run_command(
        [
            "curl",
            "-sS",
            "-D",
            "-",
            "-o",
            "-",
            "-H",
            "Host: sure.domain.com",
            "-H",
            "X-Forwarded-Host: sure.domain.com",
            "-H",
            "X-Forwarded-Port: 443",
            "-H",
            "X-Forwarded-Proto: https",
            "-H",
            "X-Forwarded-Ssl: on",
            f"http://127.0.0.1:{host_port}/service-worker",
        ],
        check=False,
    )


def assert_alpha_import_and_webauthn_config(
    container_name: str,
    expected: str,
) -> None:
    result = rails_runner_output(
        container_name,
        "config = Rails.application.config.x.webauthn; "
        "puts [SureImport::MAX_NDJSON_SIZE, SureImport.max_ndjson_size, "
        "SureImport.max_row_count, SureImport.allocate.max_row_count, "
        'config.rp_id, config.allowed_origins.join("|")].join(":")',
    )
    assert result == expected  # nosec B101


def assert_alpha_import_preflight_blocks_dirty_target(container_name: str) -> None:
    result = rails_runner_output(
        container_name,
        "association = Struct.new(:names) { def pluck(_column); names; end }; "
        "family = Struct.new(:categories, :tags, :merchants).new("
        "association.new(['Groceries']), association.new([]), association.new([])); "
        "content = ["
        "{ type: 'Category', data: { id: 'cat-1', name: 'Groceries' } }, "
        "{ type: 'MysteryType', data: { id: 'bad-1' } }"
        "].map(&:to_json).join(10.chr); "
        "result = SureImport::Preflight.new(family: family, content: content).call; "
        "counts = SureImport.dry_run_totals_from_line_type_counts("
        "{ 'Transfer' => 1, 'RejectedTransfer' => 1, 'Holding' => 1 }); "
        "puts [result.valid?, result.errors.map { |error| error[:code] }.join('|'), "
        "result.error_message.include?('Groceries'), counts[:transfers], "
        "counts[:rejected_transfers], counts[:holdings]].join(':')",
    )

    valid, codes, collision_message, transfers, rejected_transfers, holdings = (
        result.split(":")
    )
    assert valid == "false"  # nosec B101
    assert set(codes.split("|")) == {  # nosec B101
        "existing_taxonomy_collision",
        "unsupported_record_type",
    }
    assert collision_message == "true"  # nosec B101
    assert (transfers, rejected_transfers, holdings) == ("1", "1", "1")  # nosec B101


def assert_alpha_admin_reset_task_available(container_name: str) -> None:
    result = rails_runner_output(
        container_name,
        "require 'rake'; Rails.application.load_tasks; "
        "routes = Rails.application.routes; "
        "preview_route = routes.recognize_path('/settings/hosting/financial_data_reset', method: :get); "
        "destroy_route = routes.recognize_path('/settings/hosting/financial_data_reset', method: :delete); "
        "views = %w["
        "app/views/settings/hostings/_danger_zone_settings.html.erb "
        "app/views/settings/hostings/financial_data_reset.html.erb "
        "app/views/settings/hostings/financial_data_reset_complete.html.erb"
        "].all? { |path| Rails.root.join(path).exist? }; "
        "puts [defined?(Family::FinancialDataReset).present?, "
        "Rake::Task.task_defined?('sure:admin:reset_financial_data'), "
        "Family::FinancialDataReset::COUNT_KEYS.include?(:imports), "
        "Family::FinancialDataReset::COUNT_KEYS.include?(:merchants), "
        "Family::FinancialDataReset.const_defined?(:CONFIRMATION_PHRASE), "
        "preview_route[:controller] == 'settings/hostings', "
        "preview_route[:action] == 'financial_data_reset', "
        "destroy_route[:action] == 'destroy_financial_data_reset', "
        "views].join(':')",
    )

    assert result == "true:true:true:true:true:true:true:true:true"  # nosec B101


@contextmanager
def container(
    storage_volume: str,
    pgdata_volume: str,
    redis_volume: str,
    *,
    image_tag: str = IMAGE_TAG,
    name_prefix: str = "sure-aio-pytest",
    extra_env: dict[str, str] | None = None,
):
    name = f"{name_prefix}-{uuid.uuid4().hex[:10]}"
    host_port = reserve_host_port()
    v0_7_runtime_env = {
        "ALPHA_VANTAGE_MAX_REQUESTS_PER_DAY": "25",
        "BINANCE_EGRESS_IP": "127.0.0.1",
        "BINANCE_PUBLIC_URL": "https://data-api.binance.vision",
        "EODHD_MAX_REQUESTS_PER_DAY": "20",
        "GCS_BUCKET": "sure-aio-pytest",
        "GCS_KEYFILE_JSON": '{"type":"service_account","project_id":"sure-aio-pytest"}',
        "GCS_PROJECT": "sure-aio-pytest",
        "LLM_CONTEXT_WINDOW": "4096",
        "LLM_MAX_HISTORY_TOKENS": "2048",
        "LLM_MAX_ITEMS_PER_CALL": "10",
        "LLM_MAX_RESPONSE_TOKENS": "512",
        "LLM_SYSTEM_PROMPT_RESERVE": "256",
        "MFAPI_URL": "https://api.mfapi.in",
        "OPENAI_SUPPORTS_RESPONSES_ENDPOINT": "false",
        "SECURITIES_PROVIDERS": "yahoo_finance,binance_public",
        "SMTP_TLS_SKIP_VERIFY": "false",
        "TIINGO_MAX_REQUESTS_PER_HOUR": "500",
        "TWELVE_DATA_MAX_REQUESTS_PER_MINUTE": "7",
        "TWELVE_DATA_MIN_REQUEST_INTERVAL": "1.0",
    }
    command = [
        "docker",
        "run",
        "-d",
        "--platform",
        "linux/amd64",
        "--name",
        name,
        "-p",
        f"{host_port}:3000",
        "-e",
        f"SECRET_KEY_BASE={SECRET_KEY_BASE}",
        "-e",
        "SELF_HOSTED=true",
        "-e",
        "EXCHANGE_RATE_PROVIDER=yahoo_finance",
        "-e",
        "SECURITIES_PROVIDER=yahoo_finance",
        "-e",
        "ONBOARDING_STATE=open",
        "-e",
        "RAILS_ASSUME_SSL=false",
        "-e",
        "RAILS_FORCE_SSL=false",
        "-v",
        f"{storage_volume}:/rails/storage",
        "-v",
        f"{pgdata_volume}:/var/lib/postgresql/data",
        "-v",
        f"{redis_volume}:/var/lib/redis",
    ]
    runtime_env = {**v0_7_runtime_env, **(extra_env or {})}
    for key, value in runtime_env.items():
        command.extend(["-e", f"{key}={value}"])
    command.append(image_tag)
    run_command(command)
    try:
        yield name, host_port
    finally:
        run_command(["docker", "rm", "-f", name], check=False)


@pytest.fixture(scope="session")
def build_image() -> None:
    if not docker_available():
        pytest.skip("Docker is unavailable; integration tests require Docker/OrbStack.")
    ensure_pytest_image(IMAGE_TAG)


@pytest.fixture(scope="session")
def build_alpha_image() -> None:
    if not docker_available():
        pytest.skip("Docker is unavailable; integration tests require Docker/OrbStack.")
    ensure_pytest_image(
        ALPHA_IMAGE_TAG,
        dockerfile="Dockerfile.alpha",
        prebuilt_env="AIO_ALPHA_PYTEST_USE_PREBUILT_IMAGE",
    )


def test_happy_path_boot_and_recreate_persists_data(build_image) -> None:
    with (
        docker_volume("sure-aio-storage") as storage_volume,
        docker_volume("sure-aio-pg") as pgdata_volume,
        docker_volume("sure-aio-redis") as redis_volume,
    ):
        with container(storage_volume, pgdata_volume, redis_volume) as (
            name,
            host_port,
        ):
            wait_for_http(name, host_port)
            assert container_path_exists(
                name, "/var/lib/postgresql/data/PG_VERSION"
            )  # nosec B101
            assert_no_https_redirect(host_port)
            first_logs = logs(name)
            assert "Running Sure database preparations" in first_logs  # nosec B101
            assert "Listening on http://0.0.0.0:3000" in first_logs  # nosec B101
            assert (
                "export: fatal: invalid variable name" not in first_logs
            )  # nosec B101
            assert "Completed 404 Not Found" not in first_logs  # nosec B101
            assert 'table: "settings" does not exist' not in first_logs  # nosec B101

        with container(storage_volume, pgdata_volume, redis_volume) as (
            name,
            host_port,
        ):
            wait_for_http(name, host_port)
            assert container_path_exists(
                name, "/var/lib/postgresql/data/PG_VERSION"
            )  # nosec B101
            assert_no_https_redirect(host_port)
            second_logs = logs(name)
            assert (
                "PostgreSQL database already initialized." in second_logs
            )  # nosec B101
            assert (
                "Initializing PostgreSQL database..." not in second_logs
            )  # nosec B101
            assert (
                "export: fatal: invalid variable name" not in second_logs
            )  # nosec B101


# The environment of the running Puma server, read through /proc.
PUMA_ENV = (
    "for f in /proc/[0-9]*/cmdline; do "
    "if tr '\\0' ' ' < \"$f\" 2>/dev/null | grep -q '^puma'; then "
    "tr '\\0' '\\n' < \"${f%cmdline}environ\"; break; fi; done"
)
PSQL = (
    "PGPASSWORD=internal_sure_pass psql -h 127.0.0.1 -U sure_user "
    "-d sure_production -Atc"
)


def test_backups_bundle_the_instance_and_restore_it(build_image) -> None:
    """Upstream's bin/sure-backup inside the AIO: the entrypoint's stamp names the
    bundle, a manual create holds the database and uploaded files, and a restore
    brings the database back to the bundle."""
    with (
        docker_volume("sure-aio-storage") as storage_volume,
        docker_volume("sure-aio-pg") as pgdata_volume,
        docker_volume("sure-aio-redis") as redis_volume,
    ):
        with container(
            storage_volume,
            pgdata_volume,
            redis_volume,
            extra_env={"SURE_BACKUP_ENABLED": "true", "INSTANCE_ID": "pytest"},
        ) as (name, host_port):
            wait_for_http(name, host_port)
            stamp = docker_exec(name, "cat /rails/storage/.sure-runtime").stdout
            assert "SURE_VERSION=" in stamp  # nosec B101
            assert "SURE_SCHEMA_VERSION=" in stamp  # nosec B101
            puma_env = docker_exec(name, PUMA_ENV).stdout
            assert "libjemalloc" in puma_env  # nosec B101
            processes = docker_exec(
                name, "cat /proc/[0-9]*/cmdline 2>/dev/null | tr '\\0' ' '"
            ).stdout
            assert "bin/sure-backup daemon" in processes  # nosec B101

            created = docker_exec(
                name, "/usr/local/bin/sure-aio-backup create", check=False
            )
            assert created.returncode == 0, (  # nosec B101
                created.stdout + created.stderr + logs(name)[-4000:]
            )
            bundle = docker_exec(name, "ls -d /backups/*/*-manual").stdout.strip()
            files = set(docker_exec(name, f"ls {bundle}").stdout.split())
            assert {"db.dump", "storage.tar.gz", "manifest.json"} <= files  # nosec B101
            listing = docker_exec(name, "/usr/local/bin/sure-aio-backup list").stdout
            assert bundle.rsplit("/", 1)[-1] in listing  # nosec B101

            docker_exec(name, f"{PSQL} 'CREATE TABLE aio_restore_probe (id int)'")
            restored = docker_exec(
                name, "/usr/local/bin/sure-aio-backup restore latest --yes", check=False
            )
            assert restored.returncode == 0, (  # nosec B101
                restored.stdout + restored.stderr
            )
            probe = docker_exec(
                name, f"{PSQL} \"SELECT to_regclass('aio_restore_probe')\""
            ).stdout.strip()
            assert probe == ""  # nosec B101
            wait_for_http(name, host_port)


def test_upgrade_from_published_june_image_preserves_family(build_image) -> None:
    old_image = (
        "jsonbored/sure-aio@sha256:"
        "0d98498df3c9beafb114376f9245b25df83bd9ac715496fbe7ca937757c97d0f"
    )
    # The web service exports its database credentials inside its s6 process.
    # Give the separate Rails runner the same account on both image versions.
    database_env = {"POSTGRES_USER": "sure_user", "POSTGRES_PASSWORD": uuid.uuid4().hex}
    with (
        docker_volume("sure-aio-upgrade-storage") as storage,
        docker_volume("sure-aio-upgrade-postgres") as postgres,
        docker_volume("sure-aio-upgrade-redis") as redis,
    ):
        with container(
            storage, postgres, redis, image_tag=old_image, extra_env=database_env
        ) as (name, port):
            wait_for_http(name, port)
            family_id = rails_runner_output(
                name,
                'puts Family.create!(name: "Upgrade fixture", currency: "EUR").id',
            )
            uuid.UUID(family_id)
            run_command(["docker", "stop", "--time", "60", name])

        with container(storage, postgres, redis, extra_env=database_env) as (
            name,
            port,
        ):
            wait_for_http(name, port)
            restored = rails_runner_output(
                name,
                f'f = Family.find("{family_id}"); puts [f.name, f.currency].join("|")',
            )
            assert restored == "Upgrade fixture|EUR"  # nosec B101


def test_alpha_upgrade_from_0_7_7_keeps_the_bundled_database(
    build_alpha_image,
) -> None:
    # The 0.7.8 alpha base moved the postgres account from uid 101 to 997, so
    # the data directory this image wrote must be handed to the new account.
    old_image = (
        "jsonbored/sure-aio-alpha@sha256:"
        "3b515210c6ae5e541b65dc2e2a85fd784d3d612b545ee920f994d30e54bd17ca"
    )
    database_env = {"POSTGRES_USER": "sure_user", "POSTGRES_PASSWORD": uuid.uuid4().hex}
    with (
        docker_volume("sure-aio-alpha-upgrade-storage") as storage,
        docker_volume("sure-aio-alpha-upgrade-postgres") as postgres,
        docker_volume("sure-aio-alpha-upgrade-redis") as redis,
    ):
        with container(
            storage, postgres, redis, image_tag=old_image, extra_env=database_env
        ) as (name, port):
            wait_for_http(name, port)
            family_id = rails_runner_output(
                name,
                'puts Family.create!(name: "Alpha upgrade", currency: "EUR").id',
            )
            uuid.UUID(family_id)
            run_command(["docker", "stop", "--time", "60", name])

        with container(
            storage,
            postgres,
            redis,
            image_tag=ALPHA_IMAGE_TAG,
            name_prefix="sure-aio-alpha-pytest",
            extra_env=database_env,
        ) as (name, port):
            wait_for_http(name, port)
            restored = rails_runner_output(
                name,
                f'f = Family.find("{family_id}"); puts [f.name, f.currency].join("|")',
            )
            assert restored == "Alpha upgrade|EUR"  # nosec B101
            upgrade_logs = logs(name)
            assert "to the postgres account (uid" in upgrade_logs  # nosec B101
            assert "Permission denied" not in upgrade_logs  # nosec B101


def test_image_reports_pinned_upstream_version(build_image) -> None:
    result = run_command(
        [
            "docker",
            "run",
            "--rm",
            "--entrypoint",
            "cat",
            IMAGE_TAG,
            "/rails/.sure-version",
        ]
    )

    assert result.stdout.strip() == pinned_upstream_version()  # nosec B101


def test_images_keep_the_pdf_rasterizer_for_vision_processing(
    build_image, build_alpha_image
) -> None:
    # Sure's PDF vision path shells out to pdftoppm from upstream's poppler-utils.
    for image in (IMAGE_TAG, ALPHA_IMAGE_TAG):
        result = run_command(
            [
                "docker",
                "run",
                "--rm",
                "--entrypoint",
                "sh",
                image,
                "-c",
                "command -v pdftoppm",
            ],
            check=False,
        )
        assert result.returncode == 0, (image, result.stderr)  # nosec B101


def test_blank_template_fields_reach_sure_unset(build_image) -> None:
    # A blank Unraid field arrives as an empty variable; the services drop it so
    # upstream's ENV.fetch defaults apply instead of an empty string.
    result = run_command(
        [
            "docker",
            "run",
            "--rm",
            "-e",
            "DEBUG_LOG_RETENTION_DAYS=",
            "-e",
            "RENTCAST_URL=",
            "-e",
            "SURE_AIO_KEEP=1",
            "--entrypoint",
            "sh",
            IMAGE_TAG,
            "-c",
            ". /etc/sure-aio/unset-blank-env.sh && env",
        ]
    )
    names = {line.split("=", 1)[0] for line in result.stdout.splitlines()}
    assert "DEBUG_LOG_RETENTION_DAYS" not in names  # nosec B101
    assert "RENTCAST_URL" not in names  # nosec B101
    assert "SURE_AIO_KEEP=1" in result.stdout.splitlines()  # nosec B101


def test_proxy_null_origin_escape_hatch_keeps_token_csrf_validation(
    build_image,
    tmp_path,
) -> None:
    proxy_env = {
        "APP_DOMAIN": "localhost",
        "APP_URL": "https://localhost",
        "RAILS_ASSUME_SSL": "true",
        "RAILS_FORCE_SSL": "false",
        "SURE_REFERRER_POLICY": "strict-origin-when-cross-origin",
    }

    with (
        docker_volume("sure-aio-origin-default-storage") as storage_volume,
        docker_volume("sure-aio-origin-default-pg") as pgdata_volume,
        docker_volume("sure-aio-origin-default-redis") as redis_volume,
    ):
        with container(
            storage_volume,
            pgdata_volume,
            redis_volume,
            extra_env=proxy_env,
        ) as (name, host_port):
            wait_for_http(name, host_port)
            cookie_path = str(tmp_path / f"{name}.cookies")
            token = login_form_token(host_port, cookie_path)
            result = post_login_with_null_origin(host_port, cookie_path, token)

            assert "HTTP/1.1 422" in result.stdout  # nosec B101
            assert "The change you wanted was rejected" in result.stdout  # nosec B101
            assert "InvalidAuthenticityToken" in logs(name)  # nosec B101

    with (
        docker_volume("sure-aio-origin-disabled-storage") as storage_volume,
        docker_volume("sure-aio-origin-disabled-pg") as pgdata_volume,
        docker_volume("sure-aio-origin-disabled-redis") as redis_volume,
    ):
        with container(
            storage_volume,
            pgdata_volume,
            redis_volume,
            extra_env={**proxy_env, "SURE_CSRF_ORIGIN_CHECK": "false"},
        ) as (name, host_port):
            wait_for_http(name, host_port)
            cookie_path = str(tmp_path / f"{name}.cookies")
            token = login_form_token(host_port, cookie_path)
            result = post_login_with_null_origin(host_port, cookie_path, token)

            assert "HTTP/1.1 422" in result.stdout  # nosec B101
            assert (
                "The change you wanted was rejected" not in result.stdout
            )  # nosec B101
            assert "InvalidAuthenticityToken" not in logs(name)  # nosec B101


def test_proxy_service_worker_does_not_trigger_cross_origin_js_guard(
    build_image,
) -> None:
    proxy_env = {
        "APP_DOMAIN": "sure.domain.com",
        "APP_URL": "https://sure.domain.com",
        "RAILS_ASSUME_SSL": "true",
        "RAILS_FORCE_SSL": "false",
        "SURE_CSRF_ORIGIN_CHECK": "false",
        "SURE_REFERRER_POLICY": "strict-origin-when-cross-origin",
    }

    with (
        docker_volume("sure-aio-service-worker-storage") as storage_volume,
        docker_volume("sure-aio-service-worker-pg") as pgdata_volume,
        docker_volume("sure-aio-service-worker-redis") as redis_volume,
    ):
        with container(
            storage_volume,
            pgdata_volume,
            redis_volume,
            extra_env=proxy_env,
        ) as (name, host_port):
            wait_for_http(name, host_port)
            result = get_service_worker(host_port)

            assert "HTTP/1.1 200" in result.stdout  # nosec B101
            assert (
                "content-type: application/javascript" in result.stdout.lower()
            )  # nosec B101
            assert "CACHE_VERSION" in result.stdout  # nosec B101
            assert "ActionController::InvalidCrossOriginRequest" not in logs(
                name
            )  # nosec B101


def test_alpha_image_boots_with_version_import_limits_and_webauthn_env(
    build_alpha_image,
) -> None:
    with (
        docker_volume("sure-aio-alpha-storage") as storage_volume,
        docker_volume("sure-aio-alpha-pg") as pgdata_volume,
        docker_volume("sure-aio-alpha-redis") as redis_volume,
    ):
        with container(
            storage_volume,
            pgdata_volume,
            redis_volume,
            image_tag=ALPHA_IMAGE_TAG,
            name_prefix="sure-aio-alpha-pytest",
            extra_env={
                "POSTGRES_USER": "sure_user",
                "POSTGRES_PASSWORD": uuid.uuid4().hex,
                "SURE_IMPORT_MAX_NDJSON_SIZE_MB": "250",
                "SURE_IMPORT_MAX_ROWS": "1000000",
                "WEBAUTHN_RP_ID": "finance.example.com",
                "WEBAUTHN_ALLOWED_ORIGINS": (
                    "https://finance.example.com,https://sure.example.net"
                ),
            },
        ) as (
            name,
            host_port,
        ):
            wait_for_http(name, host_port)
            version = docker_exec(name, "cat /rails/.sure-version").stdout.strip()
            assert version == pinned_upstream_version("Dockerfile.alpha")  # nosec B101
            assert_alpha_import_and_webauthn_config(
                name,
                (
                    "262144000:262144000:1000000:1000000:"
                    "finance.example.com:"
                    "https://finance.example.com|https://sure.example.net"
                ),
            )
            assert_alpha_import_preflight_blocks_dirty_target(name)
            proof = (REPO_ROOT / "tests/integration/split_transfer.rb").read_text()
            assert (  # nosec B101
                rails_runner_output(name, proof) == "Split import and transfer verified"
            )
            proof = (REPO_ROOT / "tests/integration/kraken_positions.rb").read_text()
            assert (  # nosec B101
                rails_runner_output(name, proof) == "Kraken sale and pair verified"
            )
            assert_alpha_admin_reset_task_available(name)


def test_alpha_import_limit_defaults_are_runtime_defaults(build_alpha_image) -> None:
    with (
        docker_volume("sure-aio-alpha-default-storage") as storage_volume,
        docker_volume("sure-aio-alpha-default-pg") as pgdata_volume,
        docker_volume("sure-aio-alpha-default-redis") as redis_volume,
    ):
        with container(
            storage_volume,
            pgdata_volume,
            redis_volume,
            image_tag=ALPHA_IMAGE_TAG,
            name_prefix="sure-aio-alpha-default-pytest",
        ) as (name, host_port):
            wait_for_http(name, host_port)
            assert_alpha_import_and_webauthn_config(
                name,
                "262144000:262144000:1000000:1000000:localhost:"
                "http://localhost:3000",
            )


def test_alpha_import_limit_env_overrides_are_applied(build_alpha_image) -> None:
    with (
        docker_volume("sure-aio-alpha-custom-storage") as storage_volume,
        docker_volume("sure-aio-alpha-custom-pg") as pgdata_volume,
        docker_volume("sure-aio-alpha-custom-redis") as redis_volume,
    ):
        with container(
            storage_volume,
            pgdata_volume,
            redis_volume,
            image_tag=ALPHA_IMAGE_TAG,
            name_prefix="sure-aio-alpha-custom-pytest",
            extra_env={
                "SURE_IMPORT_MAX_NDJSON_SIZE_MB": "12",
                "SURE_IMPORT_MAX_ROWS": "3456",
            },
        ) as (name, host_port):
            wait_for_http(name, host_port)
            assert_alpha_import_and_webauthn_config(
                name,
                "12582912:12582912:3456:3456:localhost:http://localhost:3000",
            )


def test_alpha_import_limit_invalid_env_falls_back_to_defaults(
    build_alpha_image,
) -> None:
    with (
        docker_volume("sure-aio-alpha-invalid-storage") as storage_volume,
        docker_volume("sure-aio-alpha-invalid-pg") as pgdata_volume,
        docker_volume("sure-aio-alpha-invalid-redis") as redis_volume,
    ):
        with container(
            storage_volume,
            pgdata_volume,
            redis_volume,
            image_tag=ALPHA_IMAGE_TAG,
            name_prefix="sure-aio-alpha-invalid-pytest",
            extra_env={
                "SURE_IMPORT_MAX_NDJSON_SIZE_MB": "0",
                "SURE_IMPORT_MAX_ROWS": "not-a-number",
            },
        ) as (name, host_port):
            wait_for_http(name, host_port)
            assert_alpha_import_and_webauthn_config(
                name,
                "262144000:262144000:1000000:1000000:localhost:"
                "http://localhost:3000",
            )


def test_alpha_webauthn_env_is_parsed_by_upstream_initializer(
    build_alpha_image,
) -> None:
    with (
        docker_volume("sure-aio-alpha-webauthn-storage") as storage_volume,
        docker_volume("sure-aio-alpha-webauthn-pg") as pgdata_volume,
        docker_volume("sure-aio-alpha-webauthn-redis") as redis_volume,
    ):
        with container(
            storage_volume,
            pgdata_volume,
            redis_volume,
            image_tag=ALPHA_IMAGE_TAG,
            name_prefix="sure-aio-alpha-webauthn-pytest",
            extra_env={
                "WEBAUTHN_RP_ID": "https://finance.example.com:443/settings",
                "WEBAUTHN_ALLOWED_ORIGINS": (
                    "https://finance.example.com/, https://sure.example.net"
                ),
            },
        ) as (name, host_port):
            wait_for_http(name, host_port)
            assert_alpha_import_and_webauthn_config(
                name,
                "262144000:262144000:1000000:1000000:"
                "finance.example.com:"
                "https://finance.example.com|https://sure.example.net",
            )


# Turbo's broadcasts captured instead of sent: the targets a family's sync-complete
# event replaces while its family sync runs, and after the sync completes.
FAMILY_SYNC_TOAST_PROBE = """
calls = []
Turbo::StreamsChannel.singleton_class.prepend(Module.new do
  define_method(:broadcast_replace_to) { |*_s, **o| calls << o[:target].to_s }
end)
family = Family.create!(name: "AIO toast probe", currency: "USD")
sync = family.syncs.create!
sync.update_columns(status: "syncing")
Family::SyncCompleteEvent.new(family).broadcast
held = calls.dup
calls.clear
sync.update_columns(status: "completed")
Family::SyncCompleteEvent.new(family).broadcast
puts [held.include?("sync-toast"), held.include?("accounts-sync-controls"),
      calls.include?("sync-toast")].join(":")
family.destroy
"""


def test_alpha_family_sync_refreshes_the_page_once(build_alpha_image) -> None:
    with (
        docker_volume("sure-aio-alpha-toast-storage") as storage_volume,
        docker_volume("sure-aio-alpha-toast-pg") as pgdata_volume,
        docker_volume("sure-aio-alpha-toast-redis") as redis_volume,
    ):
        with container(
            storage_volume,
            pgdata_volume,
            redis_volume,
            image_tag=ALPHA_IMAGE_TAG,
            name_prefix="sure-aio-alpha-toast-pytest",
        ) as (name, host_port):
            wait_for_http(name, host_port)
            # The web service's own database defaults; docker exec does not carry them.
            database_env = []
            for pair in (
                "DB_HOST=127.0.0.1",
                "DB_PORT=5432",
                "POSTGRES_USER=sure_user",
                "POSTGRES_PASSWORD=internal_sure_pass",  # nosec B105
                "POSTGRES_DB=sure_production",
            ):
                database_env += ["-e", pair]
            result = run_command(
                ["docker", "exec", *database_env, name]
                + ["bin/rails", "runner", FAMILY_SYNC_TOAST_PROBE],
                check=False,
            )
            assert result.returncode == 0, result.stderr[-4000:]  # nosec B101
            last = result.stdout.strip().splitlines()[-1]
            assert last == "false:true:true", result.stdout  # nosec B101


# An image-only page and a text page, built in-process so the probe needs no
# fixture file. Without the overlay the text-less PDF reaches the model as page
# markers ("false:true:text:raised"); with it, :auto falls back to vision.
PDF_VISION_FALLBACK_PROBE = r"""
def aio_probe_pdf(text)
  stream = text ? "BT /F1 12 Tf 72 720 Td (#{text}) Tj ET" : ""
  objs = [
    "<< /Type /Catalog /Pages 2 0 R >>",
    "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
    "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R " \
      "/Resources << /Font << /F1 5 0 R >> >> >>",
    "<< /Length #{stream.bytesize} >>\nstream\n#{stream}\nendstream",
    "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"
  ]
  out = +"%PDF-1.4\n"
  offsets = objs.each_with_index.map do |body, i|
    at = out.bytesize
    out << "#{i + 1} 0 obj\n#{body}\nendobj\n"
    at
  end
  xref = out.bytesize
  out << "xref\n0 #{objs.size + 1}\n0000000000 65535 f \n"
  offsets.each { |o| out << format("%010d 00000 n \n", o) }
  out << "trailer\n<< /Size #{objs.size + 1} /Root 1 0 R >>\nstartxref\n#{xref}\n%%EOF\n"
end

def aio_probe_layer(file)
  reading = Ai::PdfReading.new(file: file, family: Family.new)
  [ file.text_pages.map { |text| text.empty? ? "0" : "1" }.join(","), file.text_layer?,
    reading.send(:reason_for, :text).inspect ].join("/")
end

blank = aio_probe_layer(DocumentFile.new(aio_probe_pdf(nil)))
texted = aio_probe_layer(DocumentFile.new(aio_probe_pdf("Statement balance 42.00")))
# A scan whose text layer holds only zero-width characters and whitespace.
DocumentFile::TextLayer.define_singleton_method(:pages) { |*_args, **_opts| [ "\u200B\u2060\uFEFF \u00A0", "\u200B" ] }
zero_width = aio_probe_layer(DocumentFile.new(aio_probe_pdf(nil)))
puts [ blank, texted, zero_width ].join(":")
"""


def test_alpha_sends_text_less_pdfs_to_vision(build_alpha_image) -> None:
    with (
        docker_volume("sure-aio-alpha-pdf-storage") as storage_volume,
        docker_volume("sure-aio-alpha-pdf-pg") as pgdata_volume,
        docker_volume("sure-aio-alpha-pdf-redis") as redis_volume,
    ):
        with container(
            storage_volume,
            pgdata_volume,
            redis_volume,
            image_tag=ALPHA_IMAGE_TAG,
            name_prefix="sure-aio-alpha-pdf-pytest",
        ) as (name, host_port):
            wait_for_http(name, host_port)
            database_env = []
            for pair in (
                "DB_HOST=127.0.0.1",
                "DB_PORT=5432",
                "POSTGRES_USER=sure_user",
                "POSTGRES_PASSWORD=internal_sure_pass",  # nosec B105
                "POSTGRES_DB=sure_production",
            ):
                database_env += ["-e", pair]
            result = run_command(
                ["docker", "exec", *database_env, name]
                + ["bin/rails", "runner", PDF_VISION_FALLBACK_PROBE],
                check=False,
            )
            assert result.returncode == 0, result.stderr[-4000:]  # nosec B101
            last = result.stdout.strip().splitlines()[-1]
            # Without the overlay the zero-width layer prints 1,1/true/nil: a text layer.
            assert (
                last == "0/false/:no_text_layer:1/true/nil:0,0/false/:no_text_layer"
            ), result.stdout  # nosec B101


# CATEGORIZATION_MODEL takes the text jobs' routes off the vision model PDF import
# needs, and CHAT_MODEL becomes the default model of new chats. Without the
# overlay every route names probe-vision (with vision) and chats default to it.
AI_JOB_MODELS_PROBE = """
ENV["OPENAI_ACCESS_TOKEN"] = "probe-token"
ENV["OPENAI_URI_BASE"] = "http://llm.invalid/v1"
ENV["OPENAI_MODEL"] = "probe-vision"
ENV["CATEGORIZATION_MODEL"] = "probe-text"
ENV["CHAT_MODEL"] = "probe-chat"
config = Ai::LegacyEnvConfig.build
routed = %i[categorize detect_merchants enhance_merchants bill_setup extract_pdf].map do |feature|
  model = config.routes_for(feature).first&.model
  "#{feature}=#{model&.name}#{"+vision" if model&.capable?(:vision)}"
end
ENV.delete("CATEGORIZATION_MODEL")
plain = Ai::LegacyEnvConfig.build.routes_for(:categorize).first&.model&.name
puts [ *routed, plain, Chat.default_model ].join(",")
"""


def test_alpha_ai_jobs_route_by_model(build_alpha_image) -> None:
    with (
        docker_volume("sure-aio-alpha-ai-storage") as storage_volume,
        docker_volume("sure-aio-alpha-ai-pg") as pgdata_volume,
        docker_volume("sure-aio-alpha-ai-redis") as redis_volume,
    ):
        with container(
            storage_volume,
            pgdata_volume,
            redis_volume,
            image_tag=ALPHA_IMAGE_TAG,
            name_prefix="sure-aio-alpha-ai-pytest",
        ) as (name, host_port):
            wait_for_http(name, host_port)
            database_env = []
            for pair in (
                "DB_HOST=127.0.0.1",
                "DB_PORT=5432",
                "POSTGRES_USER=sure_user",
                "POSTGRES_PASSWORD=internal_sure_pass",  # nosec B105
                "POSTGRES_DB=sure_production",
            ):
                database_env += ["-e", pair]
            result = run_command(
                ["docker", "exec", *database_env, name]
                + ["bin/rails", "runner", AI_JOB_MODELS_PROBE],
                check=False,
            )
            assert result.returncode == 0, result.stderr[-4000:]  # nosec B101
            last = result.stdout.strip().splitlines()[-1]
            assert last == (  # nosec B101
                "categorize=probe-text,detect_merchants=probe-text,"
                "enhance_merchants=probe-text,bill_setup=probe-text,"
                "extract_pdf=probe-vision+vision,probe-vision,probe-chat"
            ), result.stdout


# Brex's sync event and Mercury's credit card listing (both upstream's own since
# 0.7.8-alpha.4, which retired our overlays), Brex's posted_at_start format
# (zone-less since upstream 0.7.8-alpha.1) and Mercury's stuck requires_update
# status. Without the overlays the recovery field prints false, the Brex cash
# amount keeps the card's sign and the note carries Mercury's raw details; the
# negative case (an auth failure keeps requires_update) holds either way.
PROVIDER_SYNC_PROBE = """
family = Family.create!(name: "AIO provider sync probe", currency: "USD")
brex = BrexItem.create!(family: family, name: "probe", token: "probe-token")
event = (brex.send(:sync_broadcaster).class.name rescue "missing")
(brex.send(:sync_broadcaster).broadcast rescue nil)
posted = Provider::Brex.new("probe-token").send(:posted_at_start_params, Date.new(2025, 9, 1))[:posted_at_start]
item = MercuryItem.create!(family: family, name: "probe", token: "probe-token")
item.update_columns(status: "requires_update")
ok = Object.new
ok.define_singleton_method(:get_accounts) { { accounts: [] } }
MercuryItem::Importer.new(item, mercury_provider: ok).import
recovered = item.reload.good?
item.update_columns(status: "requires_update")
denied = Object.new
denied.define_singleton_method(:get_accounts) do
  raise Provider::Mercury::MercuryError.new("denied", :unauthorized)
end
(MercuryItem::Importer.new(item, mercury_provider: denied).import rescue nil)
kept = item.reload.requires_update?
reply = Struct.new(:code, :body, :message)
bodies = {
  "/accounts" => '{"accounts":[{"id":"dep-1","name":"Checking","kind":"checking"}]}',
  "/credit" => '{"accounts":[{"id":"card-1","status":"active","currentBalance":-5}]}'
}
Provider::Mercury.define_singleton_method(:get) do |url, **|
  body = bodies.find { |path, _| url.end_with?(path) }&.last
  body ? reply.new(200, body, "OK") : reply.new(403, "{}", "Forbidden")
end
listing = ->() do
  Provider::Mercury.new("probe-token").get_accounts[:accounts]
    .map { |account| "#{account[:id]}/#{account[:kind]}/#{account[:name]}" }.join(",")
end
with_card = listing.call
bodies.delete("/credit")
without_card = listing.call
card_type = Provider::MercuryAdapter.supported_account_types.include?("CreditCard")
dividend = { id: "probe-tx", amount: { amount: 2500, currency: "USD" } }
signs = %w[cash card].map do |kind|
  BrexEntry::Processor.new(dividend, brex_account: BrexAccount.new(account_kind: kind))
    .send(:amount).to_s("F")
end
wire = { id: "probe-wire", note: "rent", details: { domesticWireRoutingInfo: { accountNumber: "1" } } }
note = MercuryEntry::Processor.new(wire, mercury_account: MercuryAccount.new).send(:notes)
puts [
  event == "BrexItem::SyncCompleteEvent" ? "event" : "missing", posted, recovered, kept,
  with_card, without_card, card_type, *signs, note
].join(":")
family.destroy
"""


def test_alpha_provider_syncs_finish_cleanly(build_alpha_image) -> None:
    with (
        docker_volume("sure-aio-alpha-provider-storage") as storage_volume,
        docker_volume("sure-aio-alpha-provider-pg") as pgdata_volume,
        docker_volume("sure-aio-alpha-provider-redis") as redis_volume,
    ):
        with container(
            storage_volume,
            pgdata_volume,
            redis_volume,
            image_tag=ALPHA_IMAGE_TAG,
            name_prefix="sure-aio-alpha-provider-pytest",
        ) as (name, host_port):
            wait_for_http(name, host_port)
            database_env = []
            for pair in (
                "DB_HOST=127.0.0.1",
                "DB_PORT=5432",
                "POSTGRES_USER=sure_user",
                "POSTGRES_PASSWORD=internal_sure_pass",  # nosec B105
                "POSTGRES_DB=sure_production",
            ):
                database_env += ["-e", pair]
            result = run_command(
                ["docker", "exec", *database_env, name]
                + ["bin/rails", "runner", PROVIDER_SYNC_PROBE],
                check=False,
            )
            assert result.returncode == 0, result.stderr[-4000:]  # nosec B101
            last = result.stdout.strip().splitlines()[-1]
            assert (
                last == "event:2025-09-01T00:00:00:true:true:"
                "dep-1/checking/Checking,card-1/credit/Mercury Credit:"
                "dep-1/checking/Checking:true:-25.0:25.0:rent"
            ), result.stdout  # nosec B101


MERCURY_CORRECTNESS_PROBE = """
family = Family.create!(name: "AIO mercury probe", currency: "USD")
account = Account.create!(family: family, name: "Probe checking", balance: 0, currency: "USD", accountable: Depository.new)
item = MercuryItem.create!(family: family, name: "probe", token: "probe-token")
ma = item.mercury_accounts.create!(account_id: "acc-1", name: "Probe checking", currency: "USD")
AccountProvider.create!(account: account, provider: ma)
# A successful sync must advance the valuation used by the reverse calculator.
manager = Account::CurrentBalanceManager.new(account)
raise "prior initial anchor" unless manager.set_current_balance(0, date: Date.current - 3).success?
prior = account.valuations.current_anchor.sole.entry
ma.update!(current_balance: 42)
processor = MercuryAccount::Processor.new(ma)
2.times { processor.process }
# After a clean import the stale anchor moves forward in place: kept as its old
# day's balance, it would turn anything posted later that day into a jump.
raise "kept a mid-day waypoint" if account.valuations.reconciliation.exists?
anchor = account.valuations.current_anchor.sole.entry
raise "stale Mercury anchor" unless anchor.id == prior.id && anchor.date == Date.current && anchor.amount == 42
ma.current_balance = nil
begin
  processor.send(:process_account!)
  raise "absent balance accepted"
rescue RuntimeError => e
  raise unless e.message == "Mercury returned no balance"
end
raise "changed absent balance" unless account.reload.balance == 42
ma.reload
# An annotated anchor is kept as a reconciliation, with its figure.
anchor.update!(date: Date.current - 2, notes: "statement close")
ma.update!(current_balance: 43)
processor.process
raise "lost annotated valuation" unless anchor.reload.entryable.reconciliation? && anchor.amount == 42
anchor = account.valuations.current_anchor.sole.entry
raise "annotated anchor not replaced" unless anchor.date == Date.current && anchor.amount == 43
# So is an anchor whose sync did not import every transaction.
partial = Module.new do
  def process
    Thread.current[:aio_probe_partial] ? { success: false, total: 1, imported: 0, failed: 1, errors: [] } : super
  end
end
MercuryAccount::Transactions::Processor.prepend(partial)
anchor.update!(date: Date.current - 1)
ma.update!(current_balance: 44)
Thread.current[:aio_probe_partial] = true
processor.process
Thread.current[:aio_probe_partial] = false
raise "lost partial-import valuation" unless anchor.reload.entryable.reconciliation? && anchor.amount == 43
anchor = account.valuations.current_anchor.sole.entry
raise "partial-import anchor not replaced" unless anchor.date == Date.current && anchor.amount == 44
raise "reconciliations" unless account.valuations.reconciliation.count == 2
ma.reload
sent = { id: "t1", amount: -10, status: "sent", postedAt: "2026-11-01T12:00:00Z", counterpartyName: "Shop", kind: "debitCardTransaction" }
MercuryEntry::Processor.new(sent, mercury_account: ma).process
booked = account.entries.where(external_id: "mercury_t1").count
MercuryEntry::Processor.new(sent.merge(status: "cancelled"), mercury_account: ma).process
left = account.entries.where(external_id: "mercury_t1").count
credit = { id: "t2", amount: 25, status: "sent", postedAt: "2026-11-02T12:00:00Z", counterpartyName: "Mercury", bankDescription: "Credit for Disputed Transaction", kind: "other" }
MercuryEntry::Processor.new(credit, mercury_account: ma).process
credit_name = account.entries.find_by(external_id: "mercury_t2")&.name
own = { id: "t3", amount: -50, status: "sent", postedAt: "2026-11-03T12:00:00Z", counterpartyName: "Mercury Savings ••1234", kind: "internalTransfer" }
MercuryEntry::Processor.new(own, mercury_account: ma).process
own_merchant = account.entries.find_by(external_id: "mercury_t3")&.entryable&.merchant_id.nil?
reply = Struct.new(:code, :body, :message, :headers)
pages = (1..1200).map { |i| { id: "p#{i}", amount: -1, status: "sent" } }
Provider::Mercury.define_singleton_method(:get) do |url, *_rest, **_opts|
  query = URI.decode_www_form(URI(url).query.to_s).to_h
  reply.new(200, { total: 1200, transactions: pages[query["offset"].to_i, query["limit"].to_i] || [] }.to_json, "OK", {})
end
paged = MercuryItem::Importer.new(item, mercury_provider: Provider::Mercury.new("probe-token")).send(:fetch_transaction_pages, ma, start_date: Date.new(2026, 1, 1))[:transactions].size
item.update!(sync_start_date: Date.new(2020, 1, 1))
fresh = item.mercury_accounts.create!(account_id: "acc-2", name: "Fresh", currency: "USD")
window = MercuryItem::Importer.new(item, mercury_provider: Provider::Mercury.new("probe-token")).send(:transaction_window_start, fresh)
calls = 0
limited = Class.new
limited.define_singleton_method(:get) { |*_args, **_opts| calls += 1; reply.new(calls < 3 ? 429 : 200, "{}", "", { "retry-after" => "0" }) }
limited.define_singleton_method(:sleep) { |*_args| nil }
limited.singleton_class.prepend(SureAioAlphaProviderRateLimitRetry)
retried = limited.get("https://example.invalid/x").code
item.mercury_accounts.create!(account_id: "acc-arch", name: "Closed", currency: "USD", account_status: "archived")
listing = Object.new
listing.define_singleton_method(:get_accounts) do
  { accounts: [ { id: "acc-1", name: "Probe checking", status: "active" }, { id: "acc-arch", name: "Closed", status: "archived" } ] }
end
item.define_singleton_method(:mercury_provider) { listing }
starts = []
listing.define_singleton_method(:get_account_transactions) do |_, start_date:, offset:, limit:|
  starts << start_date
  { transactions: [], total: 0 }
end
# A backfill must never advance past an older unverified window.
ma.update!(transactions_sync_start_date: Date.current - 7)
explicit = Date.current - 14
raise "explicit Mercury sync failed" unless item.import_latest_mercury_data(sync_start_date: explicit)[:success]
raise "lost explicit window" unless starts.include?(explicit)
starts.clear
raise "incremental Mercury sync failed" unless item.import_latest_mercury_data(sync_start_date: nil)[:success]
raise "lost incremental window" unless starts.include?(Date.current - 7)
raise "skipped older window" unless fresh.reload.transactions_sync_start_date == window
listing.define_singleton_method(:get_account_transactions) { |*, **| nil }
failed = item.import_latest_mercury_data(sync_start_date: explicit)
raise "failure reported healthy" if failed[:success] || failed[:transactions_failed].zero?
raise "no health errors" if MercuryItem::Syncer.new(item).send(:import_result_errors, failed).empty?
raise "skipped failed window" unless ma.reload.transactions_sync_start_date == explicit
archived = item.mercury_accounts.where(account_id: "acc-arch").count
puts [ booked, left, credit_name, own_merchant, paged, window, retried, calls, archived ].join(":")
family.destroy
"""


def test_alpha_mercury_sync_correctness(build_alpha_image) -> None:
    with (
        docker_volume("sure-aio-alpha-mercury-storage") as storage_volume,
        docker_volume("sure-aio-alpha-mercury-pg") as pgdata_volume,
        docker_volume("sure-aio-alpha-mercury-redis") as redis_volume,
    ):
        with container(
            storage_volume,
            pgdata_volume,
            redis_volume,
            image_tag=ALPHA_IMAGE_TAG,
            name_prefix="sure-aio-alpha-mercury-pytest",
        ) as (name, host_port):
            wait_for_http(name, host_port)
            database_env = []
            for pair in (
                "DB_HOST=127.0.0.1",
                "DB_PORT=5432",
                "POSTGRES_USER=sure_user",
                "POSTGRES_PASSWORD=internal_sure_pass",  # nosec B105
                "POSTGRES_DB=sure_production",
            ):
                database_env += ["-e", pair]
            result = run_command(
                ["docker", "exec", *database_env, name]
                + ["bin/rails", "runner", MERCURY_CORRECTNESS_PROBE],
                check=False,
            )
            assert result.returncode == 0, result.stderr[-4000:]  # nosec B101
            last = result.stdout.strip().splitlines()[-1]
            # Without the overlays this prints 1:1:Mercury:false:1200:<today-7>:429:1:1
            # (paging is upstream's own since 0.7.8-alpha.4).
            assert (
                last
                == "1:0:Credit for Disputed Transaction:true:1200:2020-01-01:200:3:0"
            ), result.stdout  # nosec B101


TREASURY_PROBE = """
reply = Struct.new(:code, :body, :message, :headers)
bodies = {
  "/accounts" => { accounts: [ { id: "dep-1", name: "Checking", kind: "checking", status: "active" } ] },
  "/treasury" => { accounts: [ { id: "tre-1", status: "active", currentBalance: 105.5 }, { id: "both-1", status: "active", currentBalance: 0 } ] },
  "/invest" => { accounts: [ { id: "inv-1", status: "active", currentBalance: 0 }, { id: "both-1", status: "active", currentBalance: 0 } ] },
  "/treasury/tre-1/transactions" => { transactions: [
    { id: "l1", type: "dividendPosted", amount: 5.5, canonicalDay: "2026-11-02", description: "Dividend posted" },
    { id: "l2", type: "mercuryFeePosted", amount: -1.25, canonicalDay: "2026-11-03", description: "Fee posted" }
  ], cursor: nil }
}
Provider::Mercury.define_singleton_method(:get) do |url, *_rest, **_opts|
  body = bodies[URI(url).path.sub(%r{\\A/api/v1}, "")]
  body ? reply.new(200, body.to_json, "OK", {}) : reply.new(403, "{}", "Forbidden", {})
end
provider = Provider::Mercury.new("probe-token")
kinds = provider.get_accounts[:accounts].map { |account| "#{account[:id]}/#{account[:kind]}" }.join(",")
ledger = provider.get_account_transactions("tre-1", start_date: Date.new(2026, 11, 3))[:transactions].map { |tx| "#{tx[:id]}:#{tx[:amount]}:#{tx[:postedAt]}" }.join(",")
family = Family.create!(name: "AIO treasury probe", currency: "USD")
account = Account.create!(family: family, name: "Probe treasury", balance: 0, currency: "USD", accountable: Depository.new)
item = MercuryItem.create!(family: family, name: "probe", token: "probe-token")
record = item.mercury_accounts.create!(account_id: "tre-1", name: "Mercury Treasury", currency: "USD")
AccountProvider.create!(account: account, provider: record)
provider.get_account_transactions("tre-1")[:transactions].each { |tx| MercuryEntry::Processor.new(tx, mercury_account: record).process }
booked = account.entries.order(:date).map { |entry| "#{entry.amount.to_s('F')}:#{entry.name}" }.join(",")
investment = Provider::MercuryAdapter.supported_account_types.include?("Investment")
puts [ kinds, ledger, booked, investment ].join("|")
family.destroy
"""


def test_alpha_mercury_treasury_and_invest(build_alpha_image) -> None:
    with (
        docker_volume("sure-aio-alpha-treasury-storage") as storage_volume,
        docker_volume("sure-aio-alpha-treasury-pg") as pgdata_volume,
        docker_volume("sure-aio-alpha-treasury-redis") as redis_volume,
    ):
        with container(
            storage_volume,
            pgdata_volume,
            redis_volume,
            image_tag=ALPHA_IMAGE_TAG,
            name_prefix="sure-aio-alpha-treasury-pytest",
        ) as (name, host_port):
            wait_for_http(name, host_port)
            database_env = []
            for pair in (
                "DB_HOST=127.0.0.1",
                "DB_PORT=5432",
                "POSTGRES_USER=sure_user",
                "POSTGRES_PASSWORD=internal_sure_pass",  # nosec B105
                "POSTGRES_DB=sure_production",
            ):
                database_env += ["-e", pair]
            result = run_command(
                ["docker", "exec", *database_env, name]
                + ["bin/rails", "runner", TREASURY_PROBE],
                check=False,
            )
            # Without the overlay the probe raises: stock Sure reads a Treasury
            # account's transactions from /account/{id}/transactions (403 here).
            assert result.returncode == 0, result.stderr[-4000:]  # nosec B101
            last = result.stdout.strip().splitlines()[-1]
            assert last == (  # nosec B101
                "dep-1/checking,inv-1/investment,both-1/investment,tre-1/treasury|"
                "l2:-1.25:2026-11-03|"
                "-5.5:Dividend posted,1.25:Fee posted|true"
            ), result.stdout


# How the alpha's Rails reads an environment name: ENV["X"], ENV.fetch("X") and
# ENV.key?("X"). A floor: a read through a variable or a helper is not seen, so a
# drop in what this finds reads as "it stopped looking", never as "covered".
ENV_READ = r'ENV(\.fetch)?\(?\[?"[A-Z][A-Z0-9_]+"|ENV\.key\?\("[A-Z][A-Z0-9_]+"'

# Every name the alpha image reads outside lib/tasks with no template field, and why.
# A rake task's arguments (lib/tasks: dry runs, limits, eval datasets,
# OLD_SECRET_KEY_BASE for the settings-key rotation, ALLOW_PRICE_GAPS for a split
# repair) are given when the task runs, not set on the container, so the scan
# leaves that directory out.
ALPHA_ENV_EXCLUSIONS = {
    "BUILD_COMMIT_SHA": "set by the image build",
    "BUNDLE_GEMFILE": "boot.rb defaults it to the app's own Gemfile",
    "PIDFILE": "puma's optional pidfile; unset, puma writes none",
    "PATH": "the process search path, set by the image; it finds the PDF renderer",
    "PORT": "puma's port inside the container; the image serves 3000",
    "RAILS_ENV": "set by the image (production)",
    "RAILS_MASTER_KEY": "named only in a production.rb comment",
    "CI": "upstream's test suite only",
    "CODESPACES": "GitHub Codespaces development only",
    "CODESPACE_NAME": "GitHub Codespaces development only",
    "GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN": "GitHub Codespaces development only",
    "DEV_WEBHOOKS_URL": "upstream development only",
    "DEMO_DATA_SEED": "the demo-data generator only",
    "TRADING212_DEBUG_RAW": "a provider debug dump, never for a running install",
    "POSTHOG_DEVELOPMENT_ENABLED": "upstream's hosted analytics (SaaS)",
    "POSTHOG_SANKEY_SURVEY_ID": "upstream's hosted analytics (SaaS)",
    "STRIPE_ANNUAL_PRICE_ID": "upstream's hosted billing (SaaS)",
    "STRIPE_MONTHLY_PRICE_ID": "upstream's hosted billing (SaaS)",
    "STRIPE_SECRET_KEY": "upstream's hosted billing (SaaS)",  # nosec B105
    "STRIPE_WEBHOOK_SECRET": "upstream's hosted billing (SaaS)",  # nosec B105
}


def test_every_alpha_environment_read_has_a_template_field_or_an_exclusion(
    build_alpha_image,
) -> None:
    result = run_command(
        ["docker", "run", "--rm", "--entrypoint", "sh", ALPHA_IMAGE_TAG, "-c"]
        + [
            "cd /rails && grep -rhoE '"
            + ENV_READ
            + "' app config lib --exclude-dir=tasks"
        ],
        check=False,
    )
    assert result.returncode == 0, result.stderr[-2000:]  # nosec B101
    reads = set(re.findall(r'"([A-Z][A-Z0-9_]+)"', result.stdout))
    template = (REPO_ROOT / "sure-aio-alpha.xml").read_text()
    targets = set(re.findall(r'<Config [^>]*Target="([A-Z][A-Z0-9_]*)"', template))

    # The scan still reaches the template's own settings, named rather than counted.
    reached = {"OPENAI_ACCESS_TOKEN", "MARKET_DATA_SYNC_TIME", "MCP_API_TOKEN"}
    assert reached <= reads & targets, sorted(reached - reads)  # nosec B101
    uncovered = reads - targets - set(ALPHA_ENV_EXCLUSIONS)
    assert not uncovered, (  # nosec B101
        "Sure reads these with no sure-aio-alpha.xml field: add a field with a sane "
        f"default, or an exclusion with its reason: {sorted(uncovered)}"
    )
    stale = set(ALPHA_ENV_EXCLUSIONS) - (reads - targets)
    assert (
        not stale
    ), (  # nosec B101
        f"These exclusions excuse nothing now; remove them: {sorted(stale)}"
    )


# One open and one closed account inside a rolled-back transaction: the open account's
# 100 and the closed account's 50 from before it closed count in January's spending, its
# 25 from after does not, and the period's reportable transactions (a budget's list) are the
# same two. Without the overlay the closed account counts nothing (100, 1).
CLOSED_ACCOUNTS_PROBE = r"""
out = nil
ActiveRecord::Base.transaction do
  family = Family.create!(name: "AIO closed-account probe", currency: "USD")
  open_acct = Account.create!(family: family, name: "Open", currency: "USD", balance: 0, accountable: Depository.new)
  closed = Account.create!(family: family, name: "Closed", currency: "USD", balance: 0, accountable: Depository.new)
  [[open_acct, 100, Date.new(2026, 1, 5)], [closed, 50, Date.new(2026, 1, 5)], [closed, 25, Date.new(2026, 1, 20)]].each do |acct, amt, d|
    acct.entries.create!(name: "probe", date: d, amount: amt, currency: "USD", entryable: Transaction.new)
  end
  closed.update_columns(status: "disabled", disabled_at: Time.utc(2026, 1, 10, 12))
  period = Period.new(start_date: Date.new(2026, 1, 1), end_date: Date.new(2026, 1, 31))
  expense = IncomeStatement.new(family).totals_for(period).expense_money.amount.to_i
  listed = IncomeStatement.new(family).reportable_transactions(period: period).count
  out = "expense=#{expense}:listed=#{listed}"
  raise ActiveRecord::Rollback
end
puts out
"""


def test_alpha_reports_count_closed_accounts_before_they_closed(
    build_alpha_image,
) -> None:
    with (
        docker_volume("sure-aio-alpha-closed-storage") as storage_volume,
        docker_volume("sure-aio-alpha-closed-pg") as pgdata_volume,
        docker_volume("sure-aio-alpha-closed-redis") as redis_volume,
    ):
        with container(
            storage_volume,
            pgdata_volume,
            redis_volume,
            image_tag=ALPHA_IMAGE_TAG,
            name_prefix="sure-aio-alpha-closed-pytest",
        ) as (name, host_port):
            wait_for_http(name, host_port)
            database_env = []
            for pair in (
                "DB_HOST=127.0.0.1",
                "DB_PORT=5432",
                "POSTGRES_USER=sure_user",
                "POSTGRES_PASSWORD=internal_sure_pass",  # nosec B105
                "POSTGRES_DB=sure_production",
            ):
                database_env += ["-e", pair]
            result = run_command(
                ["docker", "exec", *database_env, name]
                + ["bin/rails", "runner", CLOSED_ACCOUNTS_PROBE],
                check=False,
            )
            assert result.returncode == 0, result.stderr[-4000:]  # nosec B101
            last = result.stdout.strip().splitlines()[-1]
            assert last == "expense=150:listed=2", result.stdout  # nosec B101
