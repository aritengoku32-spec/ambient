# -*- coding: utf-8 -*-
"""写真インデックスPDF作成ツール

フォルダ内の写真を格子状に並べ、各写真の下にファイル名を入れたPDFを作ります。
使い方: 「写真インデックス作成.bat」に写真フォルダをドラッグ＆ドロップ
     （または  python photo_index.py <フォルダ> [列数] [行数]）
"""
import os
import sys
import datetime
from PIL import Image, ImageDraw, ImageFont, ImageOps

# ---- 設定（ここを変えるとレイアウトが変わります） ----
COLS = 4            # 1ページの列数
ROWS = 3            # 1ページの行数
PAGE_MM = (297, 210)  # 用紙サイズ（mm）。A4横。A3横なら (420, 297)、A4縦なら (210, 297)
DPI = 200           # 解像度。大きいほど綺麗でファイルが重くなる
MARGIN_MM = 10      # 余白
GAP_MM = 5          # 写真どうしの間隔
EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".gif", ".webp", ".heic"}
FONT_CANDIDATES = [
    r"C:\Windows\Fonts\meiryo.ttc",
    r"C:\Windows\Fonts\YuGothM.ttc",
    r"C:\Windows\Fonts\msgothic.ttc",
    "/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
]
# ------------------------------------------------------

try:  # iPhoneのHEIC写真にも対応（pillow-heif が入っていれば）
    from pillow_heif import register_heif_opener
    register_heif_opener()
except ImportError:
    EXTS.discard(".heic")


def mm(v):
    return int(round(v / 25.4 * DPI))


def load_font(size):
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def fit_text(draw, text, font, max_w):
    """幅に収まらないファイル名は末尾を「…」で省略（拡張子は残す）"""
    if draw.textlength(text, font=font) <= max_w:
        return text
    stem, ext = os.path.splitext(text)
    while stem and draw.textlength(stem + "…" + ext, font=font) > max_w:
        stem = stem[:-1]
    return stem + "…" + ext


def natural_key(name):
    import re
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", name)]


def make_index(folder, cols=COLS, rows=ROWS):
    folder = os.path.abspath(folder)
    files = sorted(
        (f for f in os.listdir(folder)
         if os.path.splitext(f)[1].lower() in EXTS and not f.startswith(".")),
        key=natural_key,
    )
    if not files:
        print("写真が見つかりませんでした:", folder)
        return None

    pw, ph = mm(PAGE_MM[0]), mm(PAGE_MM[1])
    margin, gap = mm(MARGIN_MM), mm(GAP_MM)
    header_h = mm(10)
    label_h = mm(5)
    cell_w = (pw - margin * 2 - gap * (cols - 1)) // cols
    cell_h = (ph - margin * 2 - header_h - gap * (rows - 1)) // rows
    img_h = cell_h - label_h

    f_title = load_font(mm(4.5))
    f_small = load_font(mm(2.8))
    f_label = load_font(mm(3))

    per_page = cols * rows
    total_pages = (len(files) + per_page - 1) // per_page
    folder_name = os.path.basename(folder)
    today = datetime.date.today().strftime("%Y-%m-%d")
    pages = []

    for p in range(total_pages):
        page = Image.new("RGB", (pw, ph), "white")
        d = ImageDraw.Draw(page)
        # ヘッダー：フォルダ名・枚数・日付・ページ
        d.text((margin, margin), folder_name, font=f_title, fill="black")
        right = f"{len(files)}枚　{today}　{p + 1} / {total_pages}"
        d.text((pw - margin - d.textlength(right, font=f_small), margin + mm(1.2)),
               right, font=f_small, fill="#555555")
        d.line([(margin, margin + header_h - mm(3)), (pw - margin, margin + header_h - mm(3))],
               fill="#999999", width=max(1, mm(0.2)))

        for i, name in enumerate(files[p * per_page:(p + 1) * per_page]):
            c, r = i % cols, i // cols
            x0 = margin + c * (cell_w + gap)
            y0 = margin + header_h + r * (cell_h + gap)
            try:
                with Image.open(os.path.join(folder, name)) as im:
                    im = ImageOps.exif_transpose(im).convert("RGB")
                    im.thumbnail((cell_w, img_h), Image.LANCZOS)
                    page.paste(im, (x0 + (cell_w - im.width) // 2,
                                    y0 + (img_h - im.height) // 2))
            except Exception as e:
                d.rectangle([x0, y0, x0 + cell_w, y0 + img_h], outline="#cc0000")
                d.text((x0 + mm(2), y0 + mm(2)), "読み込めません", font=f_label, fill="#cc0000")
                print("  読み込めなかった写真:", name, e)
            label = fit_text(d, name, f_label, cell_w)
            d.text((x0 + (cell_w - d.textlength(label, font=f_label)) // 2, y0 + img_h + mm(1)),
                   label, font=f_label, fill="black")
        pages.append(page)
        print(f"  {p + 1}/{total_pages} ページ作成")

    out = os.path.join(folder, f"{folder_name}_写真インデックス.pdf")
    pages[0].save(out, "PDF", resolution=DPI, save_all=True, append_images=pages[1:])
    print("完成:", out)
    return out


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("写真フォルダを指定してください（batファイルにフォルダをドラッグ＆ドロップ）")
        sys.exit(1)
    cols = int(sys.argv[2]) if len(sys.argv) > 2 else COLS
    rows = int(sys.argv[3]) if len(sys.argv) > 3 else ROWS
    for f in sys.argv[1:2]:
        make_index(f, cols, rows)
