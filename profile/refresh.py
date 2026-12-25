"""Refresh optional external metadata while retaining the last successful values."""
import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from urllib.request import Request, urlopen

STATS_URL = ('https://github-readme-stats-anuraghazra1.vercel.app/api?username=StefanoGiacomelli'
             '&show_icons=true&theme=github_dark&hide_border=true&bg_color=0D1117'
             '&text_color=E6EDF3&title_color=58A6FF&icon_color=79C0FF&ring_color=58A6FF')


def fetch(url):
    request = Request(url, headers={'User-Agent':'StefanoGiacomelli-profile'})
    with urlopen(request, timeout=15) as result:
        body = result.read(4_000_001)
    if len(body) > 4_000_000:
        raise ValueError('Response too large')
    return body


def parse_card(data):
    # Extract numbers only. No external SVG, markup, or scripts enter the repository.
    if b'<!' in data.upper().replace(b'<!--', b''):
        raise ValueError('Unexpected SVG declaration')
    root = ET.fromstring(data)
    labels = {n.get('data-testid'): (n.text or '').strip() for n in root.iter()
              if n.get('data-testid')}
    metrics = {}
    for key in ('stars','commits','prs','issues','contribs'):
        value = labels.get(key, '').replace(',', '')
        if not re.fullmatch(r'[0-9]+(?:\.[0-9]+)?[kKmM]?', value):
            raise ValueError('Missing GitHub statistics')
        metrics[key] = value
    text = ' '.join(root.itertext())
    rank = re.search(r'Rank:\s*([SABC][+-]?)(?![A-Za-z0-9+-])', text)
    if not rank:
        raise ValueError('Missing GitHub rank')
    metrics['rank'] = rank[1]
    year = re.search(r'Commits\s*\((20\d\d)\)', text)
    metrics['year'] = year[1] if year else str(datetime.now(timezone.utc).year)
    return metrics


def refresh(snapshot, config, projects):
    try:
        rows = json.loads(fetch('https://api.github.com/users/StefanoGiacomelli/repos?per_page=100&type=owner'))
        counts = {r['name']: [r['stargazers_count'], r['forks_count']] for r in rows
                  if not r['private'] and r['owner']['login'].lower() == 'stefanogiacomelli'}
        if not counts or not all(type(v) is int and v >= 0 for pair in counts.values() for v in pair):
            raise ValueError('Invalid repository counts')
        for project in projects + config['extra']:
            slug = project['slug']
            if slug in counts:
                snapshot['counts'][slug] = counts[slug]
    except (OSError, ValueError, KeyError, TypeError):
        print('::warning::Keeping saved GitHub star and fork counts.')
    for slug, package in config['packages'].items():
        try:
            data = json.loads(fetch('https://pypi.org/pypi/'+package+'/json'))
            version = data['info']['version']
            if not re.fullmatch(r'\d+\.\d+\.\d+', version) or not any(
                    not item['yanked'] for item in data['urls']):
                raise ValueError('No published stable package')
            snapshot['versions'][slug] = version
        except (OSError, ValueError, KeyError, TypeError):
            print('::warning::Keeping saved version for '+slug)
    try:
        values = parse_card(fetch(STATS_URL))
        if values != snapshot['stats']['values']:
            snapshot['stats'] = {'values':values, 'date':datetime.now(timezone.utc).date().isoformat()}
    except (OSError, ValueError, KeyError, TypeError, ET.ParseError):
        print('::warning::Keeping the last verified GitHub Stats card.')
