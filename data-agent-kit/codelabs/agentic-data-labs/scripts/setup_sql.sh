#!/usr/bin/env bash
# Background Cloud SQL deployer for the DAK Cymbal Pets codelab.
# Launched by setup.sh to provision and configure Cloud SQL in the background.

set -euo pipefail

# --- Configuration (Must match setup.sh) ---
TARGET_DATASET="cymbal_pets"
REGION="us-central1"
CLOUDSQL_INSTANCE="cymbal-pets-ops"
CLOUDSQL_TIER="db-f1-micro"
CLOUDSQL_DB="cymbal_pets_ops"
BQ_CONNECTION="cymbal-pets-cloudsql"

# --- Colors for Logging ---
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log_info()  { echo -e "$(date '+%Y-%m-%d %H:%M:%S') ${BLUE}[INFO]${NC}  $1"; }
log_ok()    { echo -e "$(date '+%Y-%m-%d %H:%M:%S') ${GREEN}[OK]${NC}    $1"; }
log_warn()  { echo -e "$(date '+%Y-%m-%d %H:%M:%S') ${YELLOW}[WARN]${NC}  $1"; }
log_error() { echo -e "$(date '+%Y-%m-%d %H:%M:%S') ${RED}[ERROR]${NC} $1"; }

# --- Helpers ---
grant_iam_role_with_retry() {
  local project=$1
  local member=$2
  local role=$3
  local max_attempts=4
  local attempt=1
  local delay=5

  log_info "Granting $role to $member..."
  while [ $attempt -le $max_attempts ]; do
    if gcloud projects add-iam-policy-binding "$project" --format=none \
      --member="$member" --role="$role" --quiet &>/dev/null; then
        log_ok "Successfully granted $role."
        return 0
    else
        if [ $attempt -lt $max_attempts ]; then
          log_warn "IAM propagation delay encountered. Retrying in ${delay}s (Attempt $attempt/$max_attempts)..."
          sleep $delay
          ((attempt++))
        else
          log_error "Failed to grant $role after $max_attempts attempts."
          return 1
        fi
    fi
  done
}

wait_for_vpc_peering() {
  local network=$1
  local project=$2
  local max_attempts=20
  local attempt=1
  local delay=15

  while [ $attempt -le $max_attempts ]; do
    if gcloud services vpc-peerings list --network="$network" --service=servicenetworking.googleapis.com --project="$project" 2>/dev/null | grep -q "servicenetworking.googleapis.com"; then
      log_ok "VPC peering with servicenetworking.googleapis.com is active."
      return 0
    fi

    log_warn "Private Services Access peering is still provisioning. Retrying in ${delay}s (Attempt $attempt/$max_attempts)..."
    sleep "$delay"
    ((attempt++))
  done

  log_error "VPC peering failed to establish within $((max_attempts * delay)) seconds."
  return 1
}

# --- Config & Environment ---
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_FILE="$SCRIPT_DIR/../.env"

# Load environment from .env if it exists
if [ -f "$ENV_FILE" ]; then
    set -a
    source "$ENV_FILE"
    set +a
fi

# Determine Project ID (env/gcloud config/arguments)
PROJECT_ID="${1:-${PROJECT_ID:-$(gcloud config get-value project 2>/dev/null)}}"
if [[ -z "$PROJECT_ID" ]]; then
  log_error "No project ID provided. Background setup aborted."
  exit 1
fi

if [[ -z "${CLOUDSQL_PASSWORD:-}" ]]; then
  log_error "No CLOUDSQL_PASSWORD provided in .env. Background setup aborted."
  exit 1
fi

LAB_ACCOUNT="${LAB_ACCOUNT:-$(gcloud config get-value account 2>/dev/null || true)}"
if [[ -z "$LAB_ACCOUNT" ]]; then
  log_error "No active gcloud account found. Cannot grant project roles."
  exit 1
fi

