"""Practice links in list editing and public lesson rendering."""
from types import SimpleNamespace
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator

from .models import LessonBlock

validate_practice_url = URLValidator(schemes=['http', 'https'])


def practice_blocks(lesson):
    prefetched = getattr(lesson, '_admin_content_blocks', None)
    if prefetched is not None:
        return [block for block in prefetched if block.kind == LessonBlock.Kind.PRACTICE]
    return list(lesson.blocks.filter(kind=LessonBlock.Kind.PRACTICE))


def public_practice_url(value):
    value = (value or '').strip()
    try:
        validate_practice_url(value)
    except ValidationError:
        return ''
    return value


def lesson_blocks_with_practice(lesson, course):
    blocks = list(lesson.blocks.order_by('sort_order', 'id'))
    filled = []
    for block in blocks:
        if block.kind == LessonBlock.Kind.PRACTICE:
            block.practice_url = public_practice_url(block.practice_url)
            if block.practice_url:
                filled.append(block)
    # Show one own practice link, even if historical data has duplicates.
    selected = filled[0] if filled else None
    result = [block for block in blocks if block.kind != LessonBlock.Kind.PRACTICE or block is selected]
    if not filled:
        fallback = public_practice_url(course.stepik)
        if fallback:
            result.append(SimpleNamespace(
                pk='course-practice', kind=LessonBlock.Kind.PRACTICE,
                title='Практика', practice_url=fallback, is_course_practice=True,
            ))
    return result
