"""Read-only content indicators for the lesson changelist."""
from html import unescape
import re

from django.contrib import admin
from django.db.models import Prefetch
from django.utils.html import strip_tags

from .models import LessonBlock
from .practice import practice_blocks

CONTENT_COLUMNS = (
    ('has_text', 'Текст'),
    ('has_youtube', 'YouTube'),
    ('has_rutube', 'Rutube'),
    ('has_practice', 'Практика'),
)


def has_rich_content(value):
    """TinyMCE's empty paragraphs are not text; embedded media is content."""
    if not value:
        return False
    text = unescape(strip_tags(value)).replace('\u200b', '').replace('\ufeff', '').strip()
    return bool(text or re.search(r'<(?:img|iframe|video|audio|object|svg)\b', value, re.I))


class LessonContentIndicatorsMixin:
    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        visible = getattr(self, '_table_visible', self.list_display)
        if 'practice_link' in visible or any(name in visible for name, _ in CONTENT_COLUMNS):
            queryset = queryset.prefetch_related(Prefetch(
                'blocks',
                queryset=LessonBlock.objects.only(
                    'lesson_id', 'kind', 'content', 'youtube_id', 'rutube_id', 'practice_url',
                ),
                to_attr='_admin_content_blocks',
            ))
        return queryset

    def _content_flags(self, obj):
        if not hasattr(obj, '_admin_content_flags'):
            blocks = getattr(obj, '_admin_content_blocks', None)
            if blocks is None:
                blocks = obj.blocks.all()
            flags = dict.fromkeys((name for name, _ in CONTENT_COLUMNS), False)
            for block in blocks:
                if block.kind == LessonBlock.Kind.TEXT:
                    flags['has_text'] |= has_rich_content(block.content)
                elif block.kind == LessonBlock.Kind.VIDEO:
                    flags['has_youtube'] |= bool(block.youtube_id.strip())
                    flags['has_rutube'] |= bool(block.rutube_id.strip())
                elif block.kind == LessonBlock.Kind.PRACTICE:
                    flags['has_practice'] |= bool(block.practice_url.strip())
            obj._admin_content_flags = flags
        return obj._admin_content_flags

    @admin.display(description='Ссылка на практику')
    def practice_link(self, obj):
        blocks = practice_blocks(obj)
        if len(blocks) > 1:
            return 'Несколько блоков — откройте урок'
        return blocks[0].practice_url if blocks else ''

    @admin.display(boolean=True, description='Текст')
    def has_text(self, obj):
        return self._content_flags(obj)['has_text']

    @admin.display(boolean=True, description='YouTube')
    def has_youtube(self, obj):
        return self._content_flags(obj)['has_youtube']

    @admin.display(boolean=True, description='Rutube')
    def has_rutube(self, obj):
        return self._content_flags(obj)['has_rutube']

    @admin.display(boolean=True, description='Практика')
    def has_practice(self, obj):
        return self._content_flags(obj)['has_practice']
