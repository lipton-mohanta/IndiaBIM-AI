from __future__ import annotations

import inspect
import asyncio
import json
import re
from typing import Any
from urllib import error as url_error
from urllib import request as url_request

try:
    from bim_core import generate_parametric_plan
    from cadcraft_adapter import CadCraftAdapter, DEFAULT_ENDPOINT, resolve_token
except ImportError:
    from src.bim_core import generate_parametric_plan
    from src.cadcraft_adapter import CadCraftAdapter, DEFAULT_ENDPOINT, resolve_token


def parse_prompt_spec(prompt: str) -> dict[str, Any]:
    """Extract structured BIM parameters from a natural-language prompt."""
    text = (prompt or "").strip()
    lower = text.lower()

    # Plot dimensions in feet (default 30x40 ft)
    plot_w_ft, plot_d_ft = 30.0, 40.0
    dim_match = re.search(
        r"(\d+(?:\.\d+)?)\s*(?:ft|feet|')?\s*(?:x|\*|by)\s*(\d+(?:\.\d+)?)\s*(?:ft|feet|')?",
        lower,
    )
    if dim_match:
        plot_w_ft = max(10.0, min(500.0, float(dim_match.group(1))))
        plot_d_ft = max(10.0, min(500.0, float(dim_match.group(2))))

    # Storeys (1-8), supporting G+N, N-storey/story, N-floor, or BHK hints
    storeys = 2
    g_plus = re.search(r"\bg\s*\+\s*([0-7])\b", lower)
    lvl_match = re.search(r"\b([1-8])\s*(?:-|\s*)?(?:storey|story|stories|floor|floors)\b", lower)
    if g_plus:
        storeys = max(1, min(8, 1 + int(g_plus.group(1))))
    elif lvl_match:
        storeys = max(1, min(8, int(lvl_match.group(1))))
    elif "duplex" in lower and storeys < 2:
        storeys = 2
    elif "bungalow" in lower or "single floor" in lower or "1bhk" in lower:
        storeys = 1

    # Facing direction
    facing = "East"
    for direction in ("North", "South", "East", "West"):
        if re.search(rf"\b{direction.lower()}(?:\s*-?\s*facing)?\b", lower):
            facing = direction
            break

    # Vastu preference
    vastu = True
    if re.search(r"\b(?:no\s+vastu|non[-\s]*vastu|ignore\s+vastu|vastu\s+off)\b", lower):
        vastu = False

    # Roof style (flat/terrace vs sloped/hip/gable)
    roof_style = "flat"
    if any(k in lower for k in ("sloped", "slope", "pitched", "hip roof", "hipped", "gable")):
        roof_style = "sloped"
    elif any(k in lower for k in ("terrace", "flat roof", "parapet")):
        roof_style = "flat"

    # Structural, plumbing, and electrical flags
    include_footings = "no footing" not in lower and "without footing" not in lower
    include_cw_hw = not any(k in lower for k in ("no plumbing", "no pipe", "no piping"))
    include_tank_pump_heater = not any(k in lower for k in ("no tank", "no pump", "no heater", "no geyser"))
    include_electrical = not any(k in lower for k in ("no electrical", "no wiring", "no circuit"))

    return {
        "prompt": text,
        "plot_width_ft": plot_w_ft,
        "plot_depth_ft": plot_d_ft,
        "storeys": storeys,
        "facing": facing,
        "vastu": vastu,
        "roof_style": roof_style,
        "include_footings": include_footings,
        "include_cw_hw": include_cw_hw,
        "include_tank_pump_heater": include_tank_pump_heater,
        "include_electrical": include_electrical,
        "vastu_auto_placement": True,
    }


