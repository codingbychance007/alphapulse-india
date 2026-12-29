"""Local CLI bridge for Claude Pro (Claude Code CLI) and ChatGPT Plus (OpenAI Codex CLI) with clean auto-detection."""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
import time
from typing import Any, Dict, Optional, Tuple

from app.config import get_settings
from app.models.schemas import AgentEnvironmentStatus

logger = logging.getLogger(__name__)

EXTRA_BIN_DIRS = [
    "/opt/homebrew/bin",
    "/usr/local/bin",
    os.path.expanduser("~/.local/bin"),
    os.path.expanduser("~/.npm-global/bin"),
]


def _find_binary(name: str) -> Optional[str]:
    found = shutil.which(name)
    if found:
        return found
    for d in EXTRA_BIN_DIRS:
        candidate = os.path.join(d, name)
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def get_agent_environment_status() -> AgentEnvironmentStatus:
    settings = get_settings()
    claude_path = _find_binary(settings.claude_cli_bin) if settings.enable_claude_cli else None
    codex_path = _find_binary(settings.codex_cli_bin) if settings.enable_codex_cli else None

    active_parts = []
    if claude_path:
        active_parts.append("Claude Pro CLI")
    if codex_path:
        active_parts.append("ChatGPT Plus (Codex CLI)")
    if active_parts:
        active_mode = " + ".join(active_parts) + " + Quant Verifier"
        hint = "Live subscription CLIs detected and enabled for multi-agent cross-checking."
    else:
        active_mode = "Built-in Multi-Agent Quant + Adversarial Verifier (CLI Ready)"
        hint = (
            "Install `npm i -g @anthropic-ai/claude-code` (login with Claude Pro) and/or "
            "`npm i -g @openai/codex` (login with ChatGPT Plus) to upgrade agent narratives live."
        )

    return AgentEnvironmentStatus(
        claude_cli_available=bool(claude_path),
        codex_cli_available=bool(codex_path),
        claude_path=claude_path,
        codex_path=codex_path,
        active_mode=active_mode,
        setup_hint=hint,
    )


def _extract_json_block(text: str) -> Optional[Dict[str, Any]]:
    text = text.strip()
    try:
        obj = json.loads(text)
        return obj if isinstance(obj, dict) else None
    except Exception:
        pass
    decoder = json.JSONDecoder()
    for idx, ch in enumerate(text):
        if ch == "{":
            try:
                obj, _ = decoder.raw_decode(text, idx)
                if isinstance(obj, dict) and ("stance" in obj or "summary" in obj):
                    return obj
            except Exception:
                continue
    return None


def _subscription_only_env() -> Dict[str, str]:
    """Strip pay-as-you-go API keys so CLIs strictly use Claude Pro / ChatGPT Plus OAuth logins."""
    env = os.environ.copy()
    env.pop("ANTHROPIC_API_KEY", None)
    env.pop("OPENAI_API_KEY", None)
    return env


def invoke_claude_cli(prompt: str) -> Tuple[Optional[Dict[str, Any]], int, Optional[str]]:
    """Invoke Claude Code CLI (`claude -p`) read-only with tools disabled using user's Claude Pro subscription."""
    settings = get_settings()
    if not settings.enable_claude_cli:
        return None, 0, "Disabled in config"
    binary = _find_binary(settings.claude_cli_bin)
    if not binary:
        return None, 0, "Claude CLI not installed"

    start = time.time()
    try:
        proc = subprocess.run(
            [binary, "-p", prompt, "--output-format", "text", "--tools", ""],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            env=_subscription_only_env(),
            timeout=settings.cli_timeout_seconds,
        )
        ms = int((time.time() - start) * 1000)
        if proc.returncode != 0:
            err_msg = (proc.stderr or proc.stdout or "Non-zero exit").strip()[:160]
            logger.warning("Claude CLI exited %d: %s", proc.returncode, err_msg)
            return None, ms, err_msg
        parsed = _extract_json_block(proc.stdout)
        if parsed:
            return parsed, ms, None
        logger.warning("Claude CLI returned non-JSON response; falling back.")
        return None, ms, "Unparseable JSON response"
    except Exception as exc:
        logger.warning("Claude CLI invocation error: %s", exc)
        return None, int((time.time() - start) * 1000), str(exc)[:160]


def invoke_codex_cli(prompt: str) -> Tuple[Optional[Dict[str, Any]], int, Optional[str]]:
    """Invoke OpenAI Codex CLI (`codex exec`) in read-only sandbox using user's ChatGPT Plus subscription."""
    settings = get_settings()
    if not settings.enable_codex_cli:
        return None, 0, "Disabled in config"
    binary = _find_binary(settings.codex_cli_bin)
    if not binary:
        return None, 0, "Codex CLI not installed"

    start = time.time()
    try:
        proc = subprocess.run(
            [binary, "exec", "--sandbox", "read-only", "--skip-git-repo-check", prompt],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            env=_subscription_only_env(),
            timeout=settings.cli_timeout_seconds,
        )
        ms = int((time.time() - start) * 1000)
        if proc.returncode != 0:
            err_msg = (proc.stderr or proc.stdout or "Non-zero exit").strip()[:160]
            logger.warning("Codex CLI exited %d: %s", proc.returncode, err_msg)
            return None, ms, err_msg
        parsed = _extract_json_block(proc.stdout)
        if parsed:
            return parsed, ms, None
        logger.warning("Codex CLI returned non-JSON response; falling back.")
        return None, ms, "Unparseable JSON response"
    except Exception as exc:
        logger.warning("Codex CLI invocation error: %s", exc)
        return None, int((time.time() - start) * 1000), str(exc)[:160]
