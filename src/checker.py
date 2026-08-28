"""Evidence extraction for common Cisco IOS troubleshooting symptoms."""

from __future__ import annotations

import re
from typing import Callable


FindingRule = Callable[[str], list[dict]]


def _finding(kind: str, interface: str, severity: str, message: str, evidence: str) -> dict:
    return {
        "type": kind,
        "interface": interface,
        "severity": severity,
        "message": message,
        "evidence": evidence,
    }


def _admin_down(text: str) -> list[dict]:
    pattern = re.compile(r"([A-Za-z0-9/\.]+)\s+.*?administratively down", re.I)
    return [
        _finding("INTERFACE_DOWN", m.group(1), "HIGH", "Interface is administratively down", f"{m.group(1)} is administratively down")
        for m in pattern.finditer(text)
    ]


def _duplicate_ip(text: str) -> list[dict]:
    pattern = re.compile(r"%IP-4-DUPADDR.*?Duplicate address (\d+\.\d+\.\d+\.\d+)", re.I)
    return [
        _finding("DUPLICATE_IP", "Unknown", "HIGH", f"Duplicate IP address detected: {m.group(1)}", m.group(0))
        for m in pattern.finditer(text)
    ]


def _native_vlan_mismatch(text: str) -> list[dict]:
    pattern = re.compile(
        r"%CDP-4-NATIVE_VLAN_MISMATCH.*?Native VLAN mismatch discovered on "
        r"([A-Za-z0-9/\.]+) \(\d+\), with.*?([A-Za-z0-9/\.]+) \((\d+)\)", re.I
    )
    return [
        _finding("NATIVE_VLAN_MISMATCH", m.group(1), "MEDIUM", "Native VLAN mismatch detected via CDP", m.group(0))
        for m in pattern.finditer(text)
    ]


def _nat_issue(text: str) -> list[dict]:
    lower = text.lower()
    if "ip nat" in lower and "ip nat inside" not in lower and "ip nat outside" in lower:
        return [_finding("NAT_MISCONFIG", "Unknown", "HIGH", "NAT is configured but an inside designation may be missing", "Missing 'ip nat inside' configuration")]
    return []


def _dhcp_relay_issue(text: str) -> list[dict]:
    if "encapsulation dot1Q" in text and "ip helper-address" not in text and "ip address" in text:
        return [_finding("MISSING_DHCP_RELAY", "Unknown", "HIGH", "A subinterface may be missing an ip helper-address", "Missing 'ip helper-address' on interface with dot1Q")]
    return []


def _dns_issue(text: str) -> list[dict]:
    marker = "DNS Servers . . . . . . . . . . . : 0.0.0.0"
    if marker in text:
        return [_finding("DNS_MISSING", "Unknown", "HIGH", "PC DNS server is not configured (0.0.0.0)", marker)]
    return []


def _acl_denials(text: str) -> list[dict]:
    pattern = re.compile(r"deny\s+.*?\(\d+\s+matches\)", re.I)
    return [
        _finding("ACL_DENY_MATCH", "Unknown", "HIGH", "Traffic is being blocked by an ACL deny statement", m.group(0))
        for m in pattern.finditer(text)
    ]


def _missing_default_route(text: str) -> list[dict]:
    if "Gateway of last resort is not set" in text and "0.0.0.0/0" not in text:
        return [_finding("MISSING_DEFAULT_ROUTE", "Unknown", "HIGH", "Gateway of last resort is not set (missing default route)", "Gateway of last resort is not set")]
    return []


def _dhcp_pool_pressure(text: str) -> list[dict]:
    header = "Current index        IP address range                    Leased addresses"
    if header not in text:
        return []
    findings = []
    for line in text.splitlines():
        if "-" not in line or not re.search(r"\d+\s*$", line):
            continue
        fields = line.split()
        try:
            leased = int(fields[-1])
        except (ValueError, IndexError):
            continue
        if leased >= 250:
            findings.append(_finding("DHCP_POOL_EXHAUSTED", "Unknown", "HIGH", "DHCP pool appears exhausted or highly utilized", line.strip()))
    return findings


def _protocol_down(text: str) -> list[dict]:
    pattern = re.compile(r"([A-Za-z0-9/\.]+)\s+.*?up\s+down", re.I)
    return [
        _finding("PROTOCOL_DOWN", m.group(1), "HIGH", "Interface is up but line protocol is down", m.group(0))
        for m in pattern.finditer(text)
    ]


_RULES: tuple[FindingRule, ...] = (
    _admin_down,
    _duplicate_ip,
    _native_vlan_mismatch,
    _nat_issue,
    _dhcp_relay_issue,
    _dns_issue,
    _acl_denials,
    _missing_default_route,
    _dhcp_pool_pressure,
    _protocol_down,
)


def check_case(show_output: str) -> dict:
    """Scan IOS command output and return deterministic, evidence-backed findings."""
    text = str(show_output or "")
    findings: list[dict] = []
    for rule in _RULES:
        findings.extend(rule(text))

    return {
        "status": "ERRORS_DETECTED" if findings else "PASS",
        "findings": findings,
    }
