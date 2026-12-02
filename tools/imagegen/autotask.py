"""Auto mode for imagegen: one image job, generated, judged against written criteria, retried or escalated, within hard caps.

Claude (or a person) is the judge: this module makes each attempt, enforces the caps and the model ladder, refuses to go on
until the last attempt has a verdict, and writes the same ledger, contact sheet and report every time.

    imagegen.py task run    <task.yaml | run_dir> [--prompt-file f | --prompt "..."] [--prompt-append "..."] [--keep "..."]
                            [--from-attempt N] [--model id] [--note "..."] [--dry-run] [--no-check]
    imagegen.py task check  <run_dir> --attempt N [--crop x0,y0,x1,y1 ...] [--views N]   # diff vs the original
    imagegen.py task record <run_dir> --attempt N -v "1=pass: reason" ... | --verdicts-file v.yaml  [--taste ".."] [--finish]
    imagegen.py task status <run_dir> [--json]
    imagegen.py task finish <run_dir> [--copy-to PATH] [--cols N]   # contact_sheet.jpg + report.md + winner/best_attempt
    imagegen.py task caps   <run_dir> [--max-attempts N] [--max-spend USD] [--add-model id] --reason "..."   # owner-approved raise
    imagegen.py task list   [--name X] [--json]
    imagegen.py task stop   <run_dir> --reason "..."       # end a run by hand (nothing is deleted)

Run folder: output/tasks/<name>/<YYYYmmdd-HHMMSS>/ with task.yaml, ledger.json, ref_<i>.<ext>, attempt<N>.<ext>,
attempt<N>_prompt.txt, attempt<N>.json, attempt<N>_check/, contact_sheet.jpg, report.md, winner.<ext> or best_attempt.<ext>.
"""
import argparse
import datetime as dt
import json
import os
import pathlib
import shutil
import subprocess
import sys
import textwrap

import yaml

import imagegen as IG

TASKS_OUT = IG.OUT / "tasks"
CHAINS = IG.OUT / "chains.json"            # chain name -> accepted model (style consistency across a chain of tasks)
CHECKER = IG.HERE.parent.parent / ".claude" / "skills" / "openrouter-image-edit" / "scripts" / "check_edit.py"
DEFAULTS = {"attempts_per_model": 2, "caps": {"max_attempts": 5, "max_spend_usd": 0.25},
            "ladder": [IG.DEFAULT_MODEL], "params": {"output_format": "png"}, "assume_image_tokens": 2000}


class Fail(IG.Fail):
    pass


# ------------------------------------------------------------------ files
def _now():
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def _load_json(p, default):
    try:
        return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _save_json(p, data):
    p = pathlib.Path(p)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(tmp, p)                      # atomic: a crash never leaves half a ledger


def load_task(path):
    p = pathlib.Path(path)
    if not p.is_file():
        raise Fail(f"Task file not found: {p}")
    t = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    if not t.get("name"):
        raise Fail(f"{p.name}: 'name' is required")
    refs = t.get("references") or ([t["reference"]] if t.get("reference") else [])
    refs = [str((p.parent / r).resolve()) if not os.path.isabs(r) and (p.parent / r).exists()
            else str(pathlib.Path(r).resolve()) for r in refs]
    for r in refs:
        if not os.path.isfile(r):
            raise Fail(f"{p.name}: reference image not found: {r}")
    prompt = t.get("prompt")
    if not prompt and t.get("prompt_file"):
        prompt = (p.parent / t["prompt_file"]).read_text(encoding="utf-8")
    if not (prompt or "").strip():
        raise Fail(f"{p.name}: give a prompt (prompt: or prompt_file:)")
    crit = [str(c).strip() for c in (t.get("criteria") or []) if str(c).strip()]
    if not crit:
        raise Fail(f"{p.name}: give at least one acceptance criterion (criteria:)")
    caps = {**DEFAULTS["caps"], **(t.get("caps") or {})}
    for k in ("max_attempts", "max_spend_usd"):
        if not isinstance(caps[k], (int, float)) or caps[k] <= 0:
            raise Fail(f"{p.name}: caps.{k} must be a positive number")
    return {"name": str(t["name"]), "references": refs, "prompt": prompt.strip(), "criteria": crit,
            "taste": [str(x) for x in (t.get("taste") or [])], "caps": caps,
            "ladder": list(t.get("ladder") or DEFAULTS["ladder"]),
            "attempts_per_model": int(t.get("attempts_per_model", DEFAULTS["attempts_per_model"])),
            "params": {**DEFAULTS["params"], **(t.get("params") or {})}, "chain": t.get("chain"),
            "assume_image_tokens": int(t.get("assume_image_tokens", DEFAULTS["assume_image_tokens"])),
            "notes": t.get("notes", "")}


