#!/usr/bin/env python3
"""Provision Cloud SQL and Cloud Composer, load exported CSV data, and configure federation.

Requires gcloud and bq on PATH. No third-party Python packages are needed.
Run directly with: python3 setup_sql.py [PROJECT_ID] [--airflow-only]
"""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import shlex
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

SCRIPT_DIR = Path(__file__).resolve().parent
ENV_FILE = SCRIPT_DIR.parent / ".env"
TARGET_DATASET = "cymbal_pets"
REGION = "us-central1"
CLOUDSQL_INSTANCE = "cymbal-pets-ops"
CLOUDSQL_TIER = "db-f1-micro"
CLOUDSQL_DB = "cymbal_pets_ops"
BQ_CONNECTION = "cymbal-pets-cloudsql"
COMPOSER_ENVIRONMENT = "cymbal-airflow"
COMPOSER_SA_NAME = "composer-worker-sa"
COMPOSER_IMAGE_VERSION = "composer-3-airflow-2"
AIRFLOW_PROJECT_ROLES = (
    "roles/composer.admin",
    "roles/iam.serviceAccountAdmin",
    "roles/serviceusage.serviceUsageAdmin",
    "roles/serviceusage.serviceUsageConsumer",
)
TABLE_COLUMNS = {
    "customers": (
        "customer_id,first_name,last_name,email,gender,address_city,address_state,"
        "loyalty_member,customer_type,signup_date"
    ),
    "pet_profiles": (
        "pet_id,customer_id,pet_name,pet_type,age,weight,activity_level,dietary_needs"
    ),
    "products": (
        "product_id,product_name,category,subcategory,brand,price,description,"
        "inventory_level,supplier_id,average_rating,cost"
    ),
}

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS customers (
  customer_id INTEGER PRIMARY KEY,
  first_name VARCHAR(100), last_name VARCHAR(200), email VARCHAR(200),
  gender VARCHAR(10), address_city VARCHAR(200), address_state VARCHAR(100),
  loyalty_member BOOLEAN, customer_type VARCHAR(50), signup_date DATE
);
CREATE TABLE IF NOT EXISTS pet_profiles (
  pet_id INTEGER PRIMARY KEY,
  customer_id INTEGER, pet_name VARCHAR(100), pet_type VARCHAR(50),
  age INTEGER, weight INTEGER, activity_level VARCHAR(50), dietary_needs VARCHAR(100)
);
CREATE TABLE IF NOT EXISTS products (
  product_id INTEGER PRIMARY KEY,
  product_name VARCHAR(300), category VARCHAR(100), subcategory VARCHAR(100),
  brand VARCHAR(100), price DECIMAL(10,2), description TEXT,
  inventory_level INTEGER, supplier_id INTEGER, average_rating DECIMAL(3,1), cost DECIMAL(10,2)
);
CREATE TABLE IF NOT EXISTS _import_customers (
  customer_id INTEGER, first_name VARCHAR(100), last_name VARCHAR(200), email VARCHAR(200),
  gender VARCHAR(10), address_city VARCHAR(200), address_state VARCHAR(100),
  loyalty_member BOOLEAN, customer_type VARCHAR(50), signup_date DATE
);
CREATE TABLE IF NOT EXISTS _import_pet_profiles (
  pet_id INTEGER, customer_id INTEGER, pet_name VARCHAR(100), pet_type VARCHAR(50),
  age INTEGER, weight INTEGER, activity_level VARCHAR(50), dietary_needs VARCHAR(100)
);
CREATE TABLE IF NOT EXISTS _import_products (
  product_id INTEGER, product_name VARCHAR(300), category VARCHAR(100), subcategory VARCHAR(100),
  brand VARCHAR(100), price DECIMAL(10,2), description TEXT,
  inventory_level INTEGER, supplier_id INTEGER, average_rating DECIMAL(3,1), cost DECIMAL(10,2)
);
TRUNCATE TABLE _import_customers, _import_pet_profiles, _import_products;
"""

UPSERT_SQL = """
INSERT INTO customers (
  customer_id, first_name, last_name, email, gender, address_city, address_state,
  loyalty_member, customer_type, signup_date
)
SELECT customer_id, first_name, last_name, email, gender, address_city, address_state,
  loyalty_member, customer_type, signup_date
