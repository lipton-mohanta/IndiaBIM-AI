
STUDIO_CSS = """
.gradio-container {
    max-width: 1360px !important;
    margin: auto !important;
    font-family: 'Segoe UI', system-ui, -apple-system, sans-serif !important;
}
.studio-hero-card {
    background: linear-gradient(135deg, rgba(234, 88, 12, 0.14), rgba(30, 41, 59, 0.75)) !important;
    border: 1px solid rgba(251, 146, 60, 0.35) !important;
    border-radius: 14px !important;
    padding: 14px 18px !important;
    margin-bottom: 10px !important;
}
.studio-action-bar {
    background: rgba(15, 23, 42, 0.65) !important;
    border: 1px solid rgba(148, 163, 184, 0.2) !important;
    border-radius: 12px !important;
    padding: 10px 12px !important;
}
button.primary {
    background: linear-gradient(90deg, #ea580c, #f97316) !important;
    border: none !important;
    color: #ffffff !important;
    font-weight: 600 !important;
    border-radius: 10px !important;
}
button.primary:hover {
    filter: brightness(1.08) !important;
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
OUTPUT_DIR = r"C:\Users\lipto\IndiaBIM-AI\output"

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
            )
        )
        out_file = os.path.join(state["run_dir"], "execution_report.json")
        with open(out_file, "w", encoding="utf-8") as f:
            json.dump(res, f, indent=2, ensure_ascii=False)
        mode_lbl = "DRY-RUN PREVIEW (No model changes)" if preview_only else "LIVE BIM MODEL BUILD"
        return (
            f"{mode_lbl}\n"
            f"Total MCP Calls: {res['total_calls']} | Failed: {res['failed_calls']}\n"
            f"Report saved to: {out_file}\n\n"
            f"{json.dumps(res.get('failures') or res.get('schedules') or {'status': 'OK'}, indent=2)[:6000]}"
        )
    except Exception as e:
        import traceback; return "EXECUTION ERROR:\n" + "".join(traceback.format_exception(e))


with gr.Blocks(css=STUDIO_CSS, title="IndiaBIM-AI Studio") as demo:
    gr.Markdown("# IndiaBIM-AI — Local Residential BIM Automation")
    gr.Markdown(f"> {DISCLAIMER_TEXT}")

    plan_state = gr.State({})

    with gr.Accordion("1. MCP Bridge & Local Model Connection", open=True):
        with gr.Row():
            endpoint_box = gr.Textbox(value=DEFAULT_ENDPOINT, label="CadCraft MCP Endpoint")
            token_box = gr.Textbox(
                value="",
                type="password",
                placeholder="Leave blank if CADCRAFT_MCP_TOKEN env var is set",
                label="Bearer Token (Optional Override — Never Logged)",
            )
            model_box = gr.Dropdown(
                choices=["cadcraft-qwen", "qwen3.5:4b"],
                value="cadcraft-qwen",
                label="Local Ollama Model",
            )
        with gr.Row():
            test_btn = gr.Button("Test MCP Bridge (Read-Only Preflight)")
            conn_status = gr.Textbox(label="Bridge Status", interactive=False, lines=2)
        test_btn.click(ui_test_connection, inputs=[endpoint_box, token_box], outputs=[conn_status])

    with gr.Row():
        with gr.Column(scale=3):
            chatbot = gr.Chatbot(height=380, label="Architectural Design Assistant")
            msg_box = gr.Textbox(
                placeholder="e.g., Design a two-storey 3-bedroom house on a 30 ft x 40 ft plot, with a living room, kitchen, bathrooms, staircase, doors, windows, and a terrace.",
                label="Describe Your House",
            )
            ref_img_box = gr.Image(
                type="filepath",
                format="jpg",
                sources=["upload"],
                height=180,
                label="Reference Floor Plan / Elevation JPG (Optional)",
            )
            with gr.Row():
                vastu_chk = gr.Checkbox(label="Apply Optional Vastu Zoning (Safety/NBC overrides)", value=False)
                facing_dd = gr.Dropdown(choices=["East", "North", "West", "South"], value="East", label="Plot Facing")
                send_btn = gr.Button("Plan Only (Preview JSON)", variant="secondary")
                one_stop_btn = gr.Button("One-Stop Prompt -> Build 3D BIM", variant="primary")

        with gr.Column(scale=2):
            with gr.Tabs():
                with gr.Tab("Validated Spec JSON"):
                    spec_json_box = gr.Code(language="json", label="House Specification")
                with gr.Tab("Parametric Geometry (mm)"):
                    plan_json_box = gr.Code(language="json", label="Deterministic Geometry")

    with gr.Row():
        furniture_chk = gr.Checkbox(label="Include Starter Furniture", value=True)
        preview_btn = gr.Button("Dry-Run Preview in BimCraft (Safe)")
        build_btn = gr.Button("Build 3D BIM Model in BimCraft", variant="stop")

    exec_output = gr.Textbox(label="BIM Execution & Schedule Output", lines=10, interactive=False)



    send_btn.click(
        ui_plan_house,
        inputs=[msg_box, chatbot, model_box, vastu_chk, facing_dd, ref_img_box],
        outputs=[chatbot, spec_json_box, plan_json_box, plan_state],
    )
    msg_box.submit(
        ui_plan_house,
        inputs=[msg_box, chatbot, model_box, vastu_chk, facing_dd, ref_img_box],
        outputs=[chatbot, spec_json_box, plan_json_box, plan_state],
    )
    preview_btn.click(
        lambda st, ep, tk, fu: ui_execute_bim(st, ep, tk, True, fu),
        inputs=[plan_state, endpoint_box, token_box, furniture_chk],
        outputs=[exec_output],
    )
    build_btn.click(
        lambda st, ep, tk, fu: ui_execute_bim(st, ep, tk, False, fu),
        inputs=[plan_state, endpoint_box, token_box, furniture_chk],
        outputs=[exec_output],
    )

    def _run_one_stop(prompt_text, ep, tk, fu):
        out = build_from_prompt(
            prompt=prompt_text or "",
            endpoint=(ep or "").strip() or "http://127.0.0.1:47615/mcp",
            token=(tk or "").strip() or None,
            preview_only=False,
            place_furniture=bool(fu),
        )
        res = out.get("result") or {}
        log = res.get("log") or []
        failed = sum(1 for item in log if not item.get("ok", False))
        report_path = res.get("report_path") or res.get("output_dir") or "output"
        return (
            f"Spec: {out.get('spec')}\n"
            f"Total MCP Calls: {len(log)} | Failed: {failed}\n"
            f"Report: {report_path}"
        )

    one_stop_btn.click(
        _run_one_stop,
        inputs=[msg_box, endpoint_box, token_box, furniture_chk],
        outputs=[exec_output],
    )


DEFAULT_ENDPOINT = globals().get("DEFAULT_ENDPOINT") or "http://127.0.0.1:47615/mcp"

if __name__ == "__main__":
    demo.launch(server_name="127.0.0.1", server_port=7860, inbrowser=True)
