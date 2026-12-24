"""
lambda_function.py — IICS GxP Code Reviewer on AWS Lambda

Serves a self-contained HTML page via a Lambda Function URL. The browser reads
the uploaded .xml file locally (FileReader) and posts its text as a normal form
field, so there is no multipart parsing and no dependency beyond the standard
library plus boto3 (already present in the Lambda runtime).

Environment variables to set on the function:
    BEDROCK_MODEL_ID  - exact Model ID copied from the Bedrock console (required)
    AWS_REGION        - set automatically by Lambda
    REPORT_BUCKET     - optional; S3 bucket for archiving review records
    MAX_TOKENS        - optional; default 2000
"""

import base64
import datetime
import html
import json
import logging
import os
import urllib.parse
import uuid

from parser import parse_iics_asset
from reviewer import review_asset

log = logging.getLogger()
log.setLevel(os.environ.get("LOG_LEVEL", "INFO"))

REPORT_BUCKET = os.environ.get("REPORT_BUCKET", "").strip()
MAX_XML_CHARS = int(os.environ.get("MAX_XML_CHARS", "400000"))

ASSET_TYPES = [
    "Auto-detect",
    "Mapping / Mapping Task",
    "Workflow / Taskflow",
    "Connection Config",
]
STRICTNESS = ["Lenient", "Standard", "Strict"]

CATEGORIES = [
    ("bugs", "Bugs", "&#128027;"),
    ("security", "Security", "&#128274;"),
    ("performance", "Performance", "&#9889;"),
    ("best_practices", "Best Practices", "&#128214;"),
    ("positives", "Positives", "&#9989;"),
]


# ─── Entry point ─────────────────────────────────────────────────────────────

def lambda_handler(event, context):
    method = (
        event.get("requestContext", {}).get("http", {}).get("method")
        or event.get("httpMethod")
        or "GET"
    ).upper()

    try:
        if method == "GET":
            return _html(render_page())
        if method == "POST":
            return _html(handle_review(event))
        return _html(render_page(error="Unsupported request method."), status=405)
    except Exception as err:  # never return a raw stack trace to the browser
        log.exception("Unhandled error")
        return _html(
            render_page(error=f"Something went wrong: {type(err).__name__}: {err}"),
            status=500,
        )


