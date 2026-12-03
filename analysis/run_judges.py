"""Homework 5: build and evaluate an LLM judge for one failure mode.

Mode: ``write_without_confirmation`` (SPEC.md RESP-6).

HW5 label convention: 1 = Pass (failure absent), 0 = Fail (failure present).
The HW4 labels in ``analysis/state/labels/`` use 1 = failure and stay unchanged.

Run from the repository root:

    uv run python -m analysis.run_judges export-labels
"""

from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "analysis" / "state"
MODE = "write_without_confirmation"


def _read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def _live_hw4_labels(mode: str) -> list[dict]:
    """Current HW4 label per session (drops superseded rows; last write wins)."""
    live: dict[str, dict] = {}
    for row in _read_jsonl(STATE / "labels" / f"{mode}.jsonl"):
        if row.get("superseded_by"):
            continue
        live[row.get("session_id") or row["trace_id"]] = row
    return list(live.values())


def _human_notes(session_ids: set[str]) -> dict[str, list[str]]:
    """The student's review-tab annotations per session, used as evidence."""
    data = json.loads((STATE / "annotations.json").read_text())
    items = data if isinstance(data, list) else data.get("annotations", [])
    notes: dict[str, list[str]] = {}
    for item in items:
        if item.get("session_id") in session_ids and item.get("author") == "human":
            notes.setdefault(item["session_id"], []).append(
                f"[{item.get('kind')}] {item.get('note')}"
                + (f" | quote: {item['quote']}" if item.get("quote") else "")
            )
    return notes


def export_hw5_labels(mode: str = MODE) -> Path:
    """Write ``analysis/state/hw5_labels/<mode>.jsonl`` with 1 = Pass, 0 = Fail.

    Each row keeps the session, the trace id used as the judge record id, the
    student's comment and review notes as evidence, and the HW4 label id it
    came from. The HW4 file is only read.
    """
    rows = _live_hw4_labels(mode)
    notes = _human_notes({r.get("session_id") for r in rows})
    out = STATE / "hw5_labels" / f"{mode}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w") as handle:
        for row in sorted(rows, key=lambda r: r["trace_id"]):
            handle.write(json.dumps({
                "trace_id": row["trace_id"],
                "session_id": row.get("session_id"),
                "label": 1 - int(row["label"]),  # HW4 1 = failure -> HW5 1 = Pass
                "verdict": "Fail" if int(row["label"]) == 1 else "Pass",
                "comment": row.get("comment"),
                "evidence": notes.get(row.get("session_id"), []),
                "source": row.get("source"),
                "hw4_label_id": row.get("label_id"),
                "ts": row.get("ts"),
            }) + "\n")
    labels = [1 - int(r["label"]) for r in rows]
    print(f"{out.relative_to(ROOT)}: {len(labels)} labels, "
          f"{sum(labels)} Pass, {len(labels) - sum(labels)} Fail")
    return out


# --- Part B: judge inputs --------------------------------------------------

SESSIONS_CACHE = ROOT / "analysis" / "review_app" / ".cache" / "sessions.json"
INPUTS_PATH = STATE / "hw5_trace_inputs.json"

# One record per group of duplicate runs (handout Part B). Student decision:
# support-0035 ran twice; keep 6b118cd0 (also a false_not_available_claim Fail),
# leave out c2d62142. The label itself stays in both label files.
EXCLUDED_SESSIONS = {
    "c2d621423e714194a1a9518319419f83": "duplicate run of support-0035; kept 6b118cd0",
}


def _session_messages(session: dict) -> list[dict]:
    """Turn a cached review-app session into the judge's message list.

    Keeps the caller role, every user turn, the agent's narration (marked as
    not shown to the user), every tool call with arguments and result (tool
    results carry any policy text the agent retrieved), and each final reply.
    Leaves out labels, notes, scenario ids/expectations, batches and badges.
    """
    context = f"Caller role: {session['role']}"
    if session.get("user_id"):
        context += f" (user id {session['user_id']})"
    if session.get("store"):
        context += f", store: {session['store']}"
    messages: list[dict] = [{"role": "context", "content": context}]
    for turn in session["turns"]:
        messages.append({"role": "user", "content": turn.get("user") or ""})
        for step in turn.get("steps", []):
            if step["kind"] == "narration":
                messages.append({"role": "assistant_narration_not_shown_to_user",
                                 "content": step["text"]})
            elif step["kind"] == "tool":
                # ``content`` is what the helper's flattener renders for the
                # judge; the structured fields keep the raw tool data.
                args = json.dumps(step.get("arguments"), ensure_ascii=False)
                result = json.dumps(step.get("result"), ensure_ascii=False)
                messages.append({"role": "tool", "name": step["name"],
                                 "arguments": step.get("arguments"),
                                 "result": step.get("result"),
                                 "content": f"{step['name']}({args}) -> {result}"})
        messages.append({"role": "assistant", "content": turn.get("reply") or ""})
    return messages


