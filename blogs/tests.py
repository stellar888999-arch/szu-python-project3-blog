from datetime import datetime, timezone as dt_timezone

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import BlogPost


class BlogPostModelTests(TestCase):
    """Tests for BlogPost fields, string representation, and cascade behavior."""

    def setUp(self):
        self.user = User.objects.create_user(username='alice', password='TestPassword123!')

    def test_str_returns_full_short_title_and_truncates_long_title(self):
        short_post = BlogPost.objects.create(
            title='Short Title',
            text='Body text',
            owner=self.user,
        )
        long_title = 'A' * 65
        long_post = BlogPost.objects.create(
            title=long_title,
            text='Body text',
            owner=self.user,
        )
        self.assertEqual(str(short_post), 'Short Title')
        self.assertEqual(str(long_post), f"{'A' * 50}...")

    def test_deleting_owner_cascades_to_posts(self):
        BlogPost.objects.create(title='Owned Post', text='Content', owner=self.user)
        self.assertEqual(BlogPost.objects.count(), 1)
        self.user.delete()
        self.assertEqual(BlogPost.objects.count(), 0)


class PublicBlogViewsTests(TestCase):
    """Tests for public readability and chronological ordering."""

    def setUp(self):
        self.alice = User.objects.create_user(username='alice', password='TestPassword123!')
        self.bob = User.objects.create_user(username='bob', password='TestPassword123!')
        self.older = BlogPost.objects.create(
            title='First Post',
            text='Published first.',
            owner=self.alice,
        )
        self.newer = BlogPost.objects.create(
            title='Second Post',
            text='Published second.',
            owner=self.bob,
        )
        BlogPost.objects.filter(pk=self.older.pk).update(
            date_added=datetime(2026, 12, 1, 8, 0, tzinfo=dt_timezone.utc),
        )
        BlogPost.objects.filter(pk=self.newer.pk).update(
            date_added=datetime(2026, 12, 2, 8, 0, tzinfo=dt_timezone.utc),
        )

    def test_home_page_is_public_and_defaults_to_newest_first(self):
        response = self.client.get(reverse('blogs:index'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['posts']), [self.newer, self.older])
        self.assertContains(response, 'First Post')
        self.assertContains(response, 'Second Post')
        self.assertNotContains(response, 'Edit Post')

    def test_home_page_supports_oldest_first_and_handles_invalid_order(self):
        asc_response = self.client.get(reverse('blogs:index'), {'order': 'asc'})
        self.assertEqual(asc_response.status_code, 200)
        self.assertEqual(list(asc_response.context['posts']), [self.older, self.newer])

        invalid_response = self.client.get(reverse('blogs:index'), {'order': 'unknown'})
        self.assertEqual(invalid_response.status_code, 200)
        self.assertEqual(invalid_response.context['order'], 'desc')
        self.assertEqual(list(invalid_response.context['posts']), [self.newer, self.older])

    def test_post_detail_is_public_and_missing_post_returns_404(self):
        ok_resp = self.client.get(reverse('blogs:post_detail', args=[self.older.id]))
        self.assertEqual(ok_resp.status_code, 200)
        self.assertContains(ok_resp, 'First Post')

        missing_resp = self.client.get(reverse('blogs:post_detail', args=[99999]))
        self.assertEqual(missing_resp.status_code, 404)

    def test_xss_payload_is_auto_escaped_in_rendered_html(self):
        xss_post = BlogPost.objects.create(
            title="<script>alert('title')</script>",
            text="<img src=x onerror=alert('body')>",
            owner=self.alice,
        )
        response = self.client.get(reverse('blogs:post_detail', args=[xss_post.id]))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "<script>alert('title')</script>")
        self.assertContains(response, '&lt;script&gt;alert(&#x27;title&#x27;)&lt;/script&gt;')


