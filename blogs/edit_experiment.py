"""Compare edit requests on the same post in an isolated test database."""
from unittest.mock import patch

from django.contrib.auth.models import User
from django.db import connection
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from .forms import BlogPostForm
from .models import BlogPost
from .views import _is_post_owner


class EditTrace(TestCase):
    def test_edit_stages(self):
        alice = User.objects.create_user("alice")
        bob = User.objects.create_user("bob")
        post = BlogPost.objects.create(owner=alice, title="Original", text="Body")
        url = reverse("blogs:edit_post", args=[post.id])
        initial_time = post.date_added
        print("user token length | status owner_checks forms updates")
        cases = [
            (bob, False, 200, (403, 0, 0, 0)),
            (bob, True, 200, (403, 1, 0, 0)),
            (alice, True, 201, (200, 1, 1, 0)),
            (alice, True, 200, (302, 1, 1, 1)),
        ]
        for user, token, length, expected in cases:
            with self.subTest(user=user.username, token=token, length=length):
                client = Client(enforce_csrf_checks=True)
                client.force_login(user)
                client.get(reverse("blogs:new_post"))
                data = {"title": "文" * length, "text": "Revised"}
                if token:
                    data["csrfmiddlewaretoken"] = client.cookies["csrftoken"].value
                with (patch("blogs.views._is_post_owner", wraps=_is_post_owner) as owner,
                      patch("blogs.views.BlogPostForm", wraps=BlogPostForm) as form,
                      CaptureQueriesContext(connection) as queries):
                    response = client.post(url, data)
                updates = sum(q["sql"].startswith('UPDATE "blogs_blogpost"') for q in queries)
                actual = response.status_code, owner.call_count, form.call_count, updates
                print(user.username, token, length, "|", *actual)
                self.assertEqual(actual, expected)
                if length == 201:
                    self.assertIn("title", response.context["form"].errors)
                post.refresh_from_db()
                self.assertEqual(post.owner_id, alice.pk)
                self.assertEqual(post.date_added, initial_time)
                self.assertEqual(post.title, data["title"] if expected[-1] else "Original")
                self.assertEqual(post.text, "Revised" if expected[-1] else "Body")