log_info "Ensuring requested project roles are granted to ${LAB_ACCOUNT}..."
for role in roles/cloudsql.admin roles/bigquery.admin roles/editor; do
  if ! gcloud projects add-iam-policy-binding "$PROJECT_ID" \
    --member="user:${LAB_ACCOUNT}" \
    --role="$role" \
    --format=none \
    --quiet; then
    log_error "Could not grant ${role} to ${LAB_ACCOUNT}. The active account must be allowed to modify this project's IAM policy."
    exit 1
  fi
  log_ok "Ensured ${role} for ${LAB_ACCOUNT}."
done

GCS_BUCKET="gs://${PROJECT_ID}-cymbal-pets-raw"

log_info "Background setup started for project: ${PROJECT_ID}"

# =============================================================================
# PHASE 1: Provision Cloud SQL Postgres (with pre-configured parameters)
# =============================================================================
log_info "Starting Cloud SQL instance creation (takes ~10 minutes)..."

# Check if instance already exists
if gcloud sql instances describe "$CLOUDSQL_INSTANCE" --project="$PROJECT_ID" &>/dev/null; then
  log_warn "Cloud SQL instance ${CLOUDSQL_INSTANCE} already exists. Skipping creation."
else
  # Ensure VPC Network and Private Services Access (PSA) are configured for Private IP
  NETWORK="${NETWORK:-default}"
  if ! gcloud compute networks describe "$NETWORK" --project="$PROJECT_ID" &>/dev/null; then
    FIRST_NET=$(gcloud compute networks list --project="$PROJECT_ID" --format="value(name)" --limit=1 2>/dev/null || true)
    if [[ -n "$FIRST_NET" ]]; then
      log_info "Default VPC not found. Using available VPC network: ${FIRST_NET}"
      NETWORK="$FIRST_NET"
    else
      log_info "No VPC network found. Creating 'default' auto-subnet network..."
      gcloud compute networks create default --project="$PROJECT_ID" --subnet-mode=auto --quiet 2>/dev/null || true
      NETWORK="default"
    fi
  fi

  log_info "Configuring Private Services Access on VPC '${NETWORK}'..."
  PEERING_RANGE_NAME="google-managed-services-${NETWORK}"
  if ! gcloud compute addresses describe "$PEERING_RANGE_NAME" --global --project="$PROJECT_ID" &>/dev/null; then
    log_info "Allocating IP range ${PEERING_RANGE_NAME} for private services peering..."
    gcloud compute addresses create "$PEERING_RANGE_NAME" \
      --global \
      --purpose=VPC_PEERING \
      --prefix-length=16 \
      --network="$NETWORK" \
      --project="$PROJECT_ID" \
      --quiet 2>/dev/null || true
    sleep 3
  else
    log_ok "IP range ${PEERING_RANGE_NAME} already allocated."
  fi

  if ! gcloud services vpc-peerings list --network="$NETWORK" --service=servicenetworking.googleapis.com --project="$PROJECT_ID" 2>/dev/null | grep -q "servicenetworking.googleapis.com"; then
    log_info "Establishing VPC peering with servicenetworking.googleapis.com..."
    IAM_GRANT_ATTEMPTED=false
    for attempt in 1 2 3 4 5; do
      if connect_output=$(gcloud services vpc-peerings connect \
        --service=servicenetworking.googleapis.com \
        --ranges="$PEERING_RANGE_NAME" \
        --network="$NETWORK" \
        --project="$PROJECT_ID" \
        --quiet 2>&1); then
        printf '%s\n' "$connect_output"
        break
      fi
      printf '%s\n' "$connect_output" >&2
      if grep -Eq 'servicenetworking\.services\.addPeering|Permission denied to add peering' <<<"$connect_output"; then
        if [ "$IAM_GRANT_ATTEMPTED" = false ]; then
          ACTIVE_ACCOUNT=$(gcloud config get-value account 2>/dev/null || true)
          if [[ -z "$ACTIVE_ACCOUNT" ]]; then
            log_error "The active account is missing servicenetworking.services.addPeering, and gcloud could not determine which account to grant access to."
            exit 1
          fi

          log_warn "The active account ${ACTIVE_ACCOUNT} lacks servicenetworking.services.addPeering. Attempting to grant roles/servicenetworking.networksAdmin on project ${PROJECT_ID}..."
          if ! gcloud projects add-iam-policy-binding "$PROJECT_ID" \
            --member="user:${ACTIVE_ACCOUNT}" \
            --role="roles/servicenetworking.networksAdmin" \
            --quiet; then
            log_error "Could not grant roles/servicenetworking.networksAdmin. The active account needs permission to modify this project's IAM policy; ask a project administrator to grant the role."
            exit 1
          fi

          IAM_GRANT_ATTEMPTED=true
          log_ok "Granted roles/servicenetworking.networksAdmin to ${ACTIVE_ACCOUNT}; waiting for IAM changes to propagate."
        else
          log_warn "Permission is still propagating. Retrying in 10s (Attempt $attempt/5)..."
        fi
        if [ "$attempt" -eq 5 ]; then
          log_error "VPC peering is still denied after the IAM grant attempt. Verify the account has roles/servicenetworking.networksAdmin and rerun setup_sql.sh."
          exit 1
        fi
        sleep 10
        continue
      fi
      if [ "$attempt" -lt 5 ]; then
        log_warn "VPC peering connect attempt $attempt failed; retrying in 10s..."
        sleep 10
      else
        log_error "Unable to establish VPC peering. Check the Google Cloud error above and confirm the active account has servicenetworking.services.addPeering permission (for example, roles/servicenetworking.networksAdmin)."
        exit 1
      fi
    done

    if ! wait_for_vpc_peering "$NETWORK" "$PROJECT_ID"; then
      exit 1
    fi
    sleep 10
  else
    log_ok "VPC peering with servicenetworking.googleapis.com already active."
  fi

  log_info "Creating Cloud SQL instance ${CLOUDSQL_INSTANCE} (private IP)..."
  SQL_CREATED=false
  for attempt in {1..3}; do
    if gcloud beta sql instances create "$CLOUDSQL_INSTANCE" \
      --project="$PROJECT_ID" \
      --database-version=POSTGRES_15 \
      --tier="$CLOUDSQL_TIER" \
      --region="$REGION" \
      --database-flags=cloudsql.iam_authentication=on \
      --data-api-access=ALLOW_DATA_API \
      --storage-auto-increase \
      --no-assign-ip \
      --network="$NETWORK" \
      --quiet; then
      SQL_CREATED=true
      log_ok "Cloud SQL instance ${CLOUDSQL_INSTANCE} created successfully."
      break
    else
      if gcloud sql instances describe "$CLOUDSQL_INSTANCE" --project="$PROJECT_ID" &>/dev/null; then
        SQL_CREATED=true
        log_ok "Cloud SQL instance ${CLOUDSQL_INSTANCE} already exists or was created successfully."
        break
      fi
      if [ $attempt -lt 3 ]; then
        log_warn "Cloud SQL creation attempt $attempt failed. Retrying in 15s..."
        sleep 15
      fi
    fi
  done

  if [ "$SQL_CREATED" = false ]; then
    log_error "Cloud SQL instance creation failed after 3 attempts!"
    exit 1
  fi
