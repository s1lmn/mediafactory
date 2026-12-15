"""62-second silent walkthrough. Use actual screenshots and a separate sample film.
Run: python scripts/portfolio_clip.py --out docs/walkthrough.mp4
"""
import argparse
import subprocess
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parents[1]
DOCS = BASE / "docs"
FONTS = Path("/usr/share/fonts/truetype/dejavu")
STEPS = [
    ("Бриф кампании", "Формат, аудитория,\nпризыв к действию.\n\nТестовая кампания\nдля керамической\nмастерской.", "02-storyboard.png", (111,148,1259,415)),
    ("Серия роликов", "Четыре вступления\nи три стиля дают\n12 вариантов.\n\nФинальная сцена\nостаётся общей.", "02-storyboard.png", (114,660,1256,1155)),
    ("Проверка", "У видео есть своя\nверсия субтитров.\n\nПосле приёмки\nпроверяем файлы\nи выдаём ZIP.", "03-review.png", (0,445,1130,1068)),
    ("Пример работы", "Отдельный проект:\nнастольный свет.\n\nЗдесь показана\nсжатая копия\n12-секундного\nрендера FFmpeg.", None, None),
    ("Правка текста", "В демо можно\nотредактировать\nтолько субтитры.\n\nПравка закрывает\nвыгрузку SRT.", "06-desk.png", (600,229,1229,850)),
    ("Передача", "Повторная проверка\nоткрывает скачивание\nновой версии SRT.\n\nНи исходников клиента,\nни доступа к серверу.", "07-desk-mobile.png", (13,673,361,1317)),
]


def make_slide(i, title, copy, screenshot, crop):
    base = Image.new("RGB", (1024, 576), "#f8f3eb")
    draw = ImageDraw.Draw(base)
    strong = str(FONTS / "DejaVuSans-Bold.ttf")
    book = str(FONTS / "DejaVuSans.ttf")
    red = "#ac3e24"
    ink = "#2a2520"
    draw.text((34, 28), "///   MediaFactory", font=ImageFont.truetype(strong, 21), fill=red)
    draw.text((910, 32), f"{i:02} / 06", font=ImageFont.truetype(book, 18), fill=ink)
    draw.line((34, 70, 990, 70), fill="#a99b8c", width=1)
    draw.text((34, 138), title, font=ImageFont.truetype(strong, 29), fill=ink)
    draw.multiline_text((34, 198), copy, font=ImageFont.truetype(book, 20), fill=ink, spacing=8)
    draw.text((34, 514), "УЧЕБНЫЕ ДАННЫЕ", font=ImageFont.truetype(strong, 14), fill=red)
    if screenshot:
        tile = Image.open(DOCS / screenshot).convert("RGB").crop(crop)
        tile.thumbnail((638, 462), Image.Resampling.LANCZOS)
        base.paste(tile, (670 - tile.width // 2, 320 - tile.height // 2))
    return base


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--crf",type=int,default=26)
    opt = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        segments = []
        for i, step in enumerate(STEPS, 1):
            still = path / f"slide-{i}.png"
            make_slide(i,*step).save(still)
            target = path / f"{i}.mp4"
            args = ["ffmpeg", "-v", "error", "-nostdin", "-y", "-loop", "1",
                    "-framerate", "15", "-i", str(still)]
            if step[2]:
                args += ["-t", "10"]
            else:
                args += ["-i", str(BASE/"public-demo/lamp.mp4"), "-filter_complex_threads","1",
                         "-filter_complex","[1:v]fps=15,scale=258:458[clip];[0:v][clip]overlay=541:91",
                         "-t","12"]
            args += ["-an","-threads","2","-c:v","libx264","-preset","fast","-crf",str(opt.crf),
                     "-pix_fmt","yuv420p","-g","240",str(target)]
            subprocess.run(args,check=True)
            segments.append("file "+target.name)
        listing = path/"list.txt"
        listing.write_text("\n".join(segments)+"\n")
        subprocess.run(["ffmpeg","-v","error","-nostdin","-y","-f","concat","-safe","1",
                        "-i",str(listing),"-c","copy","-movflags","+faststart",str(opt.out)],check=True)

if __name__ == "__main__":
    main()
