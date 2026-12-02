"""把归档打包为单文件 HTML：图片转 WebP 后以 Base64 内嵌。

原图保留在 images/ 不动，HTML 只内嵌压缩版，便于单文件分发。
图片数量越多，越要压低 max-w / quality，否则成品会大到浏览器打不开。

CLI:
    python build_html.py --arch-dir archive [--max-w 720] [--quality 60] [--out-name x.html]
"""
import argparse
import base64
import html
import io
import json
import os

from PIL import Image


def to_data_uri(path, max_w, quality):
    im = Image.open(path)
    if im.mode in ('RGBA', 'LA', 'P'):
        im = im.convert('RGBA')
        bg = Image.new('RGB', im.size, (255, 255, 255))
        bg.paste(im, mask=im.split()[-1])
        im = bg
    else:
        im = im.convert('RGB')
    if im.width > max_w:
        h = int(im.height * max_w / im.width)
        im = im.resize((max_w, h), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, 'WEBP', quality=quality, method=4)
    b64 = base64.b64encode(buf.getvalue()).decode('ascii')
    return f'data:image/webp;base64,{b64}', im.width, im.height


TEMPLATE_HEAD = '''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
  :root {{ --bg:#f4f2ee; --card:#fff; --ink:#2b2a28; --muted:#8a857c;
           --line:#e3ded5; --accent:#a8563f; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--ink);
    font-family:system-ui,-apple-system,"Segoe UI","Microsoft YaHei",sans-serif;
    line-height:1.7; -webkit-font-smoothing:antialiased; }}
  header {{ padding:64px 24px 32px; text-align:center;
    background:linear-gradient(180deg,#fff 0%,var(--bg) 100%);
    border-bottom:1px solid var(--line); }}
  header h1 {{ margin:0; font-size:34px; letter-spacing:.06em; font-weight:600; }}
  header .sub {{ margin:10px 0 0; color:var(--muted); font-size:14px; letter-spacing:.08em; }}
  header .rule {{ width:48px; height:2px; background:var(--accent);
    margin:22px auto 0; opacity:.7; }}
  nav {{ max-width:1080px; margin:0 auto; padding:20px 24px 6px;
    display:flex; flex-wrap:wrap; gap:8px; }}
  nav a {{ font-size:12px; color:var(--muted); text-decoration:none;
    border:1px solid var(--line); background:#fff; border-radius:999px;
    padding:4px 11px; white-space:nowrap; }}
  nav a:hover {{ color:var(--accent); border-color:var(--accent); }}
  main {{ max-width:1080px; margin:0 auto; padding:16px 24px 80px; }}
  section {{ background:var(--card); border:1px solid var(--line); border-radius:14px;
    padding:26px 26px 8px; margin:22px 0; scroll-margin-top:20px; }}
  .head {{ display:flex; align-items:baseline; gap:14px; }}
  .num {{ font-size:12px; color:var(--accent); font-weight:700; letter-spacing:.1em;
    border:1px solid rgba(168,86,63,.35); border-radius:4px; padding:1px 6px; flex:none; }}
  h2 {{ margin:0; font-size:18px; font-weight:600; line-height:1.5; }}
  .src {{ display:inline-block; margin:6px 0 18px; font-size:12px;
    color:var(--muted); text-decoration:none; border-bottom:1px dotted var(--line); }}
  .src:hover {{ color:var(--accent); }}
  .gallery {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(230px,1fr));
    gap:10px; padding-bottom:20px; }}
  figure {{ margin:0; }}
  .gallery img {{ width:100%; height:auto; display:block; border-radius:8px;
    background:#eee; cursor:zoom-in; transition:transform .18s ease, box-shadow .18s ease; }}
  .gallery img:hover {{ transform:translateY(-2px); box-shadow:0 8px 22px rgba(0,0,0,.13); }}
  #lb {{ position:fixed; inset:0; background:rgba(18,17,16,.94); display:none;
    align-items:center; justify-content:center; z-index:99; cursor:zoom-out; padding:24px; }}
  #lb.on {{ display:flex; }}
  #lb img {{ max-width:100%; max-height:100%; border-radius:6px; }}
  footer {{ text-align:center; color:var(--muted); font-size:12px;
    padding:0 24px 56px; letter-spacing:.05em; }}
  @media (max-width:640px) {{
    header {{ padding:44px 18px 26px; }} header h1 {{ font-size:26px; }}
    main {{ padding:10px 14px 60px; }}
    section {{ padding:18px 16px 4px; border-radius:11px; }}
    .gallery {{ grid-template-columns:repeat(auto-fill,minmax(150px,1fr)); gap:8px; }}
    nav {{ padding:14px 14px 4px; }}
  }}
</style>
</head>
<body>
<header>
  <h1>{name}</h1>
  <p class="sub">{subtitle}</p>
  <div class="rule"></div>
</header>
<nav>{nav}</nav>
<main>
'''

TEMPLATE_TAIL = '''
</main>
<footer>由 WorkBuddy 自动归档 · 图片版权归原作者所有</footer>
<div id="lb" onclick="this.classList.remove('on')"><img id="lbi" alt=""></div>
<script>
function zoom(img) {{
  document.getElementById('lbi').src = img.src;
  document.getElementById('lb').classList.add('on');
}}
document.addEventListener('keydown', function(e) {{
  if (e.key === 'Escape') document.getElementById('lb').classList.remove('on');
}});
</script>
</body>
</html>
'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--arch-dir', default='wechat_archive')
    ap.add_argument('--max-w', type=int, default=720)
    ap.add_argument('--quality', type=int, default=60)
    ap.add_argument('--out-name', default='archive.html')
    ap.add_argument('--title', default='公众号图片归档')
    args = ap.parse_args()

    with open(os.path.join(args.arch_dir, 'data.json'), encoding='utf-8') as f:
        data = json.load(f)

    sections, nav_items = [], []
    for i, item in enumerate(data, 1):
        title = html.escape(item.get('title', f'动态 {i}'))
        url = html.escape(item.get('url', ''))
        imgs = []
        for im in item['images']:
            path = os.path.join(args.arch_dir, im['file'].replace('/', os.sep))
            if not os.path.exists(path):
                continue
            uri, w, h = to_data_uri(path, args.max_w, args.quality)
            imgs.append(f'<figure><img src="{uri}" width="{w}" height="{h}" '
                        f'loading="lazy" alt="{title}" onclick="zoom(this)"></figure>')
        sections.append(f'''  <section id="s{i}">
    <div class="head"><span class="num">{i:02d}</span><h2>{title}</h2></div>
    <a class="src" href="{url}" target="_blank" rel="noopener">查看原文 ↗</a>
    <div class="gallery">{''.join(imgs)}</div>
  </section>''')
        nav_items.append(f'<a href="#s{i}">{i:02d} {html.escape(item.get("title", "")[:14])}</a>')
        print(f'[{i}/{len(data)}] {title[:30]} -> {len(imgs)} 张', flush=True)

    total = sum(len(d['images']) for d in data)
    doc = (TEMPLATE_HEAD.format(title=args.title, name=args.title,
                                subtitle=f'{len(data)} 条动态 · {total} 张图片',
                                nav=''.join(nav_items))
           + '\n'.join(sections) + TEMPLATE_TAIL)

    out = os.path.join(args.arch_dir, args.out_name)
    with open(out, 'w', encoding='utf-8') as f:
        f.write(doc)
    print(f'\nHTML: {out}')
    print(f'体积: {os.path.getsize(out) / 1024 / 1024:.1f} MB')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
