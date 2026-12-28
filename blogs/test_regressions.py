"""Regression checks for chronological reading, author checks and demo startup."""
from io import StringIO
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse

from .models import BlogPost


class BlogBoundaryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.author = User.objects.create_user("author")
        cls.other = User.objects.create_user("reader")
        cls.first = BlogPost.objects.create(owner=cls.author, title="First", text="Original")
        cls.second = BlogPost.objects.create(owner=cls.other, title="Second", text="Another")
        cls.edit = reverse("blogs:edit_post", args=[cls.first.pk])

    def test_equal_timestamps_and_single_query(self):
        BlogPost.objects.update(date_added=self.first.date_added)
        for order, expected in [("asc", [self.first, self.second]),
                                ("desc", [self.second, self.first])]:
            with self.subTest(order=order), self.assertNumQueries(1):
                response = self.client.get("/", {"order": order})
                self.assertEqual(list(response.context["posts"]), expected)
                self.assertEqual(response.context["post_count"], 2)

    def test_anonymous_empty_archive(self):
        BlogPost.objects.all().delete()
        self.assertContains(self.client.get("/"), "No posts yet")

    def test_denied_before_form_construction(self):
        self.client.force_login(self.other)
        with patch("blogs.views.BlogPostForm") as form:
            self.assertEqual(self.client.get(self.edit).status_code, 403)
            response = self.client.post(self.edit, {"title": "Changed", "text": "Changed"})
            self.assertEqual(response.status_code, 403)
            form.assert_not_called()
        before = self.first.date_updated
        self.first.refresh_from_db()
        self.assertEqual(self.first.date_updated, before)
        self.assertEqual(self.first.owner_id, self.author.pk)

    def test_title_length_boundary_and_failed_edit(self):
        self.client.force_login(self.author)
        url = reverse("blogs:new_post")
        self.assertEqual(self.client.post(url, {"title": "文"*200, "text": "OK"}).status_code, 302)
        for title, body in [("文"*201, "body"), ("valid", "   "), (" ", "body")]:
            response = self.client.post(self.edit, {"title": title, "text": body})
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.context["form"].errors)
            self.first.refresh_from_db()
            self.assertEqual((self.first.title, self.first.text), ("First", "Original"))
        self.assertEqual(BlogPost.objects.count(), 3)

    def test_edit_preserves_owner_even_if_post_contains_owner(self):
        self.client.force_login(self.author)
        result = self.client.post(self.edit, {"title": "修改", "text": "完成", "owner": self.other.pk})
        self.assertRedirects(result, "/")
        self.first.refresh_from_db()
        self.assertEqual((self.first.owner_id, self.first.title), (self.author.pk, "修改"))

    def test_missing_edit_and_unsupported_methods(self):
        self.client.force_login(self.author)
        self.assertEqual(self.client.get(reverse("blogs:edit_post", args=[99999])).status_code, 404)
        self.assertEqual(self.client.delete(self.edit).status_code, 405)
        self.assertEqual(self.client.put(reverse("blogs:new_post")).status_code, 405)
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)
        self.assertEqual(BlogPost.objects.count(), 2)

    def test_csrf_on_write_routes(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.author)
        for url in (self.edit, reverse("blogs:new_post")):
            response = client.post(url, {"title": "Changed", "text": "Changed"})
            self.assertEqual(response.status_code, 403)
        self.first.refresh_from_db()
        self.assertEqual(self.first.title, "First")
        self.assertEqual(BlogPost.objects.count(), 2)

    def test_active_staff_without_model_permission(self):
        staff = User.objects.create_user("staff", is_staff=True)
        self.client.force_login(staff)
        self.assertEqual(self.client.get("/admin/").status_code, 200)
        self.assertEqual(self.client.get("/admin/blogs/blogpost/").status_code, 403)
        self.assertEqual(self.client.get("/admin/blogs/blogpost/add/").status_code, 403)


class DemoTests(TestCase):
    def test_relaunch_preserves_renamed_posts(self):
        call_command("seed_demo", stdout=StringIO())
        self.assertEqual((User.objects.count(), BlogPost.objects.count()), (3, 4))
        self.assertTrue(User.objects.get(username="admin").is_superuser)
        post = BlogPost.objects.first()
        post.title = "Revised"
        post.save()
        call_command("seed_demo", stdout=StringIO())
        self.assertEqual((User.objects.count(), BlogPost.objects.count()), (3, 4))
        self.assertEqual(BlogPost.objects.get(pk=post.pk).title, "Revised")

    def test_existing_user_database_is_left_alone(self):
        User.objects.create_user("reader")
        call_command("seed_demo", stdout=StringIO())
        self.assertEqual((User.objects.count(), BlogPost.objects.count()), (1, 0))

