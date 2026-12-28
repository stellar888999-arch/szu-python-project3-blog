from datetime import datetime, timezone as dt_timezone

from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import User
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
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

    def test_home_page_is_public_and_defaults_to_oldest_first(self):
        response = self.client.get(reverse('blogs:index'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['posts']), [self.older, self.newer])
        self.assertContains(response, 'First Post')
        self.assertContains(response, 'Second Post')
        self.assertNotContains(response, 'Edit Post')

    def test_home_page_supports_newest_first_and_handles_invalid_order(self):
        desc_response = self.client.get(reverse('blogs:index'), {'order': 'desc'})
        self.assertEqual(desc_response.status_code, 200)
        self.assertEqual(list(desc_response.context['posts']), [self.newer, self.older])

        invalid_response = self.client.get(reverse('blogs:index'), {'order': 'unknown'})
        self.assertEqual(invalid_response.status_code, 200)
        self.assertEqual(invalid_response.context['order'], 'asc')
        self.assertEqual(list(invalid_response.context['posts']), [self.older, self.newer])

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
    """Tests confirming Django Admin integration and active-staff access gates."""

    def setUp(self):
        self.admin = User.objects.create_superuser(
            username='admin',
            email='admin@example.com',
            password='AdminPassword123!',
        )
        self.regular = User.objects.create_user(
            username='regular_reader',
            password='RegularPassword123!',
        )
        self.inactive_staff = User.objects.create_user(
            username='inactive_staff',
            password='StaffPassword123!',
            is_staff=True,
            is_active=False,
        )

    def test_superuser_can_add_two_short_posts_via_admin_and_see_chronological_home(self):
        self.client.force_login(self.admin)
        changelist = self.client.get('/admin/blogs/blogpost/')
        self.assertEqual(changelist.status_code, 200)

        first_resp = self.client.post(
            '/admin/blogs/blogpost/add/',
            {
                'title': 'Admin Post One',
                'text': 'First short post created via Django Admin.',
                'owner': self.admin.id,
            },
            follow=True,
        )
        self.assertEqual(first_resp.status_code, 200)
        self.assertContains(first_resp, 'was added successfully')

        second_resp = self.client.post(
            '/admin/blogs/blogpost/add/',
            {
                'title': 'Admin Post Two',
                'text': 'Second short post created via Django Admin.',
                'owner': self.admin.id,
            },
            follow=True,
        )
        self.assertEqual(second_resp.status_code, 200)
        self.assertContains(second_resp, 'was added successfully')

        self.assertEqual(BlogPost.objects.filter(owner=self.admin).count(), 2)
        home_resp = self.client.get(reverse('blogs:index'))
        self.assertEqual(home_resp.status_code, 200)
        self.assertEqual(
            [post.title for post in home_resp.context['posts']],
            ['Admin Post One', 'Admin Post Two'],
        )

    def test_regular_and_inactive_staff_users_cannot_access_admin_changelist(self):
        self.client.force_login(self.regular)
        regular_resp = self.client.get('/admin/blogs/blogpost/')
        self.assertEqual(regular_resp.status_code, 302)
        self.assertIn('/admin/login/', regular_resp['Location'])

        self.client.force_login(self.inactive_staff)
        inactive_resp = self.client.get('/admin/blogs/blogpost/')
        self.assertEqual(inactive_resp.status_code, 302)
        self.assertIn('/admin/login/', inactive_resp['Location'])


class LegacyMigrationTests(TransactionTestCase):
    """Regression tests for upgrading 19-1 legacy BlogPost data across blogs.0002."""

    migrate_from = [
        ('blogs', '0001_initial'),
        ('auth', '0012_alter_user_first_name_max_length'),
    ]
    migrate_to = [('blogs', '0002_blogpost_owner')]

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        leaf_nodes = executor.loader.graph.leaf_nodes()
        executor.migrate(leaf_nodes)
        super().tearDown()

    def _migrate_to_0001(self):
        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_from)
        executor.loader.build_graph()
        return executor

    def test_migrate_0002_assigns_legacy_posts_to_non_id1_superuser_not_id1_regular_user(self):
        executor = self._migrate_to_0001()
        old_apps = executor.loader.project_state(self.migrate_from).apps
        OldUser = old_apps.get_model('auth', 'User')
        OldBlogPost = old_apps.get_model('blogs', 'BlogPost')

        OldUser.objects.create(
            id=1,
            username='regular_id1',
            password=make_password('RegularPass123!'),
            is_active=True,
            is_staff=False,
            is_superuser=False,
        )
        OldUser.objects.create(
            id=7,
            username='super_id7',
            password=make_password('SuperPass123!'),
            is_active=True,
            is_staff=True,
            is_superuser=True,
        )
        legacy_post = OldBlogPost.objects.create(
            title='Legacy 19-1 Post',
            text='Created before owner field existed.',
        )

        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_to)
        new_apps = executor.loader.project_state(self.migrate_to).apps
        NewBlogPost = new_apps.get_model('blogs', 'BlogPost')

        migrated = NewBlogPost.objects.get(pk=legacy_post.pk)
        self.assertEqual(migrated.title, 'Legacy 19-1 Post')
        self.assertEqual(migrated.owner_id, 7)

    def test_migrate_0002_without_admin_uses_disabled_unusable_fallback_account(self):
        executor = self._migrate_to_0001()
        old_apps = executor.loader.project_state(self.migrate_from).apps
        OldUser = old_apps.get_model('auth', 'User')
        OldBlogPost = old_apps.get_model('blogs', 'BlogPost')

        OldUser.objects.create(
            id=1,
            username='regular_only',
            password=make_password('RegularPass123!'),
            is_active=True,
            is_staff=False,
            is_superuser=False,
        )
        legacy_post = OldBlogPost.objects.create(
            title='Orphan Legacy Post',
            text='No superuser or staff account exists yet.',
        )

        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_to)
        new_apps = executor.loader.project_state(self.migrate_to).apps
        NewUser = new_apps.get_model('auth', 'User')
        NewBlogPost = new_apps.get_model('blogs', 'BlogPost')

        migrated = NewBlogPost.objects.get(pk=legacy_post.pk)
        self.assertNotEqual(migrated.owner_id, 1)
        fallback = NewUser.objects.get(pk=migrated.owner_id)
        self.assertFalse(fallback.is_active)
        self.assertFalse(fallback.is_staff)
        self.assertFalse(fallback.is_superuser)
        self.assertTrue(str(fallback.password).startswith('!'))

    def test_migrate_0002_on_empty_blogpost_table_creates_no_fallback_user(self):
        self._migrate_to_0001()
        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_to)
        new_apps = executor.loader.project_state(self.migrate_to).apps
        NewUser = new_apps.get_model('auth', 'User')
        NewBlogPost = new_apps.get_model('blogs', 'BlogPost')

        self.assertEqual(NewBlogPost.objects.count(), 0)
        self.assertEqual(NewUser.objects.count(), 0)
