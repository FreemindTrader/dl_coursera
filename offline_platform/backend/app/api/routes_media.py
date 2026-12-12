from __future__ import annotations

import mimetypes
import os
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse, Response
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Course, Lesson, Module, Resource
from ..security import UnsafePath, resolve_relative, resolve_within
from ..services.reading import extract_text, sanitize_html
from ..services.settings import get_settings, path_setting
from ..services.subtitles import ensure_vtt

router = APIRouter(tags=['media'])

READING_CSP = (
    "default-src 'none'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
    "font-src 'self'; media-src 'self'; script-src 'none'; frame-src 'none'"
)


def _course_for_lesson(db: Session, lesson_id: int) -> tuple[Lesson, Module, Course]:
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise HTTPException(status_code=404, detail='Lesson not found')
    module = db.get(Module, lesson.module_id)
    course = db.get(Course, module.course_id) if module else None
    if module is None or course is None:
        raise HTTPException(status_code=404, detail='Course not found for lesson')
    return lesson, module, course


def _resource_context(db: Session, resource_id: int) -> tuple[Resource, Lesson, Course]:
    resource = db.get(Resource, resource_id)
    if resource is None:
        raise HTTPException(status_code=404, detail='Resource not found')
    lesson, _module, course = _course_for_lesson(db, resource.lesson_id)
    return resource, lesson, course


def _allowed_roots(db: Session) -> list[Path]:
    settings = get_settings(db)
    return [
        Path(path_setting(settings, 'library_root')).resolve(),
        Path(path_setting(settings, 'media_root')).resolve(),
    ]


def _inside_any(path: Path, roots: list[Path]) -> bool:
    for root in roots:
        try:
            resolve_within(root, path)
            return True
        except UnsafePath:
            continue
    return False


@router.get('/api/artwork/{course_id}')
def artwork(course_id: int, db: Session = Depends(get_db)):
    course = db.get(Course, course_id)
    if course is None:
        raise HTTPException(status_code=404, detail='Course not found')
    if not course.artwork_path or not os.path.isfile(course.artwork_path):
        raise HTTPException(status_code=404, detail='Artwork not available')
    path = Path(course.artwork_path).resolve()
    if not _inside_any(path, _allowed_roots(db)):
        raise HTTPException(status_code=403, detail='Artwork is outside the library roots')
    media_type, _ = mimetypes.guess_type(path.name)
    return FileResponse(
        path,
        media_type=media_type or 'application/octet-stream',
        headers={'Cache-Control': 'public, max-age=3600'},
    )


@router.get('/api/library/resources/{resource_id}/file')
def resource_file(resource_id: int, db: Session = Depends(get_db)):
    resource, _lesson, course = _resource_context(db, resource_id)
    path = Path(resource.path)
    if not path.is_file():
        raise HTTPException(status_code=404, detail='Resource file is missing')
    try:
        path = resolve_within(Path(course.local_dir), path)
    except UnsafePath:
        raise HTTPException(status_code=403, detail='Resource path is outside the course')
    media_type = resource.mime or mimetypes.guess_type(path.name)[0] or 'application/octet-stream'
    headers = {'Cache-Control': 'private, max-age=0, must-revalidate'}
    if resource.kind in {'video', 'audio'}:
        return FileResponse(path, media_type=media_type, headers=headers)
    return FileResponse(path, media_type=media_type, filename=path.name, headers=headers)


@router.get('/api/library/lessons/{lesson_id}/subtitles')
def subtitles(
    lesson_id: int,
    language: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    lesson, _module, _course = _course_for_lesson(db, lesson_id)
    tracks = [resource for resource in lesson.resources if resource.kind == 'subtitle']
    if not tracks:
        raise HTTPException(status_code=404, detail='This lesson has no subtitles')
    track = None
    if language:
        track = next((item for item in tracks if item.language == language), None)
    if track is None:
        track = next((item for item in tracks if item.language in ('', 'en')), tracks[0])
    path = Path(track.path)
    if not path.is_file():
        raise HTTPException(status_code=404, detail='Subtitle file is missing')
    try:
        with path.open(encoding='utf-8-sig', errors='replace') as handle:
            raw = handle.read()
    except OSError:
        raise HTTPException(status_code=500, detail='Subtitle file could not be read')
    body = ensure_vtt(raw)
    return Response(
        content=body.encode('utf-8'),
        media_type='text/vtt',
        headers={'Cache-Control': 'private, max-age=300'},
    )


@router.get('/api/library/lessons/{lesson_id}/reading')
def reading(lesson_id: int, db: Session = Depends(get_db)):
    lesson, _module, course = _course_for_lesson(db, lesson_id)
    resource = next(
        (item for item in lesson.resources if item.kind == 'reading' and item.available),
        None,
    )
    if resource is None:
        raise HTTPException(status_code=404, detail='This lesson has no reading content')
    path = Path(resource.path)
    if not path.is_file():
        raise HTTPException(status_code=404, detail='Reading file is missing')
    try:
        raw = path.read_text(encoding='utf-8', errors='replace')
    except OSError:
        raise HTTPException(status_code=500, detail='Reading file could not be read')
    html = sanitize_html(raw, course.id, Path(course.local_dir), path)
    return HTMLResponse(
        content=html,
        headers={
            'Content-Security-Policy': READING_CSP,
            'X-Content-Type-Options': 'nosniff',
            'Referrer-Policy': 'no-referrer',
            'Cache-Control': 'private, max-age=60',
        },
    )


@router.get('/api/library/lessons/{lesson_id}/transcript')
def transcript(lesson_id: int, db: Session = Depends(get_db)):
    lesson, _module, _course = _course_for_lesson(db, lesson_id)
    resource = next(
        (item for item in lesson.resources if item.kind == 'reading' and item.available),
        None,
    )
    if resource is None or not Path(resource.path).is_file():
        raise HTTPException(status_code=404, detail='This lesson has no transcript')
    raw = Path(resource.path).read_text(encoding='utf-8', errors='replace')
    return PlainTextResponse(
        extract_text(raw),
        headers={'Cache-Control': 'private, max-age=300'},
    )


@router.get('/api/library/courses/{course_id}/asset/{asset_path:path}')
def course_asset(course_id: int, asset_path: str, db: Session = Depends(get_db)):
    course = db.get(Course, course_id)
    if course is None:
        raise HTTPException(status_code=404, detail='Course not found')
    try:
        target = resolve_relative(Path(course.local_dir), asset_path)
    except UnsafePath:
        raise HTTPException(status_code=404, detail='Asset not found')
    if not target.is_file():
        raise HTTPException(status_code=404, detail='Asset not found')
    media_type, _ = mimetypes.guess_type(target.name)
    headers = {
        'Cache-Control': 'private, max-age=3600',
        'X-Content-Type-Options': 'nosniff',
    }
    if media_type in {'text/html'}:
        raise HTTPException(status_code=404, detail='Asset not found')
    return FileResponse(target, media_type=media_type or 'application/octet-stream', headers=headers)
