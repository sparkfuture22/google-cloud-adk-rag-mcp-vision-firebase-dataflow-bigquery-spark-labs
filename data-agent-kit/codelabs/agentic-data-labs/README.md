# Agentic Data Labs (Coming Soon!)

This repository contains multi-environment codelabs showcasing how to run agentic data analytics, modeling, and pipeline development workflows across various AI agent platforms.

## What's Here?
* **`data/`**: Datasets and seeds for bootstrapping the lab environments.
* **`scripts/`**: Automation scripts to provision cloud resources (BigQuery, Cloud SQL, etc.) and seed data.

Full walkthrough instructions and platform-specific codelab materials are coming soon.

### Setup scripts

The Bash setup scripts have Python equivalents. They require Python 3.10+ and the
Google Cloud `gcloud` and BigQuery `bq` CLIs to be installed and authenticated;
the Python scripts use only the standard library.

```bash
cd scripts
python3 setup.py
```

To also print the VS Code Data Agent Kit MCP configuration:

```bash
python3 setup.py --vscode
```

`setup.py` starts `setup_sql.py` in the background and writes its output to
`/tmp/cloudsql_setup.log`. To run the Cloud SQL phase directly after the base
setup has completed:

```bash
python3 setup_sql.py [PROJECT_ID]
```

The Python scripts intentionally mirror the behavior of `setup.sh` and
`setup_sql.sh`, including the BigQuery base-table overwrite and the final
removal of operational BigQuery tables after Cloud SQL verification.
