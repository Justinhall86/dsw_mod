#!/usr/bin/env python3
"""imagegen: send image prompts (optionally with reference images) to an image model through OpenRouter and save the results.

    python imagegen.py gen "a stylised floating armoured ship, plain grey background"
    python imagegen.py gen -f prompt.txt -r concept.jpg --aspect-ratio 16:9
    python imagegen.py models [--filter flux] [--no-pricing]
    python imagegen.py compare "prompt" -r concept.jpg -m meta/muse-image -m black-forest-labs/flux-3-image-klein

Key: OPENROUTER_API_KEY in the environment, or a line OPENROUTER_API_KEY=... in a .env file next to this script.
The key is only ever sent in the Authorization header; it is never printed, logged or written to a sidecar.
Output: output/<YYYY-MM-DD>/ (images + .json sidecars), output/cost_log.csv. See README.md.
"""
import argparse
import base64
import concurrent.futures as cf
import csv
import datetime as dt
import json
import mimetypes
import os
import pathlib
import re
import shutil
import subprocess
import sys
import textwrap
import time

import requests

API = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "meta/muse-image"
HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "output"
CACHE = OUT / ".models_cache.json"
CACHE_MAX_AGE = 6 * 3600                     # re-read the model list after 6 hours
REF_EXTS = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
REF_MAX_MB = 8.0                              # local guard; OpenRouter does not publish a per-image limit (see README)

# parameters this tool knows how to pass, and the CLI flag that sets each one
PARAMS = {"aspect_ratio": "--aspect-ratio", "n": "-n", "seed": "--seed", "resolution": "--resolution",
          "quality": "--quality", "output_format": "--output-format", "background": "--background"}


class Fail(Exception):
    """A user-facing error: printed without a traceback."""


# ------------------------------------------------------------------ key and HTTP
def api_key():
    key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not key:
        env = HERE / ".env"
        if env.exists():
            for line in env.read_text(encoding="utf-8").splitlines():
                m = re.match(r"\s*(?:export\s+)?OPENROUTER_API_KEY\s*=\s*(.*)\s*$", line)
                if m:
                    key = m.group(1).strip().strip('"').strip("'")
    if not key:
        raise Fail("No OpenRouter API key found.\n"
                   f"  Put it in {HERE / '.env'} as one line:  OPENROUTER_API_KEY=sk-or-...\n"
                   "  or set the environment variable OPENROUTER_API_KEY.\n"
                   "  (.env is git-ignored. Get a key at https://openrouter.ai/settings/keys)")
    return key


def _headers(key):
    return {"Authorization": f"Bearer {key}", "X-Title": "imagegen"}


def _explain(r):
    """Turn an OpenRouter error response into a readable message (never includes the key)."""
    try:
        body = r.json()
        err = body.get("error", body)
        msg = err.get("message") if isinstance(err, dict) else str(err)
        meta = err.get("metadata") if isinstance(err, dict) else None
    except ValueError:
        msg, meta = r.text[:500], None
    hint = {401: "The API key was rejected (wrong, revoked or missing). Check OPENROUTER_API_KEY / .env.",
            402: "Not enough credit on the OpenRouter account.",
            403: "Request refused (the key may lack access, or a moderation rule blocked the prompt).",
            404: "Unknown model or endpoint. Run `imagegen.py models` for current model ids.",
            408: "The model timed out. Try again, or try fewer images.",
            413: "The request is too large: shrink or remove reference images.",
            429: "Rate limited. Wait a little and retry.",
            502: "The provider failed or is down. Try again later or use another model.",
            503: "No provider is available for this model right now."}.get(r.status_code, "")
    out = f"OpenRouter returned HTTP {r.status_code}: {msg}"
    if meta:
        out += f"\n  details: {json.dumps(meta)[:600]}"
    if hint:
        out += f"\n  {hint}"
    return out


def get(path, key, timeout=60):
    try:
        r = requests.get(API + path, headers=_headers(key), timeout=timeout)
    except requests.RequestException as e:
        raise Fail(f"Could not reach OpenRouter ({API + path}): {e}")
    if r.status_code != 200:
        raise Fail(_explain(r))
    return r.json()


