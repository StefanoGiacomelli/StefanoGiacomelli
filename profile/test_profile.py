import copy
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

import build
import cv
import refresh


class ProfileTests(unittest.TestCase):
    def test_cv_fields(self):
        rows = cv.skills(r'\cvSkillField{Live \& DSP}{Gen$\sim$, Max, Pure Data (Plug Data, Purr Data).}')
        self.assertEqual(rows, [('Live & DSP', ['Gen~', 'Max', 'Pure Data (Plug Data, Purr Data)'])])

    @patch.object(build, "warn")
    def test_new_skill(self, warn):
        generated = {}
        html = build.badge('A & B', {}, generated)
        warn.assert_called_once()
        self.assertIn('A &amp; B', html)
        self.assertEqual(len(generated), 1)
        ElementTree.fromstring(next(iter(generated.values())))

    def test_bibliography(self):
        tex = r'\addtocategory{pubjournals}{key}'
        bib = """@article{key,
          title = {{Nested {Title} & <text>}},
          author = {Giacomelli, Stefano and Doe, Jane},
          journal = {IEEE Example},
          year = {2026},
          doi = {10.1000/example}
        }"""
        entry = cv.bibliography(tex, bib)['key']
        self.assertIn('Nested Title &amp; &lt;text&gt;', build.citation(entry))
        self.assertIn('https://doi.org/10.1000/example', build.citation(entry))
        self.assertEqual(entry['a'], 'S. Giacomelli, J. Doe')
        with self.assertRaises(ValueError):
            cv.bibliography(tex, bib + '\n' + bib)
        with self.assertRaises(ValueError):
            cv.bibliography(tex, '')

    def test_resources(self):
        opts = {'resources': {}, 'packages': {'test': 'test'}}
        row = dict(slug='test', paper='key', label='Docs', url='https://example.org/docs')
        papers = {'key': {'url': 'https://example.org/paper'}}
        html = build.resources(row, opts, papers, {'test': '1.2.3'})
        self.assertLess(html.index('Paper'), html.index('Docs'))
        self.assertLess(html.index('Docs'), html.index('PyPI/v1.2.3'))
        self.assertNotIn('README', html)
        self.assertNotIn('Releases', html)
        with self.assertRaises(ValueError):
            build.link('example', 'javascript:example')

    def test_main_projects_only(self):
        row = dict(slug='demo', title='Demo', en='Description')
        config = {'resources': {}, 'packages': {}}
        cache = {'versions': {}}
        html = ''.join(build.projects([row], {}, config, cache))
        self.assertEqual(html.count('<table>'), 1)
        self.assertIn('### Main Projects', html)
        self.assertIn('demo">Demo</a></strong></td>', html)
        self.assertNotIn('Other Software', html)
        self.assertNotIn('☆', html)
        self.assertNotIn('fork', html)
        with self.assertRaises(ValueError):
            build.projects([row, dict(row, slug='DEMO')], {}, config, cache)

    def test_profile_links(self):
        person = build.load('identity')
        contact = ''.join(build.contact(person))
        publications = ''.join(build.publications({}, person))
        for key in ('scholar', 'orcid', 'academia', 'rg', 'ieee'):
            url = person['contacts'][key][1]
            self.assertIn(url, publications)
            self.assertNotIn(url, contact)
        self.assertIn('assets/stats.svg', contact)

    def test_offline(self):
        snapshot = build.load('snapshot')
        before = copy.deepcopy(snapshot)
        with patch.object(refresh, 'fetch', side_effect=OSError), patch('builtins.print'), patch.dict(refresh.os.environ, {'GH_TOKEN':''}):
            refresh.refresh(snapshot, build.load('projects'))
        self.assertEqual(before, snapshot)

    def test_legacy_widget(self):
        svg = '<svg><text>A+</text>'
        for name in ['Total Stars', 'Total Commits (2026)', 'Total PRs', 'Total Issues', 'Contributed to']:
            svg += f'<text>{name}:</text><text>54</text>'
        metrics = refresh.parse_card((svg+'</svg>').encode())
        self.assertEqual(metrics['rank'], 'A+')
        self.assertEqual(metrics['contribs'], '54')

    @patch.dict(refresh.os.environ, {'GH_TOKEN':'test'})
    @patch.object(refresh, 'fetch', side_effect=OSError)
    @patch.object(refresh, 'github_metrics')
    def test_card_fallback(self, api, fetch):
        cache = build.load('snapshot')
        api.return_value = dict(cache['stats']['values'])
        del api.return_value['rank']
        api.return_value['commits'] = '1' if api.return_value['commits'] != '1' else '2'
        with patch('builtins.print'):
            refresh.update_stats(cache)
        self.assertEqual(cache['stats']['values']['rank'], 'GH')

    def test_stats(self):
        xml = '<svg><title>Stats, Rank: A+</title><text>Total Commits (2026)</text>'
        xml += ''.join(f'<text data-testid="{k}">42</text>' for k in ('stars','commits','prs','issues','contribs'))
        parsed = refresh.parse_card((xml+'</svg>').encode())
        self.assertEqual(parsed['rank'], 'A+')
        self.assertEqual(parsed['year'], '2026')
        self.assertEqual(parsed['stars'], '42')
        with self.assertRaises(ValueError):
            refresh.parse_card(b'<svg><text>Error</text></svg>')


if __name__ == '__main__':
    unittest.main()
