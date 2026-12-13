from __future__ import annotations

import os
import tempfile
import unittest
from unittest import mock

from dl_coursera.Downloader import DownloaderBuiltin
from dl_coursera.lib.TaskScheduler import TaskScheduler


class FakeResponse:
    def __init__(self, data: bytes):
        self.raw = self

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def raise_for_status(self):
        pass

    def decode_content(self):
        pass

    def read(self, size=-1):
        return b''


class DownloaderBuiltinTests(unittest.TestCase):
    def test_existing_nonempty_file_is_skipped(self):
        with tempfile.TemporaryDirectory() as td:
            target = os.path.join(td, 'asset.png')
            with open(target, 'wb') as f:
                f.write(b'already downloaded')
            downloader = DownloaderBuiltin(dl_tasks=[], ts=TaskScheduler())
            with mock.patch('dl_coursera.Downloader.requests.get') as get:
                downloader._dl(url='https://example.test/asset.png', filename=target)
            get.assert_not_called()

    def test_long_path_prefix_is_applied_on_windows(self):
        downloader = DownloaderBuiltin(dl_tasks=[], ts=TaskScheduler())
        with mock.patch('dl_coursera.Downloader.os.name', 'nt'):
            self.assertTrue(downloader._long_path(r'C:\Coursera\deep\file.png').startswith('\\\\?\\'))


if __name__ == '__main__':
    unittest.main()