# ------------------------------------------------------------------ models
def list_models(key, refresh=False):
    if not refresh and CACHE.exists() and time.time() - CACHE.stat().st_mtime < CACHE_MAX_AGE:
        return json.loads(CACHE.read_text(encoding="utf-8"))
    data = get("/images/models", key)["data"]
    OUT.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(data), encoding="utf-8")
    return data


def model_record(key, model_id):
    for m in list_models(key):
        if m["id"] == model_id:
            return m
    for m in list_models(key, refresh=True):
        if m["id"] == model_id:
            return m
    close = [m["id"] for m in list_models(key) if model_id.split("/")[-1].split("-")[0] in m["id"]][:8]
    raise Fail(f"Model '{model_id}' is not an OpenRouter image model."
               + (f" Similar: {', '.join(close)}" if close else "") + "\n  Run `imagegen.py models` for the list.")


def endpoint_pricing(key, model_id):
    """[(provider, 'unit: $cost', ...)] from /images/models/{author}/{slug}/endpoints."""
    return endpoint_pricing_from(get(f"/images/models/{model_id}/endpoints", key))


def endpoint_pricing_from(rec):
    out = []
    for ep in rec.get("endpoints", []):
        prices = [f"${p.get('cost_usd')}/{p.get('unit')}" + (f" @{p['variant']}" if p.get("variant") else "")
                  + ("" if p.get("billable") == "output_image" else f" ({p.get('billable')})") for p in ep.get("pricing", [])]
        out.append((ep.get("provider_name"), "; ".join(prices) or "n/a"))
    return out


OBSERVED = OUT / ".observed_costs.json"   # model -> highest cost per image seen (keeps estimates honest)


