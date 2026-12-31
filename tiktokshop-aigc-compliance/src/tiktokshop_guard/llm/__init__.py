"""Optional cloud multimodal auditors (Google Gemini & OpenAI-compatible Vision)."""

from __future__ import annotations

import os
from typing import Optional

from ..schemas import GeminiDeepAudit, MetadataSignals, TextSignals, VisualSignals
from .gemini_auditor import run_gemini_deep_audit
from .openai_auditor import run_openai_deep_audit


def run_cloud_deep_audit(
    provider: str,
    video_path: str,
    metadata: MetadataSignals,
    visual: VisualSignals,
    text: TextSignals,
    declared_aigc_toggle: bool = False,
    gemini_api_key: Optional[str] = None,
    gemini_model: str = "gemini-4-hydrogen",
    openai_api_key: Optional[str] = None,
    openai_model: Optional[str] = None,
    openai_base_url: Optional[str] = None,
) -> Optional[GeminiDeepAudit]:
    """Dispatch cloud multimodal inspection to Gemini, OpenAI, or auto-selected provider."""
    prov = (provider or "none").lower().strip()
    g_key = (gemini_api_key or os.environ.get("GEMINI_API_KEY", "")).strip()
    o_key = (openai_api_key or os.environ.get("OPENAI_API_KEY", "")).strip()

    if prov == "none":
        return None
    if prov == "auto":
        if g_key:
            prov = "gemini"
        elif o_key:
            prov = "openai"
        else:
            return None

    if prov == "openai":
        return run_openai_deep_audit(
            metadata=metadata,
            visual=visual,
            text=text,
            declared_aigc_toggle=declared_aigc_toggle,
            api_key=o_key,
            model_name=openai_model,
            base_url=openai_base_url,
        )

    if prov == "gemini":
        return run_gemini_deep_audit(
            video_path=video_path,
            metadata=metadata,
            text=text,
            declared_aigc_toggle=declared_aigc_toggle,
            api_key=g_key,
            model_name=gemini_model,
        )

    return None


__all__ = ["run_cloud_deep_audit", "run_gemini_deep_audit", "run_openai_deep_audit"]