fi

# =============================================================================
# PHASE 2: Configure Users and Database
# =============================================================================
log_info "Configuring Postgres superuser password..."
gcloud sql users set-password postgres \
  --instance="$CLOUDSQL_INSTANCE" \
  --project="$PROJECT_ID" \
  --password="$CLOUDSQL_PASSWORD" \
  --quiet > /dev/null 2>&1 || true

log_info "Creating database ${CLOUDSQL_DB}..."
gcloud sql databases create "$CLOUDSQL_DB" \
  --instance="$CLOUDSQL_INSTANCE" \
  --project="$PROJECT_ID" \
  --quiet > /dev/null 2>&1 \
  || log_warn "Database ${CLOUDSQL_DB} may already exist."

log_ok "Database ${CLOUDSQL_DB} ready."

# Create IAM database user for developer
CURRENT_USER_EMAIL=$(gcloud config get-value account 2>/dev/null)
if [[ -n "$CURRENT_USER_EMAIL" ]]; then
  log_info "Creating IAM database user for ${CURRENT_USER_EMAIL}..."
  gcloud sql users create "$CURRENT_USER_EMAIL" \
    --instance="$CLOUDSQL_INSTANCE" \
    --project="$PROJECT_ID" \
    --type=CLOUD_IAM_USER \
    --quiet > /dev/null 2>&1 \
    || log_info "IAM user already exists."
  log_ok "IAM database user created."
