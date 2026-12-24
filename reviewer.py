"""
reviewer.py — AWS Bedrock edition, using the Converse API

Sends a parsed IICS asset to an LLM via Amazon Bedrock and returns structured
review feedback. Uses converse() rather than invoke_model() so the same code
works unmodified across model providers (Amazon Nova, Anthropic Claude,
Meta Llama, Mistral, etc.) — only BEDROCK_MODEL_ID needs to change.

This matters right now because Claude access in this account is pending a
CloudBoost approval. Available today per AWSBuildathonSupport (Cognizant):
    - Amazon Nova Pro          -> amazon.nova-pro-v1:0
    - OpenAI GPT-OSS-120B      -> check exact Bedrock model ID in the console
    - Google Gemma 3 12B IT    -> check exact Bedrock model ID in the console
    - NVIDIA Nemotron Nano 12B -> check exact Bedrock model ID in the console
Swap BEDROCK_MODEL_ID as needed; no code change required.
"""

import json
import logging
import os
import re

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError, BotoCoreError

logging.basicConfig(
    level=os.environ.get("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
log = logging.getLogger("iics-reviewer")

AWS_REGION = os.environ.get("AWS_REGION", "us-east-1")

# Default to Nova Pro — confirmed available today in this account per
# AWSBuildathonSupport. Switch to Claude by changing this one value once
# CloudBoost grants access; no other code change needed.
MODEL_ID = os.environ.get("BEDROCK_MODEL_ID", "amazon.nova-pro-v1:0")

MAX_TOKENS = int(os.environ.get("MAX_TOKENS", "2000"))
TEMPERATURE = float(os.environ.get("TEMPERATURE", "0.2"))

# Smaller / non-Claude models are noticeably less reliable at "JSON only, no
# prose" instructions. Rather than surface that as a user-facing failure, we
# retry automatically — a fresh sample from the same model very often comes
# back clean on the 2nd or 3rd attempt. This is transparent to the caller.
MAX_JSON_RETRIES = int(os.environ.get("MAX_JSON_RETRIES", "3"))

_boto_config = Config(
    region_name=AWS_REGION,
    read_timeout=120,
    connect_timeout=10,
    retries={"max_attempts": 3, "mode": "standard"},
)

_bedrock = None


def _client():
    global _bedrock
    if _bedrock is None:
        _bedrock = boto3.client("bedrock-runtime", config=_boto_config)
    return _bedrock


def review_asset(parsed: dict, asset_type: str, strictness: str = "Standard") -> dict:
    """
    Send a parsed asset to the configured Bedrock model and return structured
    feedback: {bugs, security, performance, best_practices, positives}.
    On failure the same shape is returned with an added "error" key.

    Retries automatically (up to MAX_JSON_RETRIES) if the model responds but
    fails to produce valid JSON — common with smaller/general-purpose models
    under a strict-JSON instruction. A ClientError (auth, throttling, model
    not found, etc.) is not retried here, since botocore's own retry config
    already covers transient network/throttling cases and a hard error like
    AccessDenied won't fix itself on retry.
    """
    prompt = _build_prompt(parsed, asset_type, strictness)
    last_result = None

    for attempt in range(1, MAX_JSON_RETRIES + 1):
        try:
            result = _invoke_once(prompt, parsed, asset_type, strictness, attempt)
        except ClientError as err:
            code = err.response.get("Error", {}).get("Code", "Unknown")
            msg = err.response.get("Error", {}).get("Message", str(err))
            log.error("Bedrock ClientError %s: %s", code, msg)
            return _empty(error=_friendly_error(code, msg))
        except BotoCoreError as err:
            log.error("Bedrock BotoCoreError: %s", err)
            return _empty(error=f"Could not reach Bedrock: {err}")

        if not result.get("error"):
            if attempt > 1:
                log.info("Valid JSON obtained on attempt %d/%d", attempt, MAX_JSON_RETRIES)
            return result

        last_result = result
        log.warning("Attempt %d/%d did not yield valid JSON: %s",
                    attempt, MAX_JSON_RETRIES, result.get("error"))

    # Every attempt failed to parse — return the last attempt's error, but
    # make it clear retries were already exhausted so the UI doesn't imply
    # the user should just click the button again with no expectation set.
    last_result["error"] = (
        f"{last_result.get('error', 'Model did not return valid JSON.')} "
        f"(Retried {MAX_JSON_RETRIES} times automatically — this model is "
        f"struggling with the strict-JSON instruction. Try again, or switch "
        f"to a different Bedrock model via BEDROCK_MODEL_ID.)"
    )
    return last_result


def _invoke_once(prompt: str, parsed: dict, asset_type: str, strictness: str,
                  attempt: int) -> dict:
    """Make one Bedrock Converse call and parse the response. May raise
    ClientError / BotoCoreError, which the caller handles."""
    log.info(
        "Invoking Bedrock (Converse) model=%s asset_type=%s strictness=%s attempt=%d/%d",
        MODEL_ID, parsed.get("detected_type", asset_type), strictness,
        attempt, MAX_JSON_RETRIES,
    )
    response = _client().converse(
        modelId=MODEL_ID,
        system=[{"text": _system_prompt()}],
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig={"maxTokens": MAX_TOKENS, "temperature": TEMPERATURE},
    )

    raw_text = "".join(
        block.get("text", "")
        for block in response.get("output", {}).get("message", {}).get("content", [])
        if "text" in block
    )

    usage = response.get("usage", {})
    log.info("Bedrock responded. input_tokens=%s output_tokens=%s",
             usage.get("inputTokens"), usage.get("outputTokens"))

    result = _parse_response(raw_text)
    result["_usage"] = {
        "input_tokens": usage.get("inputTokens"),
        "output_tokens": usage.get("outputTokens"),
    }
    result["_model_id"] = MODEL_ID
    result["_attempt"] = attempt
    return result


def _system_prompt() -> str:
    return (
        "You are a senior IICS (Informatica Intelligent Cloud Services) CDI/CAI "
        "reviewer with 10+ years of experience reviewing enterprise data "
        "integration assets in regulated Life Sciences environments. You know "
        "IICS best practices for Mappings, Taskflows and Connections, and you "
        "know GxP data-integrity expectations (21 CFR Part 11, EU Annex 11, "
        "GAMP 5, ALCOA+).\n\n"
        "You ALWAYS respond with valid JSON only. No markdown fences, no prose "
        "outside the JSON, no explanation before or after it. The JSON must "
        "have exactly these keys: bugs, security, performance, best_practices, "
        "positives. Each key holds an array of objects with fields: issue "
        "(string), severity (High/Medium/Low), suggestion (string). The "
        "positives array uses severity 'Good'.\n\n"
        "If a category has no findings, return an empty array for it — never "
        "omit a key."
    )


def _build_prompt(parsed: dict, asset_type: str, strictness: str) -> str:
    summary_text = json.dumps(parsed.get("summary", {}), indent=2)[:6000]
    flags = parsed.get("flags", []) or ["None detected."]
    flags_text = "\n".join(f"- {f}" for f in flags)
    snippet = (parsed.get("raw_snippet") or "")[:3000]
    detected = parsed.get("detected_type") or asset_type or "Unknown"

    strictness_note = {
        "Lenient": "Report only High-severity and clearly objective issues. "
                   "Skip stylistic and naming observations.",
        "Standard": "Balance completeness with practicality. Report issues a "
                    "senior reviewer would raise in a normal peer review.",
        "Strict": "Be thorough. Report every violation including minor naming, "
                  "documentation and style issues.",
    }.get(strictness, "Balance completeness with practicality.")

    return f"""Review this IICS {detected} asset export.

ASSET TYPE: {detected}
REVIEW STRICTNESS: {strictness} — {strictness_note}

DETERMINISTIC PRE-SCAN FLAGS (already found by rule-based checks — confirm,
do not simply repeat them, and explain the GxP impact of each):
{flags_text}

PARSED STRUCTURE:
{summary_text}

RAW XML SNIPPET (truncated):
{snippet}

Review against these IICS and GxP rules:
- Parameterisation: no hardcoded values; $ parameters for every environment-specific value
- Error handling: every failure path explicitly handled; reject links connected
- Naming conventions: meaningful names, no spaces, consistent prefixes
- Performance: sorted input on Joiners, cached Lookups, no redundant transformations
- Reusability: mapplets or reusable transformations where logic repeats
- Connections: timeouts defined, credentials parameterised, no embedded secrets
- Taskflows: failure branch per task, notification configured, no hardcoded session params
- GxP data integrity: traceability, audit trail, no silent failures (ALCOA+, Part 11)

Respond with ONLY this JSON structure and nothing else — no preamble, no
markdown fences, no closing remarks:
{{
  "bugs": [{{"issue": "...", "severity": "High|Medium|Low", "suggestion": "..."}}],
  "security": [{{"issue": "...", "severity": "High|Medium|Low", "suggestion": "..."}}],
  "performance": [{{"issue": "...", "severity": "High|Medium|Low", "suggestion": "..."}}],
  "best_practices": [{{"issue": "...", "severity": "High|Medium|Low", "suggestion": "..."}}],
  "positives": [{{"issue": "...", "severity": "Good", "suggestion": "..."}}]
}}"""


_KEYS = ["bugs", "security", "performance", "best_practices", "positives"]


def _empty(error: str = None) -> dict:
    out = {k: [] for k in _KEYS}
    if error:
        out["error"] = error
    return out


def _parse_response(raw_text: str) -> dict:
    """
    Extract the JSON object from the model's reply, defensively.

    Smaller / non-Claude models are more likely to wrap the JSON in prose or
    markdown fences even when told not to, so this is deliberately tolerant.
    """
    if not raw_text:
        return _empty(error="Empty response from the model.")

    clean = re.sub(r"```(?:json)?", "", raw_text).strip()

    start = clean.find("{")
    end = clean.rfind("}")
    if start == -1 or end == -1 or end <= start:
        log.warning("No JSON object found in model reply: %.200s", clean)
        return _empty(error="Model did not return JSON. Try a different model or lower strictness.")

    try:
        result = json.loads(clean[start:end + 1])
    except json.JSONDecodeError:
        log.warning("Model JSON failed to parse: %.300s", clean[start:end + 1])
        return _empty(error="Model returned malformed JSON. This model may need a simpler prompt.")

    if not isinstance(result, dict):
        return _empty(error="Model returned JSON that was not an object.")

    normalised = {}
    for key in _KEYS:
        items = result.get(key, [])
        if not isinstance(items, list):
            items = []
        cleaned = []
        for item in items:
            if isinstance(item, dict):
                cleaned.append({
                    "issue": str(item.get("issue", "")).strip(),
                    "severity": str(item.get("severity", "Medium")).strip(),
                    "suggestion": str(item.get("suggestion", "")).strip(),
                })
            elif isinstance(item, str):
                cleaned.append({"issue": item, "severity": "Medium", "suggestion": ""})
        normalised[key] = [c for c in cleaned if c["issue"]]

    return normalised


def _friendly_error(code: str, msg: str) -> str:
    if code == "AccessDeniedException":
        return (
            "Bedrock denied the request. Either model access for "
            f"'{MODEL_ID}' isn't granted yet, or an org policy (SCP) blocks "
            "this model/region. Check Bedrock > Model access, and confirm "
            "BEDROCK_MODEL_ID doesn't require a cross-region inference "
            "profile that your account's SCP disallows."
        )
    if code == "ValidationException":
        if "on-demand throughput isn't supported" in msg:
            return (
                f"'{MODEL_ID}' requires a cross-region inference profile and "
                "can't be invoked directly. Use a model ID that supports "
                "on-demand invocation, e.g. amazon.nova-pro-v1:0, or copy the "
                "exact inference profile ID from Bedrock > Cross-region "
                "inference — but check first whether your account permits "
                "the regions that profile spans."
            )
        return (
            f"Bedrock rejected the request: {msg} "
            "Check that BEDROCK_MODEL_ID is the exact ID shown in the "
            "Bedrock console for this region."
        )
    if code == "ThrottlingException":
        return "Bedrock throttled the request. Wait a few seconds and retry."
    if code == "ResourceNotFoundException":
        return (
            f"Model '{MODEL_ID}' not found in region {AWS_REGION}. Switch "
            "regions, or use the exact model ID from Bedrock's Model catalog "
            "for this region."
        )
    if code == "ModelTimeoutException":
        return "The model took too long. Try a smaller asset or raise MAX_TOKENS."
    return f"Bedrock error ({code}): {msg}"


if __name__ == "__main__":
    demo = {
        "detected_type": "Mapping / Mapping Task",
        "summary": {
            "transformations": [
                {"name": "exp Transformation", "type": "Expression", "port_count": 6}
            ],
            "parameters": [],
        },
        "flags": ["No parameters or variables defined — values may be hardcoded."],
        "raw_snippet": '<MAPPING NAME="m_Customer_Load"><TRANSFORMATION '
                       'NAME="exp Transformation" TYPE="Expression"/></MAPPING>',
    }
    out = review_asset(demo, "Mapping / Mapping Task", "Standard")
    print(json.dumps(out, indent=2))
