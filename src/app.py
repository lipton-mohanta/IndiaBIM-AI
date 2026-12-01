r"""
Local Browser AI Interface (Gradio) for IndiaBIM-AI.
Connects to local Ollama + CadCraft Studio MCP Bridge.
"""
import asyncio
import json
import os
from datetime import datetime
from typing import Any, Dict, List, Tuple

import gradio as gr
from openai import OpenAI

from bim_core import (
    DISCLAIMER_TEXT,
    check_missing_info,
    generate_parametric_plan,
    validate_and_normalize_spec,
)
from cadcraft_adapter import CadCraftAdapter, DEFAULT_ENDPOINT

OLLAMA_BASE_URL = "http://127.0.0.1:11434/v1"
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "output")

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


def parse_with_ollama(prompt: str, model_choice: str) -> Dict[str, Any]:
    client = OpenAI(base_url=OLLAMA_BASE_URL, api_key="ollama")
    models = [model_choice, "cadcraft-qwen", "qwen3.5:4b"]
    seen = set()
    ordered_models = [m for m in models if m and not (m in seen or seen.add(m))]

    last_err = None
    for m in ordered_models:
        try:
            resp = client.chat.completions.create(
                model=m,
                temperature=0.1,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
            )
            data = json.loads(resp.choices[0].message.content or "{}")
            data["_model_used"] = m
            return data
        except Exception as e:
            last_err = e
    raise RuntimeError(f"Ollama error ({ordered_models}): {last_err}")


def ui_test_connection(endpoint: str, token_input: str) -> str:
    try:
        adapter = CadCraftAdapter(endpoint=endpoint, token=token_input or None)
        res = asyncio.run(adapter.read_only_preflight())
        return (
            f"CONNECTED OK | Tools: {res['tool_count']} | Server: {res['server_info']}\n"
            f"Windows: {json.dumps(res['windows'], ensure_ascii=False)}"
        )
    except Exception as e:
        return f"CONNECTION FAILED: {e}"


def ui_plan_house(
    message: str,
    history: List[Tuple[str, str]],
    model_name: str,
    vastu_override: bool,
    facing: str,
) -> Tuple[List[Tuple[str, str]], str, str, Dict[str, Any]]:
    if not message.strip():
        return history, "", "", {}

    try:
        raw = parse_with_ollama(message, model_name)
    except Exception as e:
        history.append((message, f"Ollama parsing error: {e}"))
        return history, "", "", {}

    if vastu_override:
        raw["vastu_enabled"] = True
    if facing:
        raw["plot_facing"] = facing

    missing = check_missing_info(raw)
    if missing:
        q_text = "Before generating geometry, please specify:\n" + "\n".join(f"- {m}" for m in missing)
        history.append((message, q_text))
        return history, json.dumps(raw, indent=2), "", {}

    spec, notes = validate_and_normalize_spec(raw)
    plan = generate_parametric_plan(spec)

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = os.path.join(OUTPUT_DIR, f"{spec.project_name}_{ts}")
    os.makedirs(run_dir, exist_ok=True)

    with open(os.path.join(run_dir, "house_specification.json"), "w", encoding="utf-8") as f:
        json.dump(spec.to_dict(), f, indent=2, ensure_ascii=False)
    with open(os.path.join(run_dir, "parametric_geometry_plan.json"), "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=2, ensure_ascii=False)

    lines = [
        f"**Parametric Plan Ready** (parsed via `{raw.get('_model_used')}`)",
        f"- **Plot:** {spec.plot_width_ft} ft x {spec.plot_depth_ft} ft ({plan['plot_mm']['width']} x {plan['plot_mm']['depth']} mm)",
        f"- **Storeys:** {spec.storeys} + Terrace ({'Yes' if spec.has_terrace else 'No'}) | **Vastu:** {'Enabled (advisory)' if spec.vastu_enabled else 'Off'}",
    ]
    for st in plan["storeys"]:
        rms = ", ".join(f"{r['name']} ({r['area_sqm']} m2)" for r in st["rooms"])
        lines.append(f"- **{st['level_name']}:** {rms}")
    if notes or plan["nbc_warnings"]:
        lines.append("\n**NBC 2016 / Engineering Notes:**")
        for n in notes + plan["nbc_warnings"]:
            lines.append(f"- {n}")
    lines.append(f"\nSaved JSON files to `{run_dir}`.\nReview the plan, then click **Dry-Run Preview** or **Build 3D BIM Model**.")

    history.append((message, "\n".join(lines)))
    return history, json.dumps(spec.to_dict(), indent=2), json.dumps(plan, indent=2), {"plan": plan, "run_dir": run_dir}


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
        return f"EXECUTION ERROR: {e}"


with gr.Blocks(title="IndiaBIM-AI Studio") as demo:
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
            with gr.Row():
                vastu_chk = gr.Checkbox(label="Apply Optional Vastu Zoning (Safety/NBC overrides)", value=False)
                facing_dd = gr.Dropdown(choices=["East", "North", "West", "South"], value="East", label="Plot Facing")
                send_btn = gr.Button("Generate Parametric Plan", variant="primary")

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
        inputs=[msg_box, chatbot, model_box, vastu_chk, facing_dd],
        outputs=[chatbot, spec_json_box, plan_json_box, plan_state],
    )
    msg_box.submit(
        ui_plan_house,
        inputs=[msg_box, chatbot, model_box, vastu_chk, facing_dd],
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

if __name__ == "__main__":
    demo.launch(server_name="127.0.0.1", server_port=7860, inbrowser=True)

