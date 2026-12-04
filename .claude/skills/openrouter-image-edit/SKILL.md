---
name: openrouter-image-edit
description: Edit or generate concept art with an image model through the user's OpenRouter account (default Meta Muse Image, about $0.01 an image), using the repo tool tools/imagegen, and iterate small edits until they are right. Covers the key and network setup, writing "edit this image slightly" prompts, checking every pass for missed and unwanted changes (scripts/check_edit.py), targeted follow-up passes, comparing models, reading prices, and reporting cost. Use it whenever the user attaches or names an image and asks to change, remove, recolour, clean up or add something in it, wants concept art or a variation made, says "edit the attached image", "remove the antennas", "change the panel to blue", "make another version", mentions OpenRouter, Muse, imagegen, image models or image-model pricing, or wants several models compared on the same prompt, even if they do not name the tool.
---

# Image edits through OpenRouter (tools/imagegen)

The tool is **`tools/imagegen/imagegen.py`** (commands `gen`, `compare`, `models`; its README lists every option).
This skill is the working method around it: how to get a small edit right in as few paid passes as possible, and how to
prove to the user what changed. `references/lessons.md` has the detail behind each step and what each model really does;
read it before the first edit of a session, and add to it when you learn something new.

## 0. Before the first call

- **Key.** The tool reads `OPENROUTER_API_KEY`, or `tools/imagegen/.env` (git-ignored). Never ask the user to paste a key into chat.
  - *Cloud session:* openrouter.ai is reached only through the environment's network secret. If a call fails with a proxy
    `403` / "CONNECT tunnel failed", the secret is missing: ask for it with the credential tool (host `openrouter.ai`, bearer),
    which also opens the host. With the secret saved, run every command with the placeholder
    `OPENROUTER_API_KEY=proxy-injected` (the proxy overwrites the header with the real key).
  - *User's PC:* the key goes in `tools/imagegen/.env` as `OPENROUTER_API_KEY=sk-or-...`.
- **Python.** `requests` and `pillow` (`pip install -r tools/imagegen/requirements.txt`); `check_edit.py` also needs numpy.
- **Model facts change.** `python tools/imagegen/imagegen.py models --filter <name>` gives the live parameters, reference limit
  and price. Check before promising a format, ratio, seed or price; don't rely on memory or on this file for numbers.

## 1. Look at the input first

Note its size and aspect ratio, and list the features the user wants kept (shape, emblem, lights, layout of a multi-view sheet,
background). Multi-view sheets (5 views of one unit) matter: every item to remove exists once per view, and the model
tends to miss some instances. Large originals are fine to send (a 6144 px, 2.7 MB JPEG worked), but the result comes back
at about 2K (see lessons).

## 2. Write the edit prompt

Use the user's words when they gave a full prompt; otherwise build it like this, because each part prevents a failure we have seen:

```
Edit the attached image slightly: <the change, naming each item to remove/alter, and where>.
Fill those areas with <the surrounding material> so it looks like they were never there.
Keep everything else exactly the same: <explicit list of what must survive, including thin or small features
that resemble what is being removed>, the colours, the <layout/views>, the background and the lighting.
```

- Name look-alike features to keep. "Remove the thin antennas" also erased a thin seam line running through the emblem.
- Say "on the leftmost view only" (or similar) when the change is local; the model follows positional words well.
- Put long prompts in a file (`-f prompt.txt`) so shell quoting can't mangle them.

## 3. Run one pass

```
OPENROUTER_API_KEY=proxy-injected python tools/imagegen/imagegen.py gen -f prompt.txt -r <image> --output-format png
```

Preview first with `--dry-run` (prompt, params, cost; free). Build edit prompts with `--keep "item"` (repeat) and
`--prompt-append`, guard spend with `--max-cost`, name and place the result with `--name` / `--copy-to`, and add `--check` to run
the checker in the same command (see the tool README, "Control options"). Use `--output-format png` for edits (Muse defaults to WebP). One image per pass (`-n 1`) unless the user wants variants:
cost scales with images. The tool prints the saved path and `usage.cost`; it also writes a JSON sidecar and a row in
`tools/imagegen/output/cost_log.csv`.

## 4. Check the pass (don't skip; this is where the quality comes from)

```
python .claude/skills/openrouter-image-edit/scripts/check_edit.py <original> <pass1.png> [<pass2.png> ...] \
    -o <scratch>/check --labels "pass 1" "pass 2"
```

Add `--crop x0,y0,x1,y1` (repeat; original pixels) for zoomed before/after crops of the places the edit should touch, and
`--views N` on multi-view sheets to see how much each view changed. It writes `before_after.jpg` (all passes stacked), `diff_<i>.jpg` (changes tinted red) and `changes_<i>.jpg`
(before/after crops of the biggest changed regions), always **against the original**. Then look, in this order:
1. `changes_<i>.jpg`: is every changed region a wanted change? Anything else is collateral damage (e.g. a seam erased).
2. The full images side by side (and zoomed crops of each place an item should have gone): was every instance changed?
   Faint items (thin outlines, small hatches) can fall below the diff threshold (try `--thresh 8`), so a region list
   without them does not prove they were removed.
3. Size/aspect line in the script output: the aspect should match; resolution will usually drop.

## 5. Follow up only where needed

- If some instances were missed, run a **targeted pass on the latest output**, naming only what is left and where
  ("on the leftmost view only, remove the small square hatch...; keep everything else, including the other four views").
- Re-check against the original after each pass. Every pass redraws the whole image slightly, so drift adds up (edges and
  emblems shift a little more each time). Two or three passes is the practical limit; after that, restart from the
  original with a better prompt instead.
- If a pass damaged something you can't recover by prompting (a seam erased), say so and offer a fix pass rather than
  silently re-rolling.

## 6. Deliver and report

- Send the final image and `before_after.jpg` to the user (SendUserFile, render). Output lives in the git-ignored
  `tools/imagegen/output/<date>/`; copy the final to wherever the user wants it kept, with a clear name.
- Report plainly: what changed, what did not, any unwanted change, the output size vs the original, the number of passes and
  the total cost (sum of the passes' `usage.cost`).
- Spend: tell the user before anything beyond a few cents (many variants, expensive models, 4K tiers).

## Auto mode (unattended, criteria-judged)

When the user wants a job run unattended ("auto mode", "keep trying until it's right", a task file in `tools/imagegen/tasks/`),
use `imagegen.py task run/check/record/finish`. The tool holds the caps, the model ladder and the ledger; you judge each
attempt against the written criteria. The exact procedure is in `tools/imagegen/README.md`, section "Auto mode". Follow it
rather than looping `gen` by hand, so every attempt, verdict and cent is recorded.

## Comparing models

```
python tools/imagegen/imagegen.py compare -f prompt.txt -r <image> -m meta/muse-image -m black-forest-labs/flux-3-image-klein
```

Options a model does not support are skipped for that model (and noted); each model's image and sidecar plus
`compare_sheet.jpg` land in `output/<date>/compare_<time>/`. Run `models` first and pick the cheap tier on purpose
(`--resolution 768` on Klein is $0.008).

## Files

- `scripts/check_edit.py`: the pass checker (Pillow + numpy).
- `references/lessons.md`: what we learned from real runs (model behaviour, prices, failure cases, environment quirks).
- The tool itself, its README and the cost log: `tools/imagegen/`.
