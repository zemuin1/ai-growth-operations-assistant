# Repository Instructions

## Product

- This project is the AI Growth Operations Assistant.
- Version 0.1 is a CRM-independent Lead Processing Pilot for real estate agents.
- The CRM remains the system of record.
- The application is the system of intelligence and recommended action.
- Email and SMS are drafts only. No autonomous sending.
- Do not add a frontend, CRM integration, n8n workflow, OpenAI integration, or advanced analytics unless explicitly requested.

## Architecture

- Use a modular monolith.
- Organize code by business capability.
- Follow ports-and-adapters principles without unnecessary abstraction.
- FastAPI routes handle HTTP concerns only.
- Business orchestration belongs outside the HTTP routes.
- Storage implementations must be replaceable.
- Preserve existing API paths unless explicitly approved.

## Lead Intake Contract

- First name and last name are required and nonblank.
- Trim whitespace but do not automatically capitalize names.
- At least one of email or phone is required.
- Notes are required and nonblank.
- Email validation remains active.
- Phone values should only receive conservative trimming for now.
- Unknown request fields must be rejected.
- Duplicate submissions are allowed for Version 0.1.
- Source remains optional free text.
- Lead IDs use UUID.
- A missing valid UUID returns 404.
- A malformed UUID returns 422.

## Engineering Workflow

- Present a short plan before modifying files.
- Keep changes limited to the requested milestone.
- Add or update tests for every behavior change.
- Run pytest, Ruff, and mypy after implementation.
- Do not commit or push changes.
- Report files changed, tests executed, and unresolved issues.
- Do not introduce SQLite until the lead intake contract and repository port are tested.

## Current Commands

```bash
source .venv/bin/activate
python -m pytest
python -m ruff check .
python -m ruff format --check .
python -m mypy src tests
uvicorn growth_assistant.main:app --reload --env-file .env
```
