# Google Labs

This repository is a collection of Google Cloud, AI, data engineering, and
developer labs. It contains runnable examples, course exercises, sample
applications, and supporting notes across multiple technologies.

The projects are independent. Each subdirectory may have its own dependencies,
configuration, and setup instructions. Check that project's `README.md`,
`requirements.txt`, `pyproject.toml`, or other build files before running it.

## Repository areas

### AI agents and ADK

| Directory | Purpose |
| --- | --- |
| [`adk-samples/`](./adk-samples/) | Agent Development Kit recipes and runnable examples |
| [`google-adk/`](./google-adk/) | ADK course demos, from beginner to advanced agents |
| [`adk-multiagent/`](./adk-multiagent/) | Multi-agent and workflow agent experiments |
| [`adk_and_a2a/`](./adk_and_a2a/) | ADK and Agent-to-Agent integration examples |
| [`adk_mcp_tools/`](./adk_mcp_tools/) | MCP server and agent tool experiments |
| [`adk_project/`](./adk_project/) | ADK project notes and application examples |
| [`adk_challenge_lab/`](./adk_challenge_lab/) | ADK challenge lab |
| [`adk-workspace/`](./adk-workspace/) | ADK workspace experiments |
| [`adk_to_agent_engine/`](./adk_to_agent_engine/) | ADK deployment to Agent Engine |
| [`adk_to_ge/`](./adk_to_ge/) | ADK-to-Gemini Enterprise experiments |
| [`adk_tools/`](./adk_tools/) | Reusable ADK tools and utilities |
| [`agentic_pitch_generator/`](./agentic_pitch_generator/) | Agentic pitch generation application |
| [`calendar-app-lab/`](./calendar-app-lab/) | Flask Roman numeral converter lab |
| [`memory_agent_starter/`](./memory_agent_starter/) | Starter project for a memory-enabled agent |
| [`rag_bigquery/`](./rag_bigquery/) | Retrieval-augmented generation with BigQuery |
| [`secure-agent-egress/`](./secure-agent-egress/) | Challenge lab securing an ADK mortgage agent with Agent Gateway, Model Armor, and identity-based MCP egress; includes the [lab guide](./secure-agent-egress/Secure%20Agent%20Egress%20with%20Agent%20Gateway%20and%20Model%20Armor.pdf), [Terraform configuration](./secure-agent-egress/agent-security-lab/terraform/main.tf), and [deployment script](./secure-agent-egress/agent-security-lab/src/mortgage-agent/deploy_agent.py) |
| [`skill_lab/`](./skill_lab/) | Agent skills and skill-development experiments |
| [`travel-concierge/`](./travel-concierge/) | Travel concierge agent project |

### Data, analytics, and ML

| Directory | Purpose |
| --- | --- |
| [`dataflow/`](./dataflow/) | Apache Beam and Dataflow labs, tutorials, and samples |
| [`computer-vision/`](./computer-vision/) | Computer vision, Vertex AI, and media examples |
| [`data-agent-kit/`](./data-agent-kit/) | Google Cloud data-agent demos and codelabs |
| [`dbt/`](./dbt/) | dbt project for BigQuery and Cloud SQL data modeling |
| [`spark/`](./spark/) | Apache Spark and Dataproc examples |
| [`airflow1/`](./airflow1/) | Apache Airflow and Composer examples |
| [`datastream/`](./datastream/) | Datastream experiments |
| [`lakehouse/`](./lakehouse/) | Lakehouse-related lab content |

### Cloud infrastructure and application labs

| Directory | Purpose |
| --- | --- |
| [`terraform/`](./terraform/) | Terraform infrastructure examples |
| [`kubernetes-nodejs/`](./kubernetes-nodejs/) | Kubernetes and Node.js application example |
| [`cloud_technical_series/`](./cloud_technical_series/) | Cloud technical series demos |
| [`cymbal-air-toolbox-demo/`](./cymbal-air-toolbox-demo/) | Cymbal Air toolbox and data application demo |

### Firebase and serverless

| Directory | Purpose |
| --- | --- |
| [`firebase/frontend-restapi-firestore/`](./firebase/frontend-restapi-firestore/) | GSP344 Firebase and Cloud Run challenge lab for importing Netflix CSV data into Firestore, exposing it through a REST API, and consuming it from a frontend |

The lab is organized under
[`pet-theory/lab06/`](./firebase/frontend-restapi-firestore/pet-theory/lab06/):

- [`firebase-import-csv/solution/`](./firebase/frontend-restapi-firestore/pet-theory/lab06/firebase-import-csv/solution/) imports CSV records into Firestore.
- [`firebase-rest-api/solution-01/`](./firebase/frontend-restapi-firestore/pet-theory/lab06/firebase-rest-api/solution-01/) provides the initial status endpoint.
- [`firebase-rest-api/solution-02/`](./firebase/frontend-restapi-firestore/pet-theory/lab06/firebase-rest-api/solution-02/) adds year-based Firestore queries and CORS support.
- [`firebase-frontend/`](./firebase/frontend-restapi-firestore/pet-theory/lab06/firebase-frontend/) serves the Express/Handlebars frontend and fetches dataset JSON from the REST API.

### Course and reference content

| Directory | Purpose |
| --- | --- |
| [`AI-Assisted Data Science with BigQuery/`](./AI-Assisted%20Data%20Science%20with%20BigQuery/) | AI-assisted data science lab content |
| [`Build a Data Warehouse with BigQuery Challenge Lab/`](./Build%20a%20Data%20Warehouse%20with%20BigQuery%20Challenge%20Lab/) | BigQuery warehouse challenge lab |
| [`Deploy and Query Google Gemini Enterprise/`](./Deploy%20and%20Query%20Google%20Gemini%20Enterprise/) | Gemini Enterprise deployment and query lab |
| [`labs_notes/`](./labs_notes/) | General lab notes |
| [`workspace studio/`](./workspace%20studio/) | Workspace Studio experiment |

## Getting started

1. Choose a project directory.
2. Read its local documentation and configuration files.
3. Create a virtual environment or other project-specific environment.
4. Install dependencies from the project's requirements or package manifest.
5. Configure credentials and environment variables without committing secrets.

Example Python setup:

```bash
cd <project-directory>
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Some projects use `pyproject.toml`, Node.js, Terraform, dbt, or Google Cloud
CLI tools instead. Follow the instructions in the selected project.

## Credentials and generated files

Do not commit API keys, service-account files, `.env` files, Terraform state,
or other credentials. The root `.gitignore` excludes common local environments,
caches, logs, IDE files, and generated state.

CSV and ZIP files are configured for Git LFS through `.gitattributes`.

## Notes

This workspace is a mixed collection of labs and examples rather than one
single application. Project maturity, dependencies, and cloud requirements vary.
Review each project's documentation and configuration before using it.
