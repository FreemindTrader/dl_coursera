"""Coursera account, enrollment discovery and slug inspection endpoints.

Cookie contents are never logged or returned; only the configured file path is exposed.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Course
from ..schemas import (
    CourseraCookiesIn,
    CourseraEnrolledOut,
    CourseraInspectIn,
    CourseraInspectOut,
    CourseraSessionOut,
)
from ..services import coursera_api as service
from ..services.settings import get_settings

router = APIRouter(prefix='/api/coursera', tags=['coursera'])


@router.get('/session', response_model=CourseraSessionOut)
def session_status(db: Session = Depends(get_db)) -> CourseraSessionOut:
    return CourseraSessionOut(**service.session_status(get_settings(db)))


@router.post('/cookies', response_model=CourseraSessionOut)
def import_cookies(payload: CourseraCookiesIn, db: Session = Depends(get_db)) -> CourseraSessionOut:
    settings = get_settings(db)
    try:
        service.save_cookie_text(service.cookies_path_for(settings), payload.content)
    except service.CourseraApiError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    service.invalidate_enrolled_cache()
    from ..services import auth_manager

    auth_manager.clear_status_cache()
    # Deliberately no live validation here (no network on import); the UI verifies via
    # GET /api/coursera/session or /api/auth/status.
    path = service.cookies_path_for(settings)
    from pathlib import Path as _Path

    return CourseraSessionOut(
        cookies_path=path,
        cookies_exists=_Path(path).expanduser().is_file(),
        authenticated=False,
        user_id=None,
        error=None,
    )


@router.get('/enrolled', response_model=CourseraEnrolledOut)
def enrolled(
    q: str = '', refresh: bool = False, db: Session = Depends(get_db)
) -> CourseraEnrolledOut:
    settings = get_settings(db)
    try:
        # Enrollments are cached server-side to keep Coursera traffic low, but a new
        # enrollment made on coursera.org is invisible until the cache expires. The UI
        # passes refresh=1 on every My Courses visit and on the Refresh button, which
        # bypasses the cache and hits Coursera once.
        overview = service.fetch_enrolled(
            service.cookies_path_for(settings), force=refresh
        )
    except service.CourseraAuthError as exc:
        return CourseraEnrolledOut(authenticated=False, error=str(exc))
    except service.CourseraApiError as exc:
        return CourseraEnrolledOut(authenticated=False, error=str(exc))

    library_slugs = set(db.scalars(select(Course.slug)).all())
    query = (q or '').strip().lower()

    result = []
    for course in overview['courses']:
        course = dict(course)
        course.pop('s12n_ids', None)
        course['in_library'] = course['slug'] in library_slugs
        if query and query not in course['title'].lower() and query not in course['slug']:
            continue
        result.append(course)

    programs = []
    for program in overview.get('programs') or []:
        program = dict(program)
        members = []
        in_library = 0
        for member in program.get('courses') or []:
            member = dict(member)
            member.pop('s12n_ids', None)
            member['in_library'] = member['slug'] in library_slugs
            if member['in_library']:
                in_library += 1
            members.append(member)
        program['courses'] = members
        program['in_library_courses'] = in_library
        if query and query not in program['title'].lower() and query not in program['slug']:
            continue
        programs.append(program)

    return CourseraEnrolledOut(authenticated=True, courses=result, programs=programs)


@router.get('/photo/{slug}')
def photo(slug: str, type: str = 'course') -> RedirectResponse:
    """302-redirect to Coursera's public cover image for a course/specialization slug.

    No cookies are read or sent. 404 when Coursera has no image (the frontend falls back to
    its initials placeholder).
    """
    if type not in {'course', 'program'}:
        raise HTTPException(status_code=400, detail='type must be course or program')
    url = service.fetch_photo_url(slug, type)
    if not url:
        raise HTTPException(status_code=404, detail='No cover image found')
    return RedirectResponse(url, status_code=302)


@router.post('/inspect', response_model=CourseraInspectOut)
def inspect(payload: CourseraInspectIn, db: Session = Depends(get_db)) -> CourseraInspectOut:
    settings = get_settings(db)
    try:
        result = service.inspect_slug(service.cookies_path_for(settings), payload.slug)
    except service.CourseraApiError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return CourseraInspectOut(**result)
