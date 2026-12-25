"""Generate the GitHub profile from a local checkout of the public portfolio."""
import argparse
import hashlib
import json
import re
from html import escape as esc
from pathlib import Path
from urllib.parse import urlparse

from cv import bibliography, skills
from refresh import STATS_URL, refresh

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OWNER = 'StefanoGiacomelli'
GITHUB = f'https://github.com/{OWNER}/'
CATEGORIES = {'journals': 'Journals', 'conferences': 'Conference Proceedings',
              'preprints': 'Preprints &amp; Technical Reports', 'data': 'Datasets',
              'posters': 'Posters', 'demos': 'Demo'}
SEP = ' &nbsp;·&nbsp; '


def load(name):
    return json.loads((HERE / (name+'.json')).read_text(encoding='utf-8'))


def warn(text):
    print('::warning::'+text.replace('\n', ' ').replace('\r', ' '))


def link(label, url):
    if (urlparse(url).scheme != 'https' or not urlparse(url).hostname
            or any(c.isspace() for c in url)):
        raise ValueError('Invalid public link')
    return f'<a href="{esc(url)}">{label}</a>'


def picture(path, dark, alt, size=''):
    image = f'<img src="{path}" alt="{esc(alt)}"{size}>'
    if not (ROOT/path).is_file():
        raise FileNotFoundError(path)
    if dark and (ROOT/dark).is_file():
        return ('<picture><source media="(prefers-color-scheme: dark)" '
                f'srcset="{dark}">{image}</picture>')
    return image


icons = load('icons')


def icon(name):
    w, h = icons[name]
    return picture(f'assets/icons/{name}.png', f'assets/icons/{name}-dark.png', '',
                   f' width="{w}" height="{h}"')+'&nbsp;'


def centered(lines):
    return '<p align="center">\n  '+'<br>\n  '.join(lines)+'\n</p>'


def title(key, name):
    return f'<a name="{key}"></a>\n\n## {name}'


def profiles(person, names):
    def item(key):
        text, href = person['contacts'][key]
        return link(icon('ieee-mark' if key == 'ieee' else key)+esc(text), href)
    return SEP.join(item(key) for key in names.split())


def intro(person):
    banner = picture('assets/banners/day.png', 'assets/banners/night.png',
                     'Stefano Giacomelli — Researcher / Developer / Electroacoustic Music',
                     ' width="100%"')
    first, second = map(esc, person['roles'])
    roles = icon('ispc')+'<strong>'+first+'</strong>'+SEP+icon('disim')+second
    interests = [SEP.join(map(esc, row)) for row in person['interests']]
    jump = SEP.join(f'<a href="#{key}">{label}</a>' for key, label in
                    [('skills','Skills'), ('software','Software'), ('publications','Publications'),
                     ('contact','Contact'), ('analytics','Analytics')])
    return [banner, centered([roles]), *person['biography'], '---',
            centered(['<strong>Areas of Interest</strong>', *interests]), '---', centered([jump])]


def badge(skill, catalog, generated):
    if skill in catalog:
        key, width, _ = catalog[skill]
        return picture('assets/badges/'+key+'.png', None, skill,
                       f' width="{width}" height="24"')
    # Unmapped skills stay visible and get a neutral badge until a logo is supplied.
    warn('Review the new badge for '+skill)
    width = min(320, max(66, 34+len(skill)*8))
    key = hashlib.sha256(skill.encode()).hexdigest()[:16]
    path = f'assets/generated/{key}.svg'
    generated[path] = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="24" role="img">'
        f'<title>{esc(skill)}</title><rect width="100%" height="24" rx="4" fill="#30363d"/>'
        '<path d="M5 12h3l2-6 3 12 2-6h4" fill="none" stroke="#ffba7d" stroke-width="1.5"/>'
        f'<text x="24" y="16" fill="white" font-family="sans-serif" font-size="12" '
        f'textLength="{width-32}" lengthAdjust="spacingAndGlyphs">{esc(skill)}</text></svg>\n')
    return f'<img src="{path}" alt="{esc(skill)}" height="24">'


def tools(rows, generated):
    settings = load('skills')
    table, languages = [], []
    for key, items in rows:
        if key == 'Languages':
            languages = [esc(x.replace('working proficiency – ', '')) for x in items]
            continue
        name = settings['categories'].get(key, key)
        badges = ' '.join(badge(t, settings['badges'], generated) for t in items)
        table.append(f'<tr><td><strong>{esc(name)}</strong></td><td>{badges}</td></tr>')
    if not table:
        raise ValueError('No technical skills')
    answer = [title('skills','Languages & Tools'),
              '<table>\n<thead><tr><th>Category</th><th>Technologies</th></tr></thead>\n<tbody>\n'
              + '\n'.join(table)+'\n</tbody>\n</table>']
    if languages:
        answer.append('<strong>Languages</strong> &nbsp; '+SEP.join(languages))
    return answer


def resources(row, other, config, papers, versions):
    slug = row['slug']
    urls = dict(config['resources'].get(slug, {}))
    if row.get('paper'):
        urls['Paper'] = row['paper']
    if row.get('label') in ('Docs','Dataset') and row.get('url'):
        urls[row['label']] = row['url']
    out = []
    for key in ['Paper','Docs','Dataset']:
        url = urls.get(key)
        if not url:
            continue
        if not url.startswith('https://'):
            url = papers.get(url, {}).get('url')
        if url:
            out.append(link(key, url))
        else:
            warn('Check '+key+' for '+slug)
    package = config['packages'].get(slug)
    if package:
        version = versions.get(slug)
        text = 'PyPI/v'+version if version else 'PyPI'
        out.append(link(esc(text), 'https://pypi.org/project/'+package+'/'))
    if other:
        out.append(link('README', GITHUB+slug+'#readme'))
    return '<br>'.join(out) or '—'


