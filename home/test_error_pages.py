from django.test import SimpleTestCase, override_settings
from django.urls import reverse


@override_settings(DEBUG=False)
class NotFoundPageTests(SimpleTestCase):
    def test_missing_page_returns_404_without_database_queries(self):
        response = self.client.get('/this-page-does-not-exist/')
        self.assertContains(response, 'Страница не найдена', status_code=404)
        self.assertTemplateUsed(response, 'error404.html')
        self.assertContains(response, 'noindex,follow', status_code=404)
        self.assertContains(response, reverse('home:main_page'), status_code=404)
        self.assertContains(response, reverse('courses:courses_home'), status_code=404)
        self.assertContains(response, 'data-error-animation', status_code=404)
