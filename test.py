import sys
from PIL import Image, ImageDraw

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def image_to_sixel(img: Image.Image) -> str:
    """Encode a PIL Image (mode 'P') as a Sixel escape sequence."""
    width, height = img.size
    pixels = img.load()
    palette = img.getpalette()

    used_colors = set()
    for y in range(height):
        for x in range(width):
            used_colors.add(pixels[x, y])

    out = [f'\x1bP0;1;0q"1;1;{width};{height}']
    for c in sorted(used_colors):
        r = round(palette[c * 3] * 100 / 255)
        g = round(palette[c * 3 + 1] * 100 / 255)
        b = round(palette[c * 3 + 2] * 100 / 255)
        out.append(f"#{c};2;{r};{g};{b}")

    for band_y in range(0, height, 6):
        band_height = min(6, height - band_y)
        # Collect per-column bitmasks for each color present in this 6-row band
        band_masks = {}
        for dy in range(band_height):
            bit = 1 << dy
            y = band_y + dy
            for x in range(width):
                c = pixels[x, y]
                col_arr = band_masks.get(c)
                if col_arr is None:
                    col_arr = [0] * width
                    band_masks[c] = col_arr
                col_arr[x] |= bit

        color_runs = []
        for c in sorted(band_masks):
            col_arr = band_masks[c]
            row_chars = [chr(63 + b) for b in col_arr]
            compressed = []
            i = 0
            while i < width:
                ch = row_chars[i]
                j = i + 1
                while j < width and row_chars[j] == ch:
                    j += 1
                count = j - i
                if count > 3:
                    compressed.append(f"!{count}{ch}")
                else:
                    compressed.append(ch * count)
                i = j
            color_runs.append(f"#{c}" + "".join(compressed))

        out.append("$".join(color_runs) + "-")

    out.append("\x1b\\")
    return "".join(out)


def render_scene(w: int, h: int, scale: int, line_w: float) -> Image.Image:
    bg = (12, 12, 12)
    line_color = (120, 160, 210)
    node_colors = [
        (86, 182, 194),   # cyan
        (198, 120, 221),  # purple
        (152, 195, 121),  # green
        (229, 192, 123),  # gold
    ]

    canvas = Image.new("RGB", (w * scale, h * scale), bg)
    draw = ImageDraw.Draw(canvas)

    # Normalized positions so both scenes match proportionally
    nodes = [
        (int(w * 0.14), int(h * 0.22)),
        (int(w * 0.83), int(h * 0.80)),
        (int(w * 0.15), int(h * 0.80)),
        (int(w * 0.82), int(h * 0.25)),
    ]
    edges = [(0, 1), (2, 3), (0, 3), (0, 2)]

    for a, b in edges:
        x0, y0 = nodes[a]
        x1, y1 = nodes[b]
        draw.line(
            (x0 * scale, y0 * scale, x1 * scale, y1 * scale),
            fill=line_color,
            width=max(1, round(line_w * scale)),
        )

    radius = round(min(w, h) * 0.05 * scale)
    outline_w = max(1, round(line_w * 0.5 * scale))
    for (x, y), color in zip(nodes, node_colors):
        cx, cy = x * scale, y * scale
        draw.ellipse(
            (cx - radius, cy - radius, cx + radius, cy + radius),
            fill=color,
            outline=(230, 230, 230),
            width=outline_w,
        )

    return canvas.resize((w, h), Image.Resampling.LANCZOS)


if __name__ == "__main__":
    print("=== Before: 420x180, 2x supersample, 16 colors, dither ON ===\n")
    old_img = render_scene(w=420, h=180, scale=2, line_w=2.0)
    old_q = old_img.quantize(colors=16, method=Image.Quantize.MEDIANCUT)
    sys.stdout.write(image_to_sixel(old_q) + "\n\n")

    print("=== After: 840x360, 4x supersample, 64 colors, dither OFF ===\n")
    sharp_img = render_scene(w=840, h=360, scale=4, line_w=2.5)
    sharp_q = sharp_img.quantize(
        colors=64,
        method=Image.Quantize.MEDIANCUT,
        dither=Image.Dither.NONE,
    )
    sys.stdout.write(image_to_sixel(sharp_q) + "\n")
    sys.stdout.flush()