class AuthenticatedBlogCrudTests(TestCase):
    """Tests for creating and editing posts by authenticated owners."""

    def setUp(self):
        self.alice = User.objects.create_user(username='alice', password='TestPassword123!')
        self.bob = User.objects.create_user(username='bob', password='TestPassword123!')
        self.alice_post = BlogPost.objects.create(
            title='Alice Original',
            text='Original content.',
            owner=self.alice,
        )

    def test_anonymous_user_is_redirected_from_new_and_edit_views(self):
        new_url = reverse('blogs:new_post')
        edit_url = reverse('blogs:edit_post', args=[self.alice_post.id])

        resp_new_get = self.client.get(new_url)
        self.assertRedirects(resp_new_get, f"{reverse('accounts:login')}?next={new_url}")

        resp_new_post = self.client.post(new_url, {'title': 'Anon', 'text': 'Blocked'})
        self.assertRedirects(resp_new_post, f"{reverse('accounts:login')}?next={new_url}")
        self.assertEqual(BlogPost.objects.count(), 1)

        resp_edit_get = self.client.get(edit_url)
        self.assertRedirects(resp_edit_get, f"{reverse('accounts:login')}?next={edit_url}")

        resp_edit_post = self.client.post(edit_url, {'title': 'Hacked', 'text': 'No'})
        self.assertRedirects(resp_edit_post, f"{reverse('accounts:login')}?next={edit_url}")
        self.alice_post.refresh_from_db()
        self.assertEqual(self.alice_post.title, 'Alice Original')

    def test_registered_user_can_create_post_and_owner_cannot_be_spoofed(self):
        self.client.force_login(self.alice)
        response = self.client.post(
            reverse('blogs:new_post'),
            {
                'title': '  New Clean Title  ',
                'text': '  Fresh post body.  ',
                'owner': self.bob.id,  # Attempted owner spoofing must be ignored
            },
        )
        self.assertRedirects(response, reverse('blogs:index'))
        created = BlogPost.objects.get(title='New Clean Title')
        self.assertEqual(created.text, 'Fresh post body.')
        self.assertEqual(created.owner, self.alice)

    def test_whitespace_only_submission_is_rejected(self):
        self.client.force_login(self.alice)
        response = self.client.post(
            reverse('blogs:new_post'),
            {'title': '    ', 'text': '   \n\t  '},
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['form'].errors)
        self.assertEqual(BlogPost.objects.count(), 1)

    def test_owner_can_view_prefilled_form_and_edit_own_post(self):
        self.client.force_login(self.alice)
        edit_url = reverse('blogs:edit_post', args=[self.alice_post.id])

        get_resp = self.client.get(edit_url)
        self.assertEqual(get_resp.status_code, 200)
        self.assertContains(get_resp, 'Alice Original')

        original_date_added = self.alice_post.date_added
        post_resp = self.client.post(
            edit_url,
            {'title': 'Alice Updated', 'text': 'Updated body text.'},
        )
        self.assertRedirects(post_resp, reverse('blogs:index'))

        self.alice_post.refresh_from_db()
        self.assertEqual(self.alice_post.title, 'Alice Updated')
        self.assertEqual(self.alice_post.text, 'Updated body text.')
        self.assertEqual(self.alice_post.owner, self.alice)
        self.assertEqual(self.alice_post.date_added, original_date_added)


class OwnershipSecurityTests(TestCase):
    """Tests enforcing 19-5 per-user ownership protection before form processing."""

    def setUp(self):
        self.alice = User.objects.create_user(username='alice', password='TestPassword123!')
        self.bob = User.objects.create_user(username='bob', password='TestPassword123!')
        self.admin = User.objects.create_superuser(
            username='admin',
            email='admin@example.com',
            password='AdminPassword123!',
        )
        self.alice_post = BlogPost.objects.create(
            title='Alice Protected Post',
            text='Only Alice may edit this.',
            owner=self.alice,
        )
        self.bob_post = BlogPost.objects.create(
            title='Bob Post',
            text='Bob owns this post.',
            owner=self.bob,
        )

    def test_other_user_gets_403_on_edit_get_without_rendering_form(self):
        self.client.force_login(self.bob)
        response = self.client.get(reverse('blogs:edit_post', args=[self.alice_post.id]))
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'Permission Denied', status_code=403)
        self.assertNotContains(response, 'Save Changes', status_code=403)

    def test_other_user_post_attack_is_blocked_before_form_processing(self):
        self.client.force_login(self.bob)
        response = self.client.post(
            reverse('blogs:edit_post', args=[self.alice_post.id]),
            {'title': 'Tampered Title', 'text': 'Tampered Body'},
        )
        self.assertEqual(response.status_code, 403)
        self.alice_post.refresh_from_db()
        self.assertEqual(self.alice_post.title, 'Alice Protected Post')
        self.assertEqual(self.alice_post.text, 'Only Alice may edit this.')

    def test_non_owner_superuser_is_also_blocked_in_front_end_edit_view(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse('blogs:edit_post', args=[self.alice_post.id]),
            {'title': 'Admin Front-End Edit', 'text': 'Blocked here'},
        )
        self.assertEqual(response.status_code, 403)
        self.alice_post.refresh_from_db()
        self.assertEqual(self.alice_post.title, 'Alice Protected Post')

    def test_index_only_shows_edit_link_for_owned_posts(self):
        self.client.force_login(self.bob)
        response = self.client.get(reverse('blogs:index'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse('blogs:edit_post', args=[self.bob_post.id]))
        self.assertNotContains(response, reverse('blogs:edit_post', args=[self.alice_post.id]))


class BlogAdminTests(TestCase):
    """Tests confirming Django Admin integration for superuser post creation."""

    def setUp(self):
        self.admin = User.objects.create_superuser(
            username='admin',
            email='admin@example.com',
            password='AdminPassword123!',
        )

    def test_superuser_can_add_blog_post_via_admin_site(self):
        self.client.force_login(self.admin)
        changelist = self.client.get('/admin/blogs/blogpost/')
        self.assertEqual(changelist.status_code, 200)

        add_resp = self.client.post(
            '/admin/blogs/blogpost/add/',
            {
                'title': 'Admin Created Post',
                'text': 'Published via Django admin interface.',
                'owner': self.admin.id,
            },
        )
        self.assertEqual(add_resp.status_code, 302)
        self.assertTrue(BlogPost.objects.filter(title='Admin Created Post', owner=self.admin).exists())
