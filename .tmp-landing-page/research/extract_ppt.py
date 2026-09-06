"""Extract text, theme colors, fonts and images from the product intro PPTX.

Read-only against the source file; writes a markdown digest + image dump into
the temp landing-page workspace.
"""
from __future__ import annotations

import collections
import pathlib
import re
import zipfile

from pptx import Presentation
from pptx.util import Emu

SRC = pathlib.Path(r"C:/Users/24965/Desktop/爪痕/AI内容营销平台_产品介绍PPT.pptx")
OUT_DIR = pathlib.Path(__file__).resolve().parent
IMG_DIR = OUT_DIR.parent / "assets" / "ppt-media"
IMG_DIR.mkdir(parents=True, exist_ok=True)


def emu_to_px(value: int | None) -> str:
    if value is None:
        return "?"
    return f"{Emu(value).inches * 96:.0f}"


def walk_shapes(shapes, depth: int = 0):
    for shape in shapes:
        yield shape, depth
        if shape.shape_type == 6 and hasattr(shape, "shapes"):  # GROUP
            yield from walk_shapes(shape.shapes, depth + 1)


def main() -> None:
    prs = Presentation(str(SRC))
    lines: list[str] = []
    fonts: collections.Counter[str] = collections.Counter()
    colors: collections.Counter[str] = collections.Counter()

    lines.append(f"# PPT extraction: {SRC.name}\n")
    lines.append(
        f"- slide size: {emu_to_px(prs.slide_width)}x{emu_to_px(prs.slide_height)} px "
        f"({prs.slide_width}x{prs.slide_height} EMU)"
    )
    lines.append(f"- slide count: {len(prs.slides)}\n")

    # theme colours from the raw theme XML
    with zipfile.ZipFile(SRC) as zf:
        theme_names = [n for n in zf.namelist() if re.match(r"ppt/theme/theme\d+\.xml$", n)]
        for name in theme_names:
            xml = zf.read(name).decode("utf-8", "replace")
            scheme = re.search(r"<a:clrScheme.*?</a:clrScheme>", xml, re.S)
            if scheme:
                pairs = re.findall(
                    r'<a:(\w+)>\s*<a:(?:srgbClr val="([0-9A-Fa-f]{6})"|sysClr[^>]*lastClr="([0-9A-Fa-f]{6})")',
                    scheme.group(0),
                )
                lines.append(f"## Theme colour scheme ({name})\n")
                for slot, srgb, sysclr in pairs:
                    lines.append(f"- {slot}: #{(srgb or sysclr).upper()}")
                lines.append("")
            fs = re.search(r"<a:fontScheme.*?</a:fontScheme>", xml, re.S)
            if fs:
                faces = re.findall(r'<a:latin typeface="([^"]*)"', fs.group(0))
                ea = re.findall(r'<a:ea typeface="([^"]*)"', fs.group(0))
                lines.append(f"## Theme fonts ({name})\n")
                lines.append(f"- latin: {sorted(set(f for f in faces if f))}")
                lines.append(f"- east-asian: {sorted(set(f for f in ea if f))}\n")

    for idx, slide in enumerate(prs.slides, start=1):
        lines.append(f"\n---\n\n## Slide {idx}  (layout: {slide.slide_layout.name})\n")
        pics = 0
        for shape, depth in walk_shapes(slide.shapes):
            pad = "  " * depth
            if shape.shape_type == 13 or shape.__class__.__name__ == "Picture":
                pics += 1
                try:
                    image = shape.image
                    ext = image.ext
                    fn = IMG_DIR / f"slide{idx:02d}_img{pics:02d}.{ext}"
                    fn.write_bytes(image.blob)
                    lines.append(
                        f"{pad}- [IMAGE] {fn.name}  "
                        f"pos=({emu_to_px(shape.left)},{emu_to_px(shape.top)}) "
                        f"size=({emu_to_px(shape.width)}x{emu_to_px(shape.height)})"
                    )
                except Exception as exc:  # noqa: BLE001
                    lines.append(f"{pad}- [IMAGE unreadable: {exc}]")
                continue

            if shape.has_table:
                tbl = shape.table
                lines.append(f"{pad}- [TABLE {len(tbl.rows)}x{len(tbl.columns)}]")
                for row in tbl.rows:
                    cells = [c.text.replace("\n", " / ").strip() for c in row.cells]
                    lines.append(f"{pad}  | " + " | ".join(cells) + " |")
                continue

            if not shape.has_text_frame:
                continue
            txt = shape.text_frame.text.strip()
            if not txt:
                continue
            # collect font + colour usage
            for para in shape.text_frame.paragraphs:
                for run in para.runs:
                    if run.font.name:
                        fonts[run.font.name] += 1
                    try:
                        col = run.font.color
                        if col and col.type is not None and str(col.type).startswith("RGB"):
                            colors[f"#{col.rgb}"] += 1
                    except Exception:  # noqa: BLE001, S110
                        pass
            sizes = sorted(
                {
                    round(r.font.size.pt)
                    for p in shape.text_frame.paragraphs
                    for r in p.runs
                    if r.font.size
                }
            )
            meta = f" (pt: {sizes})" if sizes else ""
            body = "\n".join(f"{pad}    {ln}" for ln in txt.splitlines())
            lines.append(f"{pad}- [TEXT]{meta}\n{body}")

        if slide.has_notes_slide:
            note = slide.notes_slide.notes_text_frame.text.strip()
            if note:
                lines.append(f"\n{pad}> NOTES: {note}\n")

    lines.append("\n---\n\n## Aggregate font usage\n")
    for f, n in fonts.most_common():
        lines.append(f"- {f}: {n} runs")
    lines.append("\n## Aggregate explicit RGB colour usage\n")
    for c, n in colors.most_common(40):
        lines.append(f"- {c}: {n} runs")

    (OUT_DIR / "ppt-extract.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {OUT_DIR / 'ppt-extract.md'}")
    print(f"images -> {IMG_DIR} ({len(list(IMG_DIR.iterdir()))} files)")


if __name__ == "__main__":
    main()
