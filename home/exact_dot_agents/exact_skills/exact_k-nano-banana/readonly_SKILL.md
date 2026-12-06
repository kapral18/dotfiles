---
name: k-nano-banana
description: "Use only when the user names Nano Banana, ,nano-banana, Gemini/Google image, or gemini-*-image."
tool_version: ",nano-banana 2.0.0"
---

# Nano Banana

Cloud raster generate/edit via `,nano-banana` (`~/bin/,nano-banana` → `~/lib/,nano-banana/main.py`) in one headless `agy -p` turn using the user's Google sign-in (no API key).
Every prompt and `-i` image is uploaded to Google.

## Boundaries

- **Explicit trigger required:** confirm THIS turn named Nano Banana, `,nano-banana`, Gemini image, Google image gen/edit, or `gemini-*-image`.
  Otherwise stop without calling the CLI.
- **Not for:** unnamed image/edit requests, SVG/vector output (raster only; trace with `vtracer`/`potrace` or emit SVG via text model), video input, or photos that must stay local.

## Usage

Run `,nano-banana "<prompt>"` (allow up to 10 min; typical 40–60 s).
Flags (match completion): `-o/--output`, `-i/--input` (repeatable local image), `-a/--aspect-ratio`, `-s/--size`, `--version`, `-h/--help`.

- **Edit / style / iterate:** pass `-i <image>` with the delta instruction.
- **Semantic inpaint:** `-i` plus `"change only X to Y; keep the rest unchanged"` (no mask file).
- **Compose:** repeat `-i` and name each image's role in the prompt.
- Done when stdout prints a path and that file exists.

## Verified behavior & limits

- **Stdout = path only** (usable as `img=$(,nano-banana "...")`).
  No `-o` writes to cwd using a prompt slug (max 50 chars) + image extension.
- **Format:** currently returns one 1024×1024 JPEG; `-o foo.png` still writes JPEG bytes (convert with `magick` for real PNG).
- **`-a` / `-s` are prompt hints**, not hard API parameters. No model flag exists (fixed by Antigravity).
- **Inputs:** png/jpeg/webp/heic/heif; converted to PNG with EXIF/GPS stripped (`magick -auto-orient -strip`) in a temp workspace.
- **History:** runs persist in Antigravity history (`~/.gemini/antigravity-cli/brain/<conversation_id>/`).
- **Errors** exit non-zero with `ERROR:` and write no file: `no image` → rephrase prompt;
  `agy failed` → run `agy` interactively once to sign in.
