# imagegen: image generation and editing through OpenRouter

A small command-line tool for concept art: send a prompt, optionally with reference images (to edit an existing concept),
to an image model on OpenRouter and save what comes back. Default model: **`meta/muse-image`** ($0.01 per output image,
checked 2026-12-02 on its endpoints record).

## Install

```
pip install -r tools/imagegen/requirements.txt      # requests; pillow only for the compare sheet
```

## The API key

Put it in **`tools/imagegen/.env`** as one line (this file is git-ignored; never commit it):

```
OPENROUTER_API_KEY=sk-or-...
```

or set the environment variable `OPENROUTER_API_KEY`. Keys: https://openrouter.ai/settings/keys.
The key is only sent in the `Authorization` header. It is never printed, logged or written to a sidecar.
If no key is found, the tool says where to put it and stops.

*Claude Code cloud sessions:* the key is saved as a network secret for `openrouter.ai` on the environment, and the proxy adds it to each
request. Run with a placeholder: `OPENROUTER_API_KEY=proxy-injected python tools/imagegen/imagegen.py ...`

## Examples

```
# 1. text to image
python tools/imagegen/imagegen.py gen "a stylised floating armoured ship, plain grey background"

# 2. edit an existing concept (prompt from a file, two references, 16:9 PNG)
python tools/imagegen/imagegen.py gen -f prompt.txt -r concept.jpg -r detail.png --aspect-ratio 16:9 --output-format png

# 3. the same edit on two models, side by side
python tools/imagegen/imagegen.py compare "Edit the attached image slightly: change the teal panel to deep blue. No other changes." \
    -r concept.jpg -m meta/muse-image -m black-forest-labs/flux-3-image-klein
```

Also: `python tools/imagegen/imagegen.py models` lists every image model OpenRouter offers right now, with references allowed,
parameters and per-provider prices (`--filter flux`, `--no-pricing` for speed). `gen -h` lists every option.

## What gets written

- `output/<YYYY-MM-DD>/<HHMMSS>_<model>_<i>.<ext>`: the images (format from the bytes: Muse returns WebP by default).
- `output/<YYYY-MM-DD>/<HHMMSS>_<model>.json`: sidecar with timestamp, prompt, model, parameters sent (and any skipped),
  reference file names, `usage.cost` in USD, time taken, and the response minus the image data.
- `output/<YYYY-MM-DD>/compare_<HHMMSS>/`: one image and sidecar per model, plus `compare_sheet.jpg`.
- `output/cost_log.csv`: one row per model call (timestamp, model, images, cost, prompt, references, files).
- `output/.models_cache.json`: the model list, re-read after 6 hours (`models --refresh` forces it).

## Options and checks

`--aspect-ratio`, `-n`, `--seed`, `--resolution`, `--quality`, `--output-format`, `--background` are checked against the
model's live `supported_parameters` before anything is sent. With `gen`, an option the model does not accept is an error that
lists what it does accept. With `compare`, it is skipped for that model and noted. The tool also refuses:
- more references than the model allows, and none for an edit-only model (e.g. `krea/k3-edit` needs at least one);
- references that are not png/jpg/webp, and any over 8 MB (a local guard: OpenRouter does not publish a per-image limit);
- model ids OpenRouter does not list (it suggests similar ones).

OpenRouter errors are reported with their message plus a hint (401 bad key, 402 no credit, 429 rate limit, ...).

## Muse Image (`meta/muse-image`), as of 2026-12-02

| | |
|---|---|
| Provider | Meta (the only one) |
| Price | $0.01 per output image (nothing for input/references) |
| References | 0 to 10 (`input_references`) |
| `n` | 1 to 10 |
| `aspect_ratio` | 1:1, 1:2, 1:3, 1:4, 1:8, 2:1, 2:3, 3:1, 2.35:1, 3:2, 3:4, 4:1, 4:3, 4:5, 5:2, 5:4, 5:7, 7:5, 8:1, 9:16, 16:9, 9:19.5, 19.5:9, 9:20, 20:9, 9:21, 21:9 |
| `output_format` | png, jpeg, webp (default WebP) |
| `size` | listed but undocumented (type "boolean"); the tool does not expose it |
| Not supported | `seed`, `resolution`, `quality`, `background` |
| Output seen | 1920 × 1280 for text-to-image; an edit keeps the reference's proportions (640 × 400 in → 1920 × 1200 out) |