def open_run(target):
    """A task file starts a new run; a run folder resumes it. Returns (run_dir, ledger)."""
    p = pathlib.Path(target)
    if p.is_dir():
        led = _load_json(p / "ledger.json", None)
        if not led:
            raise Fail(f"{p} has no ledger.json; is it a task run folder?")
        return p, led
    t = load_task(p)
    run = TASKS_OUT / t["name"] / dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    run.mkdir(parents=True)
    shutil.copy(p, run / "task.yaml")
    refs = []
    for i, r in enumerate(t["references"], 1):          # copies, so the run folder is self-contained
        dst = run / f"ref_{i}{pathlib.Path(r).suffix.lower()}"
        shutil.copy(r, dst)
        refs.append({"file": dst.name, "source": r})
    chain_model = (_load_json(CHAINS, {}).get(t["chain"]) or {}).get("model") if t["chain"] else None
    ladder = t["ladder"]
    if chain_model and chain_model in ladder and ladder[0] != chain_model:
        ladder = [chain_model] + [m for m in ladder if m != chain_model]
    led = {"task": t["name"], "task_file": str(p.resolve()), "created": _now(), "run_dir": str(run.resolve()),
           "prompt": t["prompt"], "references": refs, "criteria": t["criteria"], "taste": t["taste"],
           "caps": t["caps"], "ladder": ladder, "ladder_from_task": t["ladder"], "chain": t["chain"],
           "chain_model": chain_model, "attempts_per_model": t["attempts_per_model"], "params": t["params"],
           "assume_image_tokens": t["assume_image_tokens"], "notes": t["notes"],
           "spend_usd": 0.0, "attempts": [], "winner": None, "status": "running", "stop_reason": None, "events": []}
    if chain_model:
        led["events"].append(f"{_now()} chain '{t['chain']}' accepted {chain_model} earlier: it goes first on the ladder")
    _save_json(run / "ledger.json", led)
    print(f"new run: {run}")
    return run, led


# ------------------------------------------------------------------ cost estimate (for the hard cap)
def estimate_cost(key, model, led, n_images, n_refs):
    """Worst-case USD for one call (imagegen.estimate_cost: live price list + highest cost seen)."""
    try:
        return IG.estimate_cost(key, model, n_images, n_refs, assume_tokens=led["assume_image_tokens"],
                                resolution=(led.get("params") or {}).get("resolution"))
    except IG.Fail as e:
        raise Fail(f"Cannot estimate {model}'s cost, so the spend cap cannot be enforced: {e}")


# ------------------------------------------------------------------ ladder
def next_model(led, override=None):
    if override:
        return override, f"manual choice ({override})"
    fails = {}
    for a in led["attempts"]:
        if a["result"] == "fail":
            fails[a["model"]] = fails.get(a["model"], 0) + 1
    for m in led["ladder"]:
        if fails.get(m, 0) < led["attempts_per_model"]:
            return m, f"{fails.get(m, 0)} failed attempt(s) on it so far"
    return None, "every model on the ladder used its attempts"


def remaining(led):
    return round(led["caps"]["max_spend_usd"] - led["spend_usd"], 4), led["caps"]["max_attempts"] - len(led["attempts"])


# ------------------------------------------------------------------ commands
def _draft(target):
    """In-memory ledger for --dry-run on a task file (no run folder is created)."""
    t = load_task(target)
    ladder = t["ladder"]
    chain_model = (_load_json(CHAINS, {}).get(t["chain"]) or {}).get("model") if t["chain"] else None
    if chain_model and chain_model in ladder:
        ladder = [chain_model] + [m for m in ladder if m != chain_model]
    return None, {"task": t["name"], "prompt": t["prompt"], "references": [{"file": r, "source": r} for r in t["references"]],
                  "criteria": t["criteria"], "taste": t["taste"], "caps": t["caps"], "ladder": ladder,
                  "attempts_per_model": t["attempts_per_model"], "params": t["params"],
                  "assume_image_tokens": t["assume_image_tokens"], "spend_usd": 0.0, "attempts": [], "winner": None,
                  "status": "running", "events": []}


