"""
engine/narrative.py
The ONLY place the language model may act — and it may write prose only.

Two modes:
  * deterministic (default): a templated commentary assembled purely from the
    computed figures. No model, no network. Always firewall-clean.
  * llm (--narrative, needs ANTHROPIC_API_KEY): asks a model for commentary,
    instructed to introduce no numbers. The output is then passed through
    engine.reconcile.firewall(); any number the model invents is reported as a
    violation and the narrative is rejected. The model is structurally incapable
    of being the source of a reported figure because:
      (a) figures are computed in engine/compute.py before this runs, and
      (b) every number in the model's text is verified against that output.
"""
from __future__ import annotations

import os


def deterministic_narrative(figures: list[dict], firm: str) -> str:
    breaches = [f for f in figures if str(f.get("status")).upper() == "BREACH"]
    at_limit = [f for f in figures if str(f.get("status")).upper() == "AT LIMIT"]
    lines = [f"Compliance commentary ({firm}).",
             f"This run evaluated {len(figures)} figures against the fund guidelines."]
    if breaches:
        names = ", ".join(b["figure"] for b in breaches)
        lines.append(f"Breaches requiring escalation: {names}.")
        for b in breaches:
            lines.append(f"- {b['figure']}: reported {b['value']} against limit "
                         f"{b['limit']} (status {b['status']}).")
    else:
        lines.append("No limit breaches were detected in this run.")
    if at_limit:
        names = ", ".join(a["figure"] for a in at_limit)
        lines.append(f"Figures exactly at their limit (watch list): {names}.")
    lines.append("All figures above are reproduced verbatim from the deterministic "
                 "computation layer; this commentary introduces no new numbers.")
    return "\n".join(lines)


def llm_narrative(figures: list[dict], firm: str, model: str | None = None) -> str:
    """Best-effort LLM commentary. Returns deterministic fallback if no key/SDK."""
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        return deterministic_narrative(figures, firm)
    try:
        import anthropic
    except Exception:
        return deterministic_narrative(figures, firm)

    model = model or os.environ.get("NARRATIVE_MODEL", "claude-sonnet-4-6")
    facts = "\n".join(
        f"{f['figure']}: value={f['value']} limit={f['limit']} status={f['status']}"
        for f in figures
    )
    system = (
        "You are a compliance report narrator. Write a short prose commentary on "
        "the fund's standing. CRITICAL: do NOT introduce any number, percentage, "
        "ratio, or figure that is not already present in the facts provided. Refer "
        "to figures qualitatively where possible. Do not round, restate, or invent "
        "numbers."
    )
    try:
        client = anthropic.Anthropic(api_key=api_key)
        resp = client.messages.create(
            model=model, max_tokens=400,
            system=system,
            messages=[{"role": "user",
                       "content": f"Firm: {firm}\nComputed figures:\n{facts}\n\n"
                                  "Write the commentary."}],
        )
        return "".join(block.text for block in resp.content
                       if getattr(block, "type", None) == "text")
    except Exception as exc:  # network/auth/etc. -> safe fallback
        return deterministic_narrative(figures, firm) + \
            f"\n(LLM narrative unavailable: {type(exc).__name__})"
