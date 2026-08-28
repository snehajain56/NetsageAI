"""Diagnosis orchestration: deterministic evidence first, LLM second."""

from __future__ import annotations

import json
import os
from pathlib import Path

import google.generativeai as genai

from src.checker import check_case

PROMPT_FILE = Path("prompts/diagnose_prompt.md")
DEFAULT_PROMPT = "You are a network troubleshooting assistant. Return only valid JSON."
MODEL_NAME = "gemini-1.5-pro"


def load_prompt() -> str:
    if not PROMPT_FILE.is_file():
        return DEFAULT_PROMPT
    return PROMPT_FILE.read_text(encoding="utf-8")


def _build_request(case: dict, findings: dict) -> str:
    return "\n".join(
        [
            f"Case ID: {case.get('case_id', '')}",
            f"Symptom: {case.get('symptom', '')}",
            f"Topology Note: {case.get('topology_note', '')}",
            "",
            "Show Command Outputs:",
            str(case.get("show_outputs", "")),
            "",
            "Deterministic Checker Findings:",
            json.dumps(findings, indent=2),
            "",
            "Return the requested JSON diagnosis.",
        ]
    )


def _strip_json_fence(text: str) -> str:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[-1] if "\n" in cleaned else cleaned[3:]
    if cleaned.endswith("```"):
        cleaned = cleaned[:-3]
    return cleaned.strip()


def _normalise(ai_result: dict, findings: dict, mode: str) -> dict:
    try:
        confidence = float(ai_result.get("confidence", 0.0))
    except (TypeError, ValueError):
        confidence = 0.0

    confidence = max(0.0, min(1.0, confidence))
    evidence = ai_result.get("evidence", [])
    fixes = ai_result.get("fix_steps", [])

    return {
        "mode": mode,
        "checker_results": findings,
        "diagnosis": {
            "root_cause": str(ai_result.get("root_cause", "Unable to determine root cause.")),
            "osi_layer": str(ai_result.get("osi_layer", "Unknown")),
            "confidence": confidence,
            "evidence": evidence if isinstance(evidence, list) else [str(evidence)],
            "next_command": str(ai_result.get("next_command", "")),
            "fix_steps": fixes if isinstance(fixes, list) else [str(fixes)],
        },
    }


def _demo_diagnosis(case: dict, findings: dict) -> dict:
    fault = case.get("expected_fault", "Unknown fault")
    layer = case.get("osi_layer", "Layer 3")
    diagnosis = {
        "root_cause": f"[DEMO] Expected dataset fault: {fault}",
        "osi_layer": layer,
        "confidence": 0.85,
        "evidence": [f"[DEMO] Dataset reference: {fault}"] + [item.get("evidence", "") for item in findings.get("findings", [])],
        "next_command": "show running-config",
        "fix_steps": ["! Demo mode", "configure terminal", "! Add the verified fix here"],
    }
    if case.get("case_id") == "NET-001":
        diagnosis["fix_steps"] = [
            "configure terminal",
            "interface GigabitEthernet0/0.30",
            "no shutdown",
        ]
    return _normalise(diagnosis, findings, "DEMO MODE")


def run_diagnosis(case: dict) -> dict:
    """Run deterministic checks and, when configured, request an AI diagnosis."""
    findings = check_case(case.get("show_outputs", ""))
    api_key = os.getenv("GEMINI_API_KEY", "").strip()

    if not api_key or api_key == "your_api_key_here":
        return _demo_diagnosis(case, findings)

    prompt = load_prompt() + "\n\n" + _build_request(case, findings)
    try:
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel(MODEL_NAME)
        response = model.generate_content(
            prompt,
            generation_config=genai.types.GenerationConfig(temperature=0.1),
        )
        payload = json.loads(_strip_json_fence(response.text))
        return _normalise(payload, findings, "LIVE AI MODE")
    except Exception as exc:
        return {
            "mode": "ERROR",
            "error_message": str(exc),
            "checker_results": findings,
        }
