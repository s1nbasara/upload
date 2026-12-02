"""卡片定位：在公众号列表页里自动识别列与每张卡片。

原理
----
微信列表页背景约 rgb(250,250,250)，卡片底部标题条约 rgb(238,238,240)，
两者都排除后，剩余「高密度像素」连续段即图片区域。

相比固定网格，这种方式能适配瀑布流里左右列高度错位；
相比边缘检测/标题条锚点，它对图片内部纯色、多行标题文字都不敏感。

CLI:
    python card_detect.py --image shot.png [--json out.json]
"""
import argparse
import json

import numpy as np
from PIL import Image

BG_MIN = 247          # >= 视为背景
BAR_CENTER = (238, 238, 240)
BAR_TOL = 3
ROW_THRESH_RATIO = 0.45
MIN_CARD_H = 100
GAP_MERGE = 14


def _content_mask(arr):
    is_bg = (arr[:, :, 0] >= BG_MIN) & (arr[:, :, 1] >= BG_MIN) & (arr[:, :, 2] >= BG_MIN)
    is_bar = ((np.abs(arr[:, :, 0] - BAR_CENTER[0]) <= BAR_TOL) &
              (np.abs(arr[:, :, 1] - BAR_CENTER[1]) <= BAR_TOL) &
              (np.abs(arr[:, :, 2] - BAR_CENTER[2]) <= BAR_TOL))
    return ~(is_bg | is_bar)


def detect_columns(mask, top=150, bottom=1435, min_width=60, gap=8, left=0):
    """按列密度识别 1~2 个卡片列，返回 [(x0, x1), ...]。"""
    col = mask[top:bottom, :].sum(axis=0)
    total_h = max(1, bottom - top)
    thresh = total_h * 0.18
    segs = []
    inr = False
    s = 0
    for x in range(left, len(col)):
        v = col[x]
        if v >= thresh and not inr:
            s = x
            inr = True
        elif v < thresh and inr:
            if x - s >= min_width:
                segs.append([s, x - 1])
            inr = False
    if inr and len(col) - s >= min_width:
        segs.append([s, len(col) - 1])

    merged = []
    for seg in segs:
        if merged and seg[0] - merged[-1][1] <= gap:
            merged[-1][1] = seg[1]
        else:
            merged.append(seg)
    return [tuple(s) for s in merged]


def find_content_left(arr):
    """左侧空白灰(~224) 突变为内容白(~250) 的位置。"""
    r = arr[:, :, 0]
    for x in range(300, arr.shape[1]):
        if r[200:1400, x].mean() > 245:
            return x
    return 0


def detect_cards(img_path, cols=None, top=150, bottom=1435, debug=False, left=None):
    """返回卡片列表：[{x, click_y, top, bottom}]，按从上到下、从左到右排序。"""
    arr = np.array(Image.open(img_path).convert('RGB')).astype(int)
    if left is None:
        left = find_content_left(arr)
    mask = _content_mask(arr)
    if not cols:
        cols = detect_columns(mask, top=top, bottom=bottom, left=left)
    if not cols:
        return []

    cards = []
    for x0, x1 in cols:
        width = x1 - x0
        rows = mask[top:bottom, x0:x1].sum(axis=1)
        thresh = int(width * ROW_THRESH_RATIO)
        segs = []
        inr = False
        s = 0
        for i, v in enumerate(rows):
            y = top + i
            if v >= thresh and not inr:
                s = y
                inr = True
            elif v < thresh and inr:
                segs.append([s, y - 1])
                inr = False
        if inr:
            segs.append([s, bottom - 1])

        merged = []
        for seg in segs:
            if merged and seg[0] - merged[-1][1] <= GAP_MERGE:
                merged[-1][1] = seg[1]
            else:
                merged.append(seg)

        for t, b in merged:
            if b - t + 1 >= MIN_CARD_H:
                cards.append({'x': (x0 + x1) // 2, 'top': t, 'bottom': b,
                              'click_y': (t + b) // 2})
    cards.sort(key=lambda c: (c['top'], c['x']))
    if debug:
        for c in cards:
            print(f"  x={c['x']} y={c['top']}-{c['bottom']} click={c['click_y']}")
        print(f'  cols={cols} total={len(cards)}')
    return cards


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--image', required=True)
    ap.add_argument('--json')
    args = ap.parse_args()
    cards = detect_cards(args.image, debug=True)
    if args.json:
        with open(args.json, 'w', encoding='utf-8') as f:
            json.dump(cards, f, ensure_ascii=False, indent=2)
        print(f'saved -> {args.json}')


if __name__ == '__main__':
    main()
