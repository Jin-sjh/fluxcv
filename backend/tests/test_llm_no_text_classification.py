"""Static guard: failure classification must not depend on upstream error text.

The gateway/adapter map SDK exceptions and finish reasons to causes; business
modules and routes map only ``GatewayError.kind``/``cause``. Only the protocol
adapter may probe upstream text for a ``temperature`` rejection (single
stateless fallback) and never for classification.
"""

import re
from pathlib import Path

import app

APP_DIR = Path(app.__file__).resolve().parent
ADAPTER = "llm_adapter.py"

_UPSTREAM_TEXT_MEMBERSHIP = re.compile(
    r"""(?P<quote>["'])(?P<token>401|404|connect|validation error|"""
    r"""Failed to parse JSON|Empty response|must be a mapping|temperature)"""
    r"""(?P=quote)\s+(?:not\s+)?in\b""",
    re.IGNORECASE,
)


def test_app_has_no_invalid_output_hint_classification():
    offenders = []
    for path in APP_DIR.rglob("*.py"):
        if "_INVALID_OUTPUT_HINTS" in path.read_text(encoding="utf-8"):
            offenders.append(str(path.relative_to(APP_DIR)))
    assert offenders == []


def test_only_adapter_probes_temperature_text_and_no_module_matches_upstream_text():
    offenders = []
    for path in APP_DIR.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        for match in _UPSTREAM_TEXT_MEMBERSHIP.finditer(text):
            token = match.group("token").lower()
            if path.name == ADAPTER and token == "temperature":
                continue
            offenders.append((str(path.relative_to(APP_DIR)), match.group(0)))
    assert offenders == []


def test_resume_selection_llm_does_not_precheck_the_api_key():
    path = APP_DIR / "modules" / "resume_selection" / "llm.py"
    text = path.read_text(encoding="utf-8")
    assert "settings.FLUXCV_API_KEY" not in text
    assert "not settings.FLUXCV" not in text


def test_business_modules_do_not_match_upstream_text_directly():
    modules_dir = APP_DIR / "modules"
    offenders = []
    for path in modules_dir.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        if "GatewayError" not in text:
            continue
        for match in _UPSTREAM_TEXT_MEMBERSHIP.finditer(text):
            offenders.append((str(path.relative_to(APP_DIR)), match.group(0)))
    assert offenders == []