def _html(body: str, status: int = 200) -> dict:
    return {
        "statusCode": status,
        "headers": {
            "Content-Type": "text/html; charset=utf-8",
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
        "body": body,
    }


# ─── Review flow ─────────────────────────────────────────────────────────────

def handle_review(event) -> str:
    form = _parse_form(event)

    xml_content = (form.get("xml_content") or "").strip()
    asset_type = form.get("asset_type") or "Auto-detect"
    strictness = form.get("strictness") or "Standard"
    filename = form.get("filename") or "pasted-asset.xml"

    if asset_type not in ASSET_TYPES:
        asset_type = "Auto-detect"
    if strictness not in STRICTNESS:
        strictness = "Standard"

    if not xml_content:
        return render_page(
            error="No XML content received. Choose a .xml file or paste the XML in the box.",
            asset_type=asset_type, strictness=strictness,
        )

    if len(xml_content) > MAX_XML_CHARS:
        return render_page(
            error=(
                f"That asset is {len(xml_content):,} characters — the limit is "
                f"{MAX_XML_CHARS:,}. Review a single asset rather than a whole project export."
            ),
            asset_type=asset_type, strictness=strictness,
        )

    parsed = parse_iics_asset(xml_content, asset_type)

    if parsed.get("detected_type") in ("XML Parse Error", "Unknown / Unreadable"):
        detail = " ".join(parsed.get("flags", []))
        return render_page(
            error=(
                "That file could not be parsed as IICS XML. Make sure it is an "
                "unmodified export from IICS Designer. " + detail
            ),
            asset_type=asset_type, strictness=strictness, xml_content=xml_content,
        )

    log.info("Reviewing %s (%s chars) strictness=%s",
             filename, len(xml_content), strictness)

    result = review_asset(parsed, asset_type, strictness)

    if result.get("error"):
        return render_page(
            error=result["error"],
            asset_type=asset_type, strictness=strictness, xml_content=xml_content,
        )

    record = build_record(filename, parsed, result, strictness)
    archived = archive_record(filename, record)

    return render_page(
        asset_type=asset_type,
        strictness=strictness,
        xml_content=xml_content,
        filename=filename,
        parsed=parsed,
        result=result,
        record=record,
        archived=archived,
    )


def build_record(filename, parsed, result, strictness) -> dict:
    return {
        "asset_name": filename,
        "detected_type": parsed.get("detected_type"),
        "strictness": strictness,
        "reviewed_at_utc": datetime.datetime.utcnow().isoformat(timespec="seconds") + "Z",
        "model_id": result.get("_model_id") or os.environ.get("BEDROCK_MODEL_ID", "(default)"),
        "prescan_flags": parsed.get("flags", []),
        "findings": {key: result.get(key, []) for key, _, _ in CATEGORIES},
        "token_usage": result.get("_usage", {}),
        "advisory_only": True,
        "approver_of_record": "human reviewer",
    }


def archive_record(filename: str, record: dict):
    """Write the review record to S3 as audit evidence. Never blocks the review."""
    if not REPORT_BUCKET:
        return None
    try:
        import boto3

        safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in filename)
        key = (
            f"reports/{datetime.datetime.utcnow():%Y/%m/%d}/"
            f"{safe}-{uuid.uuid4().hex[:8]}.json"
        )
        boto3.client("s3").put_object(
            Bucket=REPORT_BUCKET,
            Key=key,
            Body=json.dumps(record, indent=2).encode("utf-8"),
            ContentType="application/json",
            ServerSideEncryption="AES256",
        )
        return f"s3://{REPORT_BUCKET}/{key}"
    except Exception as err:
        log.warning("Could not archive review record: %s", err)
        return None


def _parse_form(event) -> dict:
    body = event.get("body") or ""
    if event.get("isBase64Encoded"):
        body = base64.b64decode(body).decode("utf-8", errors="ignore")
    pairs = urllib.parse.parse_qs(body, keep_blank_values=True)
    return {k: v[0] for k, v in pairs.items()}


# ─── HTML rendering ──────────────────────────────────────────────────────────