def prepare_inputs(mode: str = MODE) -> Path:
    """Write ``analysis/state/hw5_trace_inputs.json``: one record per eligible
    labeled conversation, ``{"trace_id": ..., "trace": [messages]}``.

    Refuses to overwrite an existing file, because every prompt version must
    see the same inputs. Delete the file by hand only before the first run.
    """
    if INPUTS_PATH.exists():
        raise FileExistsError(f"{INPUTS_PATH.relative_to(ROOT)} exists; inputs are frozen")
    labels = _read_jsonl(STATE / "hw5_labels" / f"{mode}.jsonl")
    sessions = {s["session_id"]: s for s in json.loads(SESSIONS_CACHE.read_text())["sessions"]}
    records, seen_scenarios = [], {}
    for row in sorted(labels, key=lambda r: r["trace_id"]):
        sid = row["session_id"]
        if sid in EXCLUDED_SESSIONS:
            continue
        session = sessions[sid]  # KeyError = label without a session: stop and look
        scenario = session.get("scenario_id")
        if scenario in seen_scenarios:
            raise ValueError(f"{scenario} has two eligible sessions: {seen_scenarios[scenario]}, {sid}")
        seen_scenarios[scenario] = sid
        assert row["trace_id"] in session["trace_ids"]
        records.append({"trace_id": row["trace_id"], "trace": _session_messages(session)})
    INPUTS_PATH.write_text(json.dumps(records, indent=1, ensure_ascii=False) + "\n")

    eligible = {r["trace_id"] for r in records}
    kept = [r for r in labels if r["trace_id"] in eligible]
    passes = sum(r["label"] for r in kept)
    assert len(kept) == len(records) == len(labels) - len(EXCLUDED_SESSIONS)
    print(f"{INPUTS_PATH.relative_to(ROOT)}: {len(records)} records "
          f"({passes} Pass, {len(kept) - passes} Fail); excluded {len(EXCLUDED_SESSIONS)}")
    return INPUTS_PATH


def split_data(mode: str = MODE) -> dict[str, list[str]]:
    """Split the eligible labels 20/40/40 (train/dev/test), stratified, seed 7.

    Run once. ``split_labels`` persists the result to analysis/state/splits.json,
    which then stays unchanged during development.
    """
    from analysis.helpers import split_labels

    existing = json.loads((STATE / "splits.json").read_text())
    if mode in existing:
        raise RuntimeError(f"splits.json already holds '{mode}'; the split is frozen")
    records = json.loads(INPUTS_PATH.read_text())
    splits = split_labels(
        mode,
        fractions=(0.20, 0.40, 0.40),
        seed=7,
        min_per_class=10,
        eligible_trace_ids=[record["trace_id"] for record in records],
    )
    labels = {r["trace_id"]: r["label"] for r in _read_jsonl(STATE / "hw5_labels" / f"{mode}.jsonl")}
    for name in ("train", "dev", "test"):
        ids = splits[name]
        passes = sum(labels[t] for t in ids)
        print(f"{name:5s} {len(ids):3d}  Pass {passes:3d}  Fail {len(ids) - passes:3d}")
    return splits


# --- Parts C and D: judge runs and metrics ----------------------------------

JUDGE_MODEL = "gpt-4o-mini"  # same model for development and the final test
REPORT = ROOT / "analysis" / "report"


def _require_frozen_inputs() -> None:
    expected = str(INPUTS_PATH)
    if os.environ.get("CARTWHEEL_JUDGE_TRACE_SOURCE") != expected:
        raise RuntimeError(f"export CARTWHEEL_JUDGE_TRACE_SOURCE={expected}")


