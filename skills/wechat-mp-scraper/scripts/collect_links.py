"""逐屏采集公众号列表里的全部永久链接。

流程（每张卡片）：
    点开详情 → 右上「更多」→「复制链接」→ 读剪贴板 → 关闭标签

每屏结束后向下滚动约半屏，用画面指纹判断是否到底。
新链接立即落盘，中断后可按链接去重安全续跑。

CLI:
    python collect_links.py --layout layout.json --out links.json --max-loops 40 [--notop]
"""
import argparse
import json
import os
import time

import numpy as np
import win32clipboard
from PIL import Image, ImageGrab
from pywinauto import keyboard, mouse

import wx_env
from card_detect import detect_cards

SNAP = '_scan.png'
SCROLL_RATIO = 0.5


def get_clip():
    for _ in range(6):
        try:
            win32clipboard.OpenClipboard()
            d = win32clipboard.GetClipboardData(win32clipboard.CF_UNICODETEXT)
            win32clipboard.CloseClipboard()
            return d.strip()
        except Exception:
            try:
                win32clipboard.CloseClipboard()
            except Exception:
                pass
            time.sleep(0.12)
    return ''


def clear_clip():
    try:
        win32clipboard.OpenClipboard()
        win32clipboard.EmptyClipboard()
        win32clipboard.CloseClipboard()
    except Exception:
        pass


def fingerprint(path):
    return np.array(Image.open(path).convert('L').resize((64, 36)), dtype=float)


def grab_one(hwnd, layout, x, y):
    """采一条链接；失败重试一次。"""
    more = tuple(layout['buttons']['more'])
    copy = tuple(layout['buttons']['copy'])
    close = tuple(layout['buttons']['close'])

    for attempt in range(2):
        wx_env.force_foreground(hwnd)
        time.sleep(0.25)
        if attempt == 0:
            mouse.click(coords=(x, y))
            time.sleep(2.0)
        mouse.click(coords=more)
        time.sleep(0.85)
        clear_clip()
        mouse.click(coords=copy)
        time.sleep(0.75)
        link = get_clip()
        if link.startswith('https://mp.weixin.qq.com/s/'):
            mouse.click(coords=close)
            time.sleep(0.95)
            return link
        keyboard.send_keys('{ESC}')
        time.sleep(0.45)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--layout', default='layout.json')
    ap.add_argument('--out', default='links.json')
    ap.add_argument('--max-loops', type=int, default=40)
    ap.add_argument('--notop', action='store_true', help='不回到列表顶部，从当前位置续采')
    args = ap.parse_args()

    with open(args.layout, encoding='utf-8') as f:
        layout = json.load(f)
    hwnd = layout['hwnd']
    _, w, h = wx_env.window_size(hwnd)
    scroll_at = (int(w * 0.74), int(h * 0.72))
    wheel = max(3, int(h * 0.42 / 120))

    links = json.load(open(args.out, encoding='utf-8')) if os.path.exists(args.out) else []
    seen = set(links)
    print(f'[start] 已有 {len(links)} 条，窗口 {w}x{h}', flush=True)

    guard = wx_env.WindowGuard()
    guard.start()
    try:
        wx_env.force_foreground(hwnd)
        time.sleep(0.5)
        if not args.notop:
            mouse.move(coords=scroll_at)
            for _ in range(90):
                mouse.scroll(coords=scroll_at, wheel_dist=5)
            time.sleep(1.5)
            print('[start] 已回到顶部', flush=True)

        prev = None
        for loop in range(args.max_loops):
            ImageGrab.grab().save(SNAP)
            cards = detect_cards(SNAP, cols=[tuple(c) for c in layout['columns']])
            print(f'--- 第 {loop + 1} 屏：{len(cards)} 张卡片 ---', flush=True)
            added = 0
            for c in cards:
                link = grab_one(hwnd, layout, c['x'], c['click_y'])
                if link and link not in seen:
                    seen.add(link)
                    links.append(link)
                    added += 1
                    print(f'  [{len(links)}] + {link}', flush=True)
                    with open(args.out, 'w', encoding='utf-8') as f:
                        json.dump(links, f, ensure_ascii=False, indent=2)
                elif link:
                    print(f'  (重复) {link}', flush=True)
                else:
                    print(f'  (未命中) x={c["x"]} y={c["click_y"]}', flush=True)
            print(f'  本屏新增 {added}，累计 {len(links)}', flush=True)

            wx_env.force_foreground(hwnd)
            time.sleep(0.3)
            mouse.move(coords=scroll_at)
            mouse.scroll(coords=scroll_at, wheel_dist=-wheel)
            time.sleep(1.3)
            ImageGrab.grab().save(SNAP)
            cur = fingerprint(SNAP)
            if prev is not None and np.abs(prev - cur).mean() < 1.0:
                print('[stop] 画面不再变化，判定已到底', flush=True)
                break
            prev = cur
    finally:
        guard.stop()

    print(f'完成：共 {len(links)} 条 -> {args.out}', flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