def refine_spec_with_ollama(
    spec: dict[str, Any],
    ollama_url: str = "http://127.0.0.1:11434",
    model: str = "qwen2.5-coder:3b",
    timeout_sec: float = 12.0,
) -> dict[str, Any]:
    """Optionally refine parsed fields using local Ollama; falls back silently if offline."""
    spec["_requested_model"] = model
    if not spec.get("prompt"):
        spec["_model_used"] = "local-rule-parser"
        return spec
    sys_msg = (
        "Extract JSON keys if clearly stated: plot_width_ft (float), plot_depth_ft (float), "
        "storeys (int 1..8), facing (North|South|East|West), vastu (bool), roof_style (flat|sloped). "
        "Reply with JSON only."
    )
    payload = json.dumps({
        "model": model,
        "stream": False,
        "messages": [
            {"role": "system", "content": sys_msg},
            {"role": "user", "content": spec["prompt"]},
        ],
    }).encode("utf-8")
    req = url_request.Request(
        f"{ollama_url.rstrip('/')}/api/chat",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with url_request.urlopen(req, timeout=timeout_sec) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
        content = ((raw.get("message") or {}).get("content") or "").strip()
        match = re.search(r"\{.*\}", content, re.DOTALL)
        if not match:
            spec["_model_used"] = f"local-rule-fallback (invalid JSON from {model})"
            return spec
        parsed = json.loads(match.group(0))
        if isinstance(parsed.get("storeys"), int) and 1 <= parsed["storeys"] <= 8:
            spec["storeys"] = parsed["storeys"]
        if parsed.get("facing") in {"North", "South", "East", "West"}:
            spec["facing"] = parsed["facing"]
        if isinstance(parsed.get("vastu"), bool):
            spec["vastu"] = parsed["vastu"]
        if parsed.get("roof_style") in {"flat", "sloped"}:
            spec["roof_style"] = parsed["roof_style"]
        for key in ("plot_width_ft", "plot_depth_ft"):
            if isinstance(parsed.get(key), (int, float)) and 10.0 <= float(parsed[key]) <= 500.0:
                spec[key] = float(parsed[key])
        spec["_model_used"] = model
    except (url_error.URLError, TimeoutError, ValueError, json.JSONDecodeError, OSError):
        spec["_model_used"] = f"local-rule-fallback ({model} unavailable)"
    return spec


def build_from_prompt(
    prompt: str,
    endpoint: str = DEFAULT_ENDPOINT,
    token: str | None = None,
    preview_only: bool = False,
    place_furniture: bool = True,
    use_ollama: bool = False,
    ollama_model: str = "qwen2.5-coder:3b",
    model: str | None = None,
) -> dict[str, Any]:
    """Parse a single natural-language prompt, generate the BIM plan, and execute in BimCraft."""
    selected_model = (model or "").strip() or ollama_model
    if model and model.strip():
        use_ollama = True

    spec = parse_prompt_spec(prompt)
    if use_ollama:
        spec = refine_spec_with_ollama(spec, model=selected_model)
    else:
        spec["_requested_model"] = selected_model
        spec["_model_used"] = "local-rule-parser"

    import dataclasses as _dc
    hs_cls = generate_parametric_plan.__annotations__.get("spec")
    if not isinstance(hs_cls, type):
        from bim_core import HouseSpec as hs_cls

    hs_fields = {f.name for f in _dc.fields(hs_cls)}
    ft_to_mm = 304.8
    w_mm = spec["plot_width_ft"] * ft_to_mm
    d_mm = spec["plot_depth_ft"] * ft_to_mm

    import re as _re
    _bhk_match = _re.search(r"\b([1-6])\s*bhk\b", (spec.get("prompt") or "").lower())
    _bedrooms = int(_bhk_match.group(1)) if _bhk_match else max(1, min(4, spec["storeys"] + 1))
    _bathrooms = max(1, _bedrooms)

    field_candidates = {
        "project_name": "Prompt Studio Residence",
        "plot_width_ft": spec["plot_width_ft"],
        "plot_depth_ft": spec["plot_depth_ft"],
        "storeys": spec["storeys"],
        "bedrooms": _bedrooms,
        "bathrooms": _bathrooms,
        "has_living": True,
        "has_kitchen": True,
        "has_staircase": spec["storeys"] > 1,
        "has_terrace": spec["roof_style"] == "flat",
        "vastu_enabled": spec["vastu"],
        "plot_facing": spec["facing"],
        "plot_width_mm": w_mm,
        "plot_depth_mm": d_mm,
        "width_mm": w_mm,
        "depth_mm": d_mm,
        "width_ft": spec["plot_width_ft"],
        "depth_ft": spec["plot_depth_ft"],
        "floors": spec["storeys"],
        "num_storeys": spec["storeys"],
        "facing": spec["facing"],
        "vastu": spec["vastu"],
        "apply_vastu": spec["vastu"],
        "roof_style": spec["roof_style"],
        "include_furniture": place_furniture,
        "place_furniture": place_furniture,
        "include_footings": spec.get("include_footings", True),
        "include_mep": spec.get("include_cw_hw", True),
        "include_plumbing": spec.get("include_cw_hw", True),
        "include_electrical": spec.get("include_electrical", True),
        "prompt": spec.get("prompt", ""),
    }
    init_kwargs = {k: v for k, v in field_candidates.items() if k in hs_fields}
    house_spec = hs_cls(**init_kwargs)
    plan = generate_parametric_plan(house_spec)
    plan["prompt_spec"] = spec

    adapter = CadCraftAdapter(endpoint=endpoint, token=token or resolve_token())
    coro_or_res = adapter.execute_parametric_plan(
        plan,
        preview_only=preview_only,
        place_furniture=place_furniture,
    )
    if asyncio.iscoroutine(coro_or_res):
        try:
            result = asyncio.run(coro_or_res)
        except RuntimeError:
            loop = asyncio.new_event_loop()
            try:
                result = loop.run_until_complete(coro_or_res)
            finally:
                loop.close()
    else:
        result = coro_or_res
    return {"spec": spec, "plan": plan, "result": result}
