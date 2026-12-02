"""把归档打包为单文件 HTML（WebP 内嵌，含折叠目录、悬浮球搜索、分页）。

原图保留在 images/ 不动；HTML 内嵌压缩版，便于单文件分发与快速打开。
"""
import os, io, json, base64, html
import argparse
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
  .nav-wrap {{ max-width:1080px; margin:0 auto; padding:14px 24px 0; }}
  .nav-head {{
    display:flex; align-items:center; justify-content:space-between; gap:12px;
  }}
  .nav-head .nav-title {{ font-size:13px; color:var(--muted); letter-spacing:.04em; }}
  .nav-head .nav-title em {{ font-style:normal; color:var(--accent); font-weight:600; }}
  .nav-toggle {{
    border:1px solid var(--line); background:#fff; color:var(--muted);
    border-radius:999px; padding:4px 14px; font-size:12px; cursor:pointer;
    font-family:inherit; transition:border-color .15s, color .15s; white-space:nowrap;
  }}
  .nav-toggle:hover {{ border-color:var(--accent); color:var(--accent); }}
  nav {{
    display:flex; flex-wrap:wrap; gap:8px;
    max-height:0; overflow:hidden; opacity:0; padding-top:0;
    transition:max-height .34s ease, padding-top .34s ease, opacity .25s ease;
  }}
  nav.open {{ max-height:340px; overflow-y:auto; padding-top:12px; opacity:1; }}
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
  .pager {{
    max-width:1080px; margin:0 auto; padding:2px 24px 6px;
    display:flex; flex-wrap:wrap; gap:10px 16px; align-items:center;
    justify-content:space-between; font-size:13px; color:var(--muted);
  }}
  .pager.bottom {{ padding:20px 24px 0; }}
  .pg-group {{ display:flex; align-items:center; gap:6px; flex-wrap:wrap; }}
  .pg-group > span {{ white-space:nowrap; }}
  .pg-group button {{
    border:1px solid var(--line); background:#fff; color:var(--ink);
    border-radius:8px; padding:5px 11px; font-size:13px; cursor:pointer;
    font-family:inherit; line-height:1.4;
    transition:border-color .15s, color .15s, background .15s;
  }}
  .pg-group button:hover:not(:disabled) {{ border-color:var(--accent); color:var(--accent); }}
  .pg-group button.on {{ background:var(--accent); border-color:var(--accent); color:#fff; }}
  .pg-group button:disabled {{ opacity:.38; cursor:not-allowed; }}
  .pg-group input {{
    width:64px; border:1px solid var(--line); border-radius:8px;
    padding:5px 8px; font-size:13px; font-family:inherit; color:var(--ink);
    outline:none; background:#fff; -moz-appearance:textfield;
  }}
  .pg-group input:focus {{ border-color:var(--accent); }}
  .pg-group input::-webkit-outer-spin-button,
  .pg-group input::-webkit-inner-spin-button {{ -webkit-appearance:none; margin:0; }}
  .pg-info {{ min-width:74px; text-align:center; font-variant-numeric:tabular-nums; }}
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
    .nav-wrap {{ padding:12px 14px 0; }}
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
<div class="nav-wrap">
  <div class="nav-head">
    <span class="nav-title">目录 · 共 <em>{total}</em> 条</span>
    <button class="nav-toggle" type="button" id="navToggle" onclick="toggleNav()">展开目录</button>
  </div>
  <nav id="navBody">{nav}</nav>
</div>
<div class="pager" id="pagerTop"></div>
<main>{''.join(sections)}
</main>
<div class="pager bottom" id="pagerBot"></div>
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

function toggleNav(force) {{
  var body = document.getElementById('navBody');
  var btn = document.getElementById('navToggle');
  if (!body || !btn) return;
  var open = (typeof force === 'boolean') ? force : !body.classList.contains('open');
  body.classList.toggle('open', open);
  btn.textContent = open ? '收起目录' : '展开目录';
  try {{ localStorage.setItem('wb_nav_open', open ? '1' : '0'); }} catch (err) {{}}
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
  var page = (typeof PER_PAGE === 'number' && PER_PAGE > 0) ? Math.ceil(i / PER_PAGE) : 1;
  var switched = (page !== curPage);
  if (switched) {{ curPage = page; applyPage(false); }}
  setTimeout(function () {{
    el.scrollIntoView({{behavior: 'smooth', block: 'start'}});
    el.classList.add('flash');
    setTimeout(function () {{ el.classList.remove('flash'); }}, 1800);
  }}, switched ? 60 : 0);
  document.getElementById('searchPanel').classList.remove('on');
  document.getElementById('fab').classList.remove('on');
}}

document.getElementById('spInput').addEventListener('input', function (e) {{
  renderList(e.target.value);
}});

document.addEventListener('keydown', function (e) {{
  var tid = (e.target && e.target.id) || '';
  if (tid && tid !== 'spInput') return;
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

/* ---------------- 分页 ---------------- */
var SECTIONS = [].slice.call(document.querySelectorAll('main > section'));
var PER_PAGE = parseInt(localStorage.getItem('wb_per_page') || '20', 10);
if (!(PER_PAGE > 0)) PER_PAGE = 20;
var curPage = 1;

function totalPages() {{
  return Math.max(1, Math.ceil(SECTIONS.length / PER_PAGE));
}}

function pagerHtml(id) {{
  var sizes = [10, 20, 30].map(function (n) {{
    return '<button type="button" data-size="' + n + '"' +
           (n === PER_PAGE ? ' class="on"' : '') + '>' + n + '</button>';
  }}).join('');
  return '<div class="pg-group"><span>每页</span>' + sizes +
         '<input type="number" min="1" max="999" id="' + id + 'Size" placeholder="自定义">' +
         '</div>' +
         '<div class="pg-group">' +
         '<button type="button" data-nav="prev">‹ 上一页</button>' +
         '<span class="pg-info"></span>' +
         '<button type="button" data-nav="next">下一页 ›</button>' +
         '<input type="number" min="1" id="' + id + 'Jump" placeholder="跳至">' +
         '</div>';
}}

function applyPage(doScroll) {{
  var start = (curPage - 1) * PER_PAGE;
  var end = start + PER_PAGE;
  SECTIONS.forEach(function (sec, i) {{
    sec.style.display = (i >= start && i < end) ? '' : 'none';
  }});
  var tp = totalPages();
  [].forEach.call(document.querySelectorAll('.pg-info'), function (s) {{
    s.textContent = curPage + ' / ' + tp;
  }});
  [].forEach.call(document.querySelectorAll('[data-size]'), function (b) {{
    b.classList.toggle('on', parseInt(b.getAttribute('data-size'), 10) === PER_PAGE);
  }});
  [].forEach.call(document.querySelectorAll('[data-nav="prev"]'), function (b) {{
    b.disabled = (curPage <= 1);
  }});
  [].forEach.call(document.querySelectorAll('[data-nav="next"]'), function (b) {{
    b.disabled = (curPage >= tp);
  }});
  if (doScroll) window.scrollTo({{top: 0, behavior: 'smooth'}});
}}

function goPage(p) {{
  curPage = Math.min(Math.max(1, p), totalPages());
  applyPage(true);
}}

function setPerPage(n) {{
  if (!(n > 0)) return;
  PER_PAGE = Math.min(n, 999);
  localStorage.setItem('wb_per_page', String(PER_PAGE));
  curPage = 1;
  applyPage(true);
}}

['pagerTop', 'pagerBot'].forEach(function (id) {{
  var el = document.getElementById(id);
  if (el) el.innerHTML = pagerHtml(id);
}});
if (SECTIONS.length) applyPage(false);
try {{ if (localStorage.getItem('wb_nav_open') === '1') toggleNav(true); }} catch (err) {{}}

document.addEventListener('click', function (e) {{
  var sizeBtn = e.target.closest('[data-size]');
  if (sizeBtn) {{ setPerPage(parseInt(sizeBtn.getAttribute('data-size'), 10)); return; }}
  var navBtn = e.target.closest('[data-nav]');
  if (navBtn) {{
    goPage(curPage + (navBtn.getAttribute('data-nav') === 'next' ? 1 : -1));
  }}
}});

document.addEventListener('keydown', function (e) {{
  if (e.key !== 'Enter') return;
  var id = (e.target && e.target.id) || '';
  if (/_Size$/.test(id)) {{
    e.preventDefault();
    var v = parseInt(e.target.value, 10);
    if (v > 0) {{ setPerPage(v); e.target.value = ''; }}
  }} else if (/_Jump$/.test(id)) {{
    e.preventDefault();
    var pg = parseInt(e.target.value, 10);
    if (pg > 0) {{ goPage(pg); e.target.value = ''; }}
  }}
}});

var navBar = document.getElementById('navBody');
if (navBar) {{
  navBar.addEventListener('click', function (e) {{
    var a = e.target.closest('a');
    if (!a) return;
    var m = (a.getAttribute('href') || '').match(/^#s(\\d+)$/);
    if (!m) return;
    e.preventDefault();
    jumpTo(parseInt(m[1], 10));
  }});
}}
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
