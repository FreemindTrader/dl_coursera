"""Versioned offline course package manifest.

The manifest is generated from the crawler cache and the files on disk. It is written to the
platform data directory rather than into the archive, so importing never modifies downloaded
course content. Paths inside the manifest are relative to the course directory.
"""
from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path

from pydantic import BaseModel, Field, field_validator

SCHEMA_VERSION = 1


def _check_relative_path(value: str) -> str:
    if not value:
        return value
    normalised = value.replace('\\', '/')
    if os.path.isabs(value) or normalised.startswith('/') or normalised.startswith('..'):
        raise ValueError('manifest paths must be relative and must not traverse upward')
    if '/../' in normalised or normalised.endswith('/..'):
        raise ValueError('manifest paths must not traverse upward')
    if ':' in normalised.split('/', 1)[0]:
        raise ValueError('manifest paths must not contain a drive prefix')
    return normalised


class ManifestResource(BaseModel):
    kind: str
    path: str
    language: str = ''
    mime: str = ''
    available: bool = True

    @field_validator('path')
    @classmethod
    def relative_path(cls, value: str) -> str:
        return _check_relative_path(value)


class ManifestLesson(BaseModel):
    id: str
    stable_key: str
    title: str
    type: str
    order: int
    duration: float | None = None
    available: bool = True
    resources: list[ManifestResource] = Field(default_factory=list)


class ManifestModule(BaseModel):
    id: str
    title: str
    description: str = ''
    order: int
    lessons: list[ManifestLesson] = Field(default_factory=list)


class ManifestCourse(BaseModel):
    id: str
    slug: str
    title: str
    description: str = ''
    source_url: str = ''
    kind: str = 'course'
    collection_slug: str = ''
    collection_title: str = ''
    artwork: str | None = None


class CourseManifest(BaseModel):
    schema_version: int = SCHEMA_VERSION
    generated_at: dt.datetime
    course: ManifestCourse
    modules: list[ManifestModule] = Field(default_factory=list)

    @field_validator('schema_version')
    @classmethod
    def supported_version(cls, value: int) -> int:
        if value != SCHEMA_VERSION:
            raise ValueError('unsupported manifest schema_version: %s' % value)
        return value


def write_manifest(manifest: CourseManifest, target: Path) -> Path:
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix('.part')
    temporary.write_text(
        manifest.model_dump_json(indent=2) + '\n', encoding='utf-8'
    )
    temporary.replace(target)
    return target


def read_manifest(path: Path) -> CourseManifest:
    return CourseManifest.model_validate(json.loads(path.read_text(encoding='utf-8')))
