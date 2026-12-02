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
import sys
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
    rec = get(f"/images/models/{model_id}/endpoints", key)
    out = []
    for ep in rec.get("endpoints", []):
        prices = [f"${p.get('cost_usd')}/{p.get('unit')}" + (f" @{p['variant']}" if p.get("variant") else "")
                  + ("" if p.get("billable") == "output_image" else f" ({p.get('billable')})") for p in ep.get("pricing", [])]
        out.append((ep.get("provider_name"), "; ".join(prices) or "n/a"))
    return out


def ref_range(rec):
    r = (rec.get("supported_parameters") or {}).get("input_references") or {}
    return int(r.get("min", 0)), int(r.get("max", 0))


def cmd_models(a):
    key = api_key()
    models = list_models(key, refresh=a.refresh)
    if a.filter:
        models = [m for m in models if a.filter.lower() in (m["id"] + " " + m.get("name", "")).lower()]
    pricing = {}
    if not a.no_pricing:
        with cf.ThreadPoolExecutor(8) as ex:
            futs = {ex.submit(endpoint_pricing, key, m["id"]): m["id"] for m in models}
            for f in cf.as_completed(futs):
                try:
                    pricing[futs[f]] = f.result()
                except Fail as e:
                    pricing[futs[f]] = [("?", str(e).splitlines()[0])]
    print(f"{len(models)} image models on OpenRouter (live list; params = what each accepts besides the prompt)\n")
    for m in sorted(models, key=lambda m: m["id"]):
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


def run_one(key, model, prompt, refs, params, outdir, stem, command, drop_unsupported=False):
    rec = model_record(key, model)
    send, warns = check_params(rec, params, refs, drop_unsupported)
    for w in warns:
        print("  note:", w)
    resp = generate(key, model, prompt, refs, send)
    paths = save_images(resp, outdir, stem)
    cost = (resp.get("usage") or {}).get("cost")
    stamp = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    side = {"timestamp": stamp, "command": command, "model": model, "prompt": prompt, "params_sent": send,
            "params_not_sent": warns, "references": [pathlib.Path(r).name for r in refs],
            "cost_usd": cost, "usage": resp.get("usage"), "seconds": resp["_seconds"],
            "files": [p.name for p in paths], "response": response_meta(resp)}
    (outdir / f"{stem}.json").write_text(json.dumps(side, indent=2), encoding="utf-8")
    log_cost({"timestamp": stamp, "command": command, "model": model, "images": len(paths), "cost_usd": cost,
              "seconds": resp["_seconds"], "prompt": prompt[:200], "references": ";".join(side["references"]),
              "params": json.dumps(send), "files": ";".join(str(p.relative_to(OUT)) for p in paths)})
    return paths, cost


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
    return text


def user_params(a):
    return {"aspect_ratio": a.aspect_ratio, "n": a.n, "seed": a.seed, "resolution": a.resolution,
            "quality": a.quality, "output_format": a.output_format, "background": a.background}


def slug(model):
    return re.sub(r"[^A-Za-z0-9.]+", "-", model.split("/")[-1])


def cmd_gen(a):
    key = api_key()
    prompt = read_prompt(a)
    outdir = OUT / dt.date.today().isoformat()
    stem = dt.datetime.now().strftime("%H%M%S") + "_" + slug(a.model)
    paths, cost = run_one(key, a.model, prompt, a.ref, user_params(a), outdir, stem, "gen")
    for p in paths:
        print("saved", p)
    print(f"cost: ${cost}" if cost is not None else "cost: not reported")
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
    outdir = OUT / dt.date.today().isoformat() / ("compare_" + dt.datetime.now().strftime("%H%M%S"))
    results, total = [], 0.0
    for m in models:
        print(f"{m} ...")
        try:
            paths, cost = run_one(key, m, prompt, a.ref, user_params(a), outdir, slug(m), "compare", drop_unsupported=True)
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

    g = sub.add_parser("gen", help="generate or edit an image"); add_gen_args(g, False); g.set_defaults(fn=cmd_gen)
    c = sub.add_parser("compare", help="same prompt and references to several models (unsupported options are skipped per model)")
    add_gen_args(c, True); c.set_defaults(fn=cmd_compare)
    m = sub.add_parser("models", help="list OpenRouter's image models with parameters and pricing")
    m.add_argument("--filter", help="only models whose id or name contains this text")
    m.add_argument("--no-pricing", action="store_true", help="skip the per-model pricing lookups (faster)")
    m.add_argument("--refresh", action="store_true", help="ignore the 6-hour cache of the model list")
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
