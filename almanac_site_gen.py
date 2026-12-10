#!/usr/bin/env python3
"""Расширенный сайт «Альманах указов» под GitHub Pages.

/opt/data/альманах-указов (md-картотека) -> /opt/data/almanac-site (статика).
Разделы: витрина (index), указы, каталог алгоритмов (У1-У10), библиотека
дайджестов, дневник читалки, страница псевдонима+лицензия.
Только stdlib. Идемпотентно. Пуш в GitHub — после заведения аккаунта.
"""
import html as H
import json
import os
import re
import shutil
import unicodedata

PROJ = '/opt/data/альманах-указов'
OUT = '/opt/data/almanac-site'
SITE_NAME = 'АЛЬМАНАХ УКАЗОВ'
TAGLINE = 'Указы, алгоритмы управления и библиотека «правление государством»'
# Псевдоним утверждён Димкой 10.12.2026. Ничего реального на витрине не светится.
PSEUDONYM = 'Дмитрий Донской'
LICENSE = '© {p}, 2026. Распространение с указанием источника: CC BY-NC-SA 4.0.'.format(p=PSEUDONYM)

CSS = """
:root{color-scheme:light dark;--bg:#fbf9f4;--ink:#20211f;--dim:#6a675f;--acc:#8c1f1f;--card:#fff;--bd:#e2ddd2;}
@media (prefers-color-scheme:dark){:root{--bg:#17181a;--ink:#e6e3da;--dim:#9a978e;--acc:#e07a5f;--card:#212225;--bd:#33353a;}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.65 Georgia,'Times New Roman',serif}
header{border-bottom:3px double var(--bd);padding:18px 20px 12px;background:var(--card)}
header a.brand{font-size:1.35rem;letter-spacing:.14em;text-decoration:none;color:var(--ink);font-weight:bold}
header .tag{color:var(--dim);font-size:.9rem;display:block}
nav.top{display:flex;flex-wrap:wrap;gap:2px 18px;padding:8px 20px;background:var(--card);border-bottom:1px solid var(--bd);font-size:.95rem}
nav.top a{color:var(--acc);text-decoration:none}
main{max-width:900px;margin:0 auto;padding:22px 20px 60px}
h1{font-size:1.6rem;line-height:1.3}h2{font-size:1.25rem;margin-top:1.6em;border-bottom:1px solid var(--bd);padding-bottom:.25em}
h3{font-size:1.05rem}a{color:var(--acc)}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px;margin:22px 0}
.card{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:16px}
.card h3{margin:.2em 0 .4em}.card p{margin:.3em 0;color:var(--dim);font-size:.92rem}
.counters{display:flex;flex-wrap:wrap;gap:10px;margin:16px 0}
.count{background:var(--card);border:1px solid var(--bd);border-radius:8px;padding:8px 14px;font-size:.9rem}
.count b{display:block;font-size:1.25rem;color:var(--acc)}
.uk{border-left:3px solid var(--acc);background:var(--card);border-radius:0 8px 8px 0;padding:10px 16px;margin:14px 0}
.toc{display:flex;flex-wrap:wrap;gap:6px 14px;margin:12px 0;font-size:.95rem}
.meta{color:var(--dim);font-size:.88rem}
blockquote{border-left:3px solid var(--bd);margin:1em 0;padding:.3em 1em;color:var(--dim)}
footer{border-top:1px solid var(--bd);padding:14px 20px;color:var(--dim);font-size:.85rem;text-align:center}
ul{padding-left:1.4em}li{margin:.15em 0}
pre{white-space:pre-wrap}
"""

NAV = [
    ('index.html', 'Витрина'),
    ('ukazy.html', 'Указы'),
    ('algoritmy.html', 'Алгоритмы'),
    ('biblioteka.html', 'Библиотека'),
    ('dnevnik.html', 'Дневник'),
    ('https://aidonskoy81-sys.github.io/patrioty/', 'Альманах героев'),
    ('o-nas.html', 'Псевдоним'),
]

def nav_join(base):
    out = []
    for href, n in NAV:
        h = href if href.startswith('http') else base + href
        out.append(f'<a href="{h}">{esc(n)}</a>')
    return ' · '.join(out)

def esc(s): return H.escape(s)

def inline(s):
    s = esc(s)
    s = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', s)
    s = re.sub(r'`([^`]+)`', r'<code>\1</code>', s)
    s = re.sub(r'\[\?\]', '<span title="спорное утверждение">[?]</span>', s)
    return s

