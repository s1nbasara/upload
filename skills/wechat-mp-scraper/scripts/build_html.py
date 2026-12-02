"""把归档打包为单文件 HTML：图片转 WebP 后以 Base64 内嵌。

原图保留在 images/ 不动，HTML 只内嵌压缩版，便于单文件分发。
页面内置悬浮球搜索：输入标题关键词，下拉候选，点击跳转定位。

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

ROOT = '.'
OUT = 'archive.html'
MAX_W = 720
QUALITY = 60


def to_data_uri(path):
    im = Image.open(path)
    if im.mode in ('RGBA', 'LA', 'P'):
        im = im.convert('RGBA')
        bg = Image.new('RGB', im.size, (255, 255, 255))
        bg.paste(im, mask=im.split()[-1])
        im = bg
    else:
        im = im.convert('RGB')
    if im.width > MAX_W:
        h = int(im.height * MAX_W / im.width)
        im = im.resize((MAX_W, h), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, 'WEBP', quality=QUALITY, method=4)
    b64 = base64.b64encode(buf.getvalue()).decode('ascii')
    return f'data:image/webp;base64,{b64}', im.width, im.height


def main():
    global ROOT, OUT, MAX_W, QUALITY

    ap = argparse.ArgumentParser()
    ap.add_argument('--arch-dir', default='archive')
    ap.add_argument('--max-w', type=int, default=720)
    ap.add_argument('--quality', type=int, default=60)
    ap.add_argument('--out-name', default='archive.html')
    ap.add_argument('--title', default='图片归档')
    ap.add_argument('--site-name', default='', help='页面大标题，默认同 --title')
    args = ap.parse_args()

    ROOT = args.arch_dir
    OUT = os.path.join(ROOT, args.out_name)
    MAX_W = args.max_w
    QUALITY = args.quality
    site_title = args.title
    site_name = args.site_name or args.title

    with open(os.path.join(ROOT, 'data.json'), encoding='utf-8') as f:
        data = json.load(f)

    sections = []
    total = len(data)
    for i, item in enumerate(data, 1):
        title = html.escape(item.get('title', f'动态 {i}'))
        url = html.escape(item.get('url', ''))
        imgs_html = []
        for im in item['images']:
            path = os.path.join(ROOT, im['file'].replace('/', os.sep))
            if not os.path.exists(path):
                continue
            uri, w, h = to_data_uri(path)
            imgs_html.append(
                f'<figure><img src="{uri}" width="{w}" height="{h}" loading="lazy" '
                f'alt="{title}" onclick="zoom(this)"></figure>')
        sections.append(f'''
    <section id="s{i}">
      <div class="head">
        <span class="num">{i:02d}</span>
        <h2>{title}</h2>
      </div>
      <a class="src" href="{url}" target="_blank" rel="noopener">查看原文 ↗</a>
      <div class="gallery">{''.join(imgs_html)}</div>
    </section>''')
        print(f'[{i}/{total}] {title[:30]} -> {len(imgs_html)} imgs', flush=True)

    nav = ''.join(
        f'<a href="#s{i}">{i:02d} {html.escape(d.get("title", "")[:14])}</a>'
        for i, d in enumerate(data, 1))

    img_count = sum(len(d['images']) for d in data)

    index_json = json.dumps(
        [{'i': i, 't': d.get('title', '')} for i, d in enumerate(data, 1)],
        ensure_ascii=False).replace('</', '<\\/')

    doc = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{site_title}</title>
<style>
  :root {{
    --bg:#f4f2ee; --card:#fff; --ink:#2b2a28; --muted:#8a857c;
    --line:#e3ded5; --accent:#a8563f;
  }}
  * {{ box-sizing:border-box; }}
  body {{
    margin:0; background:var(--bg); color:var(--ink);
    font-family:system-ui,-apple-system,"Segoe UI","Microsoft YaHei",sans-serif;
    line-height:1.7; -webkit-font-smoothing:antialiased;
  }}
  header {{
    padding:64px 24px 32px; text-align:center;
    background:linear-gradient(180deg,#fff 0%,var(--bg) 100%);
    border-bottom:1px solid var(--line);
  }}
  header h1 {{
    margin:0; font-size:34px; letter-spacing:.06em; font-weight:600;
  }}
  header .sub {{ margin:10px 0 0; color:var(--muted); font-size:14px; letter-spacing:.08em; }}
  header .rule {{ width:48px; height:2px; background:var(--accent); margin:22px auto 0; opacity:.7; }}
  nav {{
    max-width:1080px; margin:0 auto; padding:20px 24px 6px;
    display:flex; flex-wrap:wrap; gap:8px;
  }}
  nav a {{
    font-size:12px; color:var(--muted); text-decoration:none;
    border:1px solid var(--line); background:#fff; border-radius:999px;
    padding:4px 11px; white-space:nowrap;
  }}
  nav a:hover {{ color:var(--accent); border-color:var(--accent); }}
  main {{ max-width:1080px; margin:0 auto; padding:16px 24px 80px; }}
  section {{
    background:var(--card); border:1px solid var(--line); border-radius:14px;
    padding:26px 26px 8px; margin:22px 0; scroll-margin-top:20px;
  }}
  .head {{ display:flex; align-items:baseline; gap:14px; }}
  .num {{
    font-size:12px; color:var(--accent); font-weight:700; letter-spacing:.1em;
    border:1px solid rgba(168,86,63,.35); border-radius:4px; padding:1px 6px; flex:none;
  }}
  h2 {{ margin:0; font-size:18px; font-weight:600; line-height:1.5; }}
  .src {{
    display:inline-block; margin:6px 0 18px; font-size:12px;
    color:var(--muted); text-decoration:none; border-bottom:1px dotted var(--line);
  }}
  .src:hover {{ color:var(--accent); }}
  .gallery {{
    display:grid; grid-template-columns:repeat(auto-fill,minmax(230px,1fr));
    gap:10px; padding-bottom:20px;
  }}
  figure {{ margin:0; }}
  .gallery img {{
    width:100%; height:auto; display:block; border-radius:8px;
    background:#eee; cursor:zoom-in; transition:transform .18s ease, box-shadow .18s ease;
  }}
  .gallery img:hover {{ transform:translateY(-2px); box-shadow:0 8px 22px rgba(0,0,0,.13); }}
  #lb {{
    position:fixed; inset:0; background:rgba(18,17,16,.94); display:none;
    align-items:center; justify-content:center; z-index:99; cursor:zoom-out;
    padding:24px;
  }}
  #lb.on {{ display:flex; }}
  #lb img {{ max-width:100%; max-height:100%; border-radius:6px; }}
  #fab {{
    position:fixed; right:26px; bottom:26px; width:54px; height:54px; border-radius:50%;
    background:var(--accent); border:none; color:#fff; cursor:pointer; z-index:120;
    display:flex; align-items:center; justify-content:center; padding:0;
    box-shadow:0 6px 20px rgba(0,0,0,.22);
    transition:transform .22s ease, background .22s ease;
  }}
  #fab:hover {{ transform:scale(1.06); }}
  #fab.on {{ transform:rotate(45deg); background:#8d4634; }}
  #fab svg {{ width:22px; height:22px; display:block; }}
  #searchPanel {{
    position:fixed; right:26px; bottom:92px; width:370px; max-width:calc(100vw - 32px);
    background:#fff; border:1px solid var(--line); border-radius:14px; z-index:121;
    box-shadow:0 14px 40px rgba(0,0,0,.18); display:none; overflow:hidden;
  }}
  #searchPanel.on {{ display:block; }}
  .sp-head {{
    display:flex; align-items:center; gap:8px; padding:12px 14px;
    border-bottom:1px solid var(--line);
  }}
  #spInput {{
    flex:1; min-width:0; border:none; outline:none; font-size:14px;
    background:transparent; color:var(--ink); font-family:inherit;
  }}
  #spInput::placeholder {{ color:#b5afa4; }}
  .sp-close {{
    border:none; background:transparent; font-size:20px; color:var(--muted);
    cursor:pointer; line-height:1; padding:0 2px;
  }}
  #spList {{ max-height:min(52vh,380px); overflow-y:auto; }}
  .sp-item {{
    padding:10px 14px; cursor:pointer; display:flex; gap:10px;
    align-items:baseline; border-bottom:1px solid #f5f2ec;
  }}
  .sp-item:last-child {{ border-bottom:none; }}
  .sp-item:hover, .sp-item.active {{ background:#faf6f2; }}
  .sp-item .n {{
    font-size:11px; color:var(--accent); flex:none;
    border:1px solid rgba(168,86,63,.3); border-radius:4px; padding:0 5px;
  }}
  .sp-item .ti {{
    font-size:13px; color:var(--ink);
    overflow:hidden; text-overflow:ellipsis; white-space:nowrap;
  }}
  .sp-empty {{ padding:26px 14px; text-align:center; color:var(--muted); font-size:13px; }}
  section {{ transition:box-shadow .45s ease, border-color .45s ease; }}
  section.flash {{
    border-color:var(--accent) !important;
    box-shadow:0 0 0 3px rgba(168,86,63,.2);
  }}
  footer {{
    text-align:center; color:var(--muted); font-size:12px;
    padding:0 24px 56px; letter-spacing:.05em;
  }}
  @media (max-width:640px) {{
    header {{ padding:44px 18px 26px; }}
    header h1 {{ font-size:26px; }}
    main {{ padding:10px 14px 60px; }}
    section {{ padding:18px 16px 4px; border-radius:11px; }}
    .gallery {{ grid-template-columns:repeat(auto-fill,minmax(150px,1fr)); gap:8px; }}
    nav {{ padding:14px 14px 4px; }}
    #fab {{ right:16px; bottom:16px; width:48px; height:48px; }}
    #searchPanel {{ right:16px; bottom:74px; width:calc(100vw - 32px); }}
  }}
</style>
</head>
<body>
<header>
  <h1>{site_name}</h1>
  <p class="sub">{total} 条动态 · {img_count} 张图片</p>
  <div class="rule"></div>
</header>
<nav>{nav}</nav>
<main>{''.join(sections)}
</main>
<footer>由 WorkBuddy 自动归档 · 图片版权归原作者所有</footer>
<div id="lb" onclick="this.classList.remove('on')"><img id="lbi" alt=""></div>
<button id="fab" type="button" aria-label="搜索" onclick="toggleSearch(event)">
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"
       stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>
</button>
<div id="searchPanel">
  <div class="sp-head">
    <input id="spInput" type="text" placeholder="搜索标题，回车跳转…" autocomplete="off">
    <button class="sp-close" type="button" onclick="toggleSearch(event)">×</button>
  </div>
  <div id="spList"></div>
</div>
<script>
var INDEX = {index_json};
var activeIdx = -1;

function escHtml(s) {{
  return String(s).replace(/[&<>"]/g, function (c) {{
    return {{'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}}[c];
  }});
}}

function zoom(img) {{
  document.getElementById('lbi').src = img.src;
  document.getElementById('lb').classList.add('on');
}}

function toggleSearch(ev) {{
  if (ev) ev.stopPropagation();
  var p = document.getElementById('searchPanel');
  var fab = document.getElementById('fab');
  var willOpen = !p.classList.contains('on');
  p.classList.toggle('on', willOpen);
  fab.classList.toggle('on', willOpen);
  if (willOpen) {{
    var inp = document.getElementById('spInput');
    inp.value = '';
    renderList('');
    setTimeout(function () {{ inp.focus(); }}, 30);
  }}
}}

function renderList(q) {{
  var list = document.getElementById('spList');
  var kw = q.trim().toLowerCase();
  var items = kw
    ? INDEX.filter(function (x) {{ return x.t.toLowerCase().indexOf(kw) !== -1; }})
    : INDEX;
  activeIdx = items.length ? 0 : -1;
  if (!items.length) {{
    list.innerHTML = '<div class="sp-empty">没有匹配的动态</div>';
    return;
  }}
  list.innerHTML = items.map(function (x, k) {{
    return '<div class="sp-item' + (k === 0 ? ' active' : '') + '" data-i="' + x.i +
           '" onclick="jumpTo(' + x.i + ')">' +
           '<span class="n">' + ('0' + x.i).slice(-2) + '</span>' +
           '<span class="ti">' + escHtml(x.t) + '</span></div>';
  }}).join('');
}}

function jumpTo(i) {{
  var el = document.getElementById('s' + i);
  if (!el) return;
  el.scrollIntoView({{behavior: 'smooth', block: 'start'}});
  el.classList.add('flash');
  setTimeout(function () {{ el.classList.remove('flash'); }}, 1800);
  document.getElementById('searchPanel').classList.remove('on');
  document.getElementById('fab').classList.remove('on');
}}

document.getElementById('spInput').addEventListener('input', function (e) {{
  renderList(e.target.value);
}});

document.addEventListener('keydown', function (e) {{
  if (e.key === 'Escape') {{
    document.getElementById('lb').classList.remove('on');
  }}
  var p = document.getElementById('searchPanel');
  if (!p.classList.contains('on')) {{
    if (e.key === '/' || (e.key === 'k' && (e.ctrlKey || e.metaKey))) {{
      e.preventDefault();
      toggleSearch();
    }}
    return;
  }}
  var items = [].slice.call(document.querySelectorAll('#spList .sp-item'));
  if (!items.length) return;
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {{
    e.preventDefault();
    activeIdx = (activeIdx + (e.key === 'ArrowDown' ? 1 : -1) + items.length) % items.length;
    items.forEach(function (el, k) {{ el.classList.toggle('active', k === activeIdx); }});
    items[activeIdx].scrollIntoView({{block: 'nearest'}});
  }} else if (e.key === 'Enter') {{
    e.preventDefault();
    if (items[activeIdx]) jumpTo(Number(items[activeIdx].dataset.i));
  }} else if (e.key === 'Escape') {{
    toggleSearch();
  }}
}});

document.addEventListener('click', function (e) {{
  var p = document.getElementById('searchPanel');
  var fab = document.getElementById('fab');
  if (!p.classList.contains('on')) return;
  if (!p.contains(e.target) && !fab.contains(e.target)) {{
    p.classList.remove('on');
    fab.classList.remove('on');
  }}
}});
</script>
</body>
</html>'''

    with open(OUT, 'w', encoding='utf-8') as f:
        f.write(doc)
    size = os.path.getsize(OUT)
    print(f'\nHTML: {OUT}')
    print(f'SIZE: {size / 1024 / 1024:.1f} MB')


if __name__ == '__main__':
    main()