def cmd_run(a):
    key = IG.api_key()
    if a.dry_run and pathlib.Path(a.target).is_file():
        run, led = _draft(a.target)
    else:
        run, led = open_run(a.target)
    if a.dry_run:
        return _dry_run(key, run, led, a)
    lock = run / ".lock"
    if lock.exists():
        raise Fail(f"{run} is locked by another run ({lock.read_text().strip()}). Delete {lock.name} only if that run died.")
    if led["status"] != "running":
        raise Fail(f"This run is {led['status']} ({led.get('stop_reason') or 'winner #' + str(led['winner'])}). Start a new run from the task file.")
    if led["attempts"] and led["attempts"][-1]["result"] == "pending":
        raise Fail(f"Attempt {led['attempts'][-1]['n']} has no verdict yet. Judge it first:\n"
                   f"  imagegen.py task record {run} --attempt {led['attempts'][-1]['n']} -v \"1=pass: ...\" ...")
    left_usd, left_n = remaining(led)
    if left_n <= 0:
        return _stop(run, led, f"attempt cap reached ({led['caps']['max_attempts']})")
    model, why = next_model(led, a.model)
    if not model:
        return _stop(run, led, why)
    n = int(led["params"].get("n") or 1)
    est, how = estimate_cost(key, model, led, n, len(led["references"]))
    if est > left_usd + 1e-9:
        return _stop(run, led, f"spend cap: the next call on {model} could cost ${est:.4f} ({how}), only ${max(left_usd, 0):.4f} left of ${led['caps']['max_spend_usd']}")
    # prompt and base image
    prompt, refs, base = _prompt_refs(run, led, a)
    k = len(led["attempts"]) + 1
    prev_model = led["attempts"][-1]["model"] if led["attempts"] else None
    lock.write_text(f"attempt {k}, started {_now()}, pid {os.getpid()}")
    try:
        rec = IG.model_record(key, model)
        send, warns = IG.check_params(rec, led["params"], refs, drop_unsupported=True)
        (run / f"attempt{k}_prompt.txt").write_text(prompt + "\n", encoding="utf-8")
        print(f"attempt {k}: {model} ({why}); estimate ${est:.4f}; budget left ${left_usd:.4f}; base: {base}")
        for w in warns:
            print("  note:", w)
        resp = IG.generate(key, model, prompt, refs, send)
        paths = IG.save_images(resp, run, f"attempt{k}")
    finally:
        lock.unlink(missing_ok=True)
    img = paths[0]
    if len(paths) == 1:                                       # attempt3_0.png -> attempt3.png
        img = img.rename(run / f"attempt{k}{img.suffix}")
    cost = (resp.get("usage") or {}).get("cost")
    if cost is None:
        cost = est
        warns.append("the response reported no usage.cost; the estimate was booked instead")
    IG.note_observed(model, cost / max(len(paths), 1))
    side = {"n": k, "model": model, "params_sent": send, "params_not_sent": warns, "base": base,
            "references": [pathlib.Path(r).name for r in refs], "cost_usd": cost, "usage": resp.get("usage"),
            "seconds": resp["_seconds"], "files": [p.name for p in ([img] if len(paths) == 1 else paths)],
            "response": IG.response_meta(resp), "timestamp": _now()}
    _save_json(run / f"attempt{k}.json", side)
    led["spend_usd"] = round(led["spend_usd"] + cost, 6)
    att = {"n": k, "model": model, "why_model": why, "base": base, "prompt_file": f"attempt{k}_prompt.txt",
           "prompt": prompt, "prompt_changed": prompt != led["prompt"], "image": img.name,
           "extra_images": [p.name for p in paths[1:]], "cost": cost, "estimated_cost": est,
           "seconds": resp["_seconds"], "timestamp": side["timestamp"], "note": a.note or "",
           "verdict": {}, "result": "pending"}
    led["attempts"].append(att)
    if prev_model and prev_model != model:
        led["events"].append(f"{_now()} model switch before attempt {k}: {prev_model} -> {model} ({why})")
    _save_json(run / "ledger.json", led)
    IG.log_cost({"timestamp": side["timestamp"], "command": f"task:{led['task']}", "model": model, "images": len(paths),
                 "cost_usd": cost, "seconds": resp["_seconds"], "prompt": prompt[:200],
                 "references": ";".join(side["references"]), "params": json.dumps(send),
                 "files": str((run / img.name).relative_to(IG.OUT))})
    print(f"saved {run / img.name}  cost ${cost}  spent ${led['spend_usd']:.4f} of ${led['caps']['max_spend_usd']}")
    print("criteria to judge:")
    for i, c in enumerate(led["criteria"], 1):
        print(f"  {i}. {c}")
    if led["taste"]:
        print("taste (do not judge; reported to the owner):", "; ".join(led["taste"]))
    if not a.no_check:
        print("check:", _check(run, led, att))
    print(f"next: look at the image and attempt{k}_check/, then `task record {run} --attempt {k} -v \"1=pass: ...\"`")
    return 0


