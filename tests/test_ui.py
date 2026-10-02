import unittest
from unittest.mock import patch
from uuid import uuid4
from urllib.parse import urlsplit
from streamlit.testing.v1 import AppTest
from tests.test_api import app, TestClient


class UITests(unittest.TestCase):
    def run_page(self, page):
        with TestClient(app) as c:
            def get(url, **kwargs):
                kwargs.pop('timeout', None)
                parts = urlsplit(url)
                return c.get(parts.path + ('?' + parts.query if parts.query else ''), **kwargs)
            def post(url, **kwargs):
                kwargs.pop('timeout', None)
                return c.post(urlsplit(url).path, **kwargs)
            at = AppTest.from_file('frontend/app.py')
            at.session_state['learner_id'] = str(uuid4())
            at.session_state['user_level'] = 'L2'
            with patch('httpx.get', side_effect=get), patch('httpx.post', side_effect=post):
                at.run(timeout=15)
                if page:
                    at.switch_page(page).run(timeout=15)
                self.assertEqual(len(at.exception), 0, str(at.exception))
            return at

    def test_learning_and_video_pages_render(self):
        self.run_page(None)
        self.run_page('pages/02_进阶学习.py')

    def test_simulation_page_renders(self):
        self.run_page('pages/03_模拟判断.py')

    def test_decision_page_renders(self):
        self.run_page('pages/04_决策辅助.py')