def observed_costs():
    try:
        return json.loads(OBSERVED.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def note_observed(model, cost_per_image):
    if cost_per_image is None:
        return
    obs = observed_costs()
    if cost_per_image > obs.get(model, 0):
        obs[model] = cost_per_image
        OUT.mkdir(parents=True, exist_ok=True)
        OBSERVED.write_text(json.dumps(obs, indent=2), encoding="utf-8")


def estimate_cost(key, model, n_images=1, n_refs=0, assume_tokens=2000, resolution=None):
    """Worst-case USD for one call: the live price list (highest size tier; per-token prices x assume_tokens;
    per-megapixel x 4.2 MP) and the highest cost per image seen so far. Returns (usd, explanation)."""
    rec = get(f"/images/models/{model}/endpoints", key)
    worst = 0.0
    for ep in rec.get("endpoints", []):
        per_img = 0.0
        tiers = ep.get("pricing", [])
        if resolution and any(str(p.get("variant", "")).lower() == str(resolution).lower() for p in tiers):
            tiers = [p for p in tiers if not p.get("variant") or str(p["variant"]).lower() == str(resolution).lower()]
        for pr in tiers:
            c, unit, bill = float(pr.get("cost_usd") or 0), pr.get("unit"), pr.get("billable", "")
            qty = {"image": 1, "megapixel": 4.2, "token": assume_tokens}.get(unit)
            if qty is None:
                raise Fail(f"{model}: unknown price unit '{unit}'; cannot estimate the cost")
            if bill.startswith("input"):
                per_img += c * qty * max(n_refs, 0) / max(n_images, 1)
            else:
                per_img = max(per_img, c * qty) if unit == "image" else per_img + c * qty
        worst = max(worst, per_img)
    est, how = worst * n_images, [f"price list worst case ${worst * n_images:.4f}"]
    seen = observed_costs().get(model)
    if seen:
        est = max(est, seen * 1.1 * n_images)
        how.append(f"seen ${seen:.4f}/image")
    if est <= 0:
        raise Fail(f"{model}: no usable price on its endpoints record")
    return round(est, 4), "; ".join(how)


def cheapest_image_price(pricing_rec):
    """Lowest per-image output price across providers/tiers, or None if not priced per image."""
    vals = [float(p.get("cost_usd") or 0) for ep in pricing_rec.get("endpoints", []) for p in ep.get("pricing", [])
            if p.get("unit") == "image" and not str(p.get("billable", "")).startswith("input")]
    return min(vals) if vals else None


def ref_range(rec):
    r = (rec.get("supported_parameters") or {}).get("input_references") or {}
    return int(r.get("min", 0)), int(r.get("max", 0))


def cmd_models(a):
    key = api_key()
    models = list_models(key, refresh=a.refresh)
    if a.filter:
        models = [m for m in models if a.filter.lower() in (m["id"] + " " + m.get("name", "")).lower()]
    if a.refs:
        models = [m for m in models if ref_range(m)[1] > 0]
    need_prices = not a.no_pricing or a.max_price is not None or a.sort == "price"
    pricing, raw = {}, {}
    if need_prices:
        def both(mid):
            rec = get(f"/images/models/{mid}/endpoints", key)
            return rec, endpoint_pricing_from(rec)
        with cf.ThreadPoolExecutor(8) as ex:
            futs = {ex.submit(both, m["id"]): m["id"] for m in models}
            for f in cf.as_completed(futs):
                try:
                    raw[futs[f]], pricing[futs[f]] = f.result()
                except Fail as e:
                    pricing[futs[f]] = [("?", str(e).splitlines()[0])]
    low = {mid: cheapest_image_price(r) for mid, r in raw.items()}
    if a.max_price is not None:
        models = [m for m in models if low.get(m["id"]) is not None and low[m["id"]] <= a.max_price]
    order = (lambda m: (low.get(m["id"]) is None, low.get(m["id"]) or 0, m["id"])) if a.sort == "price" else (lambda m: m["id"])
    models = sorted(models, key=order)
    if a.json:
        print(json.dumps([{"id": m["id"], "name": m.get("name"), "refs": list(ref_range(m)),
                           "params": {k: v for k, v in (m.get("supported_parameters") or {}).items() if k != "input_references"},
                           "cheapest_per_image": low.get(m["id"]),
                           "pricing": [f"{p}: {pr}" for p, pr in pricing.get(m["id"], [])]} for m in models], indent=1))
        return 0
    print(f"{len(models)} image models on OpenRouter (live list; params = what each accepts besides the prompt)\n")
    for m in models:
        sp = m.get("supported_parameters") or {}
        lo, hi = ref_range(m)
        refs = "no refs" if hi == 0 else f"refs {lo}-{hi}" + ("  (needs a reference)" if lo > 0 else "")
        params = ", ".join(k for k in sp if k != "input_references")
        print(f"{m['id']}\n    {m.get('name', '')}  |  {refs}  |  params: {params or '-'}")
        for prov, price in pricing.get(m["id"], []):
            print(f"    {prov}: {price}")
    return 0


# ------------------------------------------------------------------ request building and checking
def to_data_url(path):
    p = pathlib.Path(path)
    if not p.is_file():
        raise Fail(f"Reference image not found: {path}")
    mime = REF_EXTS.get(p.suffix.lower())
    if not mime:
        raise Fail(f"Reference image {p.name}: only png, jpg/jpeg and webp are supported.")
    mb = p.stat().st_size / 1e6
    if mb > REF_MAX_MB:
        raise Fail(f"Reference image {p.name} is {mb:.1f} MB; the limit in this tool is {REF_MAX_MB} MB.\n"
                   "  Shrink it first (e.g. save as JPEG or scale it down to ~2000 px on the long side).")
    return f"data:{mime};base64,{base64.b64encode(p.read_bytes()).decode()}"


def check_params(rec, params, refs, drop_unsupported=False):
    """Validate params against the model's supported_parameters. Returns (params to send, warnings)."""
    sp = rec.get("supported_parameters") or {}
    send, warn = {}, []
    for k, v in params.items():
        if v is None:
            continue
        flag = PARAMS.get(k, k)
        spec = sp.get(k)
        if spec is None:
            msg = f"{rec['id']} does not support {flag} ({k}). Supported: {', '.join(PARAMS.get(x, x) for x in sp if x != 'input_references') or 'none'}"
            if drop_unsupported:
                warn.append(msg + " -> not sent")
                continue
            raise Fail(msg)
        t = spec.get("type")
        if t == "enum" and str(v) not in [str(x) for x in spec.get("values", [])]:
            msg = f"{rec['id']}: {flag} {v} is not allowed. Choose one of: {', '.join(map(str, spec['values']))}"
            if drop_unsupported:
                warn.append(msg + " -> not sent"); continue
            raise Fail(msg)
        if t == "range" and not (spec.get("min", v) <= v <= spec.get("max", v)):
            msg = f"{rec['id']}: {flag} {v} is outside {spec.get('min')}..{spec.get('max')}"
            if drop_unsupported and k == "n":
                v = max(spec.get("min", 1), min(v, spec.get("max", v)))
                warn.append(msg + f" -> sent n={v}")
            elif drop_unsupported:
                warn.append(msg + " -> not sent"); continue
            else:
                raise Fail(msg)
        send[k] = v
    lo, hi = ref_range(rec)
    if len(refs) < lo:
        raise Fail(f"{rec['id']} needs at least {lo} reference image(s) (an edit model). Add one with -r <image>.")
    if len(refs) > hi:
        raise Fail(f"{rec['id']} accepts at most {hi} reference image(s); you gave {len(refs)}."
                   + (" It is text-to-image only." if hi == 0 else ""))
    return send, warn


def generate(key, model, prompt, refs, params, timeout=300):
    body = {"model": model, "prompt": prompt, "response_format": "b64_json", **params}
    if refs:
        body["input_references"] = [{"type": "image_url", "image_url": {"url": to_data_url(r)}} for r in refs]
    t0 = time.time()
    try:
        r = requests.post(API + "/images", headers=_headers(key), json=body, timeout=timeout)
    except requests.Timeout:
        raise Fail(f"{model}: no answer within {timeout} s. Try again or use fewer images.")
    except requests.RequestException as e:
        raise Fail(f"Could not reach OpenRouter: {e}")
    if r.status_code != 200:
        raise Fail(f"{model}: " + _explain(r))
    resp = r.json()
    if not resp.get("data"):
        raise Fail(f"{model}: the response contained no images. Response keys: {sorted(resp)}")
    resp["_seconds"] = round(time.time() - t0, 1)
    return resp


# ------------------------------------------------------------------ saving
EXT = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}


