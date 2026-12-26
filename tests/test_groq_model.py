"""Both Groq callers share one default, and it is a model Groq still serves."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from agents.groq_model import DEFAULT_GROQ_MODEL, groq_model

ROOT = Path(__file__).resolve().parents[1]
RETIRED = "llama-3.3-70b-versatile"


@pytest.mark.parametrize(("value", "expected"), [(None, DEFAULT_GROQ_MODEL), ("  ", DEFAULT_GROQ_MODEL), ("other/model", "other/model")])
def test_groq_model_setting(monkeypatch, value, expected) -> None:
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    if value is not None:
        monkeypatch.setenv("GROQ_MODEL", value)
    assert groq_model() == expected


def test_the_default_is_not_the_retired_model() -> None:
    assert DEFAULT_GROQ_MODEL != RETIRED


def test_inventory_agent_uses_the_shared_default() -> None:
    # A fresh process, because agent.py reads the setting on import. A blank
    # value also stops a local .env from supplying one.
    import os

    env = {**os.environ, "GROQ_MODEL": ""}
    out = subprocess.run(
        [sys.executable, "-c", "import agent; print(agent.GROQ_MODEL)"],
        cwd=ROOT, env=env, capture_output=True, text=True, check=True,
    )
    assert out.stdout.strip() == DEFAULT_GROQ_MODEL


def test_supplier_summary_uses_the_shared_default(monkeypatch) -> None:
    from agents.supplier_approval.groq_client import maybe_refine_summary

    seen: list[str] = []

    class FakeOpenAI:
        def __init__(self, **_):
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

        def _create(self, **kwargs):
            seen.append(kwargs["model"])
            message = SimpleNamespace(content="Decision: approve\nReady for review.")
            return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    monkeypatch.setattr("openai.OpenAI", FakeOpenAI)
    monkeypatch.setenv("BRASALAND_SUPPLIER_AGENTS", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    assert maybe_refine_summary("Summary", "approve")[1] == "used"
    assert seen == [DEFAULT_GROQ_MODEL]
