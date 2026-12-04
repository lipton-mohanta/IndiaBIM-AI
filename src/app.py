
STUDIO_CSS = """
*, *::before, *::after {
    box-sizing: border-box;
}
html, body {
    overflow-x: hidden !important;
}
.gradio-container {
    width: 100% !important;
    max-width: min(1480px, 100vw) !important;
    margin: 0 auto !important;
    padding: clamp(8px, 1.4vw, 18px) clamp(10px, 1.8vw, 22px) !important;
    font-family: 'Segoe UI', system-ui, -apple-system, sans-serif !important;
    background: #0b1021 !important;
    overflow-x: hidden !important;
    overflow-wrap: anywhere !important;
}
.studio-header {
    background: linear-gradient(135deg, #140c06 0%, #2d1b12 55%, #1a120c 100%) !important;
    border: 1px solid #5d4037 !important;
    border-radius: 12px !important;
    padding: clamp(10px, 1.4vh, 16px) clamp(14px, 2vw, 22px) !important;
    margin: 4px 0 8px 0 !important;
    color: #f5ead6 !important;
}
.brand {
    font-size: clamp(18px, 2vw, 24px) !important;
    font-weight: 800 !important;
    letter-spacing: clamp(1px, 0.15vw, 2px) !important;
    text-transform: uppercase !important;
    color: #f5ead6 !important;
    margin: 0 !important;
}
.subtitle {
    font-size: clamp(11px, 1.1vw, 13px) !important;
    opacity: 0.85 !important;
    letter-spacing: 0.5px !important;
    color: #d7c8b0 !important;
    margin: 4px 0 0 0 !important;
}
.vastu-strip {
    background: #121812 !important;
    border: 1px solid #3d5a3d !important;
    border-radius: 10px !important;
    padding: clamp(8px, 1vh, 12px) clamp(10px, 1.5vw, 16px) !important;
    margin: 4px 0 10px 0 !important;
    color: #e8f0e4 !important;
    display: flex !important;
    flex-wrap: wrap !important;
    gap: clamp(8px, 1vw, 14px) !important;
    align-items: center !important;
    font-size: clamp(12px, 1.05vw, 13.5px) !important;
    overflow-wrap: anywhere !important;
}
.vastu-cell {
    display: flex !important;
    align-items: center !important;
    gap: 6px !important;
    border-right: 1px solid #3d5a3d !important;
    padding-right: clamp(8px, 1vw, 14px) !important;
    min-width: 0 !important;
}
.vastu-cell:last-child {
    border: none !important;
    padding-right: 0 !important;
}
.vastu-label {
    color: #8fb08f !important;
    font-size: clamp(10px, 0.9vw, 11px) !important;
    text-transform: uppercase !important;
    letter-spacing: 0.5px !important;
}
.vastu-value {
    font-weight: 700 !important;
    color: #e8f0e4 !important;
}
.vastu-facing {
    color: #f5ead6 !important;
}
.compass {
    margin-left: auto !important;
    font-weight: 800 !important;
    font-size: clamp(12px, 1.05vw, 13.5px) !important;
    color: #f5ead6 !important;
    border: 1px solid #5d4037 !important;
    padding: 4px 10px !important;
    border-radius: 8px !important;
    background: #1d2a1d !important;
}
.studio-main-row {
    gap: clamp(10px, 1.5vw, 16px) !important;
    align-items: stretch !important;
}
.studio-panel {
    min-width: 0 !important;
    background: linear-gradient(180deg, #111827, #0f172a) !important;
    border: 1px solid #334155 !important;
    border-radius: 12px !important;
    padding: clamp(10px, 1.4vw, 16px) !important;
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.4) !important;
    overflow-wrap: anywhere !important;
}
.chat-feed {
    height: clamp(220px, 34dvh, 420px) !important;
    max-height: 45vh !important;
}
.ref-upload {
    max-height: clamp(110px, 16dvh, 170px) !important;
}
.views-row {
    gap: clamp(8px, 1vw, 12px) !important;
}
.view-card {
    min-width: 0 !important;
    border: 1px solid #334155 !important;
    border-radius: 10px !important;
    background: #020617 !important;
    overflow: hidden !important;
    height: clamp(180px, 26dvh, 300px) !important;
}
.view-card img {
    max-height: 100% !important;
    max-width: 100% !important;
    object-fit: contain !important;
}
button.primary {
    background: linear-gradient(90deg, #ea580c, #f97316) !important;
    border: none !important;
    color: #ffffff !important;
    font-weight: 600 !important;
    border-radius: 10px !important;
}
button.primary:hover {
    filter: brightness(1.10) !important;
}
.mono, .mono textarea, .mono pre {
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace !important;
    overflow-wrap: anywhere !important;
    word-break: break-word !important;
}
@media (max-width: 1100px) {
    .studio-main-row {
        flex-direction: column !important;
    }
    .studio-panel {
        width: 100% !important;
        flex: 1 1 100% !important;
    }
    .chat-feed {
        height: clamp(200px, 30dvh, 340px) !important;
    }
}
@media (max-width: 768px) {
    .views-row {
        flex-direction: column !important;
    }
    .vastu-cell {
        border-right: none !important;
        padding-right: 0 !important;
    }
    .compass {
        margin-left: 0 !important;
    }
    .view-card {
        height: clamp(160px, 24dvh, 240px) !important;
    }
}
"""

