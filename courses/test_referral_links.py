from html.parser import HTMLParser

from django.test import TestCase

from .catalogue import stepik_course_id
from .landing_data import LANDING_COURSES
from .models import LearningCourse


class LandingLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            self.links.append(dict(attrs).get('href', ''))


class CourseReferralTests(TestCase):
    def test_all_five_landings_use_referral_links_everywhere(self):
        self.assertEqual(len(LANDING_COURSES), 5)
        for slug, data in LANDING_COURSES.items():
            with self.subTest(slug=slug):
                expected = 'https://stepik.org/a/' + stepik_course_id(data['stepik_url'])
                self.assertEqual(data['stepik_url'], expected)
                response = self.client.get('/learn/' + slug + '/')
                self.assertEqual(response.status_code, 200)
                parser = LandingLinks()
                parser.feed(response.content.decode())
                self.assertIn(expected, parser.links)
                self.assertFalse(any(link.startswith('https://stepik.org/course/') for link in parser.links))

    def test_course_matching_accepts_legacy_and_referral_addresses(self):
        course = LearningCourse.objects.create(title='Custom functions', slug='custom-functions', stepik='https://stepik.org/course/195619/promo?utm_source=test')
        for url in ['https://stepik.org/course/195619/promo', 'https://stepik.org/a/195619', 'https://stepik.org/a/195619?utm_source=test']:
            course.stepik = url
            course.save()
            response = self.client.get('/learn/functional-python/')
            self.assertEqual(response.context['theory_url'], course.get_absolute_url())
            home = self.client.get('/')
            card = next(card for card in home.context['course_cards'] if card['slug'] == 'functional-python')
            self.assertEqual(card['theory_url'], course.get_absolute_url())
        self.assertIsNone(stepik_course_id('https://other.example/a/195619'))
        self.assertIsNone(stepik_course_id('https://stepik.org/lesson/195619'))
