"""解析公众号永久链接，下载正文原图并生成 Markdown。

无需浏览器渲染：mp.weixin.qq.com/s/xxx 的 HTML 内嵌结构化数据
- 图片消息：picture_page_info_list[].cdn_url 即原图直链
- 普通文章：该数组为空，回退到正则抓正文 mmbiz.qpic.cn，并排除头像

CLI:
    python download_images.py --links links.json --arch-dir archive [--title 归档标题]
"""
import argparse
import html
import json
import os
import re
import time
import urllib.request

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0 Safari/537.36')


def clean_text(s):
    if not s:
        return ''
    s = (s.replace('\\x26lt;', '<').replace('\\x26gt;', '>')
          .replace('\\x26quot;', '"').replace('\\x26amp;', '&')
          .replace('\\x26nbsp;', ' '))
    s = html.unescape(s)
    return re.sub(r'\\x[0-9a-fA-F]{2}', '', s).strip()


def fetch(url, timeout=30):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode('utf-8', 'ignore')


def _split_top_items(text):
    """按顶层 {} 切分数组元素，避免把嵌套的 watermark_info 当成新元素。"""
    items, depth, s = [], 0, None
    for i, c in enumerate(text):
        if c == '{':
            if depth == 0:
                s = i
            depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0 and s is not None:
                items.append(text[s:i + 1])
                s = None
    return items


def parse_page(page):
    """返回 (title, [原图直链])。"""
    m = re.search(r'<meta property="og:title" content="([^"]*)"', page)
    title = clean_text(m.group(1)) if m else ''

    urls = []
    i = page.find('picture_page_info_list')
    if i >= 0:
        start = page.find('[', i)
        depth, end = 0, start
        for j in range(start, min(start + 300000, len(page))):
            c = page[j]
            if c == '[':
                depth += 1
            elif c == ']':
                depth -= 1
                if depth == 0:
                    end = j
                    break
        arr = page[start:end + 1]
        # 每个元素只取第一个 cdn_url：嵌套的 watermark_info.cdn_url 是带水印副本，
        # 若一并抓取会导致每张图片出现两份（视觉上"每张都多一张"）
        for item in _split_top_items(arr):
            mm = re.search(r"cdn_url:\s*'([^']+)'", item)
            if not mm:
                continue
            u = mm.group(1).replace('http://', 'https://')
            if 'mmbiz.qpic.cn' in u and 'stodownload' not in u:
                urls.append(u)

    if not urls:
        for c in re.findall(r'https?://mmbiz\.qpic\.cn/[^"\'\s<>\\]+', page):
            c = c.replace('http://', 'https://').replace('&amp;', '&')
            if 'mmbiz_png' in c or 'wx_fmt' not in c:
                continue
            urls.append(c)

    seen, uniq = set(), []
    for u in urls:
        k = u.split('?')[0]
        if k not in seen:
            seen.add(k)
            uniq.append(u)
    return title, uniq


def download(url, path):
    req = urllib.request.Request(
        url, headers={'User-Agent': UA, 'Referer': 'https://mp.weixin.qq.com/'})
    with urllib.request.urlopen(req, timeout=45) as r, open(path, 'wb') as f:
        f.write(r.read())
    return os.path.getsize(path)


def ext_of(url):
    m = re.search(r'wx_fmt=(\w+)', url)
    e = m.group(1).lower() if m else 'jpg'
    if e == 'jpeg':
        e = 'jpg'
    return e if e in ('jpg', 'png', 'gif', 'webp') else 'jpg'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--links', default='links.json')
    ap.add_argument('--arch-dir', default='wechat_archive')
    ap.add_argument('--title', default='公众号图片归档')
    args = ap.parse_args()

    img_dir = os.path.join(args.arch_dir, 'images')
    os.makedirs(img_dir, exist_ok=True)

    links = json.load(open(args.links, encoding='utf-8'))
    results = []
    for idx, link in enumerate(links, 1):
        print(f'[{idx}/{len(links)}] {link}', flush=True)
        try:
            page = fetch(link)
        except Exception as e:
            print(f'  抓取失败: {e}', flush=True)
            continue
        title, urls = parse_page(page)
        for _ in range(3):
            if urls:
                break
            time.sleep(1.5)
            try:
                page = fetch(link)
            except Exception:
                break
            title, urls = parse_page(page)
        if not urls:
            print(f'  无图片 (title={title!r})', flush=True)
            continue

        saved = []
        for j, u in enumerate(urls, 1):
            fname = f'p{idx:03d}_{j:02d}.{ext_of(u)}'
            path = os.path.join(img_dir, fname)
            try:
                size = download(u, path)
                saved.append({'file': f'images/{fname}', 'size': size})
                print(f'  {fname} {size // 1024} KB', flush=True)
            except Exception as e:
                print(f'  下载失败: {e}', flush=True)
            time.sleep(0.15)
        if saved:
            results.append({'title': title or f'动态 {idx}', 'url': link, 'images': saved})
        time.sleep(0.3)

    with open(os.path.join(args.arch_dir, 'data.json'), 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    total = sum(len(r['images']) for r in results)
    lines = [f'# {args.title}', '',
             f'> 共 {len(results)} 条动态，{total} 张图片', '',
             '> 由 WorkBuddy 自动归档', '']
    for n, r in enumerate(results, 1):
        lines += [f'## {n}. {r["title"]}', '', f'原文：{r["url"]}', '']
        for im in r['images']:
            lines += [f'![{r["title"]}]({im["file"]})', '']
        lines += ['---', '']
    with open(os.path.join(args.arch_dir, 'README.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))

    print(f'\n完成：{len(results)} 条，{total} 张图片', flush=True)
    print(f'归档目录：{os.path.abspath(args.arch_dir)}', flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
