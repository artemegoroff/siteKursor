from copy import copy

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.test import RequestFactory, SimpleTestCase, TestCase
from django.urls import reverse

from .admin_lesson_content import CONTENT_COLUMNS, has_rich_content
from .admin_lesson_table import SESSION_KEY
from .models import LearningCourse, LearningModule, Lesson, LessonBlock


class RichContentTests(SimpleTestCase):
    def test_empty_editor_markup_does_not_count_as_content(self):
        for text in ['', '  ', '<p><br></p>', '<p>&nbsp;</p>', '<div>\u200b</div>']:
            with self.subTest(text=text):
                self.assertFalse(has_rich_content(text))
        for text in ['<p>Объяснение</p>', '<pre><code>print(1)</code></pre>', '<p><img src="example.png"></p>']:
            self.assertTrue(has_rich_content(text))


class LessonContentIndicatorTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_superuser('content-editor', 'editor@example.com', 'test-only')
        course = LearningCourse.objects.create(title='Indicators', slug='indicators')
        cls.module = LearningModule.objects.create(course=course, title='Module', slug='module')
        cls.empty = Lesson.objects.create(module=cls.module, title='Empty', slug='empty')
        cls.full = Lesson.objects.create(module=cls.module, title='Full', slug='full')
        cls.single = Lesson.objects.create(module=cls.module, title='YouTube only', slug='youtube-only')
        LessonBlock.objects.create(lesson=cls.empty, kind='text', content='<p>&nbsp;<br></p>')
        LessonBlock.objects.create(lesson=cls.empty, kind='video', youtube_id=' ', rutube_id=' ')
        LessonBlock.objects.create(lesson=cls.empty, kind='practice', practice_url=' ')
        LessonBlock.objects.create(lesson=cls.full, kind='text', content='<p>Теория урока</p>')
        LessonBlock.objects.create(lesson=cls.full, kind='video', youtube_id='youtube')
        LessonBlock.objects.create(lesson=cls.full, kind='video', rutube_id='rutube')
        LessonBlock.objects.create(lesson=cls.full, kind='practice', practice_url='https://stepik.org/lesson/1')
        LessonBlock.objects.create(lesson=cls.single, kind='video', youtube_id='youtube')

    def setUp(self):
        self.client.force_login(self.user)
        self.url = reverse('admin:courses_lesson_changelist')

    def test_indicators_show_actual_filled_fields_and_stay_read_only(self):
        response = self.client.get(self.url)
        cl = response.context['cl']
        rows = {row.pk: row for row in cl.result_list}
        for column, label in CONTENT_COLUMNS:
            self.assertIn(column, cl.list_display)
            self.assertNotIn(column, cl.list_editable)
            self.assertFalse(getattr(cl.model_admin, column)(rows[self.empty.pk]))
            self.assertTrue(getattr(cl.model_admin, column)(rows[self.full.pk]))
            self.assertContains(response, label)
            self.assertContains(response, 'column-' + column)
        self.assertTrue(cl.model_admin.has_youtube(rows[self.single.pk]))
        self.assertFalse(cl.model_admin.has_rutube(rows[self.single.pk]))
        self.assertContains(response, 'icon-yes.svg')
        self.assertContains(response, 'icon-no.svg')

    def test_fields_can_be_shown_in_session_settings_but_not_made_editable(self):
        settings_url = reverse('admin:courses_lesson_table_settings')
        self.client.post(settings_url, {'visible_fields': ['title', 'has_text', 'has_youtube'], 'editable_fields': []})
        cl = self.client.get(self.url).context['cl']
        self.assertIn('has_text', cl.list_display)
        self.assertNotIn('has_rutube', cl.list_display)
        for column, _ in CONTENT_COLUMNS:
            self.client.post(settings_url, {'visible_fields': ['title', column], 'editable_fields': [column]})
            self.assertEqual(self.client.session[SESSION_KEY]['visible_fields'], ['title', 'has_text', 'has_youtube'])
            self.assertFalse(self.client.session[SESSION_KEY]['editable_fields'])

    def test_indicators_reflect_edits_and_do_not_include_child_content(self):
        LessonBlock.objects.create(lesson=self.empty, kind='text', content='<p>Добавленный текст</p>')
        child = Lesson.objects.create(module=self.module, parent=self.empty, title='Child', slug='child')
        LessonBlock.objects.create(lesson=child, kind='video', rutube_id='child-video')
        response = self.client.get(self.url)
        cl = response.context['cl']
        row = next(row for row in cl.result_list if row.pk == self.empty.pk)
        self.assertTrue(cl.model_admin.has_text(row))
        self.assertFalse(cl.model_admin.has_rutube(row))

    def test_all_indicators_use_one_prefetch_instead_of_queries_per_row(self):
        local = copy(admin.site._registry[Lesson])
        local._table_visible = tuple(name for name, _ in CONTENT_COLUMNS)
        request = RequestFactory().get(self.url)
        request.user = self.user
        def render_flags():
            rows = list(local.get_queryset(request).filter(module=self.module))
            return [[getattr(local, name)(row) for name, _ in CONTENT_COLUMNS] for row in rows]
        with self.assertNumQueries(2):
            render_flags()
        for index in range(12):
            lesson = Lesson.objects.create(module=self.module, title=f'Extra {index}', slug=f'extra-{index}')
            LessonBlock.objects.create(lesson=lesson, kind='text', content='Extra text')
        with self.assertNumQueries(2):
            render_flags()
        local._table_visible = ('title',)
        with self.assertNumQueries(1):
            list(local.get_queryset(request).filter(module=self.module))
