from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from .. import config
from ..database import get_db
from ..models import Course, Lesson
from ..schemas import HealthOut
from ..services.settings import get_settings, path_setting

router = APIRouter(tags=['health'])


@router.get('/api/health', response_model=HealthOut)
def health(db: Session = Depends(get_db)) -> HealthOut:
    database = True
    try:
        db.execute(text('SELECT 1'))
    except Exception:
        database = False

    values = get_settings(db)
    library_root = path_setting(values, 'library_root')
    courses = db.scalar(select(func.count()).select_from(Course)) or 0
    lessons = db.scalar(select(func.count()).select_from(Lesson)) or 0
    return HealthOut(
        status='ok' if database else 'degraded',
        version=config.APP_VERSION,
        database=database,
        library_root=library_root,
        library_root_exists=bool(library_root) and __import__('os').path.isdir(library_root),
        courses=int(courses),
        lessons=int(lessons),
    )
