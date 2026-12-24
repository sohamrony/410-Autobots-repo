"""
parser.py — Parses exported IICS XML assets into a structured summary
for the LLM reviewer.
"""

import xml.etree.ElementTree as ET
import re


def parse_iics_asset(xml_content: str, asset_type_hint: str = "Auto-detect") -> dict:
    """
    Parse raw IICS XML export into a structured dict for AI review.
    Handles Mappings, Taskflows, and Connection Configs.
    """
    result = {
        "raw_snippet": xml_content[:4000],   # first 4k chars for LLM context
        "detected_type": "Unknown",
        "summary": {},
        "flags": [],                          # quick pre-scan flags
    }

    try:
        # Strip multi-file comments if coming from zip
        clean_xml = re.sub(r'<!--.*?-->', '', xml_content, flags=re.DOTALL).strip()
        if not clean_xml.startswith("<"):
            result["detected_type"] = "Unknown / Unreadable"
            return result

        root = ET.fromstring(clean_xml)
        tag  = root.tag.lower()

        # ── Detect asset type ─────────────────────────────────────────────
        if any(k in tag for k in ["mapping", "session", "workflow"]):
            detected = _detect_from_tag(tag)
        elif asset_type_hint != "Auto-detect":
            detected = asset_type_hint
        else:
            detected = _detect_from_content(xml_content)

        result["detected_type"] = detected

        # ── Type-specific parsing ─────────────────────────────────────────
        if "mapping" in detected.lower() or "mapping" in tag:
            result["summary"] = _parse_mapping(root)
        elif "workflow" in detected.lower() or "taskflow" in detected.lower():
            result["summary"] = _parse_workflow(root)
        elif "connection" in detected.lower():
            result["summary"] = _parse_connection(root)
        else:
            result["summary"] = _generic_parse(root)

        # ── Quick pre-scan flags (rule-based, before AI) ──────────────────
        result["flags"] = _quick_flags(xml_content, detected)

    except ET.ParseError:
        result["detected_type"] = "XML Parse Error"
        result["flags"].append("Could not parse XML — file may be malformed or binary.")

    return result


# ─── Type Detection ───────────────────────────────────────────────────────────

def _detect_from_tag(tag: str) -> str:
    if "mapping" in tag:   return "Mapping / Mapping Task"
    if "workflow" in tag:  return "Workflow / Taskflow"
    if "session" in tag:   return "Mapping Task (Session)"
    return "Unknown"

def _detect_from_content(xml_content: str) -> str:
    lower = xml_content.lower()
    if "<mapping" in lower:      return "Mapping / Mapping Task"
    if "<workflow" in lower:     return "Workflow / Taskflow"
    if "<taskflow" in lower:     return "Workflow / Taskflow"
    if "<connection" in lower:   return "Connection Config"
    if "<session" in lower:      return "Mapping Task (Session)"
    return "Unknown"


# ─── Mapping Parser ───────────────────────────────────────────────────────────

def _parse_mapping(root: ET.Element) -> dict:
    summary = {
        "transformations": [],
        "sources": [],
        "targets": [],
        "ports_total": 0,
        "connectors": [],
        "parameters": [],
    }

    for elem in root.iter():
        tag = elem.tag.lower()

        if "transformation" in tag:
            t_name  = elem.get("NAME") or elem.get("name") or "unnamed"
            t_type  = elem.get("TYPE") or elem.get("type") or elem.tag
            ports   = [p for p in elem if "port" in p.tag.lower()]
            summary["transformations"].append({
                "name": t_name,
                "type": t_type,
                "port_count": len(ports),
            })
            summary["ports_total"] += len(ports)

        elif "source" in tag and "instance" not in tag:
            summary["sources"].append(elem.get("NAME") or elem.get("name") or tag)

        elif "target" in tag and "instance" not in tag:
            summary["targets"].append(elem.get("NAME") or elem.get("name") or tag)

        elif "connector" in tag or "link" in tag:
            summary["connectors"].append({
                "from": elem.get("FROMINSTANCE") or elem.get("frominstance") or "",
                "to":   elem.get("TOINSTANCE")   or elem.get("toinstance")   or "",
            })

        elif "parameter" in tag or "variable" in tag:
            p_name = elem.get("NAME") or elem.get("name") or ""
            if p_name:
                summary["parameters"].append(p_name)

    return summary