def _prompt_refs(run, led, a):
    if a.prompt_file:
        prompt = pathlib.Path(a.prompt_file).read_text(encoding="utf-8").strip()
    elif a.prompt:
        prompt = a.prompt.strip()
    else:
        prompt = led["attempts"][-1]["prompt"] if led["attempts"] and a.same_prompt else led["prompt"]
    prompt = IG.build_prompt(prompt, a.prompt_append, a.keep)
    refs = [str((run / r["file"]) if run else r["file"]) for r in led["references"]]
    base = "reference"
    if a.from_attempt:
        prev = _attempt(led, a.from_attempt)
        refs = [str(run / prev["image"])] + refs            # build on an attempt, keep the original as 2nd reference
        base = f"attempt {a.from_attempt} (+ original as 2nd reference)"
    return prompt, refs, base


def _dry_run(key, run, led, a):
    left_usd, left_n = remaining(led)
    print("DRY RUN (nothing sent, nothing spent, ledger unchanged)")
    print(f"task {led['task']}  status {led['status']}  attempts left {left_n}  budget left ${left_usd:.4f}")
    if led["status"] != "running":
        print(f"the run is {led['status']}: `task run` would refuse"); return 0
    if led["attempts"] and led["attempts"][-1]["result"] == "pending":
        print(f"attempt {led['attempts'][-1]['n']} has no verdict: `task run` would refuse"); return 0
    model, why = next_model(led, a.model)
    if not model or left_n <= 0:
        print("`task run` would stop:", why if not model else "attempt cap reached"); return 0
    prompt, refs, base = _prompt_refs(run, led, a)
    est, lines = IG.preview(key, model, prompt, refs, led["params"], True)
    print(f"next attempt {len(led['attempts']) + 1}: {model} ({why}); base: {base}")
    print("\n".join(lines))
    print("would be refused by the spend cap" if est > left_usd + 1e-9 else "within the spend cap")
    return 0


def _attempt(led, n):
    for a in led["attempts"]:
        if a["n"] == n:
            return a
    raise Fail(f"no attempt {n} in this run (attempts: {[x['n'] for x in led['attempts']]})")


def _stop(run, led, reason):
    led["status"], led["stop_reason"] = "stopped", reason
    led["events"].append(f"{_now()} stopped: {reason}")
    _save_json(run / "ledger.json", led)
    print(f"STOP: {reason}\nnext: `task finish {run}` to write the contact sheet and report (best attempt is kept).")
    return 3


def cmd_record(a):
    run, led = open_run(a.run_dir)
    att = _attempt(led, a.attempt)
    if att["result"] != "pending" and not a.amend:
        raise Fail(f"attempt {a.attempt} already has a verdict ({att['result']}); add --amend to replace it")
    verdict = {}
    items = list(a.verdict)
    if a.verdicts_file:                                   # {1: "pass: reason", 2: "fail: reason"} in YAML or JSON
        data = yaml.safe_load(pathlib.Path(a.verdicts_file).read_text(encoding="utf-8")) or {}
        if not isinstance(data, dict):
            raise Fail("--verdicts-file must map criterion numbers to 'pass: reason' / 'fail: reason'")
        items += [f"{k}={v}" for k, v in data.items()]
    for v in items:
        try:
            idx, rest = v.split("=", 1)
            res, _, reason = rest.partition(":")
            idx, res = int(idx.strip()), res.strip().lower()
        except ValueError:
            raise Fail(f'bad verdict "{v}": use "<criterion number>=pass: reason" or "...=fail: reason"')
        if res not in ("pass", "fail"):
            raise Fail(f'bad verdict "{v}": the result must be pass or fail')
        if not 1 <= idx <= len(led["criteria"]):
            raise Fail(f'bad verdict "{v}": criteria are numbered 1..{len(led["criteria"])}')
        if not reason.strip():
            raise Fail(f'verdict for criterion {idx} needs a one-line reason after the colon')
        verdict[str(idx)] = {"criterion": led["criteria"][idx - 1], "result": res, "reason": reason.strip()}
    missing = [i for i in range(1, len(led["criteria"]) + 1) if str(i) not in verdict]
    if missing:
        raise Fail(f"every criterion needs a verdict; missing: {missing}")
    att["verdict"] = verdict
    att["result"] = "pass" if all(v["result"] == "pass" for v in verdict.values()) else "fail"
    att["judged"] = _now()
    if a.note:
        att["note"] = (att.get("note") + " | " if att.get("note") else "") + a.note
    for t in a.taste:                                   # taste questions are flagged for the owner, never judged
        led.setdefault("taste_flags", []).append(f"attempt {att['n']}: {t}")
    print(f"attempt {att['n']} ({att['model']}): {att['result'].upper()}")
    if att["result"] == "pass":
        led["winner"], led["status"], led["stop_reason"] = att["n"], "accepted", None
        led["events"].append(f"{_now()} attempt {att['n']} accepted")
        if led.get("chain"):
            chains = _load_json(CHAINS, {})
            chains[led["chain"]] = {"model": att["model"], "task": led["task"], "run_dir": str(run.resolve()),
                                    "image": str((run / att["image"]).resolve()), "accepted": _now()}
            _save_json(CHAINS, chains)
        _save_json(run / "ledger.json", led)
        print(f"winner: attempt {att['n']}." + ("" if a.finish else f" next: `task finish {run}`"))
        return _finish(run, a) if a.finish else 0
    _save_json(run / "ledger.json", led)
    left_usd, left_n = remaining(led)
    model, why = next_model(led)
    if left_n <= 0 or not model:
        rc = _stop(run, led, f"attempt cap reached ({led['caps']['max_attempts']})" if left_n <= 0 else why)
        return _finish(run, a) if a.finish else rc
    print(f"next: `task run {run}` (next model {model}; {left_n} attempt(s) and ${left_usd:.4f} left). "
          "Adjust the prompt with --prompt-file if the failure suggests how.")
    return 0


