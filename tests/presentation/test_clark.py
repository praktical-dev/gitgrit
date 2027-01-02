"""Clark, GitGrit's badger, is the face of the feedback chat."""
from django.test import TestCase
from django.urls import reverse
from model_bakery import baker


class TestClark(TestCase):
    def setUp(self):
        member = baker.make("app.Membership", role="owner", user__first_name="Ada")
        self.client.force_login(member.user)
        self.html = self.client.get(reverse("dashboard")).content.decode()

    def test_his_head_is_the_button_which_still_says_what_it_does(self):
        button = self.html.split('class="clark-button', 1)[0].rsplit("<button", 1)[1]
        self.assertIn('aria-label="Ask us anything"', button)
        self.assertIn("app/images/clark-face.webp", self.html)

    def test_he_introduces_himself_and_says_who_answers(self):
        window = self.html.split('id="feedback_modal"', 1)[1]
        self.assertIn("app/images/clark-leaning.webp", window)
        self.assertIn("Hi Ada, I'm Clark.", window)
        self.assertIn("We answer by email.", window)

    def test_the_docs_are_one_click_away_and_do_not_scroll_with_the_chat(self):
        above_the_chat = self.html.split('id="feedback_modal"', 1)[1].split('id="feedback-thread"', 1)[0]
        self.assertIn('href="https://gitgrit.dev/getting-started/quickstart/" target="_blank"', above_the_chat)
        self.assertIn("Read the docs", above_the_chat)
