"""Pydantic schemas exposed by the HTTP API.

Absolute filesystem paths are never returned; clients receive resource identifiers and URLs.
"""
from __future__ import annotations

import datetime as dt
from typing import Literal

from pydantic import BaseModel, Field


class HealthOut(BaseModel):
    status: Literal['ok', 'degraded']
    version: str
    database: bool
    library_root: str
    library_root_exists: bool
    courses: int
    lessons: int


class ProgressOut(BaseModel):
    completed: bool = False
    position_seconds: float = 0.0
    updated_at: dt.datetime | None = None


class ResourceOut(BaseModel):
    id: int
    kind: str
    name: str = ''
    language: str
    mime: str
    available: bool


class LessonOut(BaseModel):
    id: int
    module_id: int
    title: str
    group_title: str = ''
    lesson_type: str
    position: int
    duration: float | None
    available: bool
    has_subtitles: bool = False
    progress: ProgressOut = Field(default_factory=ProgressOut)
    resources: list[ResourceOut] = Field(default_factory=list)


class ModuleOut(BaseModel):
    id: int
    title: str
    description: str
    position: int
    lessons: list[LessonOut] = Field(default_factory=list)


class CourseSummaryOut(BaseModel):
    id: int
    slug: str
    title: str
    description: str
    kind: str
    collection_slug: str = ''
    collection_title: str = ''
    artwork_url: str | None = None
    source_url: str = ''
    module_count: int = 0
    lesson_count: int = 0
    group_count: int = 0
    completed_count: int = 0
    progress_percent: float = 0.0
    last_lesson_id: int | None = None
    last_accessed: dt.datetime | None = None


class CourseDetailOut(CourseSummaryOut):
    modules: list[ModuleOut] = Field(default_factory=list)


class ProgramOut(BaseModel):
    collection_slug: str
    title: str
    course_count: int = 0
    artwork_url: str | None = None
    lesson_count: int = 0
    completed_count: int = 0
    progress_percent: float = 0.0
    last_accessed: dt.datetime | None = None
    courses: list[CourseSummaryOut] = Field(default_factory=list)


class ProgramListOut(BaseModel):
    programs: list[ProgramOut]
    total: int


class CourseListOut(BaseModel):
    courses: list[CourseSummaryOut]
    total: int


class SearchOut(BaseModel):
    query: str
    courses: list[CourseSummaryOut]
    lessons: list[LessonSearchOut] = Field(default_factory=list)


class LessonSearchOut(BaseModel):
    lesson_id: int
    course_id: int
    course_title: str
    module_title: str
    title: str
    lesson_type: str


class ProgressUpdate(BaseModel):
    completed: bool | None = None
    position_seconds: float | None = Field(default=None, ge=0)


class CourseProgressOut(BaseModel):
    course_id: int
    completed_count: int
    lesson_count: int
    progress_percent: float
    last_lesson_id: int | None = None
    last_accessed: dt.datetime | None = None


class ImportRequest(BaseModel):
    path: str | None = None
    media_root: str | None = None


class ImportResultOut(BaseModel):
    courses: int = 0
    modules: int = 0
    lessons: int = 0
    resources: int = 0
    skipped: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class DownloadOptions(BaseModel):
    quizzes: bool = False
    reading_audio: bool = False
    subtitles: str | None = None


class DownloadCreate(BaseModel):
    url: str
    destination: str | None = None
    options: DownloadOptions = Field(default_factory=DownloadOptions)


class DownloadOut(BaseModel):
    id: int
    slug: str
    url: str
    spec: bool
    destination: str
    status: str
    progress: float
    message: str
    error: str
    created_at: dt.datetime
    started_at: dt.datetime | None
    finished_at: dt.datetime | None


class DownloadDetailOut(DownloadOut):
    recent_log: list[str] = Field(default_factory=list)


class SettingsOut(BaseModel):
    library_root: str
    media_root: str
    cookies_path: str
    cookies_exists: bool
    download_dir: str
    downloader_python: str
    subtitle_languages: str
    download_quizzes: str
    download_reading_audio: str
    playback_speed: str


class SettingsUpdate(BaseModel):
    library_root: str | None = None
    media_root: str | None = None
    cookies_path: str | None = None
    download_dir: str | None = None
    subtitle_languages: str | None = None
    download_quizzes: str | None = None
    download_reading_audio: str | None = None
    playback_speed: str | None = None


class CourseraSessionOut(BaseModel):
    cookies_path: str
    cookies_exists: bool
    authenticated: bool = False
    user_id: str | None = None
    error: str | None = None


class CourseraCookiesIn(BaseModel):
    content: str = Field(min_length=1)


class CourseraCourseOut(BaseModel):
    id: str
    slug: str
    title: str
    description: str = ''
    photo_url: str | None = None
    partner_name: str | None = None
    in_library: bool = False


class CourseraEnrolledOut(BaseModel):
    authenticated: bool
    error: str | None = None
    courses: list[CourseraCourseOut] = Field(default_factory=list)
    programs: list['CourseraProgramOut'] = Field(default_factory=list)


class CourseraProgramOut(BaseModel):
    slug: str
    title: str
    description: str = ''
    photo_url: str | None = None
    partner_name: str | None = None
    course_count: int = 0
    in_library_courses: int = 0
    courses: list[CourseraCourseOut] = Field(default_factory=list)


class CourseraInspectIn(BaseModel):
    slug: str


class CourseraInspectOut(BaseModel):
    type: Literal['course', 'specialization', 'unknown']
    slug: str
    title: str | None = None
    description: str | None = None
    photo_url: str | None = None
    partner_name: str | None = None
    courses: list[CourseraCourseOut] = Field(default_factory=list)
