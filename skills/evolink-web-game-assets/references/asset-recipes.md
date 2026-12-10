# Asset recipes and checks

## What to look for per asset type

| Asset | Capabilities to find in the model's parameters | Notes |
|---|---|---|
| Sprites, cutouts, stickers, UI elements | a transparent-background option; PNG or WebP output | If no suitable model offers transparency, say so before quoting. A plain background that has to be cut out later is a different deliverable; agree on it first. |
| Icon sets | consistent style across a batch; reference image input; square sizes | For a large set, make one icon first as the style reference, get it approved, then make the rest from it. |
| Layered or editable vector art | SVG output, ideally with grouped layers and editable text | Check the returned SVG for the groups the user needs before calling it editable. |
| Textures and backgrounds | the sizes and aspect ratios the engine needs; tileable output if a model offers it | Before calling a texture tileable, check that opposite edges match. |
| Bigger versions of existing assets | an upscale route and its target sizes | Many upscale routes return one output per input image; confirm in the parameters. |
| Fixes to an existing asset | mask or region editing; reference image input | Describe exactly what must not change. |

## Keeping a set consistent

- Use one model and one prompt template for the whole set, and vary only the subject.
- Fix the palette, line weight, lighting and camera angle in words, and reuse the same reference image for every item when the model accepts one.
- Keep a short style line (for example "flat vector, 2 px outline, warm palette, front view") and repeat it in every prompt.

## Submitting and collecting

- With MCP tools: quote with `estimate_cost` using `inputs` for the whole set, submit with `generate_image` after approval, then collect with `list_tasks` (`task_ids`, up to 50 per call).
- With the CLI: `evolink estimate --model MODEL --inputs-file /absolute/inputs.json --json`, then after approval `evolink generate image --quote QUOTE_ID --confirm --json`, then `evolink tasks batch --ids ID,ID --json`.
- Never call a generate tool or command again to check progress. If a reply is lost, look for the submitted tasks first (MCP `list_tasks`; CLI `evolink tasks list --since 30m --json`).

## Checks before delivery

Check the files without changing them. These snippets use only the Python standard library and read local files.

PNG size and alpha channel:

```python
import struct, sys

data = open(sys.argv[1], "rb").read()
if data[:8] != b"\x89PNG\r\n\x1a\n":
    sys.exit("not a PNG file")
width, height = struct.unpack(">II", data[16:24])
kinds, pos = set(), 8
while pos + 8 <= len(data):
    length, kind = struct.unpack(">I4s", data[pos:pos + 8])
    kinds.add(kind)
    pos += 12 + length
alpha = data[25] in (4, 6) or b"tRNS" in kinds
print(width, height, "alpha" if alpha else "no alpha")
```

An alpha channel alone does not prove that the background is transparent: look at the image as well.

SVG outline:

```python
import re, sys

text = open(sys.argv[1], encoding="utf-8", errors="replace").read()
print("svg:", "<svg" in text,
      "viewBox:", bool(re.search(r'viewBox="[^"]+"', text)),
      "groups:", len(re.findall(r"<g[\s>]", text)))
```

Then compare each file's size and aspect ratio with the asset list, and say which assets passed.