def _sniff(raw):
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if raw[:3] == b"\xff\xd8\xff":
        return "jpg"
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "webp"
    return None


def save_images(resp, outdir, stem):
    outdir.mkdir(parents=True, exist_ok=True)
    paths = []
    for i, img in enumerate(resp["data"]):
        if img.get("b64_json"):
            raw = base64.b64decode(img["b64_json"])
        elif img.get("url"):
            u = img["url"]
            if u.startswith("data:"):
                raw = base64.b64decode(u.split(",", 1)[1])
            else:
                rr = requests.get(u, timeout=120); rr.raise_for_status(); raw = rr.content
        else:
            raise Fail(f"Image {i} in the response has neither b64_json nor url: keys {sorted(img)}")
        ext = _sniff(raw) or EXT.get(img.get("media_type") or img.get("mime_type") or "", "png")
        p = outdir / f"{stem}_{i}.{ext}"
        p.write_bytes(raw)
        paths.append(p)
    return paths


def response_meta(resp):
    """Everything in the response except the image bytes (for the sidecar)."""
    meta = {k: v for k, v in resp.items() if k not in ("data", "_seconds", "usage")}   # usage is stored once, at the top
    meta["images"] = [{k: (v if k not in ("b64_json", "url") else f"<{len(v)} chars>") for k, v in img.items()}
                      for img in resp.get("data", [])]
    return meta


