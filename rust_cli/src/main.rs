use std::env;
use std::process::Command;

fn main() {
let mut raw_args = env::args().skip(1);
let mut token_arg: Option<String> = None;
let mut prompt_parts: Vec<String> = Vec::new();

while let Some(arg) = raw_args.next() {
    if arg == "--token" {
        if let Some(val) = raw_args.next() {
            token_arg = Some(val);
        }
    } else if let Some(val) = arg.strip_prefix("--token=") {
        token_arg = Some(val.to_string());
    } else {
        prompt_parts.push(arg);
    }
}

let mut cmd = Command::new(".\\.venv\\Scripts\\python.exe");
if let Some(tok) = token_arg {
    let clean = tok.trim();
    if !clean.is_empty() && !clean.starts_with("<paste-") {
        cmd.env("CADCRAFT_MCP_TOKEN", clean);
        cmd.env("BIMCRAFT_MCP_TOKEN", clean);
    }
}

if prompt_parts.is_empty() {
    cmd.args(["src\\app.py"]);
} else {
    let prompt = prompt_parts.join(" ");
    let py_code = format!(
        "from src.prompt_studio import build_from_prompt; out = build_from_prompt({:?}, preview_only=False, place_furniture=True); print('SPEC:', out.get('spec')); print('RESULT_KEYS:', list((out.get('result') or {{}}).keys()))",
        prompt
    );
    cmd.args(["-c", &py_code]);
}

match cmd.status() {
    Ok(s) if s.success() => {}
    Ok(s) => eprintln!("Exited with status: {s}"),
    Err(e) => eprintln!("Failed to run backend: {e}"),
}
}