def md2html(md):
    out = []
    in_ul = False
    for raw in md.split('\n'):
        line = raw.rstrip()
        s = line.strip()
        if not s:
            if in_ul:
                out.append('</ul>'); in_ul = False
            continue
        m = re.match(r'^(#{1,4})\s+(.*)$', s)
        if m:
            if in_ul: out.append('</ul>'); in_ul = False
            lvl = len(m.group(1)); txt = inline(m.group(2))
            aid = ''
            if lvl == 2:
                aid = ' id="' + anchor(m.group(2)) + '"'
            out.append(f'<h{lvl}{aid}>{txt}</h{lvl}>')
            continue
        if re.match(r'^[-*]\s+', s):
            if not in_ul: out.append('<ul>'); in_ul = True
            out.append('<li>' + inline(re.sub(r'^[-*]\s+', '', s)) + '</li>')
            continue
        if in_ul: out.append('</ul>'); in_ul = False
        if re.match(r'^\s*---+\s*$', s):
            out.append('<hr>'); continue
        if s.startswith('> '):
            out.append('<blockquote>' + inline(s[2:]) + '</blockquote>'); continue
        if re.match(r'^\d+[.)]\s+', s):
            out.append('<p class="alg">' + inline(s) + '</p>'); continue
        out.append('<p>' + inline(s) + '</p>')
    if in_ul: out.append('</ul>')
    return '\n'.join(out)

def anchor(title):
    t = title.lower()
    t = re.sub(r'[^\w\s\-а-яА-ЯёЁ]', '', t)
    return 's-' + re.sub(r'\s+', '-', t).strip('-')

def page(fname, title, body, count=0):
    nav = nav_join('')
    html_doc = f"""<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} — {esc(SITE_NAME)}</title>
<link rel="stylesheet" href="style.css">
<meta name="description" content="{esc(TAGLINE)}">
</head><body>
<header><a class="brand" href="index.html">{esc(SITE_NAME)}</a><span class="tag">{esc(TAGLINE)}</span></header>
<nav class="top">{nav}</nav>
<main>
{body}
</main>
<footer>{esc(LICENSE)}{'' if not count else ' · сборка №' + str(count)}</footer>
</body></html>
"""
    with open(os.path.join(OUT, fname), 'w', encoding='utf-8') as f:
        f.write(html_doc)

def read(path):
    try:
        with open(path, encoding='utf-8') as f:
            return f.read()
    except OSError:
        return ''