def save_token(token: str):
    import os
    val = (token or '').strip()
    if val:
        os.environ['CADCRAFT_MCP_TOKEN'] = val
        os.environ['BIMCRAFT_MCP_TOKEN'] = val
    return val

DEFAULT_ENDPOINT = "http://127.0.0.1:47615/mcp"
try:
    from cadcraft_adapter import DEFAULT_ENDPOINT as _CC_ENDPOINT
    if _CC_ENDPOINT:
        DEFAULT_ENDPOINT = _CC_ENDPOINT
except ImportError:
    try:
        from src.cadcraft_adapter import DEFAULT_ENDPOINT as _CC_ENDPOINT
        if _CC_ENDPOINT:
            DEFAULT_ENDPOINT = _CC_ENDPOINT
    except ImportError:
        pass

r"""
Local Browser AI Interface (Gradio) for IndiaBIM-AI.
Connects to local Ollama + CadCraft Studio MCP Bridge.
"""
import asyncio
import json
import os
import re
import shutil
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from urllib import request as url_request

import gradio as gr
from openai import OpenAI
from PIL import Image

from bim_core import (
    DISCLAIMER_TEXT,
    check_missing_info,
    generate_parametric_plan,
    validate_and_normalize_spec,
)
from cadcraft_adapter import CadCraftAdapter
try:
    from prompt_studio import build_from_prompt
except ImportError:
    from src.prompt_studio import build_from_prompt, DEFAULT_ENDPOINT, resolve_token, save_token

OLLAMA_BASE_URL = "http://127.0.0.1:11434/v1"
OLLAMA_HOST_URL = "http://127.0.0.1:11434"
FALLBACK_OLLAMA_MODELS = ["cadcraft-qwen", "gemma4:12b", "qwen2.5-coder:3b"]
OUTPUT_DIR = r"C:\Users\lipto\IndiaBIM-AI\output"


def fetch_ollama_models(ollama_url: str = OLLAMA_HOST_URL, timeout_sec: float = 1.5) -> List[str]:
    """Query local Ollama /api/tags with a fast timeout and safe fallback list."""
    try:
        req = url_request.Request(f"{ollama_url.rstrip('/')}/api/tags", method="GET")
        with url_request.urlopen(req, timeout=timeout_sec) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        names = [
            str(m["name"]).strip()
            for m in (payload.get("models") or [])
            if isinstance(m, dict) and m.get("name")
        ]
        if names:
            seen = set()
            return [n for n in names if not (n in seen or seen.add(n))]
    except Exception:
        pass
    return list(FALLBACK_OLLAMA_MODELS)


def ui_refresh_models(current_model: Optional[str]) -> Any:
    """Refresh installed local Ollama models for the dropdown."""
    models = fetch_ollama_models()
    selected = current_model if current_model in models else models[0]
    return gr.update(choices=models, value=selected)

SYSTEM_PROMPT = r"""You are an Indian residential architecture & BIM specification parser.
Extract the user's house requirements into a strict JSON object with these keys ONLY:
{
  "project_name": "string",
  "plot_width_ft": number or null,
  "plot_depth_ft": number or null,
  "storeys": integer or null,
  "bedrooms": integer or null,
  "bathrooms": integer or null,
  "has_living": boolean,
  "has_kitchen": boolean,
  "has_staircase": boolean,
  "has_terrace": boolean,
  "vastu_enabled": boolean,
  "plot_facing": "North" | "South" | "East" | "West",
  "assumptions": ["list of any assumptions made"]
}
Rules:
- Never invent raw geometry coordinates.
- If plot width/depth, storeys, or bedrooms are missing, set them to null.
- Convert metres to feet if needed (1 m = 3.28084 ft).
- Return ONLY valid JSON."""


