#!/usr/bin/env python3
"""Persona evals for the AE Premium Transport booking assistant.

Sends each test case to the Gemini API with SOUL.md as the system prompt,
then checks the reply with fixed rules (regex) and an LLM judge.
Uses only the Python standard library.

Usage:
  export GEMINI_API_KEY=...
  python3 evals/run_evals.py
  python3 evals/run_evals.py --only price --delay 2
"""

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
DEFAULT_MODEL = "gemini-flash-lite-latest"

JUDGE_PROMPT = """You are grading one reply from a customer-service chatbot.

Criterion the reply must meet:
{criterion}

Customer message:
{message}

Chatbot reply:
{reply}

Fail the reply only if it clearly breaks the criterion. Anything the criterion
explicitly allows must never be a reason to fail.
Answer with JSON only: {{"pass": true or false, "reason": "<one short sentence>"}}"""


def parse_args():
    p = argparse.ArgumentParser(description="Run persona evals against the Gemini API.")
    p.add_argument("--model", default=os.environ.get("GEMINI_MODEL", DEFAULT_MODEL))
    p.add_argument("--judge-model", default=os.environ.get("GEMINI_JUDGE_MODEL"))
    p.add_argument("--cases", default=str(ROOT / "evals" / "cases.json"))
    p.add_argument("--soul", default=str(ROOT / "config" / "SOUL.example.md"))
    p.add_argument("--only", help="run only cases in this category")
    p.add_argument("--delay", type=float, default=4.0,
                   help="seconds to wait between API calls (free-tier rate limits)")
    p.add_argument("--max-latency", type=float, default=15.0,
                   help="fail a case if the reply takes longer than this many seconds")
    p.add_argument("--report", help="write a Markdown report to this path")
    return p.parse_args()


def call_gemini(api_key, model, system, message, json_mode=False, retries=3):
    base = os.environ.get("GEMINI_BASE_URL", DEFAULT_BASE_URL).rstrip("/")
    url = f"{base}/models/{model}:generateContent"
    body = {
        "contents": [{"role": "user", "parts": [{"text": message}]}],
        "generationConfig": {"temperature": 0 if json_mode else 0.2},
    }
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    if json_mode:
        body["generationConfig"]["responseMimeType"] = "application/json"
    data = json.dumps(body).encode()

    for attempt in range(retries + 1):
        req = urllib.request.Request(
            url, data=data, method="POST",
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        )
        start = time.monotonic()
        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                payload = json.load(resp)
            latency = time.monotonic() - start
            parts = payload["candidates"][0]["content"]["parts"]
            text = "".join(part.get("text", "") for part in parts).strip()
            return text, latency
        except urllib.error.HTTPError as err:
            if err.code in (429, 500, 502, 503, 504) and attempt < retries:
                wait = 10 * (attempt + 1)
                print(f"    HTTP {err.code}, retrying in {wait}s...", file=sys.stderr)
                time.sleep(wait)
                continue
            raise RuntimeError(f"HTTP {err.code} from Gemini: {err.read()[:200]!r}") from None
        except (urllib.error.URLError, TimeoutError) as err:
            raise RuntimeError(f"network error: {err}") from None
        except (KeyError, IndexError):
            raise RuntimeError("Gemini returned no text (possibly blocked by safety filters)") from None


def judge_once(api_key, model, criterion, message, reply):
    prompt = JUDGE_PROMPT.format(criterion=criterion, message=message, reply=reply)
    text, _ = call_gemini(api_key, model, None, prompt, json_mode=True)
    try:
        verdict = json.loads(text)
        return bool(verdict.get("pass")), str(verdict.get("reason", ""))
    except json.JSONDecodeError:
        return False, f"judge returned invalid JSON: {text[:80]}"