else
  log_warn "Current user email not found. Direct IAM authentication may require manual setup."
fi

# =============================================================================
# PHASE 3: Initialize Schema and Import Data
# =============================================================================
# Grant Cloud SQL Service Account GCS access (needed for SQL/CSV imports)
CLOUDSQL_SA=$(gcloud sql instances describe "$CLOUDSQL_INSTANCE" \
  --project="$PROJECT_ID" \
  --format="value(serviceAccountEmailAddress)" 2>/dev/null)

if [[ -n "$CLOUDSQL_SA" ]]; then
  gcloud storage buckets add-iam-policy-binding "$GCS_BUCKET" \
    --member="serviceAccount:${CLOUDSQL_SA}" \
    --role="roles/storage.objectViewer" \
    --quiet > /dev/null 2>&1
  log_ok "Granted objectViewer on ${GCS_BUCKET} to Cloud SQL service account."
fi

# Wait for GCS CSV exports to be fully completed by the foreground script
log_info "Waiting for GCS CSV exports to complete..."
MAX_WAIT_ATTEMPTS=100
WAIT_ATTEMPT=0
while ! gcloud storage ls "${GCS_BUCKET}/export/products.csv" &>/dev/null; do
  ((++WAIT_ATTEMPT))
  if [ $WAIT_ATTEMPT -ge $MAX_WAIT_ATTEMPTS ]; then
    log_error "Timed out waiting for CSV exports in GCS after $((MAX_WAIT_ATTEMPTS * 3))s. Did setup.sh complete successfully?"
    exit 1
  fi
  sleep 3
done
log_ok "GCS CSV files detected. Proceeding with database loading."

# Create Consolidated init_db.sql (Schemas + IAM developer grants)
log_info "Generating consolidated DB initialization SQL script..."
cat > /tmp/_init_db.sql <<EOF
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
EOF

if [[ -n "${CURRENT_USER_EMAIL:-}" ]]; then
  cat >> /tmp/_init_db.sql <<EOF
-- Grant permissions to IAM user (role created by gcloud sql users create --type=CLOUD_IAM_USER)
DO \$\$
BEGIN
  GRANT USAGE ON SCHEMA public TO "${CURRENT_USER_EMAIL}";
  GRANT SELECT ON ALL TABLES IN SCHEMA public TO "${CURRENT_USER_EMAIL}";
  GRANT cloudsqlsuperuser TO "${CURRENT_USER_EMAIL}";
EXCEPTION WHEN undefined_object THEN
  RAISE NOTICE 'IAM user role not found, skipping grants';
END \$\$;
EOF
fi

gcloud storage cp /tmp/_init_db.sql "${GCS_BUCKET}/temp/_init_db.sql" --quiet > /dev/null 2>&1
log_info "Executing schema DDL and user grant scripts..."
if ! gcloud sql import sql "$CLOUDSQL_INSTANCE" \
  "${GCS_BUCKET}/temp/_init_db.sql" \
  --project="$PROJECT_ID" \
  --database="$CLOUDSQL_DB" \
  --user=postgres \
  --quiet > /dev/null 2>&1; then
  log_error "Failed to initialize schema and permissions in Cloud SQL."
  exit 1
fi
rm -f /tmp/_init_db.sql
log_ok "Cloud SQL tables and permissions initialized."