def render_page(error=None, asset_type="Auto-detect", strictness="Standard",
                xml_content="", filename=None, parsed=None, result=None,
                record=None, archived=None) -> str:

    asset_options = "".join(
        f'<option value="{html.escape(a)}"{" selected" if a == asset_type else ""}>'
        f"{html.escape(a)}</option>"
        for a in ASSET_TYPES
    )
    strict_options = "".join(
        f'<option value="{s}"{" selected" if s == strictness else ""}>{s}</option>'
        for s in STRICTNESS
    )

    error_html = (
        f'<div class="alert">{html.escape(error)}</div>' if error else ""
    )

    results_html = ""
    if result is not None:
        results_html = render_results(filename, parsed, result, record, archived)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>IICS Code Reviewer</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; padding: 2rem 1.25rem 4rem;
    background: #0f1117; color: #c8d8f0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    line-height: 1.55;
  }}
  .wrap {{ max-width: 1040px; margin: 0 auto; }}
  .hero {{
    background: linear-gradient(135deg, #1a1f2e 0%, #0f1117 60%, #0d1a2e 100%);
    border: 1px solid #1e3a5f; border-radius: 16px;
    padding: 1.9rem 2.2rem; margin-bottom: 1.6rem;
  }}
  .badge {{
    display: inline-block; background: rgba(0,120,255,0.15); color: #4da6ff;
    border: 1px solid rgba(0,120,255,0.3); padding: 0.2rem 0.7rem;
    border-radius: 99px; font-size: 0.72rem; font-weight: 600;
    letter-spacing: 0.05em; margin-bottom: 0.85rem;
  }}
  h1 {{ margin: 0 0 0.3rem; font-size: 1.75rem; color: #e8f0ff; }}
  .sub {{ margin: 0; color: #7a8fb0; font-size: 0.95rem; }}
  .card {{
    background: #161b27; border: 1px solid #1e2d45; border-radius: 12px;
    padding: 1.4rem 1.6rem; margin-bottom: 1.1rem;
  }}
  label {{ display:block; font-size:0.74rem; font-weight:700; letter-spacing:0.1em;
    text-transform:uppercase; color:#7a8fb0; margin:0 0 0.45rem; }}
  select, textarea, input[type=file] {{
    width: 100%; background: #0f1420; color: #c8d8f0;
    border: 1px solid #1e3a5f; border-radius: 8px;
    padding: 0.6rem 0.75rem; font-size: 0.92rem; font-family: inherit;
  }}
  textarea {{ min-height: 150px; font-family: ui-monospace, Menlo, Consolas, monospace;
    font-size: 0.8rem; resize: vertical; }}
  .row {{ display: flex; gap: 1rem; flex-wrap: wrap; }}
  .row > div {{ flex: 1 1 220px; }}
  .field {{ margin-bottom: 1.1rem; }}
  button {{
    background: linear-gradient(135deg, #0066cc, #0047a3); color: #fff;
    border: none; border-radius: 8px; padding: 0.75rem 2.2rem;
    font-size: 0.97rem; font-weight: 600; cursor: pointer;
  }}
  button:hover {{ opacity: 0.9; }}
  button:disabled {{ opacity: 0.55; cursor: progress; }}
  .hint {{ color:#5f7694; font-size:0.8rem; margin-top:0.4rem; }}
  .alert {{
    background: rgba(255,95,95,0.1); border: 1px solid rgba(255,95,95,0.35);
    color: #ff9c9c; border-radius: 10px; padding: 0.85rem 1.1rem;
    margin-bottom: 1.1rem; font-size: 0.9rem;
  }}
  .pill {{ display:inline-block; padding:0.35rem 1.05rem; border-radius:99px;
    font-weight:700; font-size:1rem; }}
  .pill.high {{ background:rgba(255,95,95,0.15); color:#ff5f5f; border:1px solid rgba(255,95,95,0.3); }}
  .pill.med  {{ background:rgba(255,170,51,0.15); color:#ffaa33; border:1px solid rgba(255,170,51,0.3); }}
  .pill.good {{ background:rgba(61,214,140,0.15); color:#3dd68c; border:1px solid rgba(61,214,140,0.3); }}
  .meta {{ color:#4a5f7a; font-size:0.84rem; margin-top:0.7rem; }}
  .meta b {{ color:#c8d8f0; font-weight:500; }}
  h2 {{ font-size:1.05rem; color:#e8f0ff; margin:0 0 0.8rem; }}
  .finding {{
    background:#0f1420; border-left:3px solid #1e3a5f; border-radius:0 8px 8px 0;
    padding:0.7rem 1rem; margin:0.5rem 0;
  }}
  .finding.high {{ border-left-color:#ff5f5f; }}
  .finding.medium {{ border-left-color:#ffaa33; }}
  .finding.low {{ border-left-color:#4da6ff; }}
  .finding.good {{ border-left-color:#3dd68c; }}
  .sev {{ font-weight:700; font-size:0.76rem; }}
  .sev.high {{ color:#ff5f5f; }} .sev.medium {{ color:#ffaa33; }}
  .sev.low {{ color:#4da6ff; }} .sev.good {{ color:#3dd68c; }}
  .fix {{ color:#6a7f9a; font-size:0.83rem; margin-top:0.3rem;
    font-family: ui-monospace, Menlo, Consolas, monospace; }}
  .none {{ color:#4a5f7a; font-size:0.88rem; }}
  details summary {{ cursor:pointer; color:#7a8fb0; font-size:0.88rem; }}
  pre {{ background:#0a0f1a; border:1px solid #1e3a5f; border-radius:8px;
    padding:1rem; overflow:auto; font-size:0.76rem; color:#9bb8d4; max-height:340px; }}
  a.dl {{ display:inline-block; background:#161b27; border:1px solid #1e3a5f;
    color:#4da6ff; text-decoration:none; padding:0.6rem 1.3rem;
    border-radius:8px; font-size:0.9rem; font-weight:600; }}
  a.dl:hover {{ border-color:#0066cc; }}
  .note {{ color:#5f7694; font-size:0.8rem; margin-top:0.9rem; }}
</style>
</head>
<body>
<div class="wrap">

  <div class="hero">
    <div class="badge">IICS CDI / CAI &nbsp;&middot;&nbsp; Everything</div>
    <h1>&#128269; IICS Code Reviewer</h1>
    <p class="sub">Review an exported Mapping, Taskflow or Connection against 20+
    IICS data-integrity rules. Advisory only &mdash; the human reviewer
    remains approver of record.</p>
  </div>

  {error_html}

  <form method="POST" class="card" id="reviewForm">
    <div class="field">
      <label for="file">IICS asset export (.xml)</label>
      <input type="file" id="file" accept=".xml,text/xml,application/xml">
      <div class="hint">Read in your browser &mdash; the file itself is never uploaded,
      only its text is submitted for review. For a .zip export, extract it first and
      review one asset at a time.</div>
    </div>

    <div class="row">
      <div class="field">
        <label for="asset_type">Asset type</label>
        <select name="asset_type" id="asset_type">{asset_options}</select>
      </div>
      <div class="field">
        <label for="strictness">Strictness</label>
        <select name="strictness" id="strictness">{strict_options}</select>
        <div class="hint">Lenient: High severity only. Strict: includes naming and style.</div>
      </div>
    </div>

    <div class="field">
      <label for="xml_content">XML content</label>
      <textarea name="xml_content" id="xml_content"
        placeholder="Choose a file above, or paste the exported XML here...">{html.escape(xml_content)}</textarea>
    </div>

    <input type="hidden" name="filename" id="filename"
           value="{html.escape(filename or '')}">

    <button type="submit" id="submitBtn">&#128640; Review asset</button>
    <span class="hint" id="status" style="margin-left:0.9rem"></span>
  </form>

  {results_html}

</div>

<script>
  const fileInput = document.getElementById('file');
  const textarea  = document.getElementById('xml_content');
  const nameField = document.getElementById('filename');
  const form      = document.getElementById('reviewForm');
  const btn       = document.getElementById('submitBtn');
  const status    = document.getElementById('status');

  // Read the chosen file locally and put its text into the textarea.
  fileInput.addEventListener('change', function () {{
    const f = this.files && this.files[0];
    if (!f) return;
    nameField.value = f.name;
    const reader = new FileReader();
    reader.onload = e => {{
      textarea.value = e.target.result;
      status.textContent = f.name + ' loaded (' +
        Math.round(f.size / 1024) + ' KB) \u2014 click Review';
    }};
    reader.onerror = () => {{ status.textContent = 'Could not read that file.'; }};
    reader.readAsText(f);
  }});

  form.addEventListener('submit', function (e) {{
    if (!textarea.value.trim()) {{
      e.preventDefault();
      status.textContent = 'Choose a .xml file or paste the XML first.';
      return;
    }}
    if (!nameField.value) nameField.value = 'pasted-asset.xml';
    btn.disabled = true;
    btn.textContent = 'Reviewing\u2026';
    status.textContent = 'Claude is reviewing the asset \u2014 usually 20\u201330 seconds.';
  }});
</script>
</body>
</html>"""


def render_results(filename, parsed, result, record, archived) -> str:
    severities = [
        (item.get("severity") or "").strip().lower()
        for key, _, _ in CATEGORIES
        if key != "positives"
        for item in result.get(key, [])
    ]
    high = severities.count("high")
    total = len(severities)

    if high:
        cls, label = "high", f"&#9888; {high} High-severity finding" + ("s" if high > 1 else "")
    elif total:
        cls, label = "med", f"&#128312; {total} finding" + ("s" if total > 1 else "")
    else:
        cls, label = "good", "&#9989; No findings"

    usage = result.get("_usage") or {}
    usage_html = ""
    if usage:
        usage_html = (
            f' &middot; Tokens in/out: <b>{usage.get("input_tokens", "?")}'
            f' / {usage.get("output_tokens", "?")}</b>'
        )
    model_used = result.get("_model_id")
    model_html = f' &middot; Model: <b>{html.escape(model_used)}</b>' if model_used else ""

    blocks = [
        f"""
  <div class="card">
    <h2>Review outcome</h2>
    <span class="pill {cls}">{label}</span>
    <div class="meta">
      Asset: <b>{html.escape(filename or 'asset')}</b> &middot;
      Detected type: <b>{html.escape(str(parsed.get('detected_type', 'Unknown')))}</b> &middot;
      Strictness: <b>{html.escape(str(record.get('strictness', '')))}</b>{model_html}{usage_html}
    </div>
  </div>"""
    ]

    flags = parsed.get("flags") or []
    if flags:
        items = "".join(f"<li>{html.escape(f)}</li>" for f in flags)
        blocks.append(f"""
  <div class="card">
    <details>
      <summary>Deterministic pre-scan flags ({len(flags)})</summary>
      <ul>{items}</ul>
    </details>
  </div>""")

    for key, title, icon in CATEGORIES:
        items = result.get(key, [])
        if items:
            rendered = "".join(_finding(i, key) for i in items)
        else:
            rendered = '<p class="none">Nothing flagged in this category.</p>'
        blocks.append(f"""
  <div class="card">
    <h2>{icon} {title} <span style="color:#4a5f7a;font-weight:400">({len(items)})</span></h2>
    {rendered}
  </div>""")

    record_json = json.dumps(record, indent=2)
    b64 = base64.b64encode(record_json.encode("utf-8")).decode("ascii")
    safe_name = "".join(
        c if c.isalnum() or c in "-_" else "_"
        for c in (filename or "asset").rsplit(".", 1)[0]
    )
    archived_html = (
        f'<div class="note">Review record archived to <b>{html.escape(archived)}</b></div>'
        if archived else
        '<div class="note">Set REPORT_BUCKET on the function to archive records to S3 automatically.</div>'
    )

    blocks.append(f"""
  <div class="card">
    <h2>Review record</h2>
    <a class="dl" download="review_{safe_name}.json"
       href="data:application/json;base64,{b64}">&#128229; Download review record (JSON)</a>
    {archived_html}
    <details style="margin-top:1rem">
      <summary>View the record</summary>
      <pre>{html.escape(record_json)}</pre>
    </details>
  </div>""")

    return "".join(blocks)


def _finding(item: dict, category: str) -> str:
    default = "good" if category == "positives" else "medium"
    raw = (item.get("severity") or default).strip()
    sev = raw.lower()
    if sev not in ("high", "medium", "low", "good"):
        sev = default
    fix = item.get("suggestion") or ""
    fix_html = f'<div class="fix">&#128161; {html.escape(fix)}</div>' if fix else ""
    return (
        f'<div class="finding {sev}">'
        f'<span class="sev {sev}">[{html.escape(raw.upper())}]</span> '
        f'{html.escape(item.get("issue", ""))}'
        f"{fix_html}</div>"
    )
