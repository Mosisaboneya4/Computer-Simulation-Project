"""Render Phase 3 DOT diagrams to SVG (and PNG if Graphviz dot is installed).

Run: python docs/diagrams/render_diagrams.py
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DOT_FILES = ["event_graph.dot", "tandem_blocking.dot"]


def render_with_dot(dot: str, src: Path, out: Path, fmt: str) -> bool:
    try:
        subprocess.run([dot, f"-T{fmt}", str(src), "-o", str(out)], check=True, capture_output=True, text=True)
        print(f"wrote {out}")
        return True
    except Exception as e:  # noqa: BLE001
        print(f"dot render failed for {src.name} {fmt}: {e}")
        return False


def fallback_svg(name: str, out: Path) -> None:
    # Minimal placeholder SVG so the artifact exists even without Graphviz.
    msg = f"Render {name}.dot with Graphviz: dot -Tsvg {name}.dot -o {name}.svg"
    svg = f"""<svg xmlns='http://www.w3.org/2000/svg' width='1200' height='120'>
  <rect width='100%' height='100%' fill='white'/>
  <text x='20' y='60' font-family='Arial' font-size='20'>{msg}</text>
</svg>"""
    out.write_text(svg, encoding="utf-8")
    print(f"wrote placeholder {out}")


def main() -> None:
    dot = shutil.which("dot")
    for fname in DOT_FILES:
        src = ROOT / fname
        base = src.with_suffix("")
        svg = base.with_suffix(".svg")
        png = base.with_suffix(".png")
        if dot:
            ok_svg = render_with_dot(dot, src, svg, "svg")
            ok_png = render_with_dot(dot, src, png, "png")
            if not ok_svg:
                fallback_svg(src.stem, svg)
        else:
            print("Graphviz 'dot' not found on PATH; keeping .dot sources and writing SVG placeholders.")
            fallback_svg(src.stem, svg)
    print("done")


if __name__ == "__main__":
    main()
