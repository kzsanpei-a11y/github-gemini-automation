#!/usr/bin/env python3
"""codraft.py - Gemini drafting helper for the github_gemini_automation skill.

Asks Gemini (through the custom.gemini connector machinery, model
gemini-flash-latest) to draft a file's new content, saves the draft under
this skill's drafts/ folder (never inside a repository), and prints a
unified diff against the current file when one is given.

No GitHub writes. No API keys in code, environment variables, or URLs.

usage:
  codraft.py --instruction "<what to change>" [--current-file <path>] --out-name <file name>
"""
import argparse
import difflib
import importlib.util
import sys
from datetime import datetime
from pathlib import Path

GEMINI_HELPER = "/home/hatch/workspace/custom-connectors/custom.gemini/bin/gemini_api.py"
MODEL = "gemini-flash-latest"
DRAFTS_DIR = Path(__file__).resolve().parent.parent / "drafts"


def load_gemini():
    spec = importlib.util.spec_from_file_location("gemini_api", GEMINI_HELPER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def generate(mod, prompt):
    body = {"contents": [{"parts": [{"text": prompt}]}]}
    result = mod.call("POST", f"/v1beta/models/{MODEL}:generateContent", body)
    text = ""
    for cand in result.get("candidates", []):
        content = cand.get("content", {})
        for part in content.get("parts", []):
            text += part.get("text", "")
    return text


def main():
    parser = argparse.ArgumentParser(description="Gemini drafting helper (drafts only)")
    parser.add_argument("--instruction", required=True, help="What the draft should do")
    parser.add_argument("--current-file", help="Path to the current file, if updating one")
    parser.add_argument("--out-name", required=True, help="Draft file name to save under drafts/")
    args = parser.parse_args()

    current = ""
    if args.current_file:
        current = Path(args.current_file).read_text(encoding="utf-8")

    prompt = (
        "次の指示に従って、ファイル本文の下書きを作成してください。"
        "コードブロックの囲みや説明文は付けず、ファイル本文のみを出力してください。\n\n"
        f"【指示】\n{args.instruction}\n"
    )
    if current:
        prompt += f"\n【現在の内容】\n{current}\n"

    mod = load_gemini()
    draft = generate(mod, prompt)
    if not draft.strip():
        sys.stderr.write("Gemini returned an empty draft.\n")
        return 1

    DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = DRAFTS_DIR / f"{stamp}_{args.out_name}"
    out_path.write_text(draft, encoding="utf-8")
    print(f"draft saved: {out_path}")

    if current:
        diff = difflib.unified_diff(
            current.splitlines(keepends=True),
            draft.splitlines(keepends=True),
            fromfile=args.current_file,
            tofile=str(out_path),
        )
        text = "".join(diff)
        print(text if text else "(no differences)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