FROM _import_customers
ON CONFLICT (customer_id) DO UPDATE SET
  first_name = EXCLUDED.first_name, last_name = EXCLUDED.last_name, email = EXCLUDED.email,
  gender = EXCLUDED.gender, address_city = EXCLUDED.address_city,
  address_state = EXCLUDED.address_state, loyalty_member = EXCLUDED.loyalty_member,
  customer_type = EXCLUDED.customer_type, signup_date = EXCLUDED.signup_date;

INSERT INTO pet_profiles (
  pet_id, customer_id, pet_name, pet_type, age, weight, activity_level, dietary_needs
)
SELECT pet_id, customer_id, pet_name, pet_type, age, weight, activity_level, dietary_needs
FROM _import_pet_profiles
ON CONFLICT (pet_id) DO UPDATE SET
  customer_id = EXCLUDED.customer_id, pet_name = EXCLUDED.pet_name, pet_type = EXCLUDED.pet_type,
  age = EXCLUDED.age, weight = EXCLUDED.weight, activity_level = EXCLUDED.activity_level,
  dietary_needs = EXCLUDED.dietary_needs;

INSERT INTO products (
  product_id, product_name, category, subcategory, brand, price, description,
  inventory_level, supplier_id, average_rating, cost
)
SELECT product_id, product_name, category, subcategory, brand, price, description,
  inventory_level, supplier_id, average_rating, cost
FROM _import_products
ON CONFLICT (product_id) DO UPDATE SET
  product_name = EXCLUDED.product_name, category = EXCLUDED.category,
  subcategory = EXCLUDED.subcategory, brand = EXCLUDED.brand, price = EXCLUDED.price,
  description = EXCLUDED.description, inventory_level = EXCLUDED.inventory_level,
  supplier_id = EXCLUDED.supplier_id, average_rating = EXCLUDED.average_rating,
  cost = EXCLUDED.cost;
