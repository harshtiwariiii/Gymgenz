"""Check-in QR codes as standalone SVG files.

segno's svg_inline() leaves out the SVG namespace (it is meant for pasting into HTML),
and browsers refuse to draw a namespace-less SVG loaded as an image. save(kind="svg")
writes a complete file.
"""

import io

import segno


def qr_svg(token: str, scale: int) -> bytes:
    buffer = io.BytesIO()
    segno.make(token, error="m").save(buffer, kind="svg", scale=scale, border=2, xmldecl=False, svgclass=None, lineclass=None)
    return buffer.getvalue()
