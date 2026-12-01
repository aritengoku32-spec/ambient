# -*- coding: utf-8 -*-
"""写真インデックスPDF作成ツール

フォルダ内の写真を格子状に並べ、各写真の下にファイル名を入れたPDFを作ります。
使い方: 「写真インデックス作成.bat」に写真フォルダをドラッグ＆ドロップ
     → 用紙サイズと1ページの枚数を番号で選ぶ（Enterだけなら前回の設定）
"""
import os
import sys
import datetime
from PIL import Image, ImageDraw, ImageFont, ImageOps

# ---- 設定（ここを変えるとレイアウトが変わります） ----
COLS = 4            # 列数の初期値（実行時に選び直せます）
ROWS = 3            # 行数の初期値
PAGE_MM = (297, 210)  # 用紙サイズの初期値（mm）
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


def make_index(folder, cols=COLS, rows=ROWS, page_mm=PAGE_MM):
    folder = os.path.abspath(folder)
    files = sorted(
        (f for f in os.listdir(folder)
         if os.path.splitext(f)[1].lower() in EXTS and not f.startswith(".")),
        key=natural_key,
    )
    if not files:
        print("写真が見つかりませんでした:", folder)
        return None

    pw, ph = mm(page_mm[0]), mm(page_mm[1])
    margin, gap = mm(MARGIN_MM), mm(GAP_MM)
    # 文字の大きさは用紙と写真の大きさに合わせて調整（A3なら大きめ）
    k = page_mm[0] / 297 if page_mm[0] > page_mm[1] else page_mm[1] / 297
    header_h = mm(10 * k)
    cell_w = (pw - margin * 2 - gap * (cols - 1)) // cols
    label_mm = min(5.0, max(2.5, cell_w / mm(1) * 0.045))
    label_h = mm(label_mm * 1.8)
    cell_h = (ph - margin * 2 - header_h - gap * (rows - 1)) // rows
    img_h = cell_h - label_h

    f_title = load_font(mm(4.5 * k))
    f_small = load_font(mm(2.8 * k))
    f_label = load_font(mm(label_mm))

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
        d.text((pw - margin - d.textlength(right, font=f_small), margin + mm(1.2 * k)),
               right, font=f_small, fill="#555555")
        d.line([(margin, margin + header_h - mm(3 * k)), (pw - margin, margin + header_h - mm(3 * k))],
               fill="#999999", width=max(1, mm(0.2)))

        for i, name in enumerate(files[p * per_page:(p + 1) * per_page]):
            c, r = i % cols, i // cols
            x0 = margin + c * (cell_w + gap)
            y0 = margin + header_h + r * (cell_h + gap)
            try:
                with Image.open(os.path.join(folder, name)) as im:
                    im = ImageOps.exif_transpose(im).convert("RGB")
                    im.thumbnail((cell_w, img_h), Image.LANCZOS)
                    # 写真は下揃え：ファイル名が写真のすぐ下に来て、行ごとに高さが揃う
                    page.paste(im, (x0 + (cell_w - im.width) // 2,
                                    y0 + img_h - im.height))
            except Exception as e:
                d.rectangle([x0, y0, x0 + cell_w, y0 + img_h], outline="#cc0000")
                d.text((x0 + mm(2), y0 + mm(2)), "読み込めません", font=f_label, fill="#cc0000")
                print("  読み込めなかった写真:", name, e)
            label = fit_text(d, name, f_label, cell_w)
            d.text((x0 + (cell_w - d.textlength(label, font=f_label)) // 2, y0 + img_h + mm(label_mm * 0.4)),
                   label, font=f_label, fill="black")
        pages.append(page)
        print(f"  {p + 1}/{total_pages} ページ作成")

    out = os.path.join(folder, f"{folder_name}_写真インデックス.pdf")
    pages[0].save(out, "PDF", resolution=DPI, save_all=True, append_images=pages[1:])
    print("完成:", out)
    return out


PAPERS = [  # (表示名, 幅mm, 高さmm)
    ("A4横", 297, 210), ("A4縦", 210, 297),
    ("A3横", 420, 297), ("A3縦", 297, 420),
]
# 枚数 → (横長用紙の 列, 行)。縦長用紙では列と行を入れ替える
COUNTS = [(1, (1, 1)), (2, (2, 1)), (4, (2, 2)), (6, (3, 2)), (9, (3, 3)),
          (12, (4, 3)), (16, (4, 4)), (20, (5, 4)), (30, (6, 5))]
SETTINGS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "前回の設定.txt")


def ask(prompt, options, default):
    print(prompt)
    for i, label in enumerate(options, 1):
        mark = "  ← 前回" if i - 1 == default else ""
        print(f"   {i}: {label}{mark}")
    while True:
        a = input(f"番号を入力（Enterで {default + 1}）> ").strip()
        a = a.translate(str.maketrans("０１２３４５６７８９", "0123456789"))
        if a == "":
            return default
        if a.isdigit() and 1 <= int(a) <= len(options):
            return int(a) - 1
        print("   番号が正しくありません。もう一度入力してください。")


def load_last():
    try:
        p, c = open(SETTINGS_FILE, encoding="utf-8").read().split()
        return int(p), int(c)
    except Exception:
        return 0, 5  # A4横・12枚


def choose_layout():
    last_p, last_c = load_last()
    pi = ask("\n■ 用紙サイズを選んでください", [p[0] for p in PAPERS], last_p)
    ci = ask("\n■ 1ページの写真の枚数を選んでください",
             [f"{n}枚" for n, _ in COUNTS], last_c)
    try:
        open(SETTINGS_FILE, "w", encoding="utf-8").write(f"{pi} {ci}")
    except Exception:
        pass
    name, w, h = PAPERS[pi]
    n, (cols, rows) = COUNTS[ci]
    if h > w:  # 縦長の用紙は縦に多く並べる
        cols, rows = rows, cols
    print(f"\n→ {name}・{n}枚（{cols}列×{rows}行）で作成します\n")
    return cols, rows, (w, h)


if __name__ == "__main__":
    folders = [a for a in sys.argv[1:] if os.path.isdir(a)]
    if not folders:
        print("写真フォルダを指定してください（batファイルにフォルダをドラッグ＆ドロップ）")
        sys.exit(1)
    cols, rows, page_mm = choose_layout()
    for f in folders:
        print("作成中:", f)
        make_index(f, cols, rows, page_mm)
