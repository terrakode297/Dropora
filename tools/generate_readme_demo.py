"""Create the animated README showcase from verified Dropora screenshots."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps


ROOT = Path(__file__).resolve().parents[1]
SCREENSHOTS = ROOT / "docs" / "screenshots"
OUTPUT = SCREENSHOTS / "dropora-demo.gif"
SIZE = (960, 600)

SLIDES = [
    ("dropora-beranda.png", "Semua file, satu tempat", "Pilih alat cepat atau seret file ke Dropora."),
    ("dropora-tema.png", "Tampilan yang terasa milikmu", "Pilih tema, warna, dan nuansa kerja."),
    ("dropora-menu-donut.png", "Menu Donut, bebas diatur", "Susun pintasan agar alat penting mudah dicapai."),
    ("dropora-antrean.png", "Batch tetap tertata", "Lihat dan atur pekerjaan dalam satu antrean."),
    ("dropora-cincin.png", "Progres terlihat jelas", "Ikuti proses sampai hasilnya berhasil."),
]


def font(size, bold=False):
    path = Path("C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf")
    return ImageFont.truetype(str(path), size)


def make_slide(filename, title, subtitle):
    width, height = SIZE
    canvas = Image.new("RGB", SIZE, "#0b1020")
    pixels = canvas.load()
    for y in range(height):
        t = y / max(1, height - 1)
        color = tuple(round(a * (1 - t) + b * t) for a, b in zip((14, 19, 38), (24, 22, 54)))
        for x in range(width):
            pixels[x, y] = color

    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle((34, 25, 70, 61), radius=10, fill="#7565e8")
    draw.text((45, 30), "D", font=font(24, True), fill="#ffffff")
    draw.text((83, 27), "DROPORA", font=font(19, True), fill="#f8fafc")
    draw.text((83, 51), "PDF  ·  GAMBAR  ·  DOKUMEN  ·  MEDIA", font=font(11, True), fill="#a5b4fc")

    draw.text((35, 84), title, font=font(29, True), fill="#ffffff")
    draw.text((37, 124), subtitle, font=font(16), fill="#cbd5e1")

    panel = (34, 163, 926, 565)
    draw.rounded_rectangle((panel[0] + 4, panel[1] + 7, panel[2] + 4, panel[3] + 7), radius=18, fill="#080b15")
    draw.rounded_rectangle(panel, radius=18, fill="#1e293b", outline="#59627c", width=2)

    source = Image.open(SCREENSHOTS / filename).convert("RGB")
    preview = ImageOps.contain(source, (panel[2] - panel[0] - 22, panel[3] - panel[1] - 22), Image.Resampling.LANCZOS)
    px = (width - preview.width) // 2
    py = panel[1] + (panel[3] - panel[1] - preview.height) // 2
    canvas.paste(preview, (px, py))
    return canvas


def main():
    slides = [make_slide(*item) for item in SLIDES]
    frames = []
    for index, current in enumerate(slides):
        following = slides[(index + 1) % len(slides)]
        frames.append(current)
        for step in range(1, 4):
            frames.append(Image.blend(current, following, step / 4))

    frames[0].save(
        OUTPUT,
        save_all=True,
        append_images=frames[1:],
        duration=260,
        loop=0,
        optimize=True,
        disposal=2,
    )
    print("Created {} ({} bytes, {} frames)".format(OUTPUT, OUTPUT.stat().st_size, len(frames)))


if __name__ == "__main__":
    main()