def main():
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(os.path.join(OUT, 'digests'), exist_ok=True)
    os.makedirs(os.path.join(OUT, 'dnevnik'), exist_ok=True)

    # --- счётчики
    ukazy_md = read(os.path.join(PROJ, '40-АЛЬМАНАХ-УКАЗОВ.md'))
    alg_md = read(os.path.join(PROJ, '50-АЛГОРИТМЫ-УПРАВЛЕНИЯ.md'))
    n_ukaz = len(re.findall(r'\*\*Указ №\d+', ukazy_md))
    n_alg = len(re.findall(r'^\s*\d+\.\s+\*\*', alg_md, re.M))
    digests = sorted(f for f in os.listdir(os.path.join(PROJ, 'digests')) if f.endswith('.md'))
    readings = sorted(f for f in os.listdir(os.path.join(PROJ, 'reading')) if f.endswith('.md'))
    books = 0
    try:
        man = json.load(open(os.path.join(PROJ, 'manifest.json')))
        if isinstance(man, list):
            recs = man
        elif 'books' in man:
            recs = list(man['books']) if isinstance(man['books'], list) else list(man['books'].values())
        else:
            recs = list(man.values())
        recs = [r for r in recs if isinstance(r, dict)]
        books = sum(1 for r in recs if r.get('digest'))
    except (OSError, json.JSONDecodeError):
        books = len(digests)

    # --- указы
    body = md2html(ukazy_md)
    page('ukazy.html', 'Указы', body)

    # --- алгоритмы с оглавлением по разделам
    sections = re.findall(r'^## (У\d+\.[^\n]*)$', alg_md, re.M)
    toc = ['<a href="#all">Все</a>'] + [
        f'<a href="#{anchor(t)}">{esc(t)}</a>' for t in sections]
    body = '<div class="toc">' + ' '.join(toc) + '</div>' + md2html(alg_md)
    page('algoritmy.html', 'Алгоритмы управления', body)

    # --- библиотека дайджестов
    rows = []
    for fn in digests:
        slug = fn[:-3]
        md = read(os.path.join(PROJ, 'digests', fn))
        title_m = re.search(r'^#\s*(.+)$', md, re.M)
        title = title_m.group(1) if title_m else slug
        intro = re.sub(r'^#.*?\n', '', md, count=1).strip().split('\n')
        snippet = ' '.join(intro[:3])[:220]
        nav = nav_join('../')
        html_doc = f"""<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title><link rel="stylesheet" href="../style.css"></head><body>
<header><a class="brand" href="../index.html">{esc(SITE_NAME)}</a></header>
<nav class="top">{nav} · <a href="../biblioteka.html">← Библиотека</a></nav>
<main>{md2html(md)}</main>
<footer>{esc(LICENSE)}</footer></body></html>
"""
        with open(os.path.join(OUT, 'digests', slug + '.html'), 'w', encoding='utf-8') as f:
            f.write(html_doc)
        rows.append(f'<li><a href="digests/{esc(slug)}.html">{esc(title)}</a> <span class="meta">{esc(snippet)}…</span></li>')
    body = (f'<h1>Библиотека «правление государством»</h1>'
            f'<p class="meta">Дайджестов: {len(digests)}. Каждый дайджест честно помечает жанр '
            f'и смещение источника: апологетика, мемуары, полемическая, академическая.</p><ul>'
            + '\n'.join(rows) + '</ul>')
    page('biblioteka.html', 'Библиотека', body)

    # --- дневник читалки
    rows = []
    for fn in readings:
        md = read(os.path.join(PROJ, 'reading', fn))
        title_m = re.search(r'^#\s*(.+)$', md, re.M)
        title = title_m.group(1) if title_m else fn[:-3]
        slug = fn[:-3]
        nav = ' · '.join(f'<a href="../{href}">{esc(n)}</a>' for href, n in NAV)
        html_doc = f"""<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title><link rel="stylesheet" href="../style.css"></head><body>
<header><a class="brand" href="../index.html">{esc(SITE_NAME)}</a></header>
<nav class="top">{nav} · <a href="../dnevnik.html">← Дневник</a></nav>
<main>{md2html(md)}</main>
<footer>{esc(LICENSE)}</footer></body></html>
"""
        with open(os.path.join(OUT, 'dnevnik', slug + '.html'), 'w', encoding='utf-8') as f:
            f.write(html_doc)
        rows.append(f'<li><a href="dnevnik/{esc(slug)}.html">{esc(title)}</a></li>')
    body = ('<h1>Дневник читалки</h1><p class="meta">Как делался альманах: заметки '
            'конвейера по книгам библиотеки.</p><ul>' + '\n'.join(rows) + '</ul>')
    page('dnevnik.html', 'Дневник', body)

    # --- витрина
    top_ukazy = re.findall(r'\*\*Указ №(\d+)\.\s*(.+?)\.\*\*', ukazy_md)[:5]
    uk_list = '\n'.join(f'<li><b>№{n}.</b> {inline(t)}</li>' for n, t in top_ukazy)
    body = f"""
<h1>Альманах указов депутатам</h1>
<blockquote>Каждая карта: задача → формулировка указа → механизм исполнения →
измеримый эффект → контр-риск. Все карты построены на первоисточниках
библиотеки «правление государством» — от сочинений Сталина до мемуаров и
академических исследований, с честной пометкой смещения источника.</blockquote>
<div class="counters">
<div class="count"><b>{n_ukaz}</b>указов</div>
<div class="count"><b>{n_alg}</b>алгоритмов управления</div>
<div class="count"><b>{books}</b>книг прочитано конвейером</div>
<div class="count"><b>{len(digests)}</b>дайджестов</div>
</div>
<div class="cards">
<div class="card"><h3><a href="ukazy.html">Указы</a></h3><p>Готовые формулировки указов №1—{n_ukaz} с механизмом и контр-рисками.</p></div>
<div class="card"><h3><a href="algoritmy.html">Каталог алгоритмов</a></h3><p>{n_alg} управленческих механик «если X → делать Y → потому что Z → риск» по разделам У1—У10.</p></div>
<div class="card"><h3><a href="biblioteka.html">Библиотека</a></h3><p>Дайджесты {books} книг с пометкой жанра и смещения источника.</p></div>
<div class="card"><h3><a href="dnevnik.html">Дневник</a></h3><p>Как это делалось: заметки машинной читалки.</p></div>
</div>
<h2>Указы, первые пять</h2>
<ul>{uk_list}</ul>
"""
    page('index.html', 'Витрина', body)

    # --- псевдоним
    body = f"""<h1>Кто я</h1>
<p>Альманах ведёт {esc(PSEUDONYM)}. Больше — ничего.</p>
<h2>Лицензия</h2>
<p>{esc(LICENSE)}</p>
<h2>Как это сделано</h2>
<p>Материал собирает постоянный конвейер: книги библиотеки читаются, из них
вынимаются факты с источниками, из фактов — алгоритмы, из алгоритмов — указы.
Обновление ежедневное; число указов и алгоритмов на витрине живое.</p>
<p class="meta">Контакты: через форму репозитория GitHub — по всем вопросам.</p>
"""
    page('o-nas.html', 'Псевдоним', body)

    with open(os.path.join(OUT, 'style.css'), 'w', encoding='utf-8') as f:
        f.write(CSS)
    with open(os.path.join(OUT, 'robots.txt'), 'w', encoding='utf-8') as f:
        f.write('User-agent: *\nAllow: /\n')
    with open(os.path.join(OUT, 'CNAME'), 'w', encoding='utf-8') as f:
        f.write('')  # заполняется, когда будет поддомен/домен
    lic = read(os.path.join(PROJ, '90-WISHLIST.md'))
    readme = (f"# {SITE_NAME}\n\n{TAGLINE}\n\nСборка: `python3 almanac_site_gen.py` "
              f"(источник — каталог проекта). Лицензия: {LICENSE}\n")
    with open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8') as f:
        f.write(readme)
    src_gen = os.path.abspath(__file__)
    dst_gen = os.path.join(OUT, 'almanac_site_gen.py')
    if src_gen != dst_gen:
        shutil.copy(src_gen, dst_gen)
    print(f"сайт собран: {n_ukaz} указов, {n_alg} алгоритмов, дайджестов {len(digests)}, записей дневника {len(readings)}")

if __name__ == '__main__':
    main()