TRUNCATE TABLE _import_customers, _import_pet_profiles, _import_products;
"""


class SetupError(RuntimeError):
    """Raised when a required provisioning step fails."""


def log(level: str, message: str) -> None:
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    print(f"{timestamp} [{level}] {message}", flush=True)


@contextmanager
def log_elapsed_time(label: str) -> Iterator[None]:
    started = time.monotonic()
    try:
        yield
    finally:
        elapsed_seconds = int(time.monotonic() - started)
        hours, remainder = divmod(elapsed_seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        duration = (
            f"{hours}h {minutes}m {seconds}s"
            if hours
            else f"{minutes}m {seconds}s"
        )
        log("INFO", f"{label} elapsed time: {duration}.")


def run(
    command: list[str],
    *,
    check: bool = True,
    capture: bool = False,
) -> subprocess.CompletedProcess[str]:
    try:
        process_env = os.environ.copy()
        if command[0] == "gcloud":
            previous = process_env.get("CLOUDSDK_METRICS_ENVIRONMENT", "").strip()
            process_env["CLOUDSDK_METRICS_ENVIRONMENT"] = (
                f"{previous} datacloud.vscode".strip()
            )
        result = subprocess.run(
            command,
            check=False,
            text=True,
            stdout=subprocess.PIPE if capture else None,
            stderr=subprocess.PIPE if capture else None,
            env=process_env,
        )
    except FileNotFoundError as exc:
        raise SetupError(f"Required command not found: {command[0]}") from exc
    if check and result.returncode:
        details = result.stderr.strip() if result.stderr else ""
        raise SetupError(
            f"Command failed with exit code {result.returncode}: {shlex.join(command)}"
            f"{': ' + details if details else ''}"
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


def resolve_project(args: list[str], env: dict[str, str]) -> str:
    if args:
        return args[0]
    project = env.get("PROJECT_ID") or os.environ.get("PROJECT_ID", "")
    if not project:
        project = run(["gcloud", "config", "get-value", "project"],
                      check=False, capture=True).stdout.strip()
    if not project or project == "(unset)":
        raise SetupError("No project ID provided. Run setup.py first or pass PROJECT_ID.")
    return project


def grant_role(project: str, member: str, role: str) -> None:
    log("INFO", f"Granting {role} to {member}...")
    for attempt in range(1, 5):
        result = run(
            [
                "gcloud", "projects", "add-iam-policy-binding", project,
                "--format=none", f"--member={member}", f"--role={role}", "--quiet",
            ],
            check=False,
            capture=True,
        )
        if result.returncode == 0:
            log("OK", f"Successfully granted {role}.")
            return
        if attempt < 4:
            log("WARN", f"IAM update failed; retrying in 5s (Attempt {attempt}/4).")
            time.sleep(5)
        else:
            raise SetupError(
                f"Failed to grant {role} to {member}: "
                f"{(result.stderr or '').strip()}"
            )


def require_roles(project: str, account: str, roles: tuple[str, ...]) -> None:
    if not account:
        raise SetupError("No active gcloud account found. Cannot grant project roles.")
    log("INFO", f"Ensuring requested project roles are granted to {account}...")
    for role in roles:
        run(
            [
                "gcloud", "projects", "add-iam-policy-binding", project,
                f"--member=user:{account}", f"--role={role}", "--format=none", "--quiet",
            ]
        )
        log("OK", f"Ensured {role} for {account}.")


def require_project_roles(project: str, account: str) -> None:
    require_roles(
        project,
        account,
        (
            "roles/cloudsql.admin",
            "roles/bigquery.admin",
            "roles/editor",
            *AIRFLOW_PROJECT_ROLES,
        ),
    )


def provision_airflow(project: str, account: str) -> None:
    environment = os.environ.get("COMPOSER_ENVIRONMENT", COMPOSER_ENVIRONMENT)
    service_account_name = os.environ.get("COMPOSER_SA_NAME", COMPOSER_SA_NAME)
    service_account = f"{service_account_name}@{project}.iam.gserviceaccount.com"

    log("INFO", "Enabling Cloud Composer and Compute APIs...")
    run(
        [
            "gcloud", "services", "enable",
            "composer.googleapis.com", "compute.googleapis.com", "iam.googleapis.com",
            f"--project={project}", "--quiet",
        ]
    )

    log("INFO", f"Ensuring Composer worker service account {service_account}...")
    existing_account = run(
        [
            "gcloud", "iam", "service-accounts", "describe", service_account,
            f"--project={project}",
        ],
        check=False,
        capture=True,
    )
    if existing_account.returncode:
        run(
            [
                "gcloud", "iam", "service-accounts", "create", service_account_name,
                f"--project={project}",
                "--display-name=Managed Airflow Worker Service Account", "--quiet",
            ]
        )

    grant_role(project, f"serviceAccount:{service_account}", "roles/composer.worker")

    project_number = run(
        [
            "gcloud", "projects", "describe", project,
            "--format=value(projectNumber)",
        ],
        capture=True,
    ).stdout.strip()
    if not project_number:
        raise SetupError(f"Could not determine project number for {project}.")

    log("INFO", "Provisioning the Cloud Composer service identity...")
    run(
        [
            "gcloud", "beta", "services", "identity", "create",
            "--service=composer.googleapis.com", f"--project={project}",
        ]
    )
    composer_service_agent = (
        f"service-{project_number}@cloudcomposer-accounts.iam.gserviceaccount.com"
    )
    grant_role(
        project,
        f"serviceAccount:{composer_service_agent}",
        "roles/composer.ServiceAgentV2Ext",
    )
    for member in (f"user:{account}", f"serviceAccount:{composer_service_agent}"):
        run(
            [
                "gcloud", "iam", "service-accounts", "add-iam-policy-binding",
                service_account, f"--project={project}", f"--member={member}",
                "--role=roles/iam.serviceAccountUser", "--quiet",
            ]
        )

    existing_environment = run(
        [
            "gcloud", "composer", "environments", "describe", environment,
            f"--project={project}", f"--location={REGION}",
        ],
        check=False,
        capture=True,
    )
    if existing_environment.returncode:
        log(
            "INFO",
            f"Creating Managed Airflow environment {environment} in {REGION}; "
            "this can take 15-25 minutes...",
        )
        run(
            [
                "gcloud", "composer", "environments", "create", environment,
                f"--project={project}", f"--location={REGION}",
                f"--image-version={COMPOSER_IMAGE_VERSION}",
                "--environment-size=small", f"--service-account={service_account}",
                "--quiet",
            ]
        )
    else:
        log("WARN", f"Managed Airflow environment {environment} already exists. Reusing it.")

    environment_info = run(
        [
            "gcloud", "composer", "environments", "describe", environment,
            f"--project={project}", f"--location={REGION}",
            "--format=value(config.dagGcsPrefix,config.airflowUri)",
        ],
        capture=True,
    )
    details = (environment_info.stdout or "").split()
    if len(details) >= 2:
        log("OK", f"Airflow Web UI: {details[1]}")
        log("INFO", f"Upload DAGs to: {details[0]}")
    else:
        raise SetupError(
            f"Could not retrieve DAG bucket and Airflow URL for {environment}."
        )


def ensure_peering(project: str, network: str, range_name: str) -> None:
    peering = run(
        [
            "gcloud", "services", "vpc-peerings", "list",
            f"--network={network}", "--service=servicenetworking.googleapis.com",
            f"--project={project}",
        ],
        check=False,
        capture=True,
    )
    if peering.returncode == 0 and "servicenetworking.googleapis.com" in (peering.stdout or ""):
        log("OK", "VPC peering with servicenetworking.googleapis.com already active.")
        return

    log("INFO", "Establishing VPC peering with servicenetworking.googleapis.com...")
    iam_grant_attempted = False
    for attempt in range(1, 6):
        result = run(
            [
                "gcloud", "services", "vpc-peerings", "connect",
                "--service=servicenetworking.googleapis.com", f"--ranges={range_name}",
                f"--network={network}", f"--project={project}", "--quiet",
            ],
            check=False,
            capture=True,
        )
        if result.returncode == 0:
            if result.stdout:
                print(result.stdout, end="")
            break

        error_text = f"{result.stdout or ''}\n{result.stderr or ''}"
        print(error_text, file=sys.stderr, end="")
        if "servicenetworking.services.addPeering" in error_text or "Permission denied to add peering" in error_text:
            if not iam_grant_attempted:
                active_account = run(
                    ["gcloud", "config", "get-value", "account"],
                    check=False,
                    capture=True,
                ).stdout.strip()
                if not active_account or active_account == "(unset)":
                    raise SetupError("Could not identify the active account to grant peering permission.")
                log(
                    "WARN",
                    f"Account {active_account} lacks servicenetworking.services.addPeering. "
                    f"Attempting roles/servicenetworking.networksAdmin on {project}...",
                )
                grant_result = run(
                    [
                        "gcloud", "projects", "add-iam-policy-binding", project,
                        f"--member=user:{active_account}",
                        "--role=roles/servicenetworking.networksAdmin", "--quiet",
                    ],
                    check=False,
                    capture=True,
                )
                if grant_result.returncode:
                    raise SetupError(
                        "Could not grant roles/servicenetworking.networksAdmin. "
                        "The active account needs project IAM policy permissions or an "
                        "administrator must grant the role. "
                        f"{(grant_result.stderr or '').strip()}"
                    )
                iam_grant_attempted = True
                log("OK", f"Granted peering role to {active_account}; waiting 10s for propagation.")
            elif attempt == 5:
                raise SetupError(
                    "VPC peering is still denied after the IAM grant attempt. "
                    "Verify roles/servicenetworking.networksAdmin and retry."
                )
            else:
                log("WARN", f"IAM permission is still propagating (Attempt {attempt}/5).")
            time.sleep(10)
            continue

        if attempt < 5:
            log("WARN", f"VPC peering connect attempt {attempt} failed; retrying in 10s.")
            time.sleep(10)
        else:
            raise SetupError(f"Unable to establish VPC peering: {error_text.strip()}")
    else:
        raise SetupError("VPC peering connection did not complete.")

    for attempt in range(1, 21):
        status = run(
            [
                "gcloud", "services", "vpc-peerings", "list",
                f"--network={network}", "--service=servicenetworking.googleapis.com",
                f"--project={project}",
            ],
            check=False,
            capture=True,
        )
        if status.returncode == 0 and "servicenetworking.googleapis.com" in (status.stdout or ""):
            log("OK", "VPC peering with servicenetworking.googleapis.com is active.")
            time.sleep(10)
            return
        log("WARN", f"Private Services Access is provisioning (Attempt {attempt}/20); retrying in 15s.")
        time.sleep(15)
    raise SetupError("VPC peering failed to become active within 300 seconds.")


def provision_instance(project: str, network: str) -> None:
    existing = run(
        ["gcloud", "sql", "instances", "describe", CLOUDSQL_INSTANCE, f"--project={project}"],
        check=False,
        capture=True,
    )
    if existing.returncode == 0:
        log("WARN", f"Cloud SQL instance {CLOUDSQL_INSTANCE} already exists. Skipping creation.")
        return

    range_name = f"google-managed-services-{network}"
    address = run(
        [
            "gcloud", "compute", "addresses", "describe", range_name,
            "--global", f"--project={project}",
        ],
        check=False,
        capture=True,
    )
    if address.returncode:
        log("INFO", f"Allocating IP range {range_name} for private services peering...")
        allocated = run(
            [
                "gcloud", "compute", "addresses", "create", range_name, "--global",
                "--purpose=VPC_PEERING", "--prefix-length=16", f"--network={network}",
                f"--project={project}", "--quiet",
            ],
            check=False,
            capture=True,
        )
        if allocated.returncode:
            current = run(
                [
                    "gcloud", "compute", "addresses", "describe", range_name,
                    "--global", f"--project={project}",
                ],
                check=False,
                capture=True,
            )
            if current.returncode:
                raise SetupError(f"Could not allocate Private Services Access range: {allocated.stderr}")
        time.sleep(3)
    else:
        log("OK", f"IP range {range_name} already allocated.")

    ensure_peering(project, network, range_name)
    log("INFO", f"Creating Cloud SQL instance {CLOUDSQL_INSTANCE} (private IP)...")
    for attempt in range(1, 4):
        result = run(
            [
                "gcloud", "beta", "sql", "instances", "create", CLOUDSQL_INSTANCE,
                f"--project={project}", "--database-version=POSTGRES_15",
                f"--tier={CLOUDSQL_TIER}", f"--region={REGION}",
                "--database-flags=cloudsql.iam_authentication=on",
                "--data-api-access=ALLOW_DATA_API", "--storage-auto-increase",
                "--no-assign-ip", f"--network={network}", "--quiet",
            ],
            check=False,
        )
        if result.returncode == 0:
            log("OK", f"Cloud SQL instance {CLOUDSQL_INSTANCE} created successfully.")
            return
        current = run(
            ["gcloud", "sql", "instances", "describe", CLOUDSQL_INSTANCE, f"--project={project}"],
            check=False,
            capture=True,
        )
        if current.returncode == 0:
            log("OK", f"Cloud SQL instance {CLOUDSQL_INSTANCE} already exists or was created.")
            return
        if attempt < 3:
            log("WARN", f"Cloud SQL creation attempt {attempt} failed; retrying in 15s.")
            time.sleep(15)
    raise SetupError(f"Cloud SQL instance creation failed after 3 attempts: {result.stderr or ''}")


def make_init_sql(current_user: str) -> str:
    sql = SCHEMA_SQL
    if current_user:
        # Keep the role identifier quoted and escape embedded identifier quotes.
        identifier = current_user.replace('"', '""')
        sql += f'''
DO $$
BEGIN
  GRANT USAGE ON SCHEMA public TO "{identifier}";
  GRANT SELECT ON ALL TABLES IN SCHEMA public TO "{identifier}";
  GRANT cloudsqlsuperuser TO "{identifier}";
EXCEPTION WHEN undefined_object THEN
  RAISE NOTICE 'IAM user role not found, skipping grants';
END $$;
'''
    return sql


def import_sql(project: str, bucket: str, database: str, sql: str, label: str) -> None:
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", suffix=".sql", prefix="cymbal-pets-", delete=False
    ) as temp_file:
        temp_file.write(sql)
        local_path = Path(temp_file.name)
    remote_path = f"{bucket}/temp/{local_path.name}"
    try:
        run(["gcloud", "storage", "cp", str(local_path), remote_path, "--quiet"])
        log("INFO", label)
        run(
            [
                "gcloud", "sql", "import", "sql", CLOUDSQL_INSTANCE, remote_path,
                f"--project={project}", f"--database={database}", "--user=postgres", "--quiet",
            ]
        )
    finally:
        local_path.unlink(missing_ok=True)


def initialize_and_import(project: str, bucket: str, database: str, current_user: str) -> None:
    log("INFO", "Granting Cloud SQL service account access to the export bucket...")
    instance_info = run(
        [
            "gcloud", "sql", "instances", "describe", CLOUDSQL_INSTANCE,
            f"--project={project}", "--format=value(serviceAccountEmailAddress)",
        ],
        capture=True,
    )
    cloudsql_sa = (instance_info.stdout or "").strip()
    if cloudsql_sa:
        run(
            [
                "gcloud", "storage", "buckets", "add-iam-policy-binding", bucket,
                f"--member=serviceAccount:{cloudsql_sa}",
                "--role=roles/storage.objectViewer", "--quiet",
            ]
        )
        log("OK", f"Granted objectViewer on {bucket} to Cloud SQL service account.")

    log("INFO", "Waiting for GCS CSV exports to complete...")
    for attempt in range(1, 101):
        missing = [
            name for name in TABLE_COLUMNS
            if run(
                ["gcloud", "storage", "ls", f"{bucket}/export/{name}.csv"],
                check=False,
                capture=True,
            ).returncode
        ]
        if not missing:
            break
        if attempt == 100:
            raise SetupError(
                "Timed out waiting for GCS CSV exports: "
                + ", ".join(f"{name}.csv" for name in missing)
                + ". Did setup.py complete successfully?"
            )
        time.sleep(3)
    log("OK", "GCS CSV files detected. Proceeding with database loading.")

    import_sql(
        project, bucket, database, make_init_sql(current_user),
        "Executing schema DDL and user grant scripts...",
    )
    log("OK", "Cloud SQL tables and permissions initialized.")

    for table, columns in TABLE_COLUMNS.items():
        log("INFO", f"Importing {table} CSV data into Cloud SQL staging...")
        run(
            [
                "gcloud", "sql", "import", "csv", CLOUDSQL_INSTANCE,
                f"{bucket}/export/{table}.csv", f"--project={project}",
                f"--database={database}", f"--table=_import_{table}",
                f"--columns={columns}", "--quiet",
            ]
        )
        log("OK", f"{table} data loaded into staging.")

    import_sql(
        project, bucket, database, UPSERT_SQL,
        "Applying staged data to Cloud SQL tables...",
    )
    log("OK", "Cloud SQL tables were updated without dropping existing data.")


def ensure_connection(project: str, password: str) -> None:
    connection_name = f"{project}.US.{BQ_CONNECTION}"
    current = run(
        ["bq", "show", "--connection", "--format=json", connection_name],
        check=False,
        capture=True,
    )
    if current.returncode == 0:
        log("WARN", f"BigQuery connection {BQ_CONNECTION} already exists. Reusing it.")
        connection_json = current.stdout or ""
    else:
        instance = run(
            [
                "gcloud", "sql", "instances", "describe", CLOUDSQL_INSTANCE,
                f"--project={project}", "--format=value(connectionName)",
            ],
            capture=True,
        )
        connection_name_sql = (instance.stdout or "").strip()
        log("INFO", "Creating BigQuery federated connection to Cloud SQL...")
        result = run(
            [
                "bq", "mk", "--connection", f"--project_id={project}", "--location=US",
                "--label", "datacloud:vscode",
                "--connection_type=CLOUD_SQL",
                f"--properties={json.dumps({'instanceId': connection_name_sql, 'database': CLOUDSQL_DB, 'type': 'POSTGRES'}, separators=(',', ':'))}",
                f"--connection_credential={json.dumps({'username': 'postgres', 'password': password}, separators=(',', ':'))}",
                BQ_CONNECTION,
            ],
            check=False,
            capture=True,
        )
        if result.returncode:
            raise SetupError(f"Failed to create BigQuery connection: {(result.stderr or '').strip()}")
        connection_json = run(
            ["bq", "show", "--connection", "--format=json", connection_name],
            capture=True,
        ).stdout or ""

    try:
        service_account = json.loads(connection_json)["cloudSql"]["serviceAccountId"]
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        raise SetupError(f"Could not read Cloud SQL service account from BQ connection: {exc}") from exc
    grant_role(project, f"serviceAccount:{service_account}", "roles/cloudsql.client")


def verify_and_cleanup(project: str, bucket: str) -> None:
    log("INFO", "Verifying Cloud SQL data via BigQuery Connection...")
    sql = (
        f"SELECT * FROM EXTERNAL_QUERY('{project}.us.{BQ_CONNECTION}', "
        "'SELECT COUNT(*) FROM customers;')"
    )
    result = run(
        [
            "bq", "query", f"--project_id={project}", "--use_legacy_sql=false",
            "--format=csv", "--quiet", "--label", "datacloud:vscode", sql,
        ],
        check=False,
        capture=True,
    )
    customer_count = 0
    if result.returncode == 0:
        output_lines = (result.stdout or "").strip().splitlines()
        if output_lines:
            try:
                customer_count = int(output_lines[-1].strip())
            except ValueError:
                customer_count = 0
    if customer_count < 1000:
        raise SetupError(
            f"Cloud SQL verification failed (got {customer_count} customers). "
            "Not dropping BigQuery tables."
        )
    log("OK", f"Cloud SQL verified successfully: {customer_count} customers active.")

    for table in ("customers", "pet_profiles", "products"):
        resource = f"{project}:{TARGET_DATASET}.{table}"
        exists = run(
            ["bq", "show", f"--project_id={project}", resource],
            check=False,
            capture=True,
        )
        if exists.returncode == 0:
            log("INFO", f"Dropping operational BigQuery table {TARGET_DATASET}.{table}...")
            run(["bq", "rm", "--force", f"--project_id={project}", resource])
        else:
            log("WARN", f"BigQuery table {TARGET_DATASET}.{table} is already absent.")

    run(
        ["gcloud", "storage", "rm", "-r", f"{bucket}/temp/"],
        check=False,
        capture=True,
    )
    log("OK", "Cleaned temporary SQL files in GCS; retained CSV exports for reruns.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_id", nargs="?", help="Google Cloud project ID")
    parser.add_argument(
        "--airflow-only",
        action="store_true",
        help="Provision Cloud Composer without running the Cloud SQL setup.",
    )
    args = parser.parse_args()
    env = load_env_file()
    os.environ.update(env)
    project = resolve_project([args.project_id] if args.project_id else [], env)
    password = os.environ.get("CLOUDSQL_PASSWORD", "")
    if not args.airflow_only and not password:
        raise SetupError("No CLOUDSQL_PASSWORD provided in .env. Setup aborted.")

    current_user = run(
        ["gcloud", "config", "get-value", "account"],
        check=False,
        capture=True,
    ).stdout.strip()
    lab_account = os.environ.get("LAB_ACCOUNT") or current_user
    if args.airflow_only:
        if not lab_account or lab_account == "(unset)":
            raise SetupError("No active gcloud account found. Cannot provision Cloud Composer.")
        require_roles(project, lab_account, AIRFLOW_PROJECT_ROLES)
    else:
        require_project_roles(project, lab_account)
    bucket = f"gs://{project}-cymbal-pets-raw"
    log("INFO", f"Background setup started for project: {project}")

    lock_path = Path("/tmp") / f"cymbal-pets-{project}.lock"
    with lock_path.open("w", encoding="utf-8") as lock_file:
        try:
            fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise SetupError(f"Another setup_sql process is already running for {project}.") from exc

        if args.airflow_only:
            with log_elapsed_time("Cloud Composer provisioning"):
                provision_airflow(project, lab_account)
            log("OK", "Cloud Composer Setup Successfully Completed!")
            return 0

        log("INFO", "Starting Cloud SQL instance creation (takes ~10 minutes)...")
        network = os.environ.get("NETWORK", "default")
        network_check = run(
            ["gcloud", "compute", "networks", "describe", network, f"--project={project}"],
            check=False,
            capture=True,
        )
        if network_check.returncode:
            available = run(
                [
                    "gcloud", "compute", "networks", "list", f"--project={project}",
                    "--format=value(name)", "--limit=1",
                ],
                check=False,
                capture=True,
            )
            first_network = (available.stdout or "").strip()
            if first_network:
                network = first_network
                log("INFO", f"Default VPC not found. Using available network: {network}")
            else:
                log("INFO", "No VPC network found. Creating default auto-subnet network...")
                run(
                    [
                        "gcloud", "compute", "networks", "create", "default",
                        f"--project={project}", "--subnet-mode=auto", "--quiet",
                    ]
                )
                network = "default"

        log("INFO", f"Configuring Private Services Access on VPC '{network}'...")
        with log_elapsed_time("Cloud SQL instance provisioning"):
            provision_instance(project, network)

        log("INFO", "Configuring Postgres superuser password...")
        password_result = run(
            [
                "gcloud", "sql", "users", "set-password", "postgres",
                f"--instance={CLOUDSQL_INSTANCE}", f"--project={project}",
                f"--password={password}", "--quiet",
            ],
            check=False,
            capture=True,
        )
        if password_result.returncode:
            log("WARN", f"Could not set postgres password: {(password_result.stderr or '').strip()}")

        database_result = run(
            [
                "gcloud", "sql", "databases", "create", CLOUDSQL_DB,
                f"--instance={CLOUDSQL_INSTANCE}", f"--project={project}", "--quiet",
            ],
            check=False,
            capture=True,
        )
        if database_result.returncode:
            log("WARN", f"Database {CLOUDSQL_DB} may already exist: {(database_result.stderr or '').strip()}")
        log("OK", f"Database {CLOUDSQL_DB} ready.")

        if current_user and current_user != "(unset)":
            log("INFO", f"Creating IAM database user for {current_user}...")
            user_result = run(
                [
                    "gcloud", "sql", "users", "create", current_user,
                    f"--instance={CLOUDSQL_INSTANCE}", f"--project={project}",
                    "--type=CLOUD_IAM_USER", "--quiet",
                ],
                check=False,
                capture=True,
            )
            if user_result.returncode:
                log("INFO", f"IAM database user may already exist: {(user_result.stderr or '').strip()}")
            log("OK", "IAM database user ready.")
        else:
            log("WARN", "Current user email not found. IAM authentication may require manual setup.")

        initialize_and_import(project, bucket, CLOUDSQL_DB, current_user)
        ensure_connection(project, password)
        log("INFO", "Waiting 5s for federated query permissions to propagate...")
        time.sleep(5)
        verify_and_cleanup(project, bucket)

        log("INFO", "Starting Cloud Composer provisioning as the final setup step...")
        with log_elapsed_time("Cloud Composer provisioning"):
            provision_airflow(project, lab_account)

    log("INFO", "====================================================")
    log("OK", "Cloud SQL and Cloud Composer Setup Successfully Completed!")
    log("INFO", "====================================================")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (SetupError, OSError, subprocess.SubprocessError) as exc:
        log("ERROR", str(exc))
        raise SystemExit(1) from exc