def _finish(run, a):
    ns = argparse.Namespace(run_dir=str(run), copy_to=getattr(a, "copy_to", None), cols=getattr(a, "cols", None))
    return cmd_finish(ns)


def cmd_caps(a):
    run, led = open_run(a.run_dir)
    changes = []
    if a.max_attempts is not None:
        changes.append(f"max_attempts {led['caps']['max_attempts']} -> {a.max_attempts}"); led["caps"]["max_attempts"] = a.max_attempts
    if a.max_spend is not None:
        changes.append(f"max_spend_usd {led['caps']['max_spend_usd']} -> {a.max_spend}"); led["caps"]["max_spend_usd"] = a.max_spend
    for m in a.add_model:
        if m not in led["ladder"]:
            led["ladder"].append(m); changes.append(f"ladder + {m}")
    if not changes:
        raise Fail("nothing to change: give --max-attempts, --max-spend or --add-model")
    led["events"].append(f"{_now()} caps changed ({'; '.join(changes)}): {a.reason}")
    if led["status"] == "stopped" and not (led.get("stop_reason") or "").startswith("stopped by hand"):
        led["status"], led["stop_reason"] = "running", None
        led["events"].append(f"{_now()} run reopened after the caps change")
    _save_json(run / "ledger.json", led)
    print("; ".join(changes), f"| status {led['status']}")
    return 0


def cmd_list(a):
    rows = []
    for led_p in sorted(TASKS_OUT.rglob("ledger.json")):
        if "_selftest" in led_p.parts and not a.all:
            continue
        led = _load_json(led_p, {})
        if a.name and a.name not in led.get("task", ""):
            continue
        rows.append({"run_dir": str(led_p.parent), "task": led.get("task"), "status": led.get("status"),
                     "winner": led.get("winner"), "attempts": len(led.get("attempts", [])),
                     "spend_usd": round(led.get("spend_usd", 0), 4), "created": led.get("created")})
    if a.json:
        print(json.dumps(rows, indent=1)); return 0
    for r in rows:
        print(f"{r['created'][:16]}  {r['task']:<24} {r['status']:<9} attempts {r['attempts']}  ${r['spend_usd']:.3f}"
              + (f"  winner #{r['winner']}" if r["winner"] else "") + f"\n    {r['run_dir']}")
    if not rows:
        print("no task runs yet")
    return 0


def cmd_stop(a):
    run, led = open_run(a.run_dir)
    if led["status"] != "running":
        raise Fail(f"run is already {led['status']}")
    return _stop(run, led, f"stopped by hand: {a.reason}")


def _check(run, led, att, extra=()):
    if not CHECKER.exists():
        return f"(checker not found at {CHECKER})"
    base = run / led["references"][0]["file"]
    out = run / f"attempt{att['n']}_check"
    r = subprocess.run([sys.executable, str(CHECKER), str(base), str(run / att["image"]), "-o", str(out),
                        "--labels", f"attempt {att['n']} ({att['model']})"] + list(extra), capture_output=True, text=True)
    return r.stdout.strip() or r.stderr.strip()


def cmd_check(a):
    run, led = open_run(a.run_dir)
    extra = [x for c in a.crop for x in ("--crop", c)] + (["--views", str(a.views)] if a.views else [])
    print(_check(run, led, _attempt(led, a.attempt), extra))
    return 0


