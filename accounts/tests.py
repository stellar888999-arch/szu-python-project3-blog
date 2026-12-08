from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse


class AccountsAuthTests(TestCase):
    """Tests for user registration, login, and POST-only logout flows."""

    def test_user_can_register_and_is_automatically_logged_in(self):
        response = self.client.post(
            reverse('accounts:register'),
            {
                'username': 'charlie',
                'password1': 'StrongPass2026!',
                'password2': 'StrongPass2026!',
            },
        )
        self.assertRedirects(response, reverse('blogs:index'))
        self.assertTrue(User.objects.filter(username='charlie').exists())
        self.assertIn('_auth_user_id', self.client.session)

    def test_register_rejects_mismatched_passwords(self):
        response = self.client.post(
            reverse('accounts:register'),
            {
                'username': 'charlie',
                'password1': 'StrongPass2026!',
                'password2': 'DifferentPass2026!',
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username='charlie').exists())

    def test_authenticated_user_visiting_register_is_redirected_home(self):
        user = User.objects.create_user(username='alice', password='StrongPass2026!')
        self.client.force_login(user)
        response = self.client.get(reverse('accounts:register'))
        self.assertRedirects(response, reverse('blogs:index'))

    def test_login_respects_next_redirect_and_logout_clears_session(self):
        User.objects.create_user(username='alice', password='StrongPass2026!')
        next_url = reverse('blogs:new_post')
        login_resp = self.client.post(
            reverse('accounts:login'),
            {
                'username': 'alice',
                'password': 'StrongPass2026!',
                'next': next_url,
            },
        )
        self.assertRedirects(login_resp, next_url)
        self.assertIn('_auth_user_id', self.client.session)

        logout_resp = self.client.post(reverse('accounts:logout'))
        self.assertRedirects(logout_resp, reverse('blogs:index'))
        self.assertNotIn('_auth_user_id', self.client.session)
