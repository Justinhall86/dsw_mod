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

## Control options (added 2026-12-02)

`gen` and `compare`:

| Option | What it does |
|---|---|
| `--dry-run` | Shows the model, the parameters that would be sent or skipped, the references and their sizes, the final prompt and the cost estimate. Sends nothing |
| `--max-cost USD` | Refuses before sending if the estimate is higher (compare: the total over all models) |
| `--keep ITEM` (repeat) | Appends "Keep everything else exactly the same: ITEM, ITEM." Name thin look-alike features here |
| `--prompt-append TEXT` (repeat) | Appends a sentence to the prompt (handy for retries without a new prompt file) |
| `-o DIR` | Output folder instead of `output/<date>/` |
| `--timeout SEC` | Seconds to wait per call (default 300) |

`gen` only: `--name STEM` (files `<STEM>_0.png` + `<STEM>.json`; refuses to overwrite), `--copy-to PATH` (also copy the result to a
file, or into a folder ending in `/`), `--check` (run the diff checker against the first reference into `<stem>_check/`),
`--skip-unsupported` (drop options the model lacks instead of failing), `--json` (print files, copies, cost, sidecar and check folder as JSON).

`models`: `--refs` (only models that take reference images), `--max-price USD` (cheapest per-image price at most this),
`--sort price`, `--json`.

Cost estimates use the live price list (the tier matching `--resolution` when there is one, otherwise the most expensive),
and the highest cost seen per image for that model (`output/.observed_costs.json`).

Example: preview, then run with a guard and keep the result where it belongs:

```
python tools/imagegen/imagegen.py gen -f prompt.txt -r concept.png --keep "the thin seam" --output-format png --dry-run
python tools/imagegen/imagegen.py gen -f prompt.txt -r concept.png --keep "the thin seam" --output-format png \
    --max-cost 0.02 --name concept_v2 --copy-to gallery/vehicles/frigate_lead/ --check
```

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

## Auto mode (`imagegen.py task ...`): unattended, criteria-judged image jobs

For a job that should be generated, judged against written criteria, retried or escalated, and stopped by hard caps.
Claude Code is the judge (it looks at each image); the tool makes each attempt, enforces the caps and the model ladder,
refuses to continue until the last attempt has a verdict, and writes the same ledger, contact sheet and report every time.
Nothing is ever deleted.

### Task file (`tools/imagegen/tasks/<name>.yaml`)

```yaml
name: restore_emblem                     # run folders go to output/tasks/<name>/<timestamp>/
chain: thorvald_frigate_candidate        # optional: tasks in a chain start on the model the chain last accepted
reference: ../output/2026-12-02/thorvald_frigate_candidate_clean.png   # or references: [a.png, b.png]; relative to this file
prompt: |                                # or prompt_file: prompt.txt
  Edit the attached image slightly: ... Keep everything else exactly the same: ...
criteria:                                # pass/fail facts, numbered 1..n in verdicts
  - The emblem on the teal panel is a crisp geometric triangle symbol in every view where the panel is visible
  - Nothing else changed (no visible unrequested change at normal viewing size)
taste:                                   # optional: never judged, reported to the owner
  - Does the new emblem feel like House Thorvald?
caps: {max_attempts: 4, max_spend_usd: 0.20}   # hard stops (defaults 5 and $0.25)
ladder: [meta/muse-image, google/gemini-3.1-flash-image]   # default: [meta/muse-image]
attempts_per_model: 2                    # failed attempts on one model before the next rung (default 2)
params: {output_format: png}             # passed where the model supports them
assume_image_tokens: 2000                # cost estimate for models priced per token (Gemini) before one has been seen
```

### The loop (what Claude Code does when asked to "run this image task in auto mode")

