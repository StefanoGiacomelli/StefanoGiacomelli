"""Refresh optional external metadata while retaining the last successful values."""
import json
import re
import os
import subprocess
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
    if b'<!DOCTYPE' in data.upper() or b'<!ENTITY' in data.upper():
        raise ValueError('Unexpected SVG declaration')
    root = ET.fromstring(data)
    labels = {n.get('data-testid'): (n.text or '').strip() for n in root.iter()
              if n.get('data-testid')}
    # Older deployments label text nodes visually, without test IDs or an SVG title.
    words = [''.join(n.itertext()).strip() for n in root.iter() if n.tag.split('}')[-1] == 'text']
    names = ('stars', 'commits', 'prs', 'issues', 'contribs')
    for label, value in zip(words, words[1:]):
        name = re.sub(r'\s*\(\d{4}\)', '', label.lower()).strip(': ').replace('total ', '')
        key = 'contribs' if name == 'contributed to' else name
        if key in names and not labels.get(key):
            labels[key] = value
    metrics = {}
    for key in names:
        value = labels.get(key, '').replace(',', '')
        if not re.fullmatch(r'[0-9]+(?:\.[0-9]+)?[kKmM]?', value):
            raise ValueError('Missing GitHub statistics')
        metrics[key] = value
    text = ' '.join(root.itertext())
    rank = re.search(r'Rank:\s*([SABC][+-]?)(?![A-Za-z0-9+-])', text)
    grade = rank[1] if rank else next((w for w in words if re.fullmatch(r'[SABC][+-]?', w)), None)
    if not grade:
        raise ValueError('Missing GitHub rank')
    metrics['rank'] = grade
    year = re.search(r'Commits\s*\((20\d\d)\)', text)
    metrics['year'] = year[1] if year else str(datetime.now(timezone.utc).year)
    return metrics


def github_metrics():
    """Fallback for a widget outage. The CLI uses the workflow's repository token."""
    year = str(datetime.now(timezone.utc).year)
    query = """
    query($start: DateTime!) {
      user(login: "StefanoGiacomelli") {
        contributionsCollection(from: $start) { totalCommitContributions }
        repositoriesContributedTo(first: 1, contributionTypes: [COMMIT, ISSUE, PULL_REQUEST, REPOSITORY]) { totalCount }
        pullRequests(first: 1) { totalCount }
        issues(first: 1) { totalCount }
        repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC,
                     orderBy: {direction: DESC, field: STARGAZERS}) {
          nodes { stargazerCount }
          pageInfo { hasNextPage }
        }
      }
    }
    """
    result = subprocess.run(
        ['gh','api','graphql','--hostname','github.com','-f','query='+query,
         '-f','start='+year+'-01-01T00:00:00Z'],
        capture_output=True, check=True, timeout=30)
    user = json.loads(result.stdout)['data']['user']
    repos = user['repositories']
    if repos['pageInfo']['hasNextPage']:
        raise ValueError('Incomplete star count')
    values = dict(stars=sum(r['stargazerCount'] for r in repos['nodes']),
                  commits=user['contributionsCollection']['totalCommitContributions'],
                  prs=user['pullRequests']['totalCount'], issues=user['issues']['totalCount'],
                  contribs=user['repositoriesContributedTo']['totalCount'])
    if not all(type(v) is int and v >= 0 for v in values.values()):
        raise ValueError('Invalid GitHub metrics')
    return {k:str(v) for k,v in values.items()} | {'year':year}


def update_stats(snapshot):
    try:
        values = parse_card(fetch(STATS_URL))
        print('Read GitHub Stats from the public widget.')
    except (OSError, ValueError, KeyError, TypeError, ET.ParseError) as error:
        print('Widget unavailable ('+type(error).__name__+'). Checking public GitHub metrics.')
        if not os.environ.get('GH_TOKEN'):
            return
        try:
            values = github_metrics()
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as err:
            print('::warning::Keeping the last verified GitHub Stats card ('+type(err).__name__+').')
            return
        previous = snapshot['stats']['values']
        if all(previous.get(k)==v for k,v in values.items()):
            print('GitHub API confirmed the saved values.')
            return
        # The grade belongs to the widget provider. Do not invent a grade for new values.
        values['rank'] = 'GH'
        print('Updated counts directly from GitHub.')
    if values != snapshot['stats']['values']:
        snapshot['stats'] = {'values':values, 'date':datetime.now(timezone.utc).date().isoformat()}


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
    update_stats(snapshot)
