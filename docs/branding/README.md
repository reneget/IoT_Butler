# Branding assets

| File | Size | Purpose |
|---|---|---|
| `logo.svg` / `logo.png` | 256×256 / 512×512 | Icon: house with a hub and three device nodes |
| `banner.svg` / `banner.png` | 1200×320 | README header |

## Provenance and licence

The geometry was drawn for this repository; no third-party icon set, font file or
stock image is embedded. The only non-drawn element is text rendered with the
viewer's system font (Inter → Segoe UI → Roboto → Arial fallback chain), so the
SVG stays self-contained and does not ship a font binary.

Both files are part of the project and licensed under **Apache-2.0**, the same
licence as the code (see [`../../LICENSE`](../../LICENSE)). You may reuse and
modify them under those terms; the NOTICE-style attribution is the repository
itself.

## Regenerating the PNGs

```bash
cd docs/branding
rsvg-convert -w 512  -h 512 logo.svg   -o logo.png
rsvg-convert -w 1200 -h 320 banner.svg -o banner.png
```

`rsvg-convert` comes from `librsvg2-bin`; `inkscape` or `magick` work too
(`magick -background none logo.svg logo.png`).

## Palette

| Name | Hex |
|---|---|
| Background | `#0f172a` |
| Roof gradient | `#4f46e5` → `#0ea5e9` |
| Accent gradient | `#4f46e5` → `#22d3ee` |
| Text | `#f8fafc` |
| Muted text | `#a9b6d4` |
