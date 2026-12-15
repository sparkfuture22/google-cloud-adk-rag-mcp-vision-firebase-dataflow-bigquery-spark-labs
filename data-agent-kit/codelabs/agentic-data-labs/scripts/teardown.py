#!/usr/bin/env python3
"""Delete the DAK Cymbal Pets codelab resources.

Requires gcloud and bq on PATH. Run with: python3 teardown.py [PROJECT_ID]
"""

from __future__ import annotations

import argparse
import os
import shlex
import subprocess
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
ENV_FILE = SCRIPT_DIR.parent / ".env"
LOG_FILE = Path("/tmp/cloudsql_setup.log")


class TeardownError(RuntimeError):
    """Raised when a required teardown step fails."""


def log(level: str, message: str) -> None:
    print(f"[{level}] {message}", flush=True)


def run(
    command: list[str],
    *,
    check: bool = True,
    capture: bool = False,
    quiet_stderr: bool = False,
) -> subprocess.CompletedProcess[str]:
    try:
        result = subprocess.run(
            command,
            check=False,
            text=True,
            stdout=subprocess.PIPE if capture else None,
            stderr=subprocess.DEVNULL if quiet_stderr else (
                subprocess.PIPE if capture else None
            ),
        )
    except FileNotFoundError as exc:
        raise TeardownError(f"Required command not found: {command[0]}") from exc
    if check and result.returncode:
        details = result.stderr.strip() if result.stderr else ""
        raise TeardownError(
            f"Command failed with exit code {result.returncode}: "
            f"{shlex.join(command)}{': ' + details if details else ''}"
        )
    return result


def load_env_file() -> dict[str, str]:
    values: dict[str, str] = {}
    if not ENV_FILE.exists():
        return values
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip("\"'")
    return values


def resolve_project(project_arg: str | None, env: dict[str, str]) -> str:
    project = (
        project_arg
        or env.get("PROJECT_ID")
        or os.environ.get("PROJECT_ID")
        or run(
            ["gcloud", "config", "get-value", "project"],
            check=False,
            capture=True,
            quiet_stderr=True,
        ).stdout.strip()
    )
    if project and project != "(unset)":
        return project

    log("WARN", "No active project detected in gcloud config or environment.")
    project = input("Please enter your Google Cloud Project ID: ").strip()
    if not project:
        raise TeardownError("Project ID is required to perform the teardown.")
    return project


def delete_if_present(
    label: str,
    command: list[str],
    success_message: str,
    missing_message: str,
) -> None:
    log("INFO", f"Deleting {label}...")
    result = run(command, check=False, quiet_stderr=True)
    if result.returncode == 0:
        log("OK", success_message)
    else:
        log("WARN", missing_message)


def teardown(project: str) -> None:
    region = os.environ.get("REGION", "us-central1")
    composer_environment = os.environ.get("COMPOSER_ENVIRONMENT", "cymbal-airflow")
    composer_sa_name = os.environ.get("COMPOSER_SA_NAME", "composer-worker-sa")
    composer_sa_email = f"{composer_sa_name}@{project}.iam.gserviceaccount.com"

    print()
    print(f"This will delete all DAK Codelab resources in project: {project}")
    print(
        f"Including Managed Airflow environment {composer_environment} in {region} "
        f"and service account {composer_sa_email}."
    )
    print()
    confirm = input("Are you sure? [y/N]: ").strip()
    if confirm not in ("y", "Y"):
        print("Cancelled.")
        return
    print()

    composer = run(
        [
            "gcloud", "composer", "environments", "describe", composer_environment,
            f"--project={project}", f"--location={region}",
        ],
        check=False,
        capture=True,
        quiet_stderr=True,
    )
    if composer.returncode == 0:
        log(
            "INFO",
            f"Deleting Managed Airflow environment {composer_environment} "
            "(this may take 10-15 minutes)...",
        )
        run(
            [
                "gcloud", "composer", "environments", "delete", composer_environment,
                f"--project={project}", f"--location={region}", "--quiet",
            ]
        )
        log("OK", "Managed Airflow environment deleted.")
    else:
        log(
            "WARN",
            f"Managed Airflow environment {composer_environment} "
            "not found or already deleted.",
        )

    account = run(
        [
            "gcloud", "iam", "service-accounts", "describe", composer_sa_email,
            f"--project={project}",
        ],
        check=False,
        capture=True,
        quiet_stderr=True,
    )
    if account.returncode == 0:
        log("INFO", f"Deleting Composer worker service account {composer_sa_email}...")
        run(
            [
                "gcloud", "projects", "remove-iam-policy-binding", project,
                f"--member=serviceAccount:{composer_sa_email}",
                "--role=roles/composer.worker", "--quiet",
            ]
        )
        run(
            [
                "gcloud", "iam", "service-accounts", "delete", composer_sa_email,
                f"--project={project}", "--quiet",
            ]
        )
        log("OK", "Composer worker service account deleted.")
    else:
        log(
            "WARN",
            f"Composer worker service account {composer_sa_email} "
            "not found or already deleted.",
        )

    delete_if_present(
        "BigQuery dataset cymbal_pets",
        [
            "bq", "rm", "--recursive", "--force", "--dataset",
            f"{project}:cymbal_pets",
        ],
        "BigQuery dataset cymbal_pets deleted.",
        "BigQuery dataset cymbal_pets not found or already deleted.",
    )
    delete_if_present(
        "BigQuery dataset dbt_marts",
        [
            "bq", "rm", "--recursive", "--force", "--dataset",
            f"{project}:dbt_marts",
        ],
        "BigQuery dataset dbt_marts deleted.",
        "BigQuery dataset dbt_marts not found or already deleted.",
    )
    delete_if_present(
        "GCS bucket",
        ["gcloud", "storage", "rm", "-r", f"gs://{project}-cymbal-pets-raw"],
        "GCS bucket deleted.",
        "GCS bucket not found or already deleted.",
    )
    delete_if_present(
        "BigQuery connection cymbal-pets-cloudsql",
        [
            "bq", "rm", "--connection", "--force",
            f"{project}.us.cymbal-pets-cloudsql",
        ],
        "BQ connection deleted.",
        "BQ connection not found or already deleted.",
    )
    delete_if_present(
        "Cloud SQL instance cymbal-pets-ops (this takes a few minutes)",
        [
            "gcloud", "sql", "instances", "delete", "cymbal-pets-ops",
            f"--project={project}", "--quiet",
        ],
        "Cloud SQL instance deleted.",
        "Cloud SQL instance not found or already deleted.",
    )

    log("INFO", "Cleaning up local environment files...")
    ENV_FILE.unlink(missing_ok=True)
    log("OK", "Removed .env file.")
    LOG_FILE.unlink(missing_ok=True)
    log("OK", "Removed /tmp/cloudsql_setup.log.")

    print()
    log("OK", "Teardown complete.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_id", nargs="?", help="Google Cloud project ID")
    args = parser.parse_args()

    env = load_env_file()
    os.environ.update(env)
    project = resolve_project(args.project_id, env)
    teardown(project)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (TeardownError, OSError, subprocess.SubprocessError) as exc:
        log("ERROR", str(exc))
        raise SystemExit(1) from exc
