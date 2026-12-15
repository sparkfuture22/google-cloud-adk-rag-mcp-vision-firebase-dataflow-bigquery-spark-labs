#!/usr/bin/env python3
"""Provision BigQuery/GCS data and start the Cloud SQL/Cloud Composer setup worker.

This script uses the installed gcloud and bq CLIs and requires no Python
dependencies. Run it with: python3 setup.py [--vscode]
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import shlex
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
ENV_FILE = SCRIPT_DIR.parent / ".env"
SOURCE_BUCKET = "gs://sample-data-and-media/cymbal-pets/parquet"
TARGET_DATASET = "cymbal_pets"
REGION = "us-central1"
CLOUDSQL_INSTANCE = "cymbal-pets-ops"
CLOUDSQL_DB = "cymbal_pets_ops"
LOG_FILE = Path("/tmp/cloudsql_setup.log")
TOOLBOX_VERSION = os.environ.get("TOOLBOX_VERSION", "@toolbox-sdk/server@>=1.1.0")

APIS = (
    "iam.googleapis.com",
    "bigquery.googleapis.com",
    "sqladmin.googleapis.com",
    "storage.googleapis.com",
    "dataplex.googleapis.com",
    "bigqueryconnection.googleapis.com",
    "cloudresourcemanager.googleapis.com",
    "servicenetworking.googleapis.com",
    "compute.googleapis.com",
    "biglake.googleapis.com",
    "notebooks.googleapis.com",
    "datacatalog.googleapis.com",
    "dataproc.googleapis.com",
    "dataform.googleapis.com",
    "discoveryengine.googleapis.com",
    "metastore.googleapis.com",
    "serviceusage.googleapis.com",
    "secretmanager.googleapis.com",
    "aiplatform.googleapis.com",
    "composer.googleapis.com",
    "geminidataanalytics.googleapis.com",
    "dataflow.googleapis.com",
    "pubsub.googleapis.com",
)

TABLES = {
    "customers": "Cymbal Pets customers table",
    "orders": "Cymbal Pets orders table",
    "order_items": "Cymbal Pets order items table",
    "products": "Cymbal Pets products table",
    "pet_profiles": "Cymbal Pets pet profiles table",
}


def log(level: str, message: str) -> None:
    print(f"[{level}] {message}", flush=True)


def step(number: int, title: str) -> None:
    print(f"\n{'=' * 62}\n  Step {number}: {title}\n{'=' * 62}", flush=True)


def run(
    command: list[str],
    *,
    check: bool = True,
    capture: bool = False,
    cwd: Path | None = None,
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
            cwd=cwd,
            env=process_env,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(f"Required command not found: {command[0]}") from exc
    if check and result.returncode:
        details = result.stderr.strip() if result.stderr else ""
        raise RuntimeError(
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


def save_env(project_id: str, password: str) -> None:
    ENV_FILE.parent.mkdir(parents=True, exist_ok=True)
    content = (
        f"PROJECT_ID={project_id}\n"
        f"REGION={REGION}\n"
        f"CLOUDSQL_PASSWORD={password}\n"
    )
    ENV_FILE.write_text(content, encoding="utf-8")
    ENV_FILE.chmod(0o600)


def resolve_project(env: dict[str, str]) -> str:
    project_id = env.get("PROJECT_ID") or os.environ.get("PROJECT_ID", "")
    if not project_id:
        result = run(["gcloud", "config", "get-value", "project"], check=False, capture=True)
        project_id = (result.stdout or "").strip()
    if not project_id or project_id == "(unset)":
        project_id = input("Enter your Google Cloud Project ID: ").strip()
    if not project_id:
        raise RuntimeError("Google Cloud Project ID cannot be empty.")
    return project_id


def cloudsql_ready(project_id: str) -> bool:
    instance = run(
        ["gcloud", "sql", "instances", "describe", CLOUDSQL_INSTANCE, f"--project={project_id}"],
        check=False,
        capture=True,
    )
    if instance.returncode:
        return False
    database = run(
        [
            "gcloud",
            "sql",
            "databases",
            "describe",
            CLOUDSQL_DB,
            f"--instance={CLOUDSQL_INSTANCE}",
            f"--project={project_id}",
        ],
        check=False,
        capture=True,
    )
    return database.returncode == 0


def query(project_id: str, sql: str, *, quiet: bool = True, **options: str) -> None:
    command = ["bq", "query", f"--project_id={project_id}", "--use_legacy_sql=false"]
    if quiet:
        command.append("--quiet")
    command.extend(["--label", "datacloud:vscode"])
    for key, value in options.items():
        command.append(f"--{key}" if value == "" else f"--{key}={value}")
    command.append(sql)
    run(command)


def augment_data(project_id: str) -> None:
    dataset = f"`{project_id}.{TARGET_DATASET}`"
    log("INFO", "Adding columns and descriptions...")
    query(
        project_id,
        f"""ALTER TABLE {dataset}.customers
           ADD COLUMN IF NOT EXISTS customer_type STRING,
           ADD COLUMN IF NOT EXISTS signup_date DATE""",
    )
    query(
        project_id,
        f"ALTER TABLE {dataset}.orders ADD COLUMN IF NOT EXISTS promo_code STRING",
    )
    query(
        project_id,
        f"ALTER TABLE {dataset}.products ADD COLUMN IF NOT EXISTS cost FLOAT64",
    )
    query(
        project_id,
        f"""ALTER TABLE {dataset}.order_items
           ALTER COLUMN price SET OPTIONS(description='The total price for this line item (unit_price * quantity), with any applicable discounts already applied'),
           ALTER COLUMN quantity SET OPTIONS(description='The number of units purchased for this line item')""",
    )

    log("INFO", "Backfilling customer data...")
    query(
        project_id,
        f"""UPDATE {dataset}.customers
           SET customer_type = 'Individual',
               signup_date = DATE_SUB('2025-01-01', INTERVAL CAST(FLOOR(RAND() * 730) AS INT64) DAY)
           WHERE customer_type IS NULL""",
    )
    query(
        project_id,
        f"""UPDATE {dataset}.products
           SET cost = ROUND(price * (0.55 + RAND() * 0.15), 2)
           WHERE cost IS NULL""",
    )
    query(
        project_id,
        f"""UPDATE {dataset}.pet_profiles
           SET dietary_needs = CASE
             WHEN pet_type = 'Dog' AND MOD(pet_id, 5) = 0 THEN 'grain-free'
             WHEN pet_type = 'Dog' AND MOD(pet_id, 5) = 1 THEN 'high-protein'
             WHEN pet_type = 'Dog' AND MOD(pet_id, 5) = 2 THEN 'weight-management'
             WHEN pet_type = 'Dog' AND MOD(pet_id, 5) = 3 THEN 'sensitive-stomach'
             WHEN pet_type = 'Dog' AND MOD(pet_id, 5) = 4 THEN 'puppy-formula'
             WHEN pet_type = 'Cat' AND MOD(pet_id, 5) = 0 THEN 'indoor-formula'
             WHEN pet_type = 'Cat' AND MOD(pet_id, 5) = 1 THEN 'hairball-control'
             WHEN pet_type = 'Cat' AND MOD(pet_id, 5) = 2 THEN 'grain-free'
             WHEN pet_type = 'Cat' AND MOD(pet_id, 5) = 3 THEN 'senior-formula'
             WHEN pet_type = 'Cat' AND MOD(pet_id, 5) = 4 THEN 'urinary-health'
             WHEN pet_type = 'Fish' AND MOD(pet_id, 3) = 0 THEN 'tropical-flakes'
             WHEN pet_type = 'Fish' AND MOD(pet_id, 3) = 1 THEN 'bottom-feeder-pellets'
             WHEN pet_type = 'Fish' AND MOD(pet_id, 3) = 2 THEN 'color-enhancing'
             WHEN pet_type = 'Bird' AND MOD(pet_id, 3) = 0 THEN 'seed-mix'
             WHEN pet_type = 'Bird' AND MOD(pet_id, 3) = 1 THEN 'pellet-diet'
             WHEN pet_type = 'Bird' AND MOD(pet_id, 3) = 2 THEN 'fruit-supplement'
             WHEN pet_type = 'Reptile' AND MOD(pet_id, 3) = 0 THEN 'calcium-enriched'
             WHEN pet_type = 'Reptile' AND MOD(pet_id, 3) = 1 THEN 'insect-based'
             WHEN pet_type = 'Reptile' AND MOD(pet_id, 3) = 2 THEN 'vitamin-supplement'
             ELSE 'standard'
           END
           WHERE TRUE""",
    )
    ensure_b2b_data(project_id)
    query(
        project_id,
        f"""SELECT order_type, COUNT(DISTINCT o.order_id) AS order_count,
                   ROUND(SUM(oi.price) / COUNT(DISTINCT o.order_id), 2) AS aov
           FROM {dataset}.orders o
           JOIN {dataset}.order_items oi ON o.order_id = oi.order_id
           WHERE o.order_date >= '2025-01-01' AND o.order_date < '2025-02-01'
           GROUP BY order_type ORDER BY order_type""",
    )


def ensure_b2b_data(project_id: str) -> None:
    dataset = f"`{project_id}.{TARGET_DATASET}`"
    query(
        project_id,
        f"""MERGE {dataset}.customers target
        USING (
          SELECT 100000 + num AS customer_id,
            CASE MOD(num, 10)
              WHEN 0 THEN 'James' WHEN 1 THEN 'Maria' WHEN 2 THEN 'Robert'
              WHEN 3 THEN 'Linda' WHEN 4 THEN 'David' WHEN 5 THEN 'Sarah'
              WHEN 6 THEN 'Michael' WHEN 7 THEN 'Jennifer' WHEN 8 THEN 'William'
              WHEN 9 THEN 'Patricia' END AS first_name,
            CASE MOD(num, 12)
              WHEN 0 THEN 'Pet Supply Co' WHEN 1 THEN 'Animal Care LLC'
              WHEN 2 THEN 'Happy Paws Inc' WHEN 3 THEN 'Furry Friends Wholesale'
              WHEN 4 THEN 'PetMart Distribution' WHEN 5 THEN 'Critter Commerce'
              WHEN 6 THEN 'Tail Waggers Supply' WHEN 7 THEN 'Paw Palace Wholesale'
              WHEN 8 THEN 'Pet Paradise Group' WHEN 9 THEN 'Bark & Meow Trading'
              WHEN 10 THEN 'Four Legs Wholesale' WHEN 11 THEN 'Companion Care Dist'
            END AS last_name,
            CONCAT('contact', CAST(num AS STRING), '@petsupply.biz') AS email,
            IF(MOD(num, 2) = 0, 'm', 'f') AS gender,
            CASE MOD(num, 8)
              WHEN 0 THEN 'Houston' WHEN 1 THEN 'Phoenix' WHEN 2 THEN 'San Antonio'
              WHEN 3 THEN 'Dallas' WHEN 4 THEN 'Denver' WHEN 5 THEN 'Portland'
              WHEN 6 THEN 'Charlotte' WHEN 7 THEN 'Nashville' END AS address_city,
            CASE MOD(num, 8)
              WHEN 0 THEN 'Texas' WHEN 1 THEN 'Arizona' WHEN 2 THEN 'Texas'
              WHEN 3 THEN 'Texas' WHEN 4 THEN 'Colorado' WHEN 5 THEN 'Oregon'
              WHEN 6 THEN 'North Carolina' WHEN 7 THEN 'Tennessee' END AS address_state,
            FALSE AS loyalty_member, 'Business' AS customer_type,
            DATE_ADD('2025-01-01', INTERVAL CAST(FLOOR(RAND() * 28) AS INT64) DAY) AS signup_date
          FROM UNNEST(GENERATE_ARRAY(1, 100)) AS num
        ) source ON target.customer_id = source.customer_id
        WHEN NOT MATCHED THEN INSERT (
          customer_id, first_name, last_name, email, gender, address_city, address_state,
          loyalty_member, customer_type, signup_date
        ) VALUES (
          source.customer_id, source.first_name, source.last_name, source.email, source.gender,
          source.address_city, source.address_state, source.loyalty_member,
          source.customer_type, source.signup_date
        )""",
    )
    query(
        project_id,
        f"""MERGE {dataset}.orders target
        USING (
          SELECT 2000000 + num AS order_id,
            100000 + CAST(FLOOR(RAND() * 100) + 1 AS INT64) AS customer_id,
            DATE_ADD('2025-01-01', INTERVAL CAST(FLOOR(RAND() * 31) AS INT64) DAY) AS order_date,
            'B2B-Wholesale' AS order_type,
            IF(RAND() < 0.7, 'Invoice', 'Credit Card') AS payment_method,
            CAST(NULL AS STRING) AS shipping_address_city,
            CAST(NULL AS INT64) AS store_id,
            IF(RAND() < 0.92, 'BIGORDER25', NULL) AS promo_code
          FROM UNNEST(GENERATE_ARRAY(1, 25000)) AS num
        ) source ON target.order_id = source.order_id
        WHEN NOT MATCHED THEN INSERT (
          order_id, customer_id, order_date, order_type, payment_method,
          shipping_address_city, store_id, promo_code
        ) VALUES (
          source.order_id, source.customer_id, source.order_date, source.order_type,
          source.payment_method, source.shipping_address_city, source.store_id, source.promo_code
        )""",
    )
    query(
        project_id,
        f"""MERGE {dataset}.order_items target
        USING (
          WITH seed_orders AS (
            SELECT 2000000 + num AS order_id
            FROM UNNEST(GENERATE_ARRAY(1, 25000)) AS num
          ),
          eligible_products AS (
            SELECT product_id, ROUND(price * 0.75, 2) AS discounted_price,
              ROW_NUMBER() OVER (ORDER BY product_id) AS prod_row
            FROM {dataset}.products
            WHERE category IN ('Food', 'Health & Wellness')
          ),
          expanded AS (
            SELECT o.order_id, item_num,
              1 + MOD(ABS(FARM_FINGERPRINT(CONCAT(CAST(o.order_id AS STRING),
                CAST(item_num AS STRING)))), (SELECT COUNT(*) FROM eligible_products)) AS prod_idx,
              CAST(1 + MOD(ABS(FARM_FINGERPRINT(CONCAT(CAST(o.order_id AS STRING),
                CAST(item_num AS STRING)))), 4) AS INT64) AS quantity
            FROM seed_orders o
            CROSS JOIN UNNEST(GENERATE_ARRAY(1, 2)) AS item_num
          )
          SELECT 5000000 + ((e.order_id - 2000000) * 2) + (e.item_num - 1) AS order_item_id,
            e.order_id, p.product_id, e.quantity, p.discounted_price * e.quantity AS price
          FROM expanded e JOIN eligible_products p ON p.prod_row = e.prod_idx
        ) source ON target.order_item_id = source.order_item_id
        WHEN NOT MATCHED THEN INSERT (order_item_id, order_id, product_id, quantity, price)
        VALUES (source.order_item_id, source.order_id, source.product_id, source.quantity, source.price)""",
    )


def export_tables(project_id: str, bucket: str) -> None:
    columns = {
        "customers": "customer_id,first_name,last_name,email,gender,address_city,address_state,loyalty_member,customer_type,signup_date",
        "pet_profiles": "pet_id,customer_id,pet_name,pet_type,age,weight,activity_level,dietary_needs",
        "products": "product_id,product_name,category,subcategory,brand,price,description,inventory_level,supplier_id,average_rating,cost",
    }
    for table, field_list in columns.items():
        log("INFO", f"Exporting {table} from BigQuery to GCS...")
        query(
            project_id,
            f"SELECT {field_list} FROM `{project_id}.{TARGET_DATASET}.{table}`",
            destination_table=f"{project_id}:{TARGET_DATASET}._export_{table}",
            replace="",
        )
        run(
            ["gcloud", "storage", "rm", f"{bucket}/export/{table}.csv", "--quiet"],
            check=False,
            capture=True,
        )
        run(
            [
                "bq",
                "extract",
                f"--project_id={project_id}",
                "--label", "datacloud:vscode",
                "--destination_format=CSV",
                "--print_header=false",
                f"{project_id}:{TARGET_DATASET}._export_{table}",
                f"{bucket}/export/{table}.csv",
            ]
        )
        run(
            ["bq", "rm", "-f", f"--project_id={project_id}",
             f"{project_id}:{TARGET_DATASET}._export_{table}"],
            check=False,
        )
        log("OK", f"{table} exported to GCS.")


def print_vscode_config(project_id: str, password: str) -> None:
    config = {
        "servers": {
            "datacloud_bigquery_toolbox": {
                "command": "npx",
                "args": [
                    "-y", TOOLBOX_VERSION, "--prebuilt", "bigquery", "--stdio",
                    "--user-agent-metadata", "datacloud.visual studio code",
                ],
                "env": {"BIGQUERY_LOCATION": "us-central1", "BIGQUERY_PROJECT": project_id},
            },
            "datacloud_cloud-sql-postgresql-admin_toolbox": {
                "command": "npx",
                "args": [
                    "-y", TOOLBOX_VERSION, "--prebuilt", "cloud-sql-postgres-admin",
                    "--stdio", "--user-agent-metadata", "datacloud.visual studio code",
                ],
                "env": {},
            },
            "datacloud_cloud-sql-postgresql_toolbox": {
                "command": "npx",
                "args": [
                    "-y", TOOLBOX_VERSION, "--prebuilt", "cloud-sql-postgres",
                    "--stdio", "--user-agent-metadata", "datacloud.visual studio code",
                ],
                "env": {
                    "CLOUD_SQL_POSTGRES_DATABASE": os.environ.get("CLOUDSQL_DB", CLOUDSQL_DB),
                    "CLOUD_SQL_POSTGRES_INSTANCE": os.environ.get("CLOUDSQL_INSTANCE", CLOUDSQL_INSTANCE),
                    "CLOUD_SQL_POSTGRES_IP_TYPE": "PRIVATE",
                    "CLOUD_SQL_POSTGRES_PASSWORD": password,
                    "CLOUD_SQL_POSTGRES_PROJECT": project_id,
                    "CLOUD_SQL_POSTGRES_REGION": os.environ.get("REGION", REGION),
                    "CLOUD_SQL_POSTGRES_USER": "postgres",
                },
            },
        }
    }
    print("\nVS Code Data Agent Kit configuration (copy into mcp.json):")
    print(json.dumps(config, indent=2))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--vscode",
        action="store_true",
        help="print the VS Code Data Agent Kit MCP configuration",
    )
    parser.add_argument(
        "--ide",
        choices=("vscode",),
        help="print IDE-specific setup output",
    )
    args = parser.parse_args()
    show_vscode = args.vscode or args.ide == "vscode"
    env = load_env_file()
    os.environ.update(env)
    project_id = resolve_project(env)
    password = os.environ.get("CLOUDSQL_PASSWORD") or secrets.token_hex(8)
    if not os.environ.get("CLOUDSQL_PASSWORD"):
        log("OK", "Auto-generated Cloud SQL password.")
    save_env(project_id, password)
    run(["gcloud", "config", "set", "project", project_id])
    bucket = f"gs://{project_id}-cymbal-pets-raw"

    print("\nDAK Codelab: The Cymbal Pets Investigation\nSetting up environment...")
    log("INFO", f"Project: {project_id}")
    log("INFO", f"Region: {REGION}")
    log("INFO", f"Source data: {SOURCE_BUCKET}")
    log("INFO", f"GCS bucket: {bucket}")

    step(1, "Enabling required APIs")
    for api in APIS:
        log("INFO", f"Enabling {api}...")
        result = run(
            ["gcloud", "services", "enable", api, f"--project={project_id}", "--quiet"],
            check=False,
            capture=True,
        )
        if result.returncode:
            log("WARN", f"Could not enable {api}: {(result.stderr or '').strip()}")
    log("OK", "API enablement attempted.")

    step(2, "Creating GCS bucket")
    bucket_check = run(["gcloud", "storage", "ls", bucket], check=False, capture=True)
    if bucket_check.returncode == 0:
        log("WARN", f"Bucket {bucket} already exists. Reusing it.")
    else:
        run(
            ["gcloud", "storage", "buckets", "create", bucket,
             f"--project={project_id}", f"--location={REGION}", "--quiet"]
        )
        log("OK", f"Created bucket {bucket}")

    step(3, "Creating BigQuery dataset and loading base tables")
    dataset = f"{project_id}:{TARGET_DATASET}"
    dataset_check = run(["bq", "show", "--project_id", project_id, dataset],
                        check=False, capture=True)
    if dataset_check.returncode:
        run(
            ["bq", f"--project_id={project_id}", "mk", "--dataset",
             "--label", "datacloud:vscode",
             "--location=US", "--description=Cymbal Pets analytics dataset for DAK Codelab",
             dataset]
        )
    else:
        log("WARN", f"Dataset {TARGET_DATASET} already exists. Reusing it.")
    for table, description in TABLES.items():
        log("INFO", f"Loading {table} from PARQUET...")
        query(
            project_id,
            f"""LOAD DATA OVERWRITE `{project_id}.{TARGET_DATASET}.{table}`
            OPTIONS(description='{description}')
            FROM FILES (uris = ['{SOURCE_BUCKET}/{table}/*.parquet'], format = 'parquet')""",
        )
        log("OK", f"{table} loaded.")
    log("OK", "All base tables loaded.")

    step(4, "Starting Cloud SQL and Cloud Composer provisioning")
    worker_args = [sys.executable, str(SCRIPT_DIR / "setup_sql.py"), project_id]
    if cloudsql_ready(project_id):
        log("WARN", f"Cloud SQL instance {CLOUDSQL_INSTANCE} and database {CLOUDSQL_DB} already exist.")
        worker_args.append("--airflow-only")
    try:
        log_handle = LOG_FILE.open("a", encoding="utf-8")
        process = subprocess.Popen(
            worker_args,
            cwd=SCRIPT_DIR,
            stdout=log_handle,
            stderr=subprocess.STDOUT,
            start_new_session=True,
            text=True,
        )
        log_handle.close()
    except OSError as exc:
        raise RuntimeError(f"Could not start setup_sql.py: {exc}") from exc
    log(
        "INFO",
        f"Cloud SQL and Cloud Composer setup started (PID: {process.pid}). "
        f"Logs: {LOG_FILE}",
    )

    step(5, "Augmenting data with B2B mystery narrative")
    augment_data(project_id)
    export_tables(project_id, bucket)

    step(6, "Uploading promotional data")
    promo_file = SCRIPT_DIR.parent / "data" / "promo_events.json"
    run(["gcloud", "storage", "cp", str(promo_file), f"{bucket}/promo_events.json"])
    log("OK", f"Promotional data uploaded to {bucket}/promo_events.json")

    print("\nBase setup complete.")
    print(f"BigQuery dataset: {project_id}.{TARGET_DATASET}")
    print(f"GCS bucket: {bucket}")
    print(f"Monitor Cloud SQL and Cloud Composer setup: tail -f {LOG_FILE}")
    print(f"Cleanup when done: ./teardown.sh {project_id}")
    if show_vscode:
        print_vscode_config(project_id, password)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
        log("ERROR", str(exc))
        raise SystemExit(1) from exc