def cmd_status(a):
    run, led = open_run(a.run_dir)
    left_usd, left_n = remaining(led)
    if a.json:
        m, why = next_model(led) if led["status"] == "running" else (None, None)
        print(json.dumps({"task": led["task"], "status": led["status"], "winner": led["winner"], "spend_usd": led["spend_usd"],
                          "budget_left": left_usd, "attempts_left": left_n, "next_model": m,
                          "attempts": [{k: at[k] for k in ("n", "model", "result", "cost", "image")} for at in led["attempts"]]}, indent=1))
        return 0
    print(f"{led['task']}  [{led['status']}]  {run}")
    print(f"spent ${led['spend_usd']:.4f} of ${led['caps']['max_spend_usd']}  |  attempts {len(led['attempts'])} of {led['caps']['max_attempts']}")
    for at in led["attempts"]:
        fails = [k for k, v in at["verdict"].items() if v["result"] == "fail"]
        print(f"  #{at['n']} {at['model']}  {at['result']}  ${at['cost']}" + (f"  failed: {', '.join(fails)}" if fails else ""))
    if led["status"] == "running":
        m, why = next_model(led)
        print(f"next model: {m} ({why})")
    for e in led["events"]:
        print("  event:", e)
    return 0


# ------------------------------------------------------------------ outputs
def _best(led):
    judged = [a for a in led["attempts"] if a["result"] != "pending"]
    if led["winner"]:
        return _attempt(led, led["winner"])
    if not judged:
        return None
    return max(judged, key=lambda a: (sum(v["result"] == "pass" for v in a["verdict"].values()), a["n"]))


def contact_sheet(run, led, cols=None):
    from PIL import Image, ImageDraw, ImageFont
    def f(n, bold=False):
        for p in ([f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'-Bold' if bold else ''}.ttf",
                   f"C:/Windows/Fonts/arial{'bd' if bold else ''}.ttf"]):
            try:
                return ImageFont.truetype(p, n)
            except OSError:
                pass
        return ImageFont.load_default()
    items = [("original", run / led["references"][0]["file"], None)]
    items += [(f"#{a['n']}", run / a["image"], a) for a in led["attempts"]]
    W = 1960
    cols = cols or (2 if len(items) <= 4 else 3)
    tw = (W - 20 * (cols + 1)) // cols
    tiles = []
    for label, path, a in items:
        im = Image.open(path).convert("RGB")
        th = int(im.height * tw / im.width)
        im = im.resize((tw, th), Image.LANCZOS)
        lines = 3 if a else 1
        t = Image.new("RGB", (tw, th + 34 + 26 * lines), "white")
        t.paste(im, (0, 34 + 26 * lines))
        d = ImageDraw.Draw(t)
        if a is None:
            d.text((0, 4), "original (reference)", font=f(24, True), fill=(30, 30, 30))
        else:
            win = led["winner"] == a["n"]
            col = {"pass": (20, 130, 50), "fail": (190, 40, 30), "pending": (120, 120, 120)}[a["result"]]
            d.text((0, 4), f"{label}  {a['result'].upper()}{'  (WINNER)' if win else ''}", font=f(24, True), fill=col)
            d.text((0, 34), f"{a['model']}   ${a['cost']:.3f}   {a['seconds']} s", font=f(18), fill=(40, 40, 40))
            fails = [f"{k}: {v['reason']}" for k, v in a["verdict"].items() if v["result"] == "fail"]
            note = ("failed " + " / ".join(fails)) if fails else ("all criteria pass" if a["result"] == "pass" else "not judged yet")
            d.text((0, 60), textwrap.shorten(note, 70 if cols == 2 else 46), font=f(17), fill=col)
            d.text((0, 84), textwrap.shorten(f"base: {a['base']}" + ("; prompt changed" if a["prompt_changed"] else ""), 70 if cols == 2 else 46),
                   font=f(16), fill=(90, 90, 90))
        tiles.append(t)
    rows = [tiles[i:i + cols] for i in range(0, len(tiles), cols)]
    head = 110
    H = head + sum(max(t.height for t in r) + 20 for r in rows)
    sheet = Image.new("RGB", (W, H), (245, 245, 247))
    d = ImageDraw.Draw(sheet)
    d.text((20, 14), f"{led['task']}: {led['status']}" + (f" (winner #{led['winner']})" if led["winner"] else ""), font=f(30, True), fill=(20, 20, 20))
    d.text((20, 56), f"{len(led['attempts'])} attempt(s), ${led['spend_usd']:.3f} of ${led['caps']['max_spend_usd']} cap. "
           f"Criteria: " + textwrap.shorten(" | ".join(f"{i}. {c}" for i, c in enumerate(led['criteria'], 1)), 150),
           font=f(17), fill=(70, 70, 70))
    y = head
    for r in rows:
        x = 20
        for t in r:
            sheet.paste(t, (x, y)); x += t.width + 20
        y += max(t.height for t in r) + 20
    out = run / "contact_sheet.jpg"
    sheet.save(out, quality=88)
    return out


