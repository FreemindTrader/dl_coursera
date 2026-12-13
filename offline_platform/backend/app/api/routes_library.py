from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from ..database import get_db
from ..schemas import (
    CourseDetailOut,
    CourseListOut,
    ImportRequest,
    ImportResultOut,
    LessonOut,
    ModuleOut,
    ProgramListOut,
    ProgramOut,
    ResourceOut,
    SearchOut,
)
from ..services import importer
from ..services.library import (
    course_detail,
    get_course,
    get_lesson,
    lesson_out,
    list_course_summaries,
    search_lessons,
)
from ..services.settings import get_settings, path_setting

router = APIRouter(prefix='/api/library', tags=['library'])


def _library_root(db: Session) -> Path:
    return Path(path_setting(get_settings(db), 'library_root'))


def _resolve_import_path(db: Session, requested: str | None) -> Path:
    root = _library_root(db).resolve()
    target = Path(requested).expanduser().resolve() if requested else root
    if not target.is_dir():
        raise HTTPException(status_code=400, detail='Library path does not exist')
    if target != root and root not in target.parents:
        raise HTTPException(status_code=403, detail='Path is outside the configured library root')
    return target


def _run_import(db: Session, target: Path, media_root: str | None) -> ImportResultOut:
    stats = importer.import_library(
        db,
        target,
        media_root=Path(media_root) if media_root else None,
    )
    return ImportResultOut(
        courses=stats.courses,
        modules=stats.modules,
        lessons=stats.lessons,
        resources=stats.resources,
        skipped=stats.skipped,
        errors=stats.errors,
    )


@router.get('/courses', response_model=CourseListOut)
def courses(
    q: str | None = None,
    collection: str | None = None,
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> CourseListOut:
    summaries, total = list_course_summaries(
        db, query=q, collection=collection, limit=limit, offset=offset
    )
    return CourseListOut(courses=summaries, total=total)


@router.get('/programs', response_model=ProgramListOut)
def programs(
    db: Session = Depends(get_db),
) -> ProgramListOut:
    """Group downloaded courses into programs (specializations / certificates).

    Membership comes from the collection metadata written by the importer from real archive
    data — never from title similarity.
    """
    summaries, _total = list_course_summaries(db, limit=500)
    groups: dict[str, list] = {}
    for summary in summaries:
        if summary.collection_slug:
            groups.setdefault(summary.collection_slug, []).append(summary)
    result = []
    for slug, members in groups.items():
        title = next((m.collection_title for m in members if m.collection_title), slug)
        artwork = next((m.artwork_url for m in members if m.artwork_url), None)
        lesson_total = sum(m.lesson_count for m in members)
        completed_total = sum(m.completed_count for m in members)
        progress = (completed_total / lesson_total * 100.0) if lesson_total else 0.0
        last_accessed = max((m.last_accessed for m in members if m.last_accessed), default=None)
        result.append(ProgramOut(
            collection_slug=slug,
            title=title,
            course_count=len(members),
            artwork_url=artwork,
            lesson_count=lesson_total,
            completed_count=completed_total,
            progress_percent=round(progress, 1),
            last_accessed=last_accessed,
            courses=members,
        ))
    result.sort(key=lambda program: (-(program.last_accessed is not None), program.title))
    return ProgramListOut(programs=result, total=len(result))


@router.get('/courses/{course_id}', response_model=CourseDetailOut)
def course(course_id: int, db: Session = Depends(get_db)) -> CourseDetailOut:
    model = get_course(db, course_id)
    if model is None:
        raise HTTPException(status_code=404, detail='Course not found')
    return course_detail(model)


@router.get('/courses/{course_id}/modules', response_model=list[ModuleOut])
def modules(course_id: int, db: Session = Depends(get_db)) -> list[ModuleOut]:
    detail = course(course_id, db)
    return detail.modules


@router.get('/courses/{course_id}/manifest')
def manifest(course_id: int, db: Session = Depends(get_db)):
    model = get_course(db, course_id)
    if model is None:
        raise HTTPException(status_code=404, detail='Course not found')
    path = importer.manifest_path(course_id)
    if not path.is_file():
        raise HTTPException(status_code=404, detail='Manifest not generated')
    return JSONResponse(content=json.loads(path.read_text(encoding='utf-8')))


@router.get('/lessons/{lesson_id}', response_model=LessonOut)
def lesson(lesson_id: int, db: Session = Depends(get_db)) -> LessonOut:
    model = get_lesson(db, lesson_id)
    if model is None:
        raise HTTPException(status_code=404, detail='Lesson not found')
    return lesson_out(model)


@router.get('/lessons/{lesson_id}/resources', response_model=list[ResourceOut])
def resources(lesson_id: int, db: Session = Depends(get_db)) -> list[ResourceOut]:
    return lesson(lesson_id, db).resources


@router.get('/search', response_model=SearchOut)
def search(
    q: str = Query(min_length=1, max_length=200),
    db: Session = Depends(get_db),
) -> SearchOut:
    summaries, _total = list_course_summaries(db, query=q, limit=50)
    return SearchOut(query=q, courses=summaries, lessons=search_lessons(db, q))


@router.post('/import', response_model=ImportResultOut)
def import_library(request: ImportRequest, db: Session = Depends(get_db)) -> ImportResultOut:
    target = _resolve_import_path(db, request.path)
    media_root = request.media_root or path_setting(get_settings(db), 'media_root')
    return _run_import(db, target, media_root)


@router.post('/rescan', response_model=ImportResultOut)
def rescan(db: Session = Depends(get_db)) -> ImportResultOut:
    settings = get_settings(db)
    target = _resolve_import_path(db, None)
    return _run_import(db, target, path_setting(settings, 'media_root'))
