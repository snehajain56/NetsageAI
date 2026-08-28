# NetSage Network Lab

**Evidence-first Cisco network troubleshooting with optional AI assistance.**

## Overview

NetSage Network Lab is a Streamlit application for analyzing Cisco IOS / Packet Tracer troubleshooting cases. The application separates hard evidence extraction from generative diagnosis: a deterministic checker scans command output first, then an optional Gemini model receives the case context and checker findings. A human must review any proposed remediation before it is recorded as approved.

## Core workflow

```text
Case data → Evidence checks → Diagnostic request → Structured result → Human review → Audit trail
```

### Main capabilities
- Regex-based checks for common IOS faults.
- Optional Gemini-powered diagnosis using only supplied case evidence.
- Demo mode when no API key is configured.
- Approve / Edit / Reject review gate.
- JSON and Markdown audit records.
- Dashboard for case mix and review outcomes.

## Project layout

```text
cisco_netcad_VIP-main/
├── app.py
├── requirements.txt
├── .env.example
├── data/cases.csv
├── src/
│   ├── checker.py
│   └── engine.py
├── prompts/diagnose_prompt.md
├── docs/model_audit_log.md
├── outputs/audit_log.json
└── tests/test_checker.py
```

## Setup

```bash
pip install -r requirements.txt
```

Create `.env` from `.env.example` and add your Gemini API key when live AI mode is required:

```text
GEMINI_API_KEY=your_api_key_here
```

Without a key, the application uses the dataset-backed demo diagnosis.

## Run

```bash
streamlit run app.py
```

## Test

```bash
python -m pytest tests/test_checker.py
```

## Safety model

The application does not automatically apply network configuration. Suggested CLI commands are presented for human inspection, and every review decision is written to the audit trail.
