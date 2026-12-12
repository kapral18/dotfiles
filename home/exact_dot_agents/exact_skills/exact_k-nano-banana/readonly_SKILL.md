---
name: k-nano-banana
description: "Use only when the user names Nano Banana, ,nano-banana, Gemini/Google image, or gemini-*-image."
tool_version: ",nano-banana 3.0.0"
---

# Nano Banana

Cloud raster generate/edit via `,nano-banana` (`~/bin/,nano-banana` → `~/lib/,nano-banana/main.py`) in one headless `agy -p` turn using the user's Google sign-in (no API key), under a throwaway HOME so no user hooks, rules, skills, MCP, or settings load.
Every prompt and `-i` image is uploaded to Google.

## Boundaries

- **Explicit trigger required:** confirm THIS turn named Nano Banana, `,nano-banana`, Gemini image, Google image gen/edit, or `gemini-*-image`.
  Otherwise stop without calling the CLI.
- **Not for:** unnamed image/edit requests, SVG/vector output (raster only; trace with `vtracer`/`potrace` or emit SVG via text model), video input, or photos that must stay local.

## Usage

Run `,nano-banana "<prompt>"` (allow up to 10 min).
Flags (match completion): `-o/--output`, `-i/--input` (repeatable local image), `-a/--aspect-ratio`, `--version`, `-h/--help`.

- **Edit / style / iterate:** pass `-i <image>` with the delta instruction.
- **Semantic inpaint:** `-i` plus `"change only X to Y; keep the rest unchanged"` (no mask file).
- **Compose:** repeat `-i` and name each image's role in the prompt.
- Done when stdout prints a path and that file exists.

## Verified behavior & limits

- **Stdout = absolute path only** (usable as `img=$(,nano-banana "...")`).
  No `-o` writes to the caller's cwd using a prompt slug (max 50 chars) + image extension.
- **Format:** one ~1K JPEG (1024×1024 at 1:1, 1152×864 at 4:3; Antigravity's `generate_image` takes no resolution);
  `-o foo.png` still writes JPEG bytes (convert with `magick` for real PNG).
- **`-a`** is a prompt hint the agent passes as `AspectRatio`. No model flag exists (fixed by Antigravity).
- **Inputs:** png/jpeg/webp/heic/heif; converted to PNG with EXIF/GPS stripped (`magick -auto-orient -strip`) in a temp workspace.
- **History:** none; the throwaway HOME (only `Library/Keychains` symlinked, for the sign-in token) is deleted after the copy.
- **Errors** exit non-zero with `ERROR:` and write no file: `no image` → rephrase prompt;
  `agy failed` → run `agy` interactively once to sign in.