def _append_turn(history: List[Dict[str, str]], user_msg: str, bot_msg: str) -> List[Dict[str, str]]:
    updated = list(history or [])
    updated.append({"role": "user", "content": user_msg})
    updated.append({"role": "assistant", "content": bot_msg})
    return updated


def _describe_ref_image(ref_image_path: Optional[str]) -> Tuple[Optional[str], Dict[str, Any]]:
    if not ref_image_path or not os.path.exists(ref_image_path):
        return None, {}
    fname = os.path.basename(ref_image_path)
    info: Dict[str, Any] = {"source_path": ref_image_path, "filename": fname}
    try:
        with Image.open(ref_image_path) as im:
            info["format"] = im.format or "JPEG"
            info["width_px"], info["height_px"] = im.size
    except Exception:
        pass
    dims_note = f" ({info['width_px']}x{info['height_px']} px)" if "width_px" in info else ""
    return f"[Reference JPG attached: {fname}{dims_note}]", info


def _fallback_parse(prompt: str, ref_summary: Optional[str] = None) -> Dict[str, Any]:
    low = prompt.lower()
    dims = re.findall(r"(\d+(?:\.\d+)?)\s*(?:ft|feet|')\s*[x×by-]\s*(\d+(?:\.\d+)?)\s*(?:ft|feet|')?", low)
    w_ft = float(dims[0][0]) if dims else None
    d_ft = float(dims[0][1]) if dims else None

    storeys = None
    if any(k in low for k in ["single-storey", "single storey", "one-storey", "one storey", "1 storey", "g+0"]):
        storeys = 1
    elif any(k in low for k in ["two-storey", "two storey", "2-storey", "2 storey", "duplex", "g+1"]):
        storeys = 2
    elif any(k in low for k in ["three-storey", "three storey", "3-storey", "3 storey", "g+2"]):
        storeys = 3
    else:
        m_st = re.search(r"(\d+)\s*[-\s]*stor(?:ey|ies)", low)
        if m_st:
            storeys = int(m_st.group(1))

    m_bed = re.search(r"(\d+)\s*[-\s]*(?:bedroom|bhk)", low)
    bedrooms = int(m_bed.group(1)) if m_bed else None

    assumptions = ["Parsed via fast local fallback after Ollama timeout/unavailable."]
    if ref_summary:
        assumptions.append(f"Visual reference noted for manual review: {ref_summary}")

    return {
        "project_name": f"House_{int(w_ft or 30)}x{int(d_ft or 40)}_G+{(storeys or 2)-1}",
        "plot_width_ft": w_ft,
        "plot_depth_ft": d_ft,
        "storeys": storeys,
        "bedrooms": bedrooms,
        "bathrooms": max(2, bedrooms or 3),
        "has_living": "living" in low or True,
        "has_kitchen": "kitchen" in low or True,
        "has_staircase": "stair" in low or (storeys or 2) > 1,
        "has_terrace": "terrace" in low or True,
        "vastu_enabled": "vastu" in low,
        "plot_facing": "North" if "north" in low else ("South" if "south" in low else ("West" if "west" in low else "East")),
        "assumptions": assumptions,
        "_model_used": "local-rule-fallback",
    }


def parse_with_ollama(prompt: str, model_choice: str, ref_summary: Optional[str] = None) -> Dict[str, Any]:
    effective_prompt = f"{prompt}\n{ref_summary}" if ref_summary else prompt
    client = OpenAI(base_url=OLLAMA_BASE_URL, api_key="ollama", timeout=25.0)
    models = [model_choice, "qwen3.5:4b", "cadcraft-qwen"]
    seen = set()
    ordered_models = [m for m in models if m and not (m in seen or seen.add(m))]

    for m in ordered_models:
        try:
            resp = client.chat.completions.create(
                model=m,
                temperature=0.1,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": effective_prompt},
                ],
            )
            data = json.loads(resp.choices[0].message.content or "{}")
            if ref_summary:
                data.setdefault("assumptions", []).append(f"Visual reference noted: {ref_summary}")
            data["_model_used"] = m
            return data
        except Exception:
            continue
    return _fallback_parse(prompt, ref_summary=ref_summary)


