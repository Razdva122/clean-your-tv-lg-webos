"""Public Pages data must stay separate from the local test feed."""
import json
import re
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from cytv import package
from homebrew import build, pages, two_package, versions
from homebrew.transition import catalogs


class HomebrewPages(unittest.TestCase):
    def test_hbc_080_short_description_is_one_escaped_paragraph(self):
        for app, text in pages.SUMMARIES.items():
            with self.subTest(app=app):
                description = pages.card_description(app)
                self.assertEqual(description, '<p>' + text + '</p>')
                self.assertLessEqual(len(description), 80)
        with patch.dict(pages.SUMMARIES, {pages.HOME: 'Home & <Helper>'}):
            self.assertEqual(pages.card_description(pages.HOME), '<p>Home &amp; &lt;Helper&gt;</p>')

    def test_gallery_matches_readme_and_preserves_existing_feeds(self):
        names = re.findall(r'<img src="docs/(launcher-[a-z-]+[.]jpg)"', (pages.ROOT / 'README.md').read_text())
        self.assertEqual(len(set(names)), 6)
        self.assertEqual(names[0], 'launcher-liquid-glass.jpg')
        for name in names:
            self.assertTrue((pages.ROOT / 'docs' / name).is_file())
        for group, rows in pages.ROUTES.items():
            for app, slug, _ in rows:
                old = {'shortDescription': pages.card_description(app)}
                self.assertEqual(catalogs.descriptions(app, slug, '1.39.0'), old)
                card = catalogs.descriptions(app, slug, '1.39.1')
                if group == 'components':
                    self.assertEqual(card, old)
                    continue
                self.assertLessEqual(len(card['shortDescription']), 80)
                self.assertTrue(card['fullDescriptionUrl'].endswith(f'/v1.39.1/homebrew/catalog/{slug}.html'))
                detail = (pages.CATALOG / (slug + '.html')).read_text()
                entry = (pages.CATALOG / (app + '.yml')).read_text()
                self.assertIn(catalogs.SETUP_SUMMARIES[slug], ' '.join(detail.split()))
                for content in [detail, entry]:
                    self.assertEqual(re.findall(r'/docs/(launcher-[a-z-]+[.]jpg)', content), names)

    def test_candidate_versions_are_checked_independently(self):
        selected = {pages.APP_ID: versions.ROOT_SETUP, pages.SETUP: versions.NO_ROOT_SETUP,
                    pages.HOME: versions.HOME, pages.HELPER: versions.HELPER}
        pages.check_versions(selected)
        for app in selected:
            with self.subTest(app=app), self.assertRaisesRegex(ValueError, 'version'):
                pages.check_versions({**selected, app: '0.0.0'})
        with self.assertRaisesRegex(ValueError, 'version'):
            pages.check_versions({app: v for app, v in selected.items() if app != pages.HELPER})

    def test_setup_must_describe_the_published_pair(self):
        def component(app, version):
            helper = app == pages.HELPER
            info = {'id': app, 'version': version, 'title': 'CYTV Helper' if helper else 'CYTV Home',
                    'type': 'native' if helper else 'web', 'icon': 'icon.png', 'cytvTwoPackage': True}
            prefix = 'usr/palm/applications/' + app + '/'
            arch = 'arm' if helper else 'all'
            raw = package.ipk(app, version, {prefix + 'appinfo.json': pages.encode(info),
                                            prefix + 'icon.png': b'icon'}, architecture=arch)
            title = '2. CYTV Helper' if helper else '1. CYTV Home'
            return two_package.entry(raw, app, version, arch, title, 'test')

        with tempfile.TemporaryDirectory() as work, patch('scripts.tv_web_build.compile_web', side_effect=lambda f: f):
            feeds = []
            for version in ('1.0.0', '1.0.1'):
                feed = Path(work) / version
                entries = [component(pages.HOME, '1.0.0'), component(pages.HELPER, version)]
                two_package.write_setup(feed, pages.BASE, entries, '1920x1080')
                setup, = json.loads((feed / 'apps.json').read_bytes())['packages']
                folder = feed / setup['manifestUrl'].split('/')[-2]
                meta = json.loads((folder / 'manifest.json').read_bytes())
                raw = next(folder.glob('*.ipk')).read_bytes()
                size = sum(map(len, package.data_files(raw).values()))
                self.assertEqual(meta['installedSize'], size)
                self.assertEqual([line for line in build.ipk_control_lines(raw)
                                  if line.startswith('Installed-Size:')], [f'Installed-Size: {size}'])
                pair = pages.read_pair(feed)
                self.assertEqual(pair[pages.HELPER][0]['version'], version)
                feeds.append(feed)
            old, new = feeds
            # Each package still has a valid hash, but Setup lists the previous Helper.
            shutil.copyfile(old / 'apps.json', new / 'apps.json')
            key = json.loads((old / 'apps.json').read_bytes())['packages'][0]['manifestUrl'].split('/')[-2]
            shutil.copytree(old / key, new / key)
            with self.assertRaisesRegex(ValueError, 'Setup component catalog mismatch'):
                pages.read_pair(new)

    def test_setup_route_and_public_instructions(self):
        readme = (pages.ROOT / 'README.md').read_text()
        guide = (pages.ROOT / 'homebrew/README.md').read_text()
        self.assertIn('](homebrew/README.md)', readme)
        self.assertIn('https://cytv.click/get/apps.json', readme)
        self.assertNotIn('https://cytv.click/ipk/apps.json', readme)
        self.assertEqual(list(pages.ROUTES), ['installers', 'components'])
        self.assertEqual([app for row in pages.ROUTES.values() for app, *_ in row],
                         [pages.APP_ID, pages.SETUP, pages.HOME, pages.HELPER])
        for route, row in pages.ROUTES.items():
            short = 'get' if route == 'installers' else 'ipk'
            self.assertIn(f'https://cytv.click/{short}/apps.json', guide)
            for app, slug, title in row:
                if route == 'installers':
                    entry = (pages.CATALOG / (app + '.yml')).read_text()
                    self.assertIn('title: ' + title + '\n', entry)
                    self.assertIn('shortDescription: ' + catalogs.SETUP_SUMMARIES[slug] + '\n', entry)
                    if app == pages.SETUP:
                        self.assertIn('https://cytv.click/get/no-root.json', entry)
        self.assertTrue(all(len(item) <= 80 for item in pages.SUMMARIES.values()))

    def test_staging_is_opt_in_atomic_and_limited_to_public_files(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            site = folder / 'site'
            pages.stage(site, folder)
            self.assertFalse(site.exists())
            files = {}
            for route, apps in pages.ROUTES.items():
                files[route + '/apps.json'] = pages.encode({'packages': [{'id': app} for app, _, _ in apps]})
                for app, slug, _ in apps:
                    files[f'{route}/{slug}.json'] = pages.encode({'id': app, 'ipkUrl': 'unchanged'})
                    files[f'{route}/{slug}.png'] = b'icon'
            source = folder / 'published'
            pages.write(source, files)
            (source / 'note.txt').write_text('must stay out of site')
            record = folder / 'pages-approval.json'
            approval = {'sha256': pages.hashes(files), 'human_review': 'test'}
            record.write_text(json.dumps(approval))
            with self.assertRaisesRegex(ValueError, 'hardware_acceptance'):
                pages.stage(site, folder)
            approval['hardware_acceptance'] = 'test'
            record.write_text(json.dumps(approval))
            path = source / 'components/home.json'
            path.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'Unreviewed'):
                pages.stage(site, folder)
            self.assertFalse(site.exists())
            path.write_bytes(files['components/home.json'])
            # A conflicting site route must not leave the other catalogs staged.
            (site / 'ipk').mkdir(parents=True)
            with self.assertRaisesRegex(ValueError, 'already exists'):
                pages.stage(site, folder)
            self.assertEqual(list(site.iterdir()), [site / 'ipk'])
            (site / 'ipk').rmdir()
            pages.stage(site, folder)
            actual = {p.relative_to(site).as_posix(): p.read_bytes()
                      for p in site.rglob('*') if p.is_file()}
            self.assertEqual(len(actual), 20)
            for route, short in [('installers', 'get'), ('components', 'ipk')]:
                cards = json.loads(actual[short + '/apps.json'])['packages']
                for card, (app, slug, _) in zip(cards, pages.ROUTES[route], strict=True):
                    url = f'https://cytv.click/{short}/{slug}'
                    self.assertEqual(card, {'id': app, 'iconUri': url + '.png', 'manifestUrl': url + '.json'})
                    self.assertEqual(json.loads(actual[f'{short}/{slug}.json']),
                                     {'id': app, 'ipkUrl': 'unchanged', 'iconUri': url + '.png'})
                    self.assertEqual(actual[f'{short}/{slug}.png'], b'icon')
                for name, raw in actual.items():
                    if name.startswith(short + '/'):
                        self.assertEqual(actual[name.replace(short + '/', 'homebrew/' + route + '/', 1)], raw)

    def test_rejects_local_feed_and_modified_download(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            (folder / 'components').mkdir()
            (folder / 'apps.json').write_bytes(pages.encode({'packages': [
                {'id': pages.SETUP, 'manifestUrl': 'http://127.0.0.1/local/manifest.json'}]}))
            (folder / 'components/apps.json').write_bytes(pages.encode({'packages': [
                {'id': pages.HOME}, {'id': pages.HELPER}]}))
            with self.assertRaisesRegex(ValueError, 'Wrong Pages base'):
                pages.read_pair(folder)
        with patch.object(pages, 'fetch', return_value=b'xxx'):
            with self.assertRaisesRegex(ValueError, 'mismatch'):
                pages.verify_download({'ipkUrl': pages.RELEASES + 'test', 'ipkSize': 3,
                                       'ipkHash': {'sha256': pages.digest(b'abc')}, 'id': pages.HOME})
