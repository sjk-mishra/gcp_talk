# GCP Infrastructure Assistant (ADK Agent)

A **Google Agent Development Kit (ADK)** agent that acts as a GCP infrastructure assistant. It uses a single LLM agent with tools to manage Compute Engine, Cloud Storage, Networking (VPC, firewall, subnets), and reporting (resource usage and billing).

## Requirements

- Python 3.10 or later
- A Gemini API key
- For GCP tools: a GCP project and a service account JSON key with appropriate permissions

## Environment variables

Copy `.env.example` to `.env` and set:

| Variable | Description |
|----------|-------------|
| `GOOGLE_GENAI_USE_VERTEXAI` | `0` for Gemini API, `1` for Vertex AI |
| `GOOGLE_API_KEY` | Gemini API key (required for the LLM) |
| `GCP_PROJECT_ID` | Your GCP project ID (required for tools) |
| `GCP_SERVICE_ACCOUNT_KEY_PATH` | Path to service account JSON key file (required for tools) |

Do not commit `.env`; it is listed in `.gitignore`.

## Setup

1. Create and activate a virtual environment:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   On Linux/macOS:

   ```bash
   python -m venv .venv
   source .venv/bin/activate
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Configure `.env` as above.

## Run the agent

Activate the virtual environment first so the `adk` command is available (or use `.\.venv\Scripts\adk.exe` on Windows).

**CLI (interactive):** From the parent directory of `my_agent` (e.g. `ADK-Agent`):

```bash
adk run my_agent
```

Or from inside `my_agent`:

```bash
adk run
```

**Web UI (development only):** From the parent directory of `my_agent`:

```bash
adk web --port 8000
```

Then open http://localhost:8000, select the agent, and chat.

## Capabilities

- **Compute Engine:** create, list, get details, delete, start, stop VM instances  
- **Cloud Storage:** create/list buckets, get bucket info, upload/download files, delete buckets  
- **Networking:** list VPC networks, get network info, list/create firewall rules, list subnets  
- **Reporting:** list projects, resource usage report, billing info, cost report  

The agent explains actions before running tools and confirms destructive operations (e.g. delete VM or bucket).