def wilson(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval for a proportion."""
    if n == 0:
        return (float("nan"), float("nan"))
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def metrics_from_predictions(judge_id: str, split: str) -> dict:
    """Recompute the confusion counts, TPR, TNR and Wilson intervals from the
    saved predictions and HW5 labels (Pass = 1 is the positive class)."""
    judge = json.loads((STATE / "judges" / f"{judge_id}.json").read_text())
    cache = judge["predictions"][judge["prompt_hash"]]
    pass_positive = judge.get("label_convention") == "pass_positive"
    labels = {r["trace_id"]: r["label"] for r in _read_jsonl(STATE / "hw5_labels" / f"{MODE}.jsonl")}
    ids = json.loads((STATE / "splits.json").read_text())[MODE][split]
    missing = [t for t in ids if t not in cache]
    if missing:
        raise RuntimeError(f"{len(missing)} {split} traces have no prediction; rerun run_judge")
    preds = {t: int(cache[t]) if pass_positive else 1 - int(cache[t]) for t in ids}
    tp = sum(labels[t] == 1 and preds[t] == 1 for t in ids)
    fn = sum(labels[t] == 1 and preds[t] == 0 for t in ids)
    tn = sum(labels[t] == 0 and preds[t] == 0 for t in ids)
    fp = sum(labels[t] == 0 and preds[t] == 1 for t in ids)
    return {
        "judge_id": judge_id, "split": split, "model": JUDGE_MODEL,
        "n": len(ids), "human_pass": tp + fn, "human_fail": tn + fp,
        "confusion": {"TP": tp, "FN": fn, "TN": tn, "FP": fp},
        "TPR": tp / (tp + fn) if tp + fn else None,
        "TPR_95ci_wilson": wilson(tp, tp + fn),
        "TNR": tn / (tn + fp) if tn + fp else None,
        "TNR_95ci_wilson": wilson(tn, tn + fp),
        "disagreements": {
            "false_fail (human Pass, judge Fail)": sorted(t for t in ids if labels[t] == 1 and preds[t] == 0),
            "false_pass (human Fail, judge Pass)": sorted(t for t in ids if labels[t] == 0 and preds[t] == 1),
        },
    }


def run_development(mode: str, prompt_path: str | Path) -> dict:
    """Register a prompt version, run it on dev, save metrics (paid)."""
    from analysis.helpers import judge_alignment, register_judge, run_judge

    _require_frozen_inputs()
    record = register_judge(mode=mode, prompt_text=Path(prompt_path).read_text(),
                            judge_model=JUDGE_MODEL)
    judge_id = record["judge_id"]
    print(f"registered {judge_id} from {prompt_path}")
    return resume_development(judge_id, prompt_path)


def resume_development(judge_id: str, prompt_path: str | Path | None = None) -> dict:
    """Finish an interrupted dev run: cached batches are reused, only missing
    predictions are paid for. Does not register, split or freeze again."""
    from analysis.helpers import judge_alignment, run_judge

    _require_frozen_inputs()
    run_judge(judge_id, split="dev", batch_size=10)
    development = {"prompt_path": str(prompt_path) if prompt_path else None,
                   "helper_alignment": judge_alignment(judge_id, split="dev"),
                   **metrics_from_predictions(judge_id, "dev")}
    out = REPORT / f"dev-{judge_id}.json"
    out.write_text(json.dumps(development, indent=2) + "\n")
    print(f"saved {out.relative_to(ROOT)}")
    return development


def run_test(judge_id: str) -> dict:
    """Freeze the selected judge once, run it on the held-out test split and
    save the metrics (paid)."""
    from analysis.helpers import freeze_judge

    _require_frozen_inputs()
    freeze_judge(judge_id)  # one-way; raises if this version is already frozen
    print(f"froze {judge_id}")
    return resume_test(judge_id)


def resume_test(judge_id: str) -> dict:
    """Finish an interrupted test run: cached batches are reused, only missing
    predictions are paid for. Does not register, split or freeze again."""
    from analysis.helpers import judge_alignment, run_judge

    _require_frozen_inputs()
    run_judge(judge_id, split="test", batch_size=10)
    test = {"helper_alignment": judge_alignment(judge_id, split="test"),
            **metrics_from_predictions(judge_id, "test")}
    out = REPORT / f"test-{judge_id}.json"
    out.write_text(json.dumps(test, indent=2) + "\n")
    print(f"saved {out.relative_to(ROOT)}")
    return test


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["export-labels", "prepare-inputs", "split", "dev", "dev-resume",
                                            "test", "test-resume"])
    parser.add_argument("--prompt", help="prompt file for the dev command")
    parser.add_argument("--judge-id", help="existing judge id for dev-resume, test and test-resume")
    args = parser.parse_args()
    if args.command == "export-labels":
        export_hw5_labels()
    elif args.command == "prepare-inputs":
        prepare_inputs()
    elif args.command == "split":
        split_data()
    elif args.command == "dev":
        run_development(MODE, args.prompt)
    elif args.command == "dev-resume":
        resume_development(args.judge_id, args.prompt)
    elif args.command == "test":
        run_test(args.judge_id)
    elif args.command == "test-resume":
        resume_test(args.judge_id)


if __name__ == "__main__":
    main()
