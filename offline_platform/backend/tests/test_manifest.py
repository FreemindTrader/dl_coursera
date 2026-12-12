from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from app.services.manifest import (
    CourseManifest,
    ManifestCourse,
    ManifestResource,
    read_manifest,
    write_manifest,
)

_TMP = Path(tempfile.mkdtemp(prefix='manifest-test-'))


class ManifestValidationTests(unittest.TestCase):
    def test_relative_path_accepted(self):
        resource = ManifestResource(kind='video', path='01@module/01@lesson/01@.mp4')
        self.assertEqual(resource.path, '01@module/01@lesson/01@.mp4')

    def test_parent_traversal_rejected(self):
        with self.assertRaises(ValueError):
            ManifestResource(kind='video', path='../outside.mp4')

    def test_nested_traversal_rejected(self):
        with self.assertRaises(ValueError):
            ManifestResource(kind='video', path='01@module/../outside.mp4')

    def test_absolute_path_rejected(self):
        with self.assertRaises(ValueError):
            ManifestResource(kind='video', path='C:/Windows/system.ini')

    def test_unsupported_schema_version_rejected(self):
        with self.assertRaises(ValueError):
            CourseManifest(
                schema_version=99,
                generated_at='2026-12-12T00:00:00Z',
                course=ManifestCourse(id='c', slug='s', title='t'),
            )

    def test_write_and_read_roundtrip(self):
        manifest = CourseManifest(
            generated_at='2026-12-12T00:00:00Z',
            course=ManifestCourse(id='c1', slug='demo', title='Demo'),
        )
        target = _TMP / 'nested' / 'course.json'
        write_manifest(manifest, target)
        self.assertTrue(target.is_file())
        loaded = read_manifest(target)
        self.assertEqual(loaded.course.title, 'Demo')
        self.assertEqual(loaded.schema_version, 1)
        self.assertFalse(target.with_suffix('.part').exists())


class ManifestPathSafetyTests(unittest.TestCase):
    def test_drive_prefixed_relative_path_rejected(self):
        with self.assertRaises(ValueError):
            ManifestResource(kind='video', path='C:relative.mp4')


if __name__ == '__main__':
    unittest.main()