def report(run, led, best):
    L = [f"# Image task: {led['task']}", ""]
    status = {"accepted": f"**Accepted:** attempt {led['winner']} passes every criterion.",
              "stopped": f"**Stopped without a winner:** {led['stop_reason']}.",
              "running": "**Still running** (not finished)."}[led["status"]]
    L += [status, "",
          f"- Attempts: {len(led['attempts'])} of {led['caps']['max_attempts']}; spent **${led['spend_usd']:.4f}** of ${led['caps']['max_spend_usd']}",
          f"- Ladder: {' -> '.join(led['ladder'])} ({led['attempts_per_model']} failed attempts per model before moving on)"]
    if led.get("chain"):
        L.append(f"- Chain: `{led['chain']}`" + (f" (earlier accepted model {led['chain_model']} put first)" if led.get("chain_model") else ""))
    if best:
        name = ("winner" if led["winner"] else "best_attempt") + pathlib.Path(best["image"]).suffix
        L.append(f"- {'Winner' if led['winner'] else 'Best attempt'}: **`{name}`** (= attempt {best['n']}, {best['model']})")
    L += ["- Reference: " + ", ".join(f"`{r['file']}` (from `{r['source']}`)" for r in led["references"]), "",
          "## Criteria", ""] + [f"{i}. {c}" for i, c in enumerate(led["criteria"], 1)]
    if led["taste"] or led.get("taste_flags"):
        L += ["", "## For the owner to decide (taste, not judged)", ""] + [f"- {x}" for x in led["taste"]] \
             + [f"- {x}" for x in led.get("taste_flags", [])]
    L += ["", "## Attempts", "", "| # | Model | Base | Cost | Result | " + " | ".join(f"C{i}" for i in range(1, len(led['criteria']) + 1)) + " |",
          "|---|---|---|---|---|" + "---|" * len(led["criteria"])]
    for a in led["attempts"]:
        cells = [a["verdict"].get(str(i), {}).get("result", "-") for i in range(1, len(led["criteria"]) + 1)]
        L.append(f"| {a['n']} | {a['model']} | {a['base']} | ${a['cost']:.3f} | {a['result']} | " + " | ".join(cells) + " |")
    L += ["", "## Verdicts", ""]
    for a in led["attempts"]:
        L.append(f"**Attempt {a['n']}** ({a['model']}, `{a['image']}`){': ' + a['note'] if a.get('note') else ''}")
        for i in range(1, len(led["criteria"]) + 1):
            v = a["verdict"].get(str(i))
            L.append(f"- C{i}: " + (f"{v['result']}: {v['reason']}" if v else "not judged"))
        L.append("")
    L += ["## Prompts", ""]
    seen = {}
    for a in led["attempts"]:
        if a["prompt"] in seen:
            L.append(f"- Attempt {a['n']}: same prompt as attempt {seen[a['prompt']]}")
        else:
            seen[a["prompt"]] = a["n"]
            L += [f"- Attempt {a['n']} (`{a['prompt_file']}`){' (changed from the task prompt)' if a['prompt_changed'] else ''}:", "",
                  "  ```", textwrap.indent(a["prompt"], "  "), "  ```"]
    switches = [e for e in led["events"] if "model switch" in e]
    L += ["", "## Model switches", ""] + ([f"- {e}" for e in switches] or ["- none"])
    L += ["", "## Events", ""] + [f"- {e}" for e in led["events"]]
    L += ["", "_Nothing is deleted: every attempt image, prompt and response record stays in this folder._", ""]
    out = run / "report.md"
    out.write_text("\n".join(L), encoding="utf-8")
    return out


def cmd_finish(a):
    run, led = open_run(a.run_dir)
    if led["attempts"] and led["attempts"][-1]["result"] == "pending":
        print(f"warning: attempt {led['attempts'][-1]['n']} has no verdict; it is shown as not judged")
    best = _best(led)
    if best:
        name = ("winner" if led["winner"] else "best_attempt") + pathlib.Path(best["image"]).suffix
        shutil.copy(run / best["image"], run / name)
        print(f"{name} <- attempt {best['n']}")
    print("sheet:", contact_sheet(run, led, getattr(a, "cols", None)) if led["attempts"] else "(no attempts)")
    print("report:", report(run, led, best))
    if best and getattr(a, "copy_to", None):
        dst = pathlib.Path(a.copy_to)
        if a.copy_to.endswith(("/", os.sep)) or dst.is_dir():
            dst.mkdir(parents=True, exist_ok=True); dst = dst / f"{led['task']}_{name}"
        elif not dst.suffix:
            dst = dst.with_suffix(pathlib.Path(best["image"]).suffix)
        if dst.exists():
            raise Fail(f"--copy-to target {dst} already exists (nothing is overwritten)")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(run / best["image"], dst)
        print("copied to", dst)
    return 0