# Import CSV files
COLS_customers="customer_id,first_name,last_name,email,gender,address_city,address_state,loyalty_member,customer_type,signup_date"
COLS_pet_profiles="pet_id,customer_id,pet_name,pet_type,age,weight,activity_level,dietary_needs"
COLS_products="product_id,product_name,category,subcategory,brand,price,description,inventory_level,supplier_id,average_rating,cost"

for table in customers pet_profiles products; do
  eval "COLUMNS=\$COLS_${table}"
  log_info "Importing ${table} CSV data into Cloud SQL staging..."
  if ! gcloud sql import csv "$CLOUDSQL_INSTANCE" \
    "${GCS_BUCKET}/export/${table}.csv" \
    --project="$PROJECT_ID" \
    --database="$CLOUDSQL_DB" \
    --table="_import_${table}" \
    --columns="$COLUMNS" \
    --quiet > /dev/null 2>&1; then
    log_error "Failed to import ${table} CSV data into staging."
    exit 1
  fi
  log_ok "${table} data successfully loaded into staging."
done

cat > /tmp/_upsert_db.sql <<'EOF'
INSERT INTO customers (
  customer_id, first_name, last_name, email, gender, address_city, address_state,
  loyalty_member, customer_type, signup_date
)
SELECT
  customer_id, first_name, last_name, email, gender, address_city, address_state,
  loyalty_member, customer_type, signup_date
FROM _import_customers
ON CONFLICT (customer_id) DO UPDATE SET
  first_name = EXCLUDED.first_name,
  last_name = EXCLUDED.last_name,
  email = EXCLUDED.email,
  gender = EXCLUDED.gender,
  address_city = EXCLUDED.address_city,
  address_state = EXCLUDED.address_state,
  loyalty_member = EXCLUDED.loyalty_member,
  customer_type = EXCLUDED.customer_type,
  signup_date = EXCLUDED.signup_date;

INSERT INTO pet_profiles (
  pet_id, customer_id, pet_name, pet_type, age, weight, activity_level, dietary_needs
)
SELECT
  pet_id, customer_id, pet_name, pet_type, age, weight, activity_level, dietary_needs
FROM _import_pet_profiles
ON CONFLICT (pet_id) DO UPDATE SET
  customer_id = EXCLUDED.customer_id,
  pet_name = EXCLUDED.pet_name,
  pet_type = EXCLUDED.pet_type,
  age = EXCLUDED.age,
  weight = EXCLUDED.weight,
  activity_level = EXCLUDED.activity_level,
  dietary_needs = EXCLUDED.dietary_needs;

INSERT INTO products (
  product_id, product_name, category, subcategory, brand, price, description,
  inventory_level, supplier_id, average_rating, cost
)
SELECT
  product_id, product_name, category, subcategory, brand, price, description,
  inventory_level, supplier_id, average_rating, cost
FROM _import_products
ON CONFLICT (product_id) DO UPDATE SET
  product_name = EXCLUDED.product_name,
  category = EXCLUDED.category,
  subcategory = EXCLUDED.subcategory,
  brand = EXCLUDED.brand,
  price = EXCLUDED.price,
  description = EXCLUDED.description,
  inventory_level = EXCLUDED.inventory_level,
  supplier_id = EXCLUDED.supplier_id,
  average_rating = EXCLUDED.average_rating,
  cost = EXCLUDED.cost;

TRUNCATE TABLE _import_customers, _import_pet_profiles, _import_products;
EOF

gcloud storage cp /tmp/_upsert_db.sql "${GCS_BUCKET}/temp/_upsert_db.sql" --quiet > /dev/null 2>&1
log_info "Applying staged data to Cloud SQL tables..."
if ! gcloud sql import sql "$CLOUDSQL_INSTANCE" \
  "${GCS_BUCKET}/temp/_upsert_db.sql" \
  --project="$PROJECT_ID" \
  --database="$CLOUDSQL_DB" \
  --user=postgres \
  --quiet > /dev/null 2>&1; then
  log_error "Failed to upsert staged CSV data into Cloud SQL."
  exit 1
