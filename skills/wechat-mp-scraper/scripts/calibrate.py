"""布局校准：截屏分析内容区、卡片列、标签栏，输出 layout.json。

微信窗口尺寸/布局会随会话变化（双列瀑布流 ↔ 单列时间线），
因此**每次任务开始都应重新校准**，不要复用旧配置。

CLI:
    python calibrate.py --out layout.json [--shot shot.png] [--dump]
"""
import argparse
import json
import os
import time

import numpy as np
from PIL import Image, ImageGrab
from card_detect import detect_columns, _content_mask
import wx_env


def grab(path):
    ImageGrab.grab().save(path)
    return path


def find_content_left(arr):
    """内容区左边界：左侧空白灰(~224) 突变为内容白(~250) 的位置。"""
    r = arr[:, :, 0]
    for x in range(300, arr.shape[1]):
        if r[200:1400, x].mean() > 245:
            return x
    return 0


def _blocks_at(arr, y, left, span=900):
    """某一行附近横向文字块区间。"""
    band = arr[max(0, y - 7):y + 7, left:left + span, :]
    gray = band.mean(axis=2)
    mask = gray < 170
    col = mask.sum(axis=0)
    segs, inr, s = [], False, 0
    for x, v in enumerate(col):
        if v >= 1 and not inr:
            s = x
            inr = True
        elif v < 1 and inr:
            if x - s >= 8:
                segs.append((left + s, left + x - 1))
            inr = False
    merged = []
    for sg in segs:
        if merged and sg[0] - merged[-1][1] <= 18:
            merged[-1] = (merged[-1][0], sg[1])
        else:
            merged.append(sg)
    return merged


def find_tab_row(arr, content_left):
    """标签栏 y：账号信息下方、首张卡片上方那一段 3~5 个并排短文字块。

    只作参考。不同账号标签数量不同，实际点击前请用 --dump 截图核对。
    """
    best = None
    for y in range(140, 215):
        blocks = _blocks_at(arr, y, content_left)
        if 3 <= len(blocks) <= 5:
            widths = [b[1] - b[0] for b in blocks]
            if all(10 <= w <= 110 for w in widths):
                if best is None:
                    best = y
                continue
    return best if best is not None else 147


def tab_candidates(arr, tab_y, left=0):
    """标签行上的文字块 x 区间（未命名，供人工核对）。"""
    return [b for b in _blocks_at(arr, tab_y, left) if 14 <= b[1] - b[0] <= 220]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='layout.json')
    ap.add_argument('--shot', default='_calib.png')
    ap.add_argument('--dump', action='store_true', help='输出裁剪图供人工核对')
    args = ap.parse_args()

    hwnd = wx_env.find_wechat_window()
    if not hwnd:
        print('未找到微信窗口')
        return 1
    if not wx_env.restore_window(hwnd):
        print('窗口恢复失败，请手动最大化微信窗口')
        return 1

    grab(args.shot)
    arr = np.array(Image.open(args.shot).convert('RGB')).astype(int)

    left = find_content_left(arr)
    mask = _content_mask(arr)
    cols = detect_columns(mask, top=150, bottom=1435, min_width=120, left=left)
    tab_y = find_tab_row(arr, left)
    tabs = tab_candidates(arr, tab_y, left)
    rect, w, h = wx_env.window_size(hwnd)
    more, copy, close = wx_env.detail_buttons(hwnd)

    layout = {
        'hwnd': hwnd,
        'rect': list(rect),
        'size': [w, h],
        'content_left': left,
        'columns': [list(c) for c in cols],
        'tab_row_y': tab_y,
        'tab_candidates': [list(t) for t in tabs],
        'buttons': {'more': list(more), 'copy': list(copy), 'close': list(close)},
        'shot': os.path.abspath(args.shot),
        'ts': time.strftime('%Y-%m-%d %H:%M:%S'),
    }
    with open(args.out, 'w', encoding='utf-8') as f:
        json.dump(layout, f, ensure_ascii=False, indent=2)

    print(f'窗口     : {w}x{h} rect={rect}')
    print(f'内容区左 : {left}')
    print(f'卡片列   : {cols}  (共 {len(cols)} 列)')
    print(f'标签行 y : {tab_y}')
    print(f'标签候选 : {tabs}')
    print(f'按钮     : more={more} copy={copy} close={close}')
    print(f'已写入   : {args.out}')

    if args.dump:
        img = Image.open(args.shot)
        img.crop((max(0, left - 40), max(0, tab_y - 40),
                  min(img.width, left + 800), tab_y + 60)).save('_calib_tabs.png')
        print('标签区裁剪 -> _calib_tabs.png')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