def main(argv):
    ap = argparse.ArgumentParser(prog="imagegen task", description="auto mode: criteria-judged image job with hard caps")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="make the next attempt (respects caps, ladder and verdict order)")
    r.add_argument("target", help="task .yaml (starts a new run) or a run folder (continues it)")
    r.add_argument("--prompt-file"); r.add_argument("--prompt")
    r.add_argument("--same-prompt", action="store_true", help="reuse the previous attempt's prompt instead of the task prompt")
    r.add_argument("--from-attempt", type=int, help="edit this attempt's image instead of the original (original added as 2nd reference)")
    r.add_argument("--model", help="override the ladder for this attempt (recorded)")
    r.add_argument("--note", help="why this attempt differs (recorded)")
    r.add_argument("--prompt-append", action="append", default=[], metavar="TEXT", help="append a sentence to the prompt (repeat)")
    r.add_argument("--keep", action="append", default=[], metavar="ITEM", help='append "Keep everything else exactly the same: ..." (repeat)')
    r.add_argument("--dry-run", action="store_true", help="show the next model, estimate, prompt and cap check; send nothing, change nothing")
    r.add_argument("--no-check", action="store_true", help="skip the automatic diff check after the attempt")
    r.set_defaults(fn=cmd_run)
    c = sub.add_parser("check", help="diff an attempt against the original (writes attempt<N>_check/)")
    c.add_argument("run_dir"); c.add_argument("--attempt", type=int, required=True)
    c.add_argument("--crop", action="append", default=[], metavar="x0,y0,x1,y1", help="zoomed before/after crop, in original pixels (repeat)")
    c.add_argument("--views", type=int, metavar="N", help="multi-view sheet: report how much each of N equal-width views changed")
    c.set_defaults(fn=cmd_check)
    v = sub.add_parser("record", help="write the verdict for an attempt")
    v.add_argument("run_dir"); v.add_argument("--attempt", type=int, required=True)
    v.add_argument("-v", "--verdict", action="append", default=[], help='"<n>=pass: reason" or "<n>=fail: reason", one per criterion')
    v.add_argument("--note"); v.add_argument("--amend", action="store_true")
    v.add_argument("--taste", action="append", default=[], help="a taste question you noticed but must not judge (goes to the owner)")
    v.add_argument("--verdicts-file", metavar="FILE", help='YAML/JSON {1: "pass: reason", 2: "fail: reason"} (combines with -v)')
    v.add_argument("--finish", action="store_true", help="when this verdict ends the run (winner or a cap), write the sheet and report too")
    v.add_argument("--copy-to", metavar="PATH", help="with --finish: copy the winner/best attempt here")
    v.add_argument("--cols", type=int, help="with --finish: contact-sheet columns")
    v.set_defaults(fn=cmd_record)
    s = sub.add_parser("status"); s.add_argument("run_dir"); s.add_argument("--json", action="store_true"); s.set_defaults(fn=cmd_status)
    fi = sub.add_parser("finish", help="contact sheet, report, winner/best_attempt copy"); fi.add_argument("run_dir")
    fi.add_argument("--copy-to", metavar="PATH", help="also copy the winner/best attempt here (file name, or folder ending in /)")
    fi.add_argument("--cols", type=int, help="contact-sheet columns (default 2, or 3 for more than 4 images)")
    fi.set_defaults(fn=cmd_finish)
    cp = sub.add_parser("caps", help="raise or change a run's caps/ladder (owner-approved; logged; reopens a cap-stopped run)")
    cp.add_argument("run_dir"); cp.add_argument("--max-attempts", type=int); cp.add_argument("--max-spend", type=float)
    cp.add_argument("--add-model", action="append", default=[]); cp.add_argument("--reason", required=True)
    cp.set_defaults(fn=cmd_caps)
    ls = sub.add_parser("list", help="list task runs"); ls.add_argument("--name"); ls.add_argument("--json", action="store_true")
    ls.add_argument("--all", action="store_true", help="include self-test runs"); ls.set_defaults(fn=cmd_list)
    st = sub.add_parser("stop", help="end a run by hand"); st.add_argument("run_dir"); st.add_argument("--reason", required=True); st.set_defaults(fn=cmd_stop)
    a = ap.parse_args(argv)
    return a.fn(a)
