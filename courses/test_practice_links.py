from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import LearningCourse, LearningModule, Lesson, LessonBlock


class PracticeLinkTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_superuser('practice-editor', 'editor@example.com', 'test-only')
        self.client.force_login(self.user)
        self.course = LearningCourse.objects.create(title='Practice', slug='practice', stepik='https://stepik.org/course/63085/promo')
        self.module = LearningModule.objects.create(course=self.course, title='Module', slug='module')
        self.lesson = Lesson.objects.create(module=self.module, title='Lesson', slug='lesson', sort_order=1)
        self.text = LessonBlock.objects.create(lesson=self.lesson, kind='text', content='<p>Теория</p>', sort_order=8)
        self.list_url = reverse('admin:courses_lesson_changelist')
        self.client.post(reverse('admin:courses_lesson_table_settings'), {'visible_fields': ['title', 'practice_link', 'has_practice'], 'editable_fields': ['practice_link']})

    def save_link(self, url):
        return self.client.post(self.list_url, {'form-TOTAL_FORMS': 1, 'form-INITIAL_FORMS': 1, 'form-MIN_NUM_FORMS': 0, 'form-MAX_NUM_FORMS': 1000, 'form-0-id': self.lesson.pk, 'form-0-practice_link': url, '_save': 'Сохранить'})

    def test_create_update_and_delete_practice_block_from_list(self):
        response = self.save_link('https://stepik.org/lesson/100/step/1')
        self.assertEqual(response.status_code, 302)
        block = self.lesson.blocks.get(kind='practice')
        self.assertEqual(block.sort_order, 9)
        block.title = 'Мои задания'
        block.save()
        response = self.save_link('https://stepik.org/lesson/200/step/1')
        self.assertEqual(response.status_code, 302)
        block.refresh_from_db()
        self.assertEqual(block.practice_url, 'https://stepik.org/lesson/200/step/1')
        self.assertEqual(block.title, 'Мои задания')
        self.assertEqual(self.lesson.blocks.filter(kind='practice').count(), 1)
        self.assertEqual(self.save_link('').status_code, 302)
        self.assertFalse(self.lesson.blocks.filter(kind='practice').exists())
        self.assertTrue(self.lesson.blocks.filter(pk=self.text.pk).exists())

    def test_existing_link_is_initial_and_course_fallback_is_not_initial(self):
        response = self.client.get(self.list_url)
        self.assertEqual(response.context['cl'].formset.forms[0]['practice_link'].value(), '')
        block = self.lesson.blocks.create(kind='practice', practice_url='https://stepik.org/lesson/123')
        response = self.client.get(self.list_url)
        self.assertEqual(response.context['cl'].formset.forms[0]['practice_link'].value(), block.practice_url)

    def test_invalid_url_does_not_change_any_blocks(self):
        block = self.lesson.blocks.create(kind='practice', practice_url='https://stepik.org/lesson/123')
        for value in ['not a url', 'javascript:alert(1)', 'ftp://example.com/file', 'https://stepik.org/' + 'a' * 600]:
            response = self.save_link(value)
            self.assertEqual(response.status_code, 200)
            self.assertIn('practice_link', response.context['cl'].formset.forms[0].errors)
            block.refresh_from_db()
            self.assertEqual(block.practice_url, 'https://stepik.org/lesson/123')

    def test_multiple_blocks_cannot_be_overwritten_from_single_field(self):
        for index in range(2):
            self.lesson.blocks.create(kind='practice', practice_url=f'https://stepik.org/lesson/{index + 1}')
        response = self.client.get(self.list_url)
        self.assertTrue(response.context['cl'].formset.forms[0].fields['practice_link'].disabled)
        self.save_link('')
        self.assertEqual(self.lesson.blocks.filter(kind='practice').count(), 2)

    def test_hidden_or_read_only_column_cannot_modify_blocks(self):
        self.client.post(reverse('admin:courses_lesson_table_settings'), {'visible_fields': ['title', 'practice_link'], 'editable_fields': ['title']})
        data = {'form-TOTAL_FORMS': 1, 'form-INITIAL_FORMS': 1, 'form-0-id': self.lesson.pk, 'form-0-title': 'Renamed', 'form-0-practice_link': 'https://stepik.org/lesson/999', '_save': 'Сохранить'}
        self.assertEqual(self.client.post(self.list_url, data).status_code, 302)
        self.assertFalse(self.lesson.blocks.filter(kind='practice').exists())
        response = self.client.get(self.list_url)
        self.assertNotIn('practice_link', response.context['cl'].formset.forms[0].fields)

    def test_own_link_wins_and_empty_practice_blocks_do_not_repeat_fallback(self):
        for _ in range(2):
            self.lesson.blocks.create(kind='practice', practice_url='')
        count_before = self.lesson.blocks.count()
        response = self.client.get(self.lesson.get_absolute_url())
        self.assertContains(response, 'href="' + self.course.stepik + '"', count=1)
        self.assertNotContains(response, 'href=""')
        self.assertEqual(self.lesson.blocks.count(), count_before)
        self.lesson.blocks.create(kind='practice', practice_url='https://stepik.org/lesson/456')
        response = self.client.get(self.lesson.get_absolute_url())
        self.assertContains(response, 'href="https://stepik.org/lesson/456"')
        self.assertNotContains(response, 'href="' + self.course.stepik + '"')

    def test_no_link_means_no_practice_panel_and_clear_restores_course_link(self):
        self.save_link('https://stepik.org/lesson/456')
        self.save_link('')
        response = self.client.get(self.lesson.get_absolute_url())
        self.assertContains(response, 'href="' + self.course.stepik + '"')
        self.course.stepik = ''
        self.course.save()
        response = self.client.get(self.lesson.get_absolute_url())
        self.assertNotContains(response, 'Открыть курс на Stepik')
        self.assertNotContains(response, 'Перейти к заданиям')

    def test_only_first_filled_historical_link_is_shown_without_deleting_data(self):
        self.lesson.blocks.create(kind='practice', practice_url='https://stepik.org/lesson/111', sort_order=1)
        self.lesson.blocks.create(kind='practice', practice_url='https://stepik.org/lesson/222', sort_order=2)
        response = self.client.get(self.lesson.get_absolute_url())
        self.assertContains(response, 'href="https://stepik.org/lesson/111"')
        self.assertNotContains(response, 'href="https://stepik.org/lesson/222"')
        self.assertEqual(self.lesson.blocks.filter(kind='practice').count(), 2)

    def test_invalid_second_row_prevents_practice_creation_for_first_row(self):
        other = Lesson.objects.create(module=self.module, title='Other', slug='other', sort_order=2)
        data = {'form-TOTAL_FORMS': 2, 'form-INITIAL_FORMS': 2, 'form-0-id': self.lesson.pk,
                'form-0-practice_link': 'https://stepik.org/lesson/123', 'form-1-id': other.pk,
                'form-1-practice_link': 'not a url', '_save': 'Сохранить'}
        response = self.client.post(self.list_url, data)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(LessonBlock.objects.filter(lesson__in=[self.lesson, other], kind='practice').exists())

    def test_lesson_permission_alone_does_not_grant_block_editing(self):
        from django.contrib.auth.models import Permission
        user = get_user_model().objects.create_user('lesson-only-editor', is_staff=True)
        user.user_permissions.add(*Permission.objects.filter(content_type__app_label='courses', codename__in=['view_lesson', 'change_lesson']))
        self.client.force_login(user)
        self.client.post(reverse('admin:courses_lesson_table_settings'), {'visible_fields': ['title', 'practice_link'], 'editable_fields': ['title', 'practice_link']})
        response = self.client.get(self.list_url)
        self.assertNotIn('practice_link', response.context['cl'].list_editable)
        response = self.client.post(self.list_url, {'form-TOTAL_FORMS': 1, 'form-INITIAL_FORMS': 1,
            'form-0-id': self.lesson.pk, 'form-0-title': 'Allowed title change',
            'form-0-practice_link': 'https://stepik.org/lesson/999', '_save': 'Сохранить'})
        self.assertEqual(response.status_code, 302)
        self.lesson.refresh_from_db()
        self.assertEqual(self.lesson.title, 'Allowed title change')
        self.assertFalse(self.lesson.blocks.filter(kind='practice').exists())
