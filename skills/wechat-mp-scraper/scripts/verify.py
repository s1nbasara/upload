"""归档完整性校验：图片重复、缩略图混入、MD 引用缺失、章节数一致性。

CLI:
    python verify.py --arch-dir archive
"""
import argparse
import collections
import hashlib
import json
import os
import re
import sys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--arch-dir', default='wechat_archive')
    ap.add_argument('--min-kb', type=int, default=25)
    args = ap.parse_args()

    root = args.arch_dir
    img_dir = os.path.join(root, 'images')
    if not os.path.isdir(img_dir):
        print(f'缺少图片目录: {img_dir}')
        return 1

    files = sorted(os.listdir(img_dir))
    hashes = collections.defaultdict(list)
    small = []
    for f in files:
        p = os.path.join(img_dir, f)
        hashes[hashlib.md5(open(p, 'rb').read()).hexdigest()].append(f)
        if os.path.getsize(p) < args.min_kb * 1024:
            small.append(f)

    dups = {k: v for k, v in hashes.items() if len(v) > 1}

    md_path = os.path.join(root, 'README.md')
    md_refs, md_missing, sections = [], [], 0
    if os.path.exists(md_path):
        md = open(md_path, encoding='utf-8').read()
        md_refs = re.findall(r'!\[[^\]]*\]\(([^)]+)\)', md)
        md_missing = [r for r in md_refs if not os.path.exists(os.path.join(root, r))]
        sections = md.count('\n## ')

    data_entries, data_imgs = 0, 0
    data_path = os.path.join(root, 'data.json')
    if os.path.exists(data_path):
        data = json.load(open(data_path, encoding='utf-8'))
        data_entries = len(data)
        data_imgs = sum(len(d['images']) for d in data)

    print(f'图片文件      : {len(files)}  (唯一 {len(hashes)})')
    print(f'重复组        : {len(dups)}')
    for k, v in list(dups.items())[:5]:
        print(f'  {v}')
    print(f'小于 {args.min_kb}KB  : {len(small)} {small[:5]}')
    print(f'data.json     : {data_entries} 条 / {data_imgs} 张')
    print(f'MD 章节       : {sections}')
    print(f'MD 图片引用   : {len(md_refs)}  缺失 {len(md_missing)} {md_missing[:5]}')

    ok = True
    if dups:
        print('重复图片：可保留，如需去重请手动清理')
    if small:
        print('存在极小文件，可能是图标或下载失败，建议核查')
        ok = False
    if md_missing:
        print('MD 存在失效引用，必须修复')
        ok = False
    if sections and data_entries and sections != data_entries:
        print('章节数与数据条数不一致，请检查是否中途中断')
        ok = False

    print('结论：' + ('通过' if ok else '存在问题'))
    return 0 if ok else 2


if __name__ == '__main__':
    sys.exit(main())