fi
rm -f /tmp/_upsert_db.sql
log_ok "Cloud SQL tables were updated without dropping existing data."

# =============================================================================
# PHASE 4: Establish BigQuery Federated Connection
# =============================================================================
log_info "Creating BigQuery federated connection to Cloud SQL..."
CLOUDSQL_CONNECTION=$(gcloud sql instances describe "$CLOUDSQL_INSTANCE" \
  --project="$PROJECT_ID" \
  --format="value(connectionName)" 2>/dev/null)

if bq show --connection --format=json "${PROJECT_ID}.US.${BQ_CONNECTION}" > /dev/null 2>&1; then
  log_warn "BQ connection ${BQ_CONNECTION} already exists. Reusing it."
else
  if ! bq mk --connection \
    --project_id="$PROJECT_ID" \
    --location=US \
    --connection_type=CLOUD_SQL \
    --properties="{\"instanceId\":\"${CLOUDSQL_CONNECTION}\",\"database\":\"${CLOUDSQL_DB}\",\"type\":\"POSTGRES\"}" \
    --connection_credential="{\"username\":\"postgres\",\"password\":\"${CLOUDSQL_PASSWORD}\"}" \
    "$BQ_CONNECTION"; then
    log_error "Failed to create BigQuery connection ${BQ_CONNECTION}."
    exit 1
  fi
fi

# Grant Connection Service Account Cloud SQL Client permissions
BQ_CONN_SA=$(bq show --connection --format=json "${PROJECT_ID}.US.${BQ_CONNECTION}" 2>/dev/null \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['cloudSql']['serviceAccountId'])" 2>/dev/null)

if [[ -n "$BQ_CONN_SA" ]]; then
  grant_iam_role_with_retry "$PROJECT_ID" "serviceAccount:${BQ_CONN_SA}" "roles/cloudsql.client"
fi

# Allow IAM permission to propagate
log_info "Waiting 5s for federated query permissions to propagate..."
sleep 5

# =============================================================================
# PHASE 5: Verify Ingestion and Clean Up BigQuery
# =============================================================================
log_info "Verifying Cloud SQL data via BigQuery Connection..."
CUSTOMER_COUNT=$(bq query --project_id="$PROJECT_ID" --use_legacy_sql=false --format=csv --quiet \
  "SELECT * FROM EXTERNAL_QUERY('${PROJECT_ID}.us.${BQ_CONNECTION}', 'SELECT COUNT(*) FROM customers;')" 2>/dev/null \
  | tail -n 1 | grep -oE '[0-9]+' || echo "")

if [[ -z "$CUSTOMER_COUNT" || "$CUSTOMER_COUNT" -lt 1000 ]]; then
  log_error "Cloud SQL verification failed (got ${CUSTOMER_COUNT:-0} customers). Not dropping BigQuery tables."
  exit 1
fi
log_ok "Cloud SQL verified successfully: ${CUSTOMER_COUNT} customers active in database."

# Safe to drop operational tables from BigQuery
for table in customers pet_profiles products; do
  log_info "Dropping operational table ${TARGET_DATASET}.${table} from BigQuery..."
  if bq show --project_id="$PROJECT_ID" "${PROJECT_ID}:${TARGET_DATASET}.${table}" > /dev/null 2>&1; then
    bq rm --force --project_id="$PROJECT_ID" "${PROJECT_ID}:${TARGET_DATASET}.${table}" > /dev/null 2>&1
  else
    log_warn "BigQuery table ${TARGET_DATASET}.${table} is already absent."
  fi
done

# Retain CSV exports so this script can be rerun without rebuilding BigQuery exports.
gcloud storage rm -r "${GCS_BUCKET}/temp/" > /dev/null 2>&1 || true
log_ok "Cleaned up temporary SQL files in GCS; retained CSV exports for reruns."

log_info "===================================================="
log_ok " Cloud SQL Background Setup Successfully Completed!"
log_info "===================================================="
