---
name: k-nano-banana
description: "Use only when the user names Nano Banana, ,nano-banana, Gemini/Google image, or gemini-*-image."
tool_version: ",nano-banana 2.0.0"
---

# Nano Banana (cloud generate and edit)

Wraps the `,nano-banana` CLI (`~/bin/,nano-banana` → `~/lib/,nano-banana/main.py`).
One prompt in, one raster file out, through Antigravity's image tool (Nano Banana) in one headless `agy -p` turn.
It runs on the user's `agy` Google sign-in, so their Google AI plan pays; no API key exists.
Every prompt and `-i` input is uploaded to Google. That is the point of this tool.

This named image lane is not the raster default. Load it only for the explicit this-turn names checked in First actions, step 1.

Do not use:

- unnamed image, icon, sticker, illustration, or edit requests: do not load this skill.
- SVG / vector output: the tool returns raster bitmaps only.
- photos that must not leave the machine: this CLI is cloud-only; stop and use the on-device editor instead.

## First actions

1. Confirm this turn named Nano Banana, `,nano-banana`, Gemini image, Google image gen/edit, or a `gemini-*-image` model.
   If it did not, stop without calling the CLI.
2. Classify the request: generate, edit, compose, inpaint, or style.
3. Quote the prompt. Set `-o` or `cd` first. Allow up to 10 minutes; a run usually takes 40–60 s.
4. Done when the CLI printed a path and that file exists.

## Command

```bash
,nano-banana "PROMPT"                                      # generate
,nano-banana "PROMPT" -o path/out.jpg
,nano-banana "PROMPT" -a 16:9 -s 2K
,nano-banana "make the sky sunset" -i photo.png            # edit
,nano-banana "change only the blue sofa to brown leather" -i room.png   # semantic inpaint
,nano-banana "put the logo on the shirt" -i person.png -i logo.png
```

Flags: `-o/--output`, `-i/--input` (repeatable local image), `-a/--aspect-ratio`, `-s/--size`, `--version`, `-h/--help`.

## Request classes

| Class            | How                                                                    |
| ---------------- | ---------------------------------------------------------------------- |
| Generate         | prompt only.                                                           |
| Edit             | `-i` the photo plus an instruction ("make the sky sunset").            |
| Semantic inpaint | `-i` plus "change only X to Y; keep the rest unchanged". No mask file. |
| Compose / try-on | repeat `-i` and name each image's role in the prompt.                  |
| Style transfer   | `-i` plus the target medium ("watercolor").                            |
| Iterate          | pass the previous output as `-i` and describe the delta.               |

## Behavior (verified)

- **Output location:** no `-o` → current directory, prompt slug (max 50 chars) plus the image's own extension.
- **Stdout = the path.** Nothing else, so `img=$(,nano-banana "a red fox")`.
- **Format is the tool's.** It currently returns 1024×1024 JPEG. `-o foo.png` still writes JPEG bytes into that name.
  Convert with `magick` for a real PNG.
- **`-a` / `-s` are requests in the prompt,** not API parameters; the agent may not honor them exactly.
- **Inputs:** png/jpeg/webp/heic/heif, converted to PNG with EXIF/GPS stripped (`magick -auto-orient -strip`) in a temporary agent workspace.
- **History:** each run stays in Antigravity's history like any other `agy` conversation, including its image under `~/.gemini/antigravity-cli/brain/<conversation_id>/`.
- **Model:** fixed by Antigravity; there is no model flag.

## Limitations

- Raster only. For vectors: generate then trace (`vtracer`/`potrace`), or emit SVG from a text model.
- One output image per invocation. No video input.
- Needs `agy` signed in once interactively (`agy`); headless runs reuse that login.

## Troubleshooting

- `ERROR: agy produced no image (status=…)`: the agent replied without generating (refusal or a misread prompt). Rephrase the prompt.
- `ERROR: agy failed`: usually not signed in. Run `agy` once and sign in.
- Errors exit non-zero with `ERROR:` and write no file.