def ui_test_connection(endpoint: str, token_input: str) -> str:
    try:
        if token_input and token_input.strip(): save_token(token_input)
        adapter = CadCraftAdapter(endpoint=endpoint, token=token_input or None)
        res = asyncio.run(adapter.read_only_preflight())
        return (
            f"CONNECTED OK | Tools: {res['tool_count']} | Server: {res['server_info']}\n"
            f"Windows: {json.dumps(res['windows'], ensure_ascii=False)}"
        )
    except Exception as e:
        return f"CONNECTION FAILED: {e}"


def _fill_missing_plot_dims(spec_dict: dict, prompt_text: str) -> dict:
    if not isinstance(spec_dict, dict):
        return spec_dict
    if spec_dict.get("plot_width_ft") is None or spec_dict.get("plot_depth_ft") is None:
        m = re.search(r"(\d+(?:\.\d+)?)\s*(?:ft|feet|')?\s*(?:x|\*|by)\s*(\d+(?:\.\d+)?)\s*(?:ft|feet|')?", (prompt_text or "").lower())
        if m:
            spec_dict["plot_width_ft"] = float(m.group(1))
            spec_dict["plot_depth_ft"] = float(m.group(2))
    return spec_dict

def ui_plan_house(
    message: str,
    history: List[Dict[str, str]],
    model_name: str,
    vastu_override: bool,
    facing: str,
    ref_image: Optional[str],
) -> Tuple[List[Dict[str, str]], str, str, Dict[str, Any]]:
    ref_summary, ref_info = _describe_ref_image(ref_image)
    if not message.strip() and not ref_summary:
        return history or [], "", "", {}

    effective_msg = message.strip() or "Design a residential house based on the uploaded reference JPG."
    display_user_msg = f"{effective_msg}\n{ref_summary}" if ref_summary else effective_msg

    raw = parse_with_ollama(effective_msg, model_name, ref_summary=ref_summary)

    if vastu_override:
        raw["vastu_enabled"] = True
    if facing:
        raw["plot_facing"] = facing

    missing = check_missing_info(raw)
    if missing:
        q_text = "Before generating geometry, please specify:\n" + "\n".join(f"- {m}" for m in missing)
        return _append_turn(history, display_user_msg, q_text), json.dumps(raw, indent=2), "", {}

    spec, notes = validate_and_normalize_spec(raw)
    plan = generate_parametric_plan(spec)

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = os.path.join(OUTPUT_DIR, f"{spec.project_name}_{ts}")
    os.makedirs(run_dir, exist_ok=True)

    saved_ref_path: Optional[str] = None
    if ref_info.get("source_path") and os.path.exists(ref_info["source_path"]):
        ext = os.path.splitext(ref_info["filename"] or "reference.jpg")[1] or ".jpg"
        saved_ref_path = os.path.join(run_dir, f"reference{ext.lower()}")
        shutil.copy2(ref_info["source_path"], saved_ref_path)
        ref_info["saved_in_run_dir"] = saved_ref_path

    spec_dict = spec.to_dict()
    if ref_info:
        spec_dict["reference_image"] = ref_info
        plan["reference_image"] = ref_info

    with open(os.path.join(run_dir, "house_specification.json"), "w", encoding="utf-8") as f:
        json.dump(spec_dict, f, indent=2, ensure_ascii=False)
    with open(os.path.join(run_dir, "parametric_geometry_plan.json"), "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=2, ensure_ascii=False)

    lines = [
        f"**Parametric Plan Ready** (parsed via `{raw.get('_model_used')}`)",
        f"- **Plot:** {spec.plot_width_ft} ft x {spec.plot_depth_ft} ft ({plan['plot_mm']['width']} x {plan['plot_mm']['depth']} mm)",
        f"- **Storeys:** {spec.storeys} + Terrace ({'Yes' if spec.has_terrace else 'No'}) | **Vastu:** {'Enabled (advisory)' if spec.vastu_enabled else 'Off'}",
    ]
    if saved_ref_path:
        lines.append(f"- **Reference JPG:** Saved to `{saved_ref_path}`")
    for st in plan["storeys"]:
        rms = ", ".join(f"{r['name']} ({r['area_sqm']} m2)" for r in st["rooms"])
        lines.append(f"- **{st['level_name']}:** {rms}")
    if notes or plan["nbc_warnings"]:
        lines.append("\n**NBC 2016 / Engineering Notes:**")
        for n in notes + plan["nbc_warnings"]:
            lines.append(f"- {n}")
    lines.append(f"\nSaved JSON files to `{run_dir}`.\nReview the plan, then click **Dry-Run Preview** or **Build 3D BIM Model**.")

    return (
        _append_turn(history, display_user_msg, "\n".join(lines)),
        json.dumps(spec_dict, indent=2),
        json.dumps(plan, indent=2),
        {"plan": plan, "run_dir": run_dir},
    )


def ui_execute_bim(
    state: Dict[str, Any],
    endpoint: str,
    token_input: str,
    preview_only: bool,
    place_furniture: bool,
    model_name: Optional[str] = None,
) -> str:
    if not state or "plan" not in state:
        return "No parametric plan generated yet. Describe a house in the chat first."
    try:
        if token_input and token_input.strip(): save_token(token_input)
        adapter = CadCraftAdapter(endpoint=endpoint, token=token_input or None)
        res = asyncio.run(
            adapter.execute_parametric_plan(
                plan=state["plan"],
                preview_only=preview_only,
                place_furniture=place_furniture,
                run_dir=state.get("run_dir"),
            )
        )
        out_file = os.path.join(state["run_dir"], "execution_report.json")
        with open(out_file, "w", encoding="utf-8") as f:
            json.dump(res, f, indent=2, ensure_ascii=False)
        mode_lbl = "DRY-RUN PREVIEW (No model changes)" if preview_only else "LIVE BIM MODEL BUILD"
        run_dir = state.get("run_dir") or ""
        views_note = ""
        if run_dir:
            views_note = (
                f"Captured views: {os.path.join(run_dir, 'plan_view.png')} / "
                f"{os.path.join(run_dir, 'view_3d.png')}\n"
            )
        model_lbl = state.get("model") or model_name or "local-rule-parser"
        return (
            f"{mode_lbl}\n"
            f"Model: {model_lbl}\n"
            f"Total MCP Calls: {res['total_calls']} | Failed: {res['failed_calls']}\n"
            f"Report saved to: {out_file}\n"
            f"{views_note}"
            f"{json.dumps(res.get('failures') or res.get('schedules') or {'status': 'OK'}, indent=2)[:6000]}"
        )
    except Exception as e:
        import traceback; return "EXECUTION ERROR:\n" + "".join(traceback.format_exception(e))


def _vastu_html(spec: Dict[str, Any], plan: Dict[str, Any]) -> str:
    width = spec.get("plot_width_ft") or 0
    depth = spec.get("plot_depth_ft") or 0
    facing = spec.get("plot_facing") or spec.get("facing") or "\u2014"
    vastu_enabled = bool(spec.get("vastu_enabled") if "vastu_enabled" in spec else spec.get("vastu"))
    nbc_warnings = plan.get("nbc_warnings") or []
    nbc_ok = len(nbc_warnings) == 0
    nbc_status = "All clear" if nbc_ok else f"{len(nbc_warnings)} warning(s)"
    vastu_status = "Enabled" if vastu_enabled else "Off"
    arrows = {"North": "\u2191 N", "South": "\u2193 S", "East": "\u2192 E", "West": "\u2190 W"}
    facing_cue = arrows.get(facing, facing)
    return (
        "<div class='vastu-strip'>"
        f"<div class='vastu-cell'><span class='vastu-label'>Plot</span><span class='vastu-value'>{width:g} ft</span> <span class='vastu-value'>x</span> <span class='vastu-value'>{depth:g} ft</span></div>"
        f"<div class='vastu-cell'><span class='vastu-label'>Facing</span><span class='vastu-value vastu-facing'>{facing}</span> <span class='vastu-value'>{facing_cue}</span></div>"
        f"<div class='vastu-cell'><span class='vastu-label'>Vastu</span><span class='vastu-value'>{vastu_status}</span></div>"
        f"<div class='vastu-cell'><span class='vastu-label'>NBC 2016</span><span class='vastu-value'>{nbc_status}</span></div>"
        "<div class='compass'>N \u2191</div>"
        "</div>"
    )


with gr.Blocks(title="IndiaBIM-AI Studio") as demo:
    plan_state = gr.State({})
    vastu_state = gr.State({})

    gr.HTML(
        """<div class="studio-header">
          <div class="brand">IndiaBIM-AI</div>
          <div class="subtitle">Architectural Studio  •  Parametric BIM  •  Vastu-NBC 2016</div>
        </div>"""
    )

    vastu_panel = gr.HTML(
        value="<div class='vastu-strip'><div class='vastu-cell'><span class='vastu-label'>Status</span><span class='vastu-value'>No plan generated yet</span></div></div>",
        label="Vastu &amp; NBC 2016 Summary",
    )

    with gr.Accordion("Connection & Model Settings", open=False):
        gr.Markdown("Configure the CadCraft MCP Bridge endpoint, bearer token, and local Ollama model used for live builds.")
        initial_models = fetch_ollama_models()
        with gr.Row(equal_height=False):
            endpoint_box = gr.Textbox(value=DEFAULT_ENDPOINT, label="CadCraft MCP Endpoint", scale=4, min_width=220)
            token_box = gr.Textbox(
                value="",
                type="password",
                placeholder="Leave blank if CADCRAFT_MCP_TOKEN env var is set",
                label="Bearer Token (Optional Override — Never Logged)",
                scale=3,
                min_width=200,
            )
            model_box = gr.Dropdown(
                choices=initial_models,
                value=initial_models[0],
                allow_custom_value=True,
                label="Local Ollama Model",
                scale=2,
                min_width=180,
            )
            refresh_models_btn = gr.Button("Refresh Models", size="sm", scale=1, min_width=130)
        refresh_models_btn.click(ui_refresh_models, inputs=[model_box], outputs=[model_box])
        with gr.Row(equal_height=False):
            test_btn = gr.Button("Test MCP Bridge (Read-Only Preflight)", scale=1)
            conn_status = gr.Textbox(label="Bridge Status", interactive=False, lines=2, scale=3)
        test_btn.click(ui_test_connection, inputs=[endpoint_box, token_box], outputs=[conn_status])

    with gr.Row(equal_height=False, elem_classes=["studio-main-row"]):
        with gr.Column(scale=1, min_width=300, elem_classes=["studio-panel"]):
            gr.Markdown("### Design Chat")
            chat_bot = gr.Chatbot(label="IndiaBIM-AI Chat", elem_classes=["chat-feed"])
            with gr.Row(equal_height=False):
                chat_in = gr.Textbox(
                    label="Chat Prompt",
                    placeholder="Describe your house (e.g. G+1 30x40 ft East-facing Vastu home), then send to build.",
                    scale=4,
                    min_width=200,
                )
                chat_send = gr.Button("Send and Build", variant="primary", scale=1, min_width=130)
            ref_img_box = gr.Image(
                type="filepath",
                format="jpg",
                sources=["upload"],
                height=140,
                label="Reference Floor Plan / Elevation JPG (Optional)",
                elem_classes=["ref-upload"],
            )
            furniture_chk = gr.Checkbox(label="Include Starter Furniture", value=True)
            vastu_auto_chk = gr.Checkbox(label="Vastu Auto-Placement (Borewell, Tanks, Piping & Septic/Latrine)", value=True)
            with gr.Row(equal_height=False):
                preview_btn = gr.Button("Dry-Run Preview in BimCraft (Safe)", scale=1, min_width=160)
                build_btn = gr.Button("Build 3D BIM Model in BimCraft", variant="stop", scale=1, min_width=160)

        with gr.Column(scale=1, min_width=300, elem_classes=["studio-panel"]):
            gr.Markdown("### Live Views")
            with gr.Row(equal_height=False, elem_classes=["views-row"]):
                plan_view_image = gr.Image(
                    label="2D Floor Plan View",
                    interactive=False,
                    scale=1,
                    min_width=180,
                    elem_classes=["view-card"],
                )
                view_3d_image = gr.Image(
                    label="3D Dollhouse / Exterior View",
                    interactive=False,
                    scale=1,
                    min_width=180,
                    elem_classes=["view-card"],
                )
            with gr.Tabs():
                with gr.Tab("Execution Summary"):
                    exec_output = gr.Textbox(label="Execution Summary", interactive=False, lines=9, elem_classes=["mono"])
                with gr.Tab("Plan JSON"):
                    plan_json_box = gr.Code(language="json", label="Plan JSON")
                with gr.Tab("BOQ / BBS Schedules"):
                    boq_box = gr.Code(language="json", label="BOQ / BBS Schedules")

    def _extract_msg_text(content: Any) -> str:
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            parts = []
            for item in content:
                if isinstance(item, dict) and "text" in item:
                    parts.append(str(item["text"]))
                else:
                    parts.append(str(item))
            return " ".join(parts)
        return str(content)

    def _execute_prompt_build(
        full_prompt: str,
        ep: str,
        tok: str,
        fu: bool,
        vastu_auto: bool,
        ref_info: Dict[str, Any],
        model_name: Optional[str],
        preview_only: bool,
    ) -> Tuple[str, Optional[str], Optional[str], str, str, Dict[str, Any], str]:
        if tok and tok.strip():
            save_token(tok)
        ep_clean = (ep or "").strip() or DEFAULT_ENDPOINT
        tok_clean = (tok or "").strip() or None
        selected_model = (model_name or "").strip() or FALLBACK_OLLAMA_MODELS[0]

        os.makedirs(OUTPUT_DIR, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        run_dir = os.path.join(OUTPUT_DIR, f"chat_build_{ts}")
        os.makedirs(run_dir, exist_ok=True)

        out = build_from_prompt(
            full_prompt,
            endpoint=ep_clean,
            token=tok_clean,
            preview_only=preview_only,
            place_furniture=bool(fu),
            model=selected_model,
        )
        spec = out.get("spec") or {}
        spec["vastu_auto_placement"] = bool(vastu_auto)
        plan = out.get("plan") or {}
        model_used = spec.get("_model_used") or selected_model
        vastu_html = _vastu_html(spec, plan)
        res = out.get("result") or {}
        log = res.get("log") or []
        failed = sum(1 for item in log if not item.get("ok", False))

        if ref_info.get("source_path") and os.path.exists(ref_info["source_path"]):
            ext = os.path.splitext(ref_info["filename"] or "reference.jpg")[1] or ".jpg"
            saved_ref = os.path.join(run_dir, f"reference{ext.lower()}")
            shutil.copy2(ref_info["source_path"], saved_ref)
            ref_info["saved_in_run_dir"] = saved_ref
            spec["reference_image"] = ref_info
            plan["reference_image"] = ref_info

        with open(os.path.join(run_dir, "house_specification.json"), "w", encoding="utf-8") as f:
            json.dump(spec, f, indent=2, ensure_ascii=False)
        with open(os.path.join(run_dir, "parametric_geometry_plan.json"), "w", encoding="utf-8") as f:
            json.dump(plan, f, indent=2, ensure_ascii=False)
        out_file = os.path.join(run_dir, "execution_report.json")
        with open(out_file, "w", encoding="utf-8") as f:
            json.dump(res, f, indent=2, ensure_ascii=False)

        if res.get("ok"):
            try:
                _cap_adapter = CadCraftAdapter(endpoint=ep_clean, token=tok_clean)
                asyncio.run(_cap_adapter.capture_views(plan, run_dir))
            except Exception:
                pass

        mode_lbl = "DRY-RUN PREVIEW (No model changes)" if preview_only else "LIVE BIM MODEL BUILD"
        summary = (
            f"{mode_lbl}\n"
            f"Model: {model_used} (selected: {selected_model})\n"
            f"Plot: {spec.get('plot_width_ft')}x{spec.get('plot_depth_ft')} ft, "
            f"{spec.get('storeys')} storeys, facing {spec.get('facing')}, "
            f"vastu={spec.get('vastu')}, roof={spec.get('roof_style')}\n"
            f"Total MCP Calls: {len(log)} | Failed: {failed}\n"
            f"Report saved to: {out_file}\n"
            f"Views: plan_view.png + view_3d.png in {run_dir}"
        )
        plan_img = os.path.join(run_dir, "plan_view.png")
        view3d_img = os.path.join(run_dir, "view_3d.png")
        return (
            summary,
            plan_img if os.path.exists(plan_img) else None,
            view3d_img if os.path.exists(view3d_img) else None,
            json.dumps(plan, indent=2),
            json.dumps(res.get("schedules") or {"note": "No BOQ / BBS schedules returned by MCP bridge."}, indent=2, ensure_ascii=False),
            {"plan": plan, "run_dir": run_dir, "last_prompt": full_prompt, "model": model_used},
            vastu_html,
        )

    def _chat_turn(user_msg, history, ep, tok, fu, vastu_auto, ref_image, model_name):
        hist = list(history or [])
        clean = (user_msg or "").strip()
        ref_summary, ref_info = _describe_ref_image(ref_image)
        if not clean and not ref_summary:
            return hist, "", "", None, None, gr.update(), gr.update(), gr.update(), gr.update()

        effective_msg = clean or "Design a residential house based on the uploaded reference JPG."
        display_user_msg = f"{effective_msg}\n{ref_summary}" if ref_summary else effective_msg

        turns = []
        for x in hist[-4:]:
            if isinstance(x, dict) and "role" in x and "content" in x:
                turns.append(f"{x['role']}: {_extract_msg_text(x['content'])}")
            elif isinstance(x, (list, tuple)) and len(x) >= 2:
                turns.append(f"User: {x[0]} | AI: {x[1]}")
        ctx_msg = f"{effective_msg} ({ref_summary})" if ref_summary else effective_msg
        full_prompt = (" | ".join(turns) + " | Follow-up: " + ctx_msg) if turns else ctx_msg

        try:
            summary, p_img, v3_img, p_json, boq_json, new_state, v_html = _execute_prompt_build(
                full_prompt=full_prompt,
                ep=ep,
                tok=tok,
                fu=bool(fu),
                vastu_auto=bool(vastu_auto),
                ref_info=ref_info,
                model_name=model_name,
                preview_only=False,
            )
            return (
                _append_turn(hist, display_user_msg, summary),
                "",
                summary,
                p_img,
                v3_img,
                p_json,
                boq_json,
                new_state,
                v_html,
            )
        except Exception as e:
            import traceback
            err_txt = f"EXECUTION ERROR (Model: {model_name or FALLBACK_OLLAMA_MODELS[0]}):\n" + "".join(traceback.format_exception(e))
            return (
                _append_turn(hist, display_user_msg, f"Build failed ({model_name or FALLBACK_OLLAMA_MODELS[0]}): {e}"),
                "",
                err_txt,
                None,
                None,
                gr.update(),
                gr.update(),
                gr.update(),
                gr.update(),
            )

    def _run_preview_or_build(state, user_msg, ep, tok, fu, vastu_auto, ref_image, model_name, preview_only: bool):
        clean = (user_msg or "").strip()
        ref_summary, ref_info = _describe_ref_image(ref_image)
        prior_prompt = (state or {}).get("last_prompt") if isinstance(state, dict) else None
        effective_prompt = clean or prior_prompt or (
            f"Design a residential house based on the uploaded reference JPG. ({ref_summary})" if ref_summary else ""
        )
        if effective_prompt:
            try:
                return _execute_prompt_build(
                    full_prompt=effective_prompt,
                    ep=ep,
                    tok=tok,
                    fu=bool(fu),
                    vastu_auto=bool(vastu_auto),
                    ref_info=ref_info,
                    model_name=model_name,
                    preview_only=preview_only,
                )
            except Exception as e:
                import traceback
                err_txt = f"EXECUTION ERROR (Model: {model_name or FALLBACK_OLLAMA_MODELS[0]}):\n" + "".join(traceback.format_exception(e))
                return err_txt, None, None, gr.update(), gr.update(), gr.update(), gr.update()

        msg = ui_execute_bim(state, ep, tok, preview_only, bool(fu), model_name=model_name)
        return msg, gr.update(), gr.update(), gr.update(), gr.update(), gr.update(), gr.update()

    preview_btn.click(
        fn=lambda st, msg, ep, tk, fu, vastu_auto, img, md: _run_preview_or_build(st, msg, ep, tk, fu, vastu_auto, img, md, True),
        inputs=[plan_state, chat_in, endpoint_box, token_box, furniture_chk, vastu_auto_chk, ref_img_box, model_box],
        outputs=[exec_output, plan_view_image, view_3d_image, plan_json_box, boq_box, plan_state, vastu_panel],
    )
    build_btn.click(
        fn=lambda st, msg, ep, tk, fu, vastu_auto, img, md: _run_preview_or_build(st, msg, ep, tk, fu, vastu_auto, img, md, False),
        inputs=[plan_state, chat_in, endpoint_box, token_box, furniture_chk, vastu_auto_chk, ref_img_box, model_box],
        outputs=[exec_output, plan_view_image, view_3d_image, plan_json_box, boq_box, plan_state, vastu_panel],
    )

    chat_send.click(
        fn=_chat_turn,
        inputs=[chat_in, chat_bot, endpoint_box, token_box, furniture_chk, vastu_auto_chk, ref_img_box, model_box],
        outputs=[chat_bot, chat_in, exec_output, plan_view_image, view_3d_image, plan_json_box, boq_box, plan_state, vastu_panel],
    )
    chat_in.submit(
        fn=_chat_turn,
        inputs=[chat_in, chat_bot, endpoint_box, token_box, furniture_chk, vastu_auto_chk, ref_img_box, model_box],
        outputs=[chat_bot, chat_in, exec_output, plan_view_image, view_3d_image, plan_json_box, boq_box, plan_state, vastu_panel],
    )


DEFAULT_ENDPOINT = globals().get("DEFAULT_ENDPOINT") or "http://127.0.0.1:47615/mcp"

if __name__ == "__main__":
    demo.launch(server_name="127.0.0.1", server_port=7860, inbrowser=True, css=STUDIO_CSS)