# ─── Workflow / Taskflow Parser ───────────────────────────────────────────────

def _parse_workflow(root: ET.Element) -> dict:
    summary = {
        "tasks": [],
        "links": [],
        "has_error_handler": False,
        "has_email_task": False,
        "parameters": [],
    }

    for elem in root.iter():
        tag = elem.tag.lower()

        if "task" in tag:
            t_name = elem.get("NAME") or elem.get("name") or "unnamed"
            t_type = elem.get("TYPE") or elem.get("type") or elem.tag
            summary["tasks"].append({"name": t_name, "type": t_type})
            if "email" in t_type.lower():
                summary["has_email_task"] = True
            if "error" in t_name.lower() or "exception" in t_name.lower():
                summary["has_error_handler"] = True

        elif "link" in tag or "transition" in tag:
            cond = elem.get("CONDITION") or elem.get("condition") or ""
            summary["links"].append({
                "from": elem.get("FROMTASK") or elem.get("fromtask") or "",
                "to":   elem.get("TOTASK")   or elem.get("totask")   or "",
                "condition": cond,
            })
            if "failure" in cond.lower() or "error" in cond.lower():
                summary["has_error_handler"] = True

        elif "parameter" in tag:
            p_name = elem.get("NAME") or elem.get("name") or ""
            if p_name:
                summary["parameters"].append(p_name)

    return summary


# ─── Connection Config Parser ─────────────────────────────────────────────────

def _parse_connection(root: ET.Element) -> dict:
    summary = {
        "connection_type": root.get("TYPE") or root.get("type") or "Unknown",
        "attributes": {},
        "potential_hardcoded": [],
    }

    sensitive_keys = ["password", "passwd", "secret", "key", "token", "credential"]
    server_keys    = ["host", "server", "url", "endpoint", "database", "schema"]

    for elem in root.iter():
        for attr_name, attr_val in elem.attrib.items():
            lk = attr_name.lower()
            lv = attr_val.lower()

            # Flag hardcoded sensitive values
            if any(s in lk for s in sensitive_keys) and attr_val not in ("", "****"):
                summary["potential_hardcoded"].append(f"{attr_name}={attr_val[:6]}***")

            # Flag what look like literal server names / IPs
            if any(s in lk for s in server_keys):
                if attr_val and not attr_val.startswith("$"):  # $ prefix = parameterized
                    summary["potential_hardcoded"].append(f"{attr_name}={attr_val}")
                summary["attributes"][attr_name] = attr_val

    return summary


# ─── Generic Fallback ─────────────────────────────────────────────────────────

def _generic_parse(root: ET.Element) -> dict:
    children = list(root)
    return {
        "root_tag":      root.tag,
        "child_count":   len(children),
        "child_tags":    list({c.tag for c in children})[:20],
        "attributes":    dict(root.attrib),
    }


# ─── Quick Rule-Based Pre-Scan ────────────────────────────────────────────────

def _quick_flags(xml_content: str, detected_type: str) -> list:
    """Fast regex/string checks — runs before LLM, adds to context."""
    flags = []
    lower = xml_content.lower()

    # Hardcoded IPs
    if re.search(r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b', xml_content):
        flags.append("Hardcoded IP address detected in asset.")

    # Hardcoded passwords
    if re.search(r'password\s*=\s*["\'][^"\']{3,}["\']', lower):
        flags.append("Possible hardcoded password value found.")

    # Non-parameterized values (not starting with $)
    if "mapping" in detected_type.lower():
        hardcoded = re.findall(r'defaultvalue="([^"$][^"]{4,})"', xml_content)
        if hardcoded:
            flags.append(f"Possible hardcoded default values: {hardcoded[:3]}")

    # No parameters at all
    if "<parameter" not in lower and "<variable" not in lower:
        flags.append("No parameters or variables defined — values may be hardcoded.")

    return flags