```
export OPENROUTER_API_KEY=proxy-injected        # cloud session; on a PC the key comes from .env
python tools/imagegen/imagegen.py task run    tools/imagegen/tasks/<name>.yaml   # new run folder + attempt 1
python tools/imagegen/imagegen.py task check  <run_dir> --attempt N             # diff vs the original (changed-region crops)
python tools/imagegen/imagegen.py task record <run_dir> --attempt N -v "1=pass: reason" -v "2=fail: reason" [--taste "..."] [--note "..."]
python tools/imagegen/imagegen.py task run    <run_dir> [--prompt-file adjusted.txt] [--from-attempt N] [--note "why"]
python tools/imagegen/imagegen.py task status <run_dir>
python tools/imagegen/imagegen.py task finish <run_dir>                         # contact_sheet.jpg, report.md, winner/best_attempt
python tools/imagegen/imagegen.py task stop   <run_dir> --reason "..."
```

1. `task run <task.yaml>` starts a run and makes attempt 1 on the first model of the ladder.
2. Judge it: open the attempt image and `attempt<N>_check/` (`changes_1.jpg`, `before_after.jpg`), zoom where the criteria point.
   Give **every** criterion a verdict with a one-line reason. Judge only facts. If you notice a matter of taste (a design
   change, "looks more Spice Wars"), record it with `--taste`, never as a fail. "Nothing else changed" means no visible
   unrequested change at normal size: every model redraws the whole image, so the diff is never zero.
3. All pass: the run is accepted (and the chain remembers the model). Go to 6.
4. Any fail: `task run <run_dir>` again. If the failure suggests a fix, write an adjusted prompt file and pass `--prompt-file`
   (it is saved as `attempt<N>_prompt.txt` and flagged as changed). Retries edit the **original** by default; use
   `--from-attempt N` only to build on an attempt (the original goes along as a second reference). After
   `attempts_per_model` fails the tool moves to the next model and logs the switch.
5. The tool stops by itself when the attempt cap is reached, the next call could cross the spend cap (it estimates the worst
   case from the live price list and the highest cost seen for that model), or the ladder is used up.
6. `task finish <run_dir>`, then send the user `contact_sheet.jpg` and `report.md` (and `winner.*` or `best_attempt.*`).

More task options:
- `task run ... --dry-run` shows the next model, estimate, prompt and whether the caps allow it, without creating a run or changing the ledger;
  `--prompt-append TEXT` / `--keep ITEM` adjust the prompt without a file; the diff check runs automatically after each attempt (`--no-check` to skip).
- `task check <run_dir> --attempt N --crop x0,y0,x1,y1 --views 5` adds zoomed before/after crops (original pixels) and a per-view
  changed-% sheet for multi-view concept sheets.
- `task record ... --verdicts-file v.yaml` (`{1: "pass: reason", 2: "fail: reason"}`) and `--finish [--copy-to PATH]` (writes the sheet and
  report as soon as the run ends).
- `task finish <run_dir> --copy-to PATH --cols N`; `task status <run_dir> --json`; `task list [--name X] [--all] [--json]`.
- `task caps <run_dir> --max-attempts N --max-spend USD --add-model ID --reason "owner approved ..."` raises caps (logged in the ledger) and
  reopens a run that a cap had stopped. Only raise caps when the owner approved it.

Guards: a `.lock` stops two runs on one folder; `record` needs every criterion and refuses to overwrite without `--amend`;
`run` refuses while the last attempt is unjudged or the run is accepted/stopped. Every attempt also goes into
`output/cost_log.csv` (command `task:<name>`). The key is never written anywhere.

Run folder: `task.yaml` (copy), `ledger.json`, `ref_<i>.*` (copies of the references), `attempt<N>.png`,
`attempt<N>_prompt.txt`, `attempt<N>.json` (response record), `attempt<N>_check/`, `contact_sheet.jpg`, `report.md`,
`winner.*` or `best_attempt.*`. `output/chains.json` holds each chain's accepted model; `output/.observed_costs.json`
the highest cost per image seen per model.
