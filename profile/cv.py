"""Read the public CV's explicit skill and publication macros, never execute TeX."""
import re


def groups(src, n, start=0):
    out = []
    for _ in range(n):
        while start < len(src) and src[start].isspace():
            start += 1
        if start >= len(src) or src[start] != '{':
            raise ValueError('Missing braced CV field')
        begin = start + 1
        depth = 1
        while depth:
            start += 1
            if start >= len(src):
                raise ValueError('Unterminated CV field')
            if src[start-1] != '\\':
                depth += (src[start] == '{') - (src[start] == '}')
        out.append(src[begin:start])
        start += 1
    return out


def macros(src, command):
    for match in re.finditer(r'(?m)^\\' + command + r'\b', src):
        yield groups(src, 2, match.end())


def clean(value):
    for old, new in [(r'\textsuperscript{\textregistered}', ''), (r'$\sim$', '∼'),
                     (r'\\', ' · '), ('~', ' '), ('∼', '~'), (r'\ldots', '…'),
                     (r"\'e", "é"), (r"\'n", "ń"), ('--', '–'), ("'", "’")]:
        value = value.replace(old, new)
    value = re.sub(r'\\([&#_%])', r'\1', value)
    value = re.sub(r'\\(?:emph|textit|textbf|texttt)\b', '', value)
    return ' '.join(value.replace('{', '').replace('}', '').split())


def skills(tex):
    rows = []
    for name, items in macros(tex, 'cvSkillField'):
        values = [clean(x) for x in re.split(r', (?![^()]*\))', items.rstrip('.'))]
        if not all(values):
            raise ValueError('Empty skill')
        rows.append((clean(name), values))
    if not rows or len(set(k for k, v in rows)) != len(rows):
        raise ValueError('Missing or duplicate skills table')
    return rows


def authors(value):
    names = []
    for name in value.split(' and '):
        if ', ' in name:
            surname, first = name.split(', ', 1)
            name = ' '.join(t[0] + '.' for t in first.split()) + ' ' + surname
        names.append(name)
    return ', '.join(names)


def bibliography(tex, bib):
    categories = {}
    for category, ids in macros(tex, 'addtocategory'):
        for key in ids.replace('%', '').split(','):
            key = key.strip()
            if key:
                if key in categories:
                    raise ValueError('Duplicated CV citation key')
                categories[key] = category[3:]
    papers = {}
    dois = set()
    for match in re.finditer(r'(?m)^@\w+\{([^,]+),', bib):
        key = match[1]
        entry = groups(bib, 1, match.start()+match[0].index('{'))[0]
        fields = {m[1]: clean(groups(entry, 1, m.end())[0])
                  for m in re.finditer(r'(?m)^\s*(\w+)\s*=\s*(?=\{)', entry)}
        category = categories[key]
        if category == 'other':
            if fields.get('publisher') == 'Zenodo':
                category = 'data'
            elif fields.get('publisher') == 'arXiv' or 'at2seld' in key:
                category = 'preprints'
            else:
                category = 'posters'
        doi = fields.get('doi', '')
        if key in papers or (doi and doi.lower() in dois):
            raise ValueError('Duplicate publication key or DOI')
        if doi:
            dois.add(doi.lower())
        venue = next((fields[k] for k in ('journal', 'booktitle', 'note', 'publisher')
                      if k in fields), 'arXiv')
        papers[key] = dict(id=key, k=category, y=fields['year'], t=fields['title'],
                           a=authors(fields['author']), p=venue, d=doi,
                           url='https://doi.org/'+doi if doi else fields.get('url', ''))
    if not papers or papers.keys() != categories.keys():
        raise ValueError('CV categories and BibTeX entries do not match')
    return papers
