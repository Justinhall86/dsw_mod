# Lessons from real runs

Add a dated line under the right heading whenever a run teaches something. Keep numbers sourced (live model record or a run).

## OpenRouter API (checked 2026-12-02)

- `POST https://openrouter.ai/api/v1/images`, Bearer auth. Body: `model`, `prompt`, `response_format` (`b64_json` default or `url`),
  `input_references: [{"type": "image_url", "image_url": {"url": "data:image/png;base64,..."}}]`, plus model-specific parameters.
- Response: `data[i].b64_json` + `data[i].media_type`, and `usage.cost` in USD (also token counts; `image_tokens` ~916 for one Muse image).
- `GET /api/v1/images/models` lists ~66 models with `supported_parameters` (types: enum with `values`, range with `min`/`max`,
  or boolean with no values). **It has no prices.** Prices are only in `GET /api/v1/images/models/{author}/{slug}/endpoints`
  (`pricing: [{billable, unit, cost_usd, variant}]`). `variant` is the size tier (`768`, `1k`, `2k`, `4k`), so one model can have
  five prices; some bill per megapixel or charge for input images.
- Parameter names seen across models: aspect_ratio, input_references, n, resolution, output_format, seed, background, quality,
  output_compression, size. Some models need at least one reference (edit-only: `krea/k3-edit`, the `recraft-v4-styles*` family);
  a few accept none.
- No published per-image size limit for references; the tool guards at 8 MB. A 2.7 MB, 6144 × 3360 JPEG was accepted.

## Meta Muse Image (`meta/muse-image`)

- One provider (Meta); $0.01 per output image, references free. `n` 1-10, references 0-10, 27 aspect ratios (8:1 to 1:8),
  `output_format` png/jpeg/webp (default WebP). **No `seed`, `resolution`, `quality` or `background`.** `size` is listed with no values.
- Output is about 2K on the long side whatever goes in: text-to-image 1920 × 1280; 640 × 400 in → 1920 × 1200 out;
  6144 × 3360 in → 2080 × 1136 out. Aspect ratio of a reference is kept (1.829 → 1.831).
- Speed: 7-13 s per image.
- Edits are good but not pixel-exact: framing can shift slightly, and the whole image is redrawn, so small surfaces, edges and
  emblems change a little on every pass.

## Edit behaviour (2026-12-02, Thorvald frigate candidate concept sheet, 5 views)

- A single "remove A, B and C" pass removed every antenna and dome but **missed one of the two square side hatches** (on the
  leftmost view). A second pass on the output, naming only that hatch and "on the leftmost view only", removed it and left the
  other views essentially as they were (small edge drift, see below). Total $0.02.
- **Collateral damage:** "remove the thin antennas" also erased the thin vertical seam where it crossed the teal emblem panel on
  both front views. Name thin look-alike features in the keep list.
- Chained passes add drift: the second pass changed 2.8 % of the image vs the original, against 1.4 % after the first, mostly small
  edge shifts the user did not ask for. Check every pass against the original, not just the previous pass.
- Simple flat test image (grey hull, teal panel): "change the teal panel to deep blue" came back right in one pass with both Muse
  and FLUX 3 Image Klein; Klein's blue was brighter / more saturated.

## Other models

- FLUX 3 Image Klein (`black-forest-labs/flux-3-image-klein`): $0.008 @768, $0.009 @1k, $0.011 @1.5k, $0.014 @2k, $0.036 @4k;
  references 0-10; supports seed and resolution. About 5 s. A good cheap second opinion in `compare`.
- Cheapest seen (2026-12-02): Recraft v4.1 flash at $0.007, but it takes no references (text-to-image only).

## Environment quirks

- Claude Code cloud session: openrouter.ai is blocked until the OpenRouter key is saved as a network secret for that host; then the
  proxy injects it. Run the tool with `OPENROUTER_API_KEY=proxy-injected`. A wrong-key 401 cannot be reproduced there (the proxy
  replaces whatever key is sent).
- The repo's root `.gitignore` ignores `*test*.*`, so files with "test" in the name are never committed.
- `tools/imagegen/output/` (images, sidecars, cost log) is git-ignored. Copy finals the user wants to keep elsewhere.

## Auto mode (2026-12-02)

- First live task (`restore_emblem`): Muse restored a crisp emblem on all five views in one attempt ($0.01, 2.1 % changed), but
  drew a different design (a triangle of 16 small triangles instead of the original three-part triangle) and a brighter glow.
  "Crisp geometric triangle" was met literally; whether the design is right is taste, so it went to the owner as a taste flag.
  Write the criterion more tightly (describe the emblem's structure) if the design itself must be kept.
- Gemini 3.1 Flash Image is priced per output token ($6e-05) with no tokens-per-image figure; auto mode assumes 2,000 tokens
  ($0.132) until it has seen a real cost.