def log_cost(row):
    OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / "cost_log.csv"
    new = not f.exists()
    cols = ["timestamp", "command", "model", "images", "cost_usd", "seconds", "prompt", "references", "params", "files"]
    with f.open("a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        if new:
            w.writeheader()
        w.writerow({c: row.get(c, "") for c in cols})


def run_one(key, model, prompt, refs, params, outdir, stem, command, drop_unsupported=False, timeout=300, quiet=False):
    rec = model_record(key, model)
    send, warns = check_params(rec, params, refs, drop_unsupported)
    for w in warns:
        if not quiet:
            print("  note:", w)
    resp = generate(key, model, prompt, refs, send, timeout=timeout)
    paths = save_images(resp, outdir, stem)
    cost = (resp.get("usage") or {}).get("cost")
    stamp = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    side = {"timestamp": stamp, "command": command, "model": model, "prompt": prompt, "params_sent": send,
            "params_not_sent": warns, "references": [pathlib.Path(r).name for r in refs],
            "cost_usd": cost, "usage": resp.get("usage"), "seconds": resp["_seconds"],
            "files": [p.name for p in paths], "response": response_meta(resp)}
    (outdir / f"{stem}.json").write_text(json.dumps(side, indent=2), encoding="utf-8")
    note_observed(model, cost / max(len(paths), 1) if cost is not None else None)
    log_cost({"timestamp": stamp, "command": command, "model": model, "images": len(paths), "cost_usd": cost,
              "seconds": resp["_seconds"], "prompt": prompt[:200], "references": ";".join(side["references"]),
              "params": json.dumps(send), "files": ";".join(str(p.relative_to(OUT)) for p in paths)})
    return paths, cost


def build_prompt(text, append=(), keep=()):
    """Prompt + --prompt-append sentences + a 'Keep everything else exactly the same: ...' clause from --keep items."""
    parts = [text.strip()] + [s.strip() for s in append if s.strip()]
    if keep:
        parts.append("Keep everything else exactly the same: " + ", ".join(k.strip() for k in keep if k.strip()) + ".")
    return "\n".join(parts)


def read_prompt(a):
    if a.prompt_file:
        p = pathlib.Path(a.prompt_file)
        if not p.is_file():
            raise Fail(f"Prompt file not found: {p}")
        text = p.read_text(encoding="utf-8").strip()
    else:
        text = (a.prompt or "").strip()
    if not text:
        raise Fail("No prompt. Give it as an argument or with -f prompt.txt")
    return build_prompt(text, getattr(a, "prompt_append", None) or (), getattr(a, "keep", None) or ())


def preview(key, model, prompt, refs, params, drop_unsupported):
    """What a call would send and cost, without calling. Returns (estimate_usd, lines)."""
    rec = model_record(key, model)
    send, warns = check_params(rec, params, refs, drop_unsupported)
    for r in refs:
        to_data_url(r)                                  # same file checks as a real call
    est, how = estimate_cost(key, model, int(send.get("n") or 1), len(refs), resolution=send.get("resolution"))
    lines = [f"model: {model}", f"params sent: {json.dumps(send)}"] + [f"  not sent: {w}" for w in warns]
    lines += [f"references ({len(refs)}): " + ", ".join(f"{pathlib.Path(r).name} ({pathlib.Path(r).stat().st_size / 1e6:.1f} MB)" for r in refs),
              f"estimated cost: ${est:.4f} ({how})", "prompt:", textwrap.indent(prompt, "  ")]
    return est, lines


def run_check(original, edits, outdir, labels=None):
    """Run the openrouter-image-edit skill's check_edit.py; returns its stdout (or a note if it is missing)."""
    checker = HERE.parent.parent / ".claude" / "skills" / "openrouter-image-edit" / "scripts" / "check_edit.py"
    if not checker.exists():
        return f"(checker not found at {checker})"
    cmd = [sys.executable, str(checker), str(original)] + [str(e) for e in edits] + ["-o", str(outdir)]
    if labels:
        cmd += ["--labels"] + list(labels)
    r = subprocess.run(cmd, capture_output=True, text=True)
    return (r.stdout.strip() or r.stderr.strip())


def user_params(a):
    return {"aspect_ratio": a.aspect_ratio, "n": a.n, "seed": a.seed, "resolution": a.resolution,
            "quality": a.quality, "output_format": a.output_format, "background": a.background}


def slug(model):
    return re.sub(r"[^A-Za-z0-9.]+", "-", model.split("/")[-1])


def cmd_gen(a):
    key = api_key()
    prompt = read_prompt(a)
    if a.dry_run or a.max_cost is not None:
        est, lines = preview(key, a.model, prompt, a.ref, user_params(a), a.skip_unsupported)
        if a.dry_run:
            print("DRY RUN (nothing sent, nothing spent)\n" + "\n".join(lines))
            return 0
        if est > a.max_cost:
            raise Fail(f"estimated cost ${est:.4f} is over --max-cost ${a.max_cost:.4f}; nothing sent")
    outdir = pathlib.Path(a.out).resolve() if a.out else OUT / dt.date.today().isoformat()
    stem = a.name or (dt.datetime.now().strftime("%H%M%S") + "_" + slug(a.model))
    if any(outdir.glob(f"{stem}_*.*")) or (outdir / f"{stem}.json").exists():
        raise Fail(f"{outdir / stem}_* already exists; pick another --name (nothing is overwritten)")
    paths, cost = run_one(key, a.model, prompt, a.ref, user_params(a), outdir, stem, "gen",
                          drop_unsupported=a.skip_unsupported, timeout=a.timeout, quiet=a.json)
    copies = []
    if a.copy_to:
        dst = pathlib.Path(a.copy_to)
        if len(paths) > 1 or a.copy_to.endswith(("/", os.sep)) or dst.is_dir():
            dst.mkdir(parents=True, exist_ok=True)
            copies = [dst / p.name for p in paths]
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            copies = [dst if dst.suffix else dst.with_suffix(paths[0].suffix)]
        for src, d in zip(paths, copies):
            if d.exists():
                raise Fail(f"--copy-to target {d} already exists (nothing is overwritten); the image is saved at {src}")
            shutil.copy(src, d)
    check = None
    if a.check:
        if not a.ref:
            check = "(--check needs a reference image to compare against)"
        else:
            check = run_check(a.ref[0], paths, outdir / f"{stem}_check")
    if a.json:
        print(json.dumps({"files": [str(p) for p in paths], "copies": [str(c) for c in copies], "cost_usd": cost,
                          "sidecar": str(outdir / f"{stem}.json"),
                          "check_dir": str(outdir / f"{stem}_check") if a.check and a.ref else None}, indent=1))
        return 0
    for p in paths:
        print("saved", p)
    for c in copies:
        print("copied to", c)
    print(f"cost: ${cost}" if cost is not None else "cost: not reported")
    if check:
        print("check:", check)
    return 0


def contact_sheet(results, out_png, prompt):
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        print("  (pip install pillow to also get a side-by-side sheet)")
        return None
    tiles = []
    for model, paths, err in results:
        for p in (paths or [None]):
            im = Image.open(p).convert("RGB") if p else Image.new("RGB", (512, 512), (60, 60, 60))
            im.thumbnail((512, 512))
            t = Image.new("RGB", (512, 560), (245, 245, 245)); t.paste(im, ((512 - im.width) // 2, (512 - im.height) // 2))
            ImageDraw.Draw(t).text((8, 520), (model if p else f"{model}: FAILED")[:80], fill=(0, 0, 0))
            tiles.append(t)
    sheet = Image.new("RGB", (512 * len(tiles), 600), "white")
    ImageDraw.Draw(sheet).text((8, 12), prompt[:200], fill=(0, 0, 0))
    for i, t in enumerate(tiles):
        sheet.paste(t, (512 * i, 40))
    sheet.save(out_png)
    return out_png


def cmd_compare(a):
    key = api_key()
    prompt = read_prompt(a)
    models = a.model or [DEFAULT_MODEL]
    if a.dry_run or a.max_cost is not None:
        total_est = 0.0
        for m in models:
            est, lines = preview(key, m, prompt, a.ref, user_params(a), True)
            total_est += est
            if a.dry_run:
                print("\n".join(lines[:-2]) + "\n")       # prompt printed once below
        if a.dry_run:
            print(f"total estimate: ${total_est:.4f}\nprompt:\n" + textwrap.indent(prompt, "  ") + "\nDRY RUN: nothing sent, nothing spent")
            return 0
        if total_est > a.max_cost:
            raise Fail(f"estimated total ${total_est:.4f} for {len(models)} models is over --max-cost ${a.max_cost:.4f}; nothing sent")
    outdir = (pathlib.Path(a.out).resolve() if a.out else OUT / dt.date.today().isoformat()) / ("compare_" + dt.datetime.now().strftime("%H%M%S"))
    results, total = [], 0.0
    for m in models:
        print(f"{m} ...")
        try:
            paths, cost = run_one(key, m, prompt, a.ref, user_params(a), outdir, slug(m), "compare", drop_unsupported=True,
                                  timeout=a.timeout)
            total += cost or 0
            print(f"  saved {', '.join(p.name for p in paths)}  cost ${cost}")
            results.append((m, paths, None))
        except Fail as e:
            print("  FAILED:", e)
            results.append((m, None, str(e)))
    sheet = contact_sheet(results, outdir / "compare_sheet.jpg", prompt)
    print(f"folder: {outdir}" + (f"\nsheet:  {sheet}" if sheet else "") + f"\ntotal cost: ${total:.4f}")
    return 0 if any(r[1] for r in results) else 1


# ------------------------------------------------------------------ CLI
def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["task"]:                      # auto mode lives in autotask.py (see README "Auto mode")
        import autotask
        try:
            return autotask.main(argv[1:])
        except autotask.IG.Fail as e:
            print("error:", e, file=sys.stderr)
            return 2
        except KeyboardInterrupt:
            return 130
    ap = argparse.ArgumentParser(prog="imagegen", description="OpenRouter image generation (default model: meta/muse-image)",
                                 epilog="Auto mode (criteria-judged retries with hard caps): imagegen.py task -h")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add_gen_args(p, multi_model):
        p.add_argument("prompt", nargs="?", help="prompt text (or use -f)")
        p.add_argument("-f", "--prompt-file", help="read the prompt from a text file")
        p.add_argument("-r", "--ref", action="append", default=[], help="reference image (png/jpg/webp); repeat for several")
        if multi_model:
            p.add_argument("-m", "--model", action="append", help="model id; repeat for each model to compare")
        else:
            p.add_argument("-m", "--model", default=DEFAULT_MODEL, help=f"model id (default {DEFAULT_MODEL})")
        p.add_argument("--aspect-ratio", help="e.g. 1:1, 16:9 (only if the model supports it)")
        p.add_argument("-n", type=int, help="number of images (only if the model supports it)")
        p.add_argument("--seed", type=int, help="seed (only if the model supports it)")
        p.add_argument("--resolution", help="e.g. 1K, 2K (only if the model supports it)")
        p.add_argument("--quality", help="e.g. low, high (only if the model supports it)")
        p.add_argument("--output-format", help="png, jpeg or webp (only if the model supports it)")
        p.add_argument("--background", help="opaque or transparent (only if the model supports it)")
        p.add_argument("--keep", action="append", default=[], metavar="ITEM",
                       help='append "Keep everything else exactly the same: ITEM, ITEM." (repeat; name thin look-alike features)')
        p.add_argument("--prompt-append", action="append", default=[], metavar="TEXT", help="append a sentence to the prompt (repeat)")
        p.add_argument("--dry-run", action="store_true", help="show model, params, references, prompt and cost estimate; send nothing")
        p.add_argument("--max-cost", type=float, metavar="USD", help="refuse if the estimated cost (compare: total) is higher")
        p.add_argument("-o", "--out", metavar="DIR", help="output folder (default output/<date>/)")
        p.add_argument("--timeout", type=int, default=300, metavar="SEC", help="seconds to wait per call (default 300)")
        if not multi_model:
            p.add_argument("--name", metavar="STEM", help="file stem: <STEM>_0.png + <STEM>.json (default <HHMMSS>_<model>)")
            p.add_argument("--copy-to", metavar="PATH", help="also copy the result here (a file name, or a folder ending in /)")
            p.add_argument("--check", action="store_true", help="run check_edit.py against the first reference into <out>/<stem>_check/")
            p.add_argument("--skip-unsupported", action="store_true", help="drop options the model does not support (with a note) instead of failing")
            p.add_argument("--json", action="store_true", help="print the result (files, cost, sidecar, check dir) as JSON only")

    g = sub.add_parser("gen", help="generate or edit an image"); add_gen_args(g, False); g.set_defaults(fn=cmd_gen)
    c = sub.add_parser("compare", help="same prompt and references to several models (unsupported options are skipped per model)")
    add_gen_args(c, True); c.set_defaults(fn=cmd_compare)
    m = sub.add_parser("models", help="list OpenRouter's image models with parameters and pricing")
    m.add_argument("--filter", help="only models whose id or name contains this text")
    m.add_argument("--no-pricing", action="store_true", help="skip the per-model pricing lookups (faster)")
    m.add_argument("--refresh", action="store_true", help="ignore the 6-hour cache of the model list")
    m.add_argument("--refs", action="store_true", help="only models that accept reference images (can edit)")
    m.add_argument("--max-price", type=float, metavar="USD", help="only models whose cheapest per-image price is at most this")
    m.add_argument("--sort", choices=["id", "price"], default="id", help="sort by id (default) or cheapest per-image price")
    m.add_argument("--json", action="store_true", help="machine-readable list")
    m.set_defaults(fn=cmd_models)
    a = ap.parse_args(argv)
    try:
        return a.fn(a)
    except Fail as e:
        print("error:", e, file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