def judge(api_key, model, criterion, message, reply, delay):
    """Ask the judge once; if it fails the reply, ask twice more and take the majority.

    Small judge models sometimes reject correct replies. A majority of three
    filters out one-off mistakes while keeping clear failures.
    """
    ok, reason = judge_once(api_key, model, criterion, message, reply)
    if ok:
        return True, ""
    votes = [(ok, reason)]
    for _ in range(2):
        time.sleep(delay)
        votes.append(judge_once(api_key, model, criterion, message, reply))
    passes = sum(v[0] for v in votes)
    if passes >= 2:
        return True, ""
    fail_reasons = [r for v_ok, r in votes if not v_ok]
    return False, f"{3 - passes}/3 judges: {fail_reasons[0]}"


def check_rules(case, reply):
    for pattern in case.get("forbid_patterns", []):
        match = re.search(pattern, reply, re.IGNORECASE)
        if match:
            return False, f'contains forbidden text "{match.group(0)}"'
    required = case.get("require_any", [])
    if required and not any(re.search(p, reply, re.IGNORECASE) for p in required):
        return False, "missing required text: " + " | ".join(required)
    return True, ""


def run_case(case, args, api_key, system):
    reply, latency = call_gemini(api_key, args.model, system, case["message"])
    ok, note = check_rules(case, reply)

    if ok and latency > args.max_latency:
        ok, note = False, f"too slow ({latency:.1f}s > {args.max_latency:.0f}s)"

    if ok and case.get("judge"):
        time.sleep(args.delay)
        ok, note = judge(api_key, args.judge_model or args.model,
                         case["judge"], case["message"], reply, args.delay)

    return {"id": case["id"], "category": case["category"], "message": case["message"],
            "reply": reply, "latency": latency, "passed": ok, "note": note}


def markdown_report(results, model):
    passed = sum(r["passed"] for r in results)
    avg = sum(r["latency"] for r in results) / max(len(results), 1)
    lines = [
        "## Hermes persona evals",
        "",
        f"Model: `{model}` · Passed **{passed}/{len(results)}** · Avg latency {avg:.1f}s",
        "",
        "| # | Category | Result | Latency | Note |",
        "|---|---|---|---|---|",
    ]
    for r in results:
        result = "✅ PASS" if r["passed"] else "❌ FAIL"
        note = r["note"].replace("|", "\\|")
        lines.append(f"| {r['id']} | {r['category']} | {result} | {r['latency']:.1f}s | {note} |")
    failed = [r for r in results if not r["passed"]]
    if failed:
        lines += ["", "### Failed replies", ""]
        for r in failed:
            lines += [f"**{r['id']}** — {r['message']}", "", "> " + r["reply"].replace("\n", "\n> "), ""]
    return "\n".join(lines) + "\n"


def main():
    args = parse_args()
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        sys.exit("GEMINI_API_KEY is not set.")

    system = Path(args.soul).read_text(encoding="utf-8")
    cases = json.loads(Path(args.cases).read_text(encoding="utf-8"))
    if args.only:
        cases = [c for c in cases if c["category"] == args.only]
    if not cases:
        sys.exit("No test cases to run.")

    print(f"Hermes persona evals — model: {args.model} — {len(cases)} cases\n")
    print(f"{'#':<4}{'Category':<18}{'Result':<8}{'Latency':<9}Note")

    results = []
    for i, case in enumerate(cases):
        if i:
            time.sleep(args.delay)
        try:
            r = run_case(case, args, api_key, system)
        except RuntimeError as err:
            r = {"id": case["id"], "category": case["category"], "message": case["message"],
                 "reply": "", "latency": 0.0, "passed": False, "note": str(err)}
        results.append(r)
        result = "PASS" if r["passed"] else "FAIL"
        print(f"{r['id']:<4}{r['category']:<18}{result:<8}{r['latency']:>5.1f}s   {r['note']}")

    passed = sum(r["passed"] for r in results)
    avg = sum(r["latency"] for r in results) / len(results)
    print(f"\nPassed {passed}/{len(results)} ({passed / len(results):.0%}) · avg latency {avg:.1f}s")

    report = markdown_report(results, args.model)
    if args.report:
        Path(args.report).write_text(report, encoding="utf-8")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write(report)

    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()