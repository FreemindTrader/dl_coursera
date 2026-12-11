import io
import os
import tempfile
import unittest
from unittest import mock

import requests

from dl_coursera.Downloader import DownloaderBuiltin
from dl_coursera.markup import CML, normalize_asset_names, sanitize_asset_name


class _FakeResponse:
    def __init__(self, data=b'PAYLOAD', error=None):
        self._data = data
        self._error = error
        self.raw = io.BytesIO(data)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def raise_for_status(self):
        if self._error:
            raise self._error


class _FailingStream(io.BytesIO):
    def __init__(self, data):
        super().__init__(data)
        self._calls = 0

    def read(self, size=-1):
        self._calls += 1
        if self._calls > 1:
            raise OSError('connection lost')
        return super().read(size)


class _FailingResponse(_FakeResponse):
    def __init__(self, data):
        super().__init__(data)
        self.raw = _FailingStream(data)


class SanitizeAssetNameTests(unittest.TestCase):
    def test_replaces_windows_and_smb_hostile_characters(self):
        self.assertEqual(
            sanitize_asset_name('a/b:c*d?e"f<g>h|i\\j.png'),
            'a_b_c_d_e_f_g_h_i_j.png',
        )

    def test_strips_trailing_dots_and_spaces(self):
        self.assertEqual(sanitize_asset_name('  figure.png. '), 'figure.png')

    def test_empty_name_falls_back_to_asset(self):
        self.assertEqual(sanitize_asset_name(''), 'asset')
        self.assertEqual(sanitize_asset_name(None), 'asset')

    def test_reserved_device_names_are_prefixed(self):
        self.assertEqual(sanitize_asset_name('con'), '_con')
        self.assertEqual(sanitize_asset_name('LPT1.txt'), '_LPT1.txt')
        self.assertEqual(sanitize_asset_name('console.txt'), 'console.txt')


class NormalizeAssetNamesTests(unittest.TestCase):
    def test_sanitizes_and_uses_url_extension(self):
        assets = [
            {
                'name': 'diagram',
                'url': 'https://cdn.example.test/path/diagram.PNG?token=1',
            }
        ]
        normalize_asset_names(assets)
        self.assertEqual(assets[0]['name'], 'diagram.PNG')

    def test_duplicate_names_get_stable_case_insensitive_suffixes(self):
        assets = [
            {'name': 'image.png', 'url': 'https://example.test/1.png'},
            {'name': 'image.png', 'url': 'https://example.test/2.png'},
            {'name': 'IMAGE.png', 'url': 'https://example.test/3.png'},
        ]
        normalize_asset_names(assets)
        self.assertEqual(
            [asset['name'] for asset in assets],
            ['image.png', 'image (2).png', 'IMAGE (3).png'],
        )

    def test_shared_used_set_prevents_collisions_across_cml_items(self):
        used = set()
        first = [{'name': 'image.png', 'url': 'https://example.test/1.png'}]
        second = [{'name': 'image.png', 'url': 'https://example.test/2.png'}]
        normalize_asset_names(first, used)
        normalize_asset_names(second, used)
        self.assertEqual(first[0]['name'], 'image.png')
        self.assertEqual(second[0]['name'], 'image (2).png')


class CmlImageTests(unittest.TestCase):
    def _render(self, definition, assets):
        cml = CML(definition)
        collected, _, refs = cml.get_resources()
        self.assertEqual(refs, [])
        return cml.to_html(assets=assets + collected)

    def test_image_keeps_alt_dimensions_and_quoted_src(self):
        html = self._render(
            '<co-content><img assetId="a1" alt="Sales chart" '
            'width="640" height="480" title="Chart 1"/></co-content>',
            [{'id': 'a1', 'name': 'my chart.png', 'url': 'https://x/y.png'}],
        )
        self.assertIn('src="my%20chart.png"', html)
        self.assertIn('alt="Sales chart"', html)
        self.assertIn('width="640"', html)
        self.assertIn('height="480"', html)
        self.assertIn('title="Chart 1"', html)

    def test_image_without_alt_uses_asset_name(self):
        html = self._render(
            '<co-content><img assetId="a1"/></co-content>',
            [{'id': 'a1', 'name': 'figure.png', 'url': 'https://x/figure.png'}],
        )
        self.assertIn('src="figure.png"', html)
        self.assertIn('alt="figure.png"', html)


class AtomicDownloadTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = os.path.join(self.tmp.name, 'nested', 'asset.bin')
        self.downloader = object.__new__(DownloaderBuiltin)

    def test_successful_download_writes_only_the_final_file(self):
        with mock.patch(
            'dl_coursera.Downloader.requests.get', return_value=_FakeResponse()
        ):
            self.downloader._dl(url='https://example.test/a', filename=self.path)
        with open(self.path, 'rb') as ifs:
            self.assertEqual(ifs.read(), b'PAYLOAD')
        self.assertFalse(os.path.exists(self.path + '.part'))

    def test_http_error_leaves_no_partial_file(self):
        error = requests.HTTPError('404')
        with mock.patch(
            'dl_coursera.Downloader.requests.get',
            return_value=_FakeResponse(error=error),
        ):
            with self.assertRaises(requests.HTTPError):
                self.downloader._dl(url='https://example.test/a', filename=self.path)
        self.assertFalse(os.path.exists(self.path))
        self.assertFalse(os.path.exists(self.path + '.part'))

    def test_interrupted_stream_leaves_no_partial_file(self):
        with mock.patch(
            'dl_coursera.Downloader.requests.get',
            return_value=_FailingResponse(b'x' * 1024 * 1024),
        ):
            with self.assertRaises(OSError):
                self.downloader._dl(url='https://example.test/a', filename=self.path)
        self.assertFalse(os.path.exists(self.path))
        self.assertFalse(os.path.exists(self.path + '.part'))


if __name__ == '__main__':
    unittest.main()
