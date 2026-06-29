"""Tiny PDF drawing helper used to avoid external plotting dependencies."""

from __future__ import annotations


def pdf_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


class PdfCanvas:
    def __init__(self, path: str, width: int = 420, height: int = 300) -> None:
        self.path = path
        self.width = width
        self.height = height
        self.ops: list[str] = []

    def color(self, rgb: tuple[int, int, int]) -> None:
        r, g, b = (v / 255.0 for v in rgb)
        self.ops.append(f"{r:.4f} {g:.4f} {b:.4f} RG {r:.4f} {g:.4f} {b:.4f} rg")

    def line_width(self, width: float) -> None:
        self.ops.append(f"{width:.3f} w")

    def line_dash(self, pattern: list[float] | None = None) -> None:
        if pattern:
            dash = " ".join(f"{value:.2f}" for value in pattern)
            self.ops.append(f"[{dash}] 0 d")
        else:
            self.ops.append("[] 0 d")

    def line(self, x1: float, y1: float, x2: float, y2: float) -> None:
        self.ops.append(f"{x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S")

    def rect_stroke(self, x: float, y: float, w: float, h: float) -> None:
        self.ops.append(f"{x:.2f} {y:.2f} {w:.2f} {h:.2f} re S")

    def polyline(self, points: list[tuple[float, float]]) -> None:
        if not points:
            return
        chunks = [f"{points[0][0]:.2f} {points[0][1]:.2f} m"]
        for x, y in points[1:]:
            chunks.append(f"{x:.2f} {y:.2f} l")
        chunks.append("S")
        self.ops.append(" ".join(chunks))

    def rect_fill(self, x: float, y: float, w: float, h: float) -> None:
        self.ops.append(f"{x:.2f} {y:.2f} {w:.2f} {h:.2f} re f")

    def text(self, x: float, y: float, text: str, size: int = 9, align: str = "left") -> None:
        escaped = pdf_escape(text)
        if align == "center":
            x -= 0.25 * size * len(text)
        elif align == "right":
            x -= 0.5 * size * len(text)
        self.ops.append(f"BT /F1 {size} Tf {x:.2f} {y:.2f} Td ({escaped}) Tj ET")

    def rotated_text(self, x: float, y: float, text: str, size: int = 9, align: str = "center") -> None:
        escaped = pdf_escape(text)
        if align == "center":
            y -= 0.25 * size * len(text)
        elif align == "right":
            y -= 0.5 * size * len(text)
        self.ops.append(f"BT /F1 {size} Tf 0 1 -1 0 {x:.2f} {y:.2f} Tm ({escaped}) Tj ET")

    def marker(self, x: float, y: float, shape: str, size: float = 3.4) -> None:
        if shape == "circle":
            self.ops.append(
                f"{x-size:.2f} {y:.2f} m {x-size:.2f} {y+size:.2f} {x:.2f} {y+size:.2f} {x:.2f} {y+size:.2f} c "
                f"{x+size:.2f} {y+size:.2f} {x+size:.2f} {y:.2f} {x+size:.2f} {y:.2f} c "
                f"{x+size:.2f} {y-size:.2f} {x:.2f} {y-size:.2f} {x:.2f} {y-size:.2f} c "
                f"{x-size:.2f} {y-size:.2f} {x-size:.2f} {y:.2f} {x-size:.2f} {y:.2f} c f"
            )
        elif shape == "square":
            self.rect_fill(x - size, y - size, 2 * size, 2 * size)
        elif shape == "diamond":
            self.ops.append(
                f"{x:.2f} {y+size:.2f} m {x+size:.2f} {y:.2f} l {x:.2f} {y-size:.2f} l {x-size:.2f} {y:.2f} l h f"
            )
        else:
            self.ops.append(
                f"{x:.2f} {y+size:.2f} m {x+size:.2f} {y-size:.2f} l {x-size:.2f} {y-size:.2f} l h f"
            )

    def save(self) -> None:
        stream = "\n".join(self.ops).encode("latin-1")
        objects: list[bytes] = [
            b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {self.width} {self.height}] "
                f"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>"
            ).encode("latin-1"),
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
            b"<< /Length " + str(len(stream)).encode("latin-1") + b" >>\nstream\n" + stream + b"\nendstream",
        ]
        with open(self.path, "wb") as fh:
            fh.write(b"%PDF-1.4\n")
            offsets = [0]
            for i, obj in enumerate(objects, start=1):
                offsets.append(fh.tell())
                fh.write(f"{i} 0 obj\n".encode("latin-1"))
                fh.write(obj)
                fh.write(b"\nendobj\n")
            xref = fh.tell()
            fh.write(f"xref\n0 {len(objects)+1}\n".encode("latin-1"))
            fh.write(b"0000000000 65535 f \n")
            for offset in offsets[1:]:
                fh.write(f"{offset:010d} 00000 n \n".encode("latin-1"))
            fh.write(
                f"trailer << /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("latin-1")
            )
