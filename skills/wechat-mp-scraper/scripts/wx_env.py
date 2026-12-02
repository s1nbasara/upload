"""微信窗口工具：查找、恢复显示、前台切换、干扰弹窗守护。

微信 4.x 为 Qt 自绘（类名 Qt51514QWindowIcon），UIA 读不到控件，只能坐标操作。
本模块为其余脚本提供稳定的窗口定位与置前能力。

CLI:
    python wx_env.py --check      # 打印窗口状态
    python wx_env.py --restore    # 强制显示并最大化
"""
import argparse
import threading
import time

import win32api
import win32con
import win32gui
import win32process

WECHAT_TITLE = '微信'
# 微信 4.x 主窗口类名；不同小版本可能不同，找不到时退回按标题匹配
WECHAT_CLASSES = ('Qt51514QWindowIcon', 'Qt51QWindowIcon')
IGNORE_TITLES = {'小火箭通用加速', '加速小火箭', '实时加速工具', ''}
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

BTN_MORE_RATIO = (0.929, 0.040)      # 详情页「更多」
BTN_COPY_RATIO = (0.885, 0.127)      # 菜单「复制链接」
BTN_CLOSE_RATIO = (0.939, 0.040)     # 标签关闭 ×


def get_process_name(hwnd):
    try:
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        h = win32api.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not h:
            return ''
        try:
            path = win32process.GetModuleFileNameEx(h, 0)
        finally:
            win32api.CloseHandle(h)
        return path.rsplit('\\', 1)[-1].lower()
    except Exception:
        return ''


def find_wechat_window():
    """按类名+标题查找微信主窗口；类名不匹配时退回按标题+进程名。"""
    found = []

    def cb(hwnd, _):
        cls = win32gui.GetClassName(hwnd)
        title = win32gui.GetWindowText(hwnd)
        if cls in WECHAT_CLASSES and title == WECHAT_TITLE:
            found.append(hwnd)
            return
        if title == WECHAT_TITLE and get_process_name(hwnd).startswith(('weixin', 'wechat')):
            rect = win32gui.GetWindowRect(hwnd)
            if rect[2] - rect[0] > 400 and rect[3] - rect[1] > 300:
                found.append(hwnd)

    win32gui.EnumWindows(cb, None)
    return found[0] if found else None


def force_foreground(hwnd):
    """把窗口切到前台，含 AttachThreadInput 兜底。"""
    if not hwnd:
        return False
    if win32gui.GetForegroundWindow() == hwnd:
        return True
    try:
        if win32gui.IsIconic(hwnd):
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
        win32gui.SetForegroundWindow(hwnd)
        if win32gui.GetForegroundWindow() == hwnd:
            return True
    except Exception:
        pass
    try:
        fg = win32gui.GetForegroundWindow()
        fg_thread, _ = win32process.GetWindowThreadProcessId(fg)
        cur = win32api.GetCurrentThreadId()
        attached = False
        if fg_thread and fg_thread != cur:
            attached = win32process.AttachThreadInput(cur, fg_thread, True)
        try:
            win32gui.SetForegroundWindow(hwnd)
        finally:
            if attached:
                win32process.AttachThreadInput(cur, fg_thread, False)
        return win32gui.GetForegroundWindow() == hwnd
    except Exception:
        return False


def restore_window(hwnd):
    """隐藏/最小化状态恢复为最大化——否则所有坐标全部失效。"""
    if not hwnd:
        return False
    win32gui.ShowWindow(hwnd, win32con.SW_SHOW)
    time.sleep(0.3)
    win32gui.ShowWindow(hwnd, win32con.SW_MAXIMIZE)
    time.sleep(0.8)
    force_foreground(hwnd)
    time.sleep(0.6)
    return bool(win32gui.IsWindowVisible(hwnd))


def window_size(hwnd):
    rect = win32gui.GetWindowRect(hwnd)
    return rect, rect[2] - rect[0], rect[3] - rect[1]


def detail_buttons(hwnd):
    """按窗口尺寸换算详情页按钮绝对坐标，适配任意窗口大小。"""
    _, w, h = window_size(hwnd)
    def pt(r):
        return (int(w * r[0]), int(h * r[1]))
    return pt(BTN_MORE_RATIO), pt(BTN_COPY_RATIO), pt(BTN_CLOSE_RATIO)


def is_guard_popup(hwnd):
    if not win32gui.IsWindowVisible(hwnd):
        return False
    if win32gui.GetWindowText(hwnd) in IGNORE_TITLES:
        return False
    pname = get_process_name(hwnd)
    return pname.startswith('qqpc') or pname.startswith('tencent')


class WindowGuard(threading.Thread):
    """后台关闭安全软件/管家弹窗。

    只做弹窗清理，绝不周期性置前微信——那会收起已展开的右键菜单，
    导致「复制链接」点击落空。
    """

    def __init__(self, interval=0.6, verbose=True):
        super().__init__(daemon=True)
        self.interval = interval
        self.verbose = verbose
        self.running = True
        self.closed = 0

    def sweep(self):
        popups = []

        def cb(hwnd, _):
            if is_guard_popup(hwnd):
                popups.append((hwnd, win32gui.GetWindowText(hwnd)))

        win32gui.EnumWindows(cb, None)
        for hwnd, title in popups:
            win32gui.PostMessage(hwnd, win32con.WM_CLOSE, 0, 0)
            self.closed += 1
            if self.verbose:
                print(f'[guard] closed popup: {title}', flush=True)

    def run(self):
        while self.running:
            try:
                self.sweep()
            except Exception:
                pass
            time.sleep(self.interval)

    def stop(self):
        self.running = False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--restore', action='store_true')
    args = ap.parse_args()

    hwnd = find_wechat_window()
    if not hwnd:
        print('未找到微信窗口。请确认微信 4.x 已启动并已登录。')
        return 1

    if args.restore:
        ok = restore_window(hwnd)
        print(f'restore -> {ok}')

    rect, w, h = window_size(hwnd)
    print(f'hwnd     : {hwnd}')
    print(f'visible  : {bool(win32gui.IsWindowVisible(hwnd))}')
    print(f'iconic   : {bool(win32gui.IsIconic(hwnd))}')
    print(f'rect     : {rect}  size={w}x{h}')
    print(f'title    : {win32gui.GetWindowText(hwnd)}')
    more, copy, close = detail_buttons(hwnd)
    print(f'buttons  : more={more} copy={copy} close={close}')
    if not win32gui.IsWindowVisible(hwnd):
        print('窗口不可见，请执行：python wx_env.py --restore')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