def projects(main, papers, config, cache):
    sections = [title('software','Open Source Tools & Frameworks')]
    if not main:
        raise ValueError('No portfolio repositories')
    names = {p['slug'].lower() for p in main}
    extra = [p for p in config['extra'] if p['slug'].lower() not in names]
    seen = set()
    for other, heading, rows in [(False,'Main Projects',main),(True,'Other Software & Projects',extra)]:
        if not rows:
            continue
        table = []
        for row in rows:
            slug = row['slug']
            if not re.fullmatch(r'[\w.-]+', slug, re.ASCII) or slug.lower() in seen:
                raise ValueError('Invalid or duplicate repository')
            seen.add(slug.lower())
            name = link(esc(row['title']), GITHUB+slug)
            stats = ''
            if slug in cache['counts']:
                stars, forks = cache['counts'][slug]
                stats = f'<br>☆ {int(stars)} · {int(forks)} fork'+('' if forks == 1 else 's')
            links = resources(row, other, config, papers, cache['versions'])
            table.append(f"<tr><td><strong>{name}</strong>{stats}</td><td>{esc(row['en'])}</td><td>{links}</td></tr>")
        sections += ['### '+heading,
                     '<table>\n<thead><tr><th>Repository</th><th>About</th><th>Resources</th></tr></thead>\n'
                     '<tbody>\n'+'\n'.join(table)+'\n</tbody>\n</table>']
    return sections


def citation(item):
    mark = ''
    for token, name in [('ieee','ieee'),('eurasip','eurasip'),('arxiv','arxiv'),
                        ('eusipco','eusipco'),('aimi','aimi'),('researchcatalogue','sar'),
                        ('zenodo','zenodo')]:
        if token in (item['p']+' '+item['url']).lower():
            mark = icon(name)
            break
    if not mark:
        warn('No venue logo for '+item['id'])
    authors = esc(item['a']).replace('S. Giacomelli', '<b>S. Giacomelli</b>')
    venue = '<i>'+esc(item['p'])+'</i>'
    if item['y'] not in item['p']:
        venue += ', '+esc(item['y'])
    if item['url']:
        label = 'DOI '+esc(item['d']) if item['d'] else 'Program'
        venue += ' · '+link(label, item['url'])
    return f"<li><strong>{esc(item['t'])}</strong><br>{authors}<br>{mark}{venue}</li>"


def publications(papers, person):
    out = [title('publications','Publications'),
           centered([profiles(person, 'scholar orcid academia rg ieee')])]
    if any(p['k'] not in CATEGORIES for p in papers.values()):
        raise ValueError('Unrecognized bibliography category')
    for key, name in CATEGORIES.items():
        items = [p for p in papers.values() if p['k'] == key]
        if items:
            items.sort(key=lambda p: p['y'], reverse=True)
            out += ['### '+name, '<ol>\n'+'\n'.join(map(citation, items))+'\n</ol>']
    return out


def contact(person):
    addresses = [icon(key)+f'<a href="mailto:{esc(mail)}">{esc(mail)}</a>'
                 for key, mail in person['mail'].items()]
    return [title('contact','Get in Touch'),
            centered([profiles(person, 'portfolio pdf linkedin'),
                      profiles(person, 'scholar orcid academia rg ieee')]),
            centered(addresses), title('analytics','GitHub Stats'),
            centered([link('<img src="assets/stats.svg" width="495" alt="Stefano Giacomelli’s GitHub Stats">',
                           STATS_URL.split('&text_color=')[0])])]


def render(source, cache):
    data = source / 'data'
    tex = (data/'main.tex').read_text(encoding='utf-8')
    papers = bibliography(tex, (data/'publications.bib').read_text(encoding='utf-8'))
    main = json.loads((source/'site/content/repositories.json').read_text(encoding='utf-8'))
    person, config = load('identity'), load('projects')
    generated = {}
    sections = ['<!-- Generated by profile/build.py. See profile/README.md for editing instructions. -->',
                *intro(person), *tools(skills(tex), generated), *projects(main, papers, config, cache),
                *publications(papers, person), *contact(person)]
    text = '\n\n'.join(sections)+'\n'
    if text.count('<li>') != len(papers) or len(text.encode()) > 480000:
        raise ValueError('Incomplete or oversized README')
    return text, generated


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('portfolio', type=Path)
    parser.add_argument('--refresh', action='store_true')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    cache = load('snapshot')
    if args.refresh:
        projects = json.loads((args.portfolio/'site/content/repositories.json').read_text())
        refresh(cache, load('projects'), projects)
    content, generated = render(args.portfolio, cache)
    metrics = {k:esc(v) for k,v in cache['stats']['values'].items()}
    card = (HERE/'card.svg').read_text().format(date=esc(cache['stats']['date']), **metrics)
    files = {'README.md':content, 'assets/stats.svg':card, **generated,
             'profile/snapshot.json':json.dumps(cache, ensure_ascii=False, indent=2)+'\n'}
    for name, value in files.items():
        path = ROOT/name
        if args.check:
            if not path.exists() or path.read_text(encoding='utf-8') != value:
                raise SystemExit('Out of date: '+name)
        else:
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_text(value, encoding='utf-8')
    for path in (ROOT/'assets/generated').glob('*.svg'):
        if path.relative_to(ROOT).as_posix() not in generated:
            if args.check:
                raise SystemExit('Stale badge')
            path.unlink()
    print('Verified', content.count('<li>'), 'bibliographic entries and', content.count('assets/badges/'), 'custom badges')


if __name__ == '__main__':
    main()
