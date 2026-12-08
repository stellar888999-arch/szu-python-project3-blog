from datetime import datetime, timezone as dt_timezone

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from blogs.models import BlogPost

DEMO_USERS = [
    ('admin', 'AdminPass2026!', 'admin@example.com', True),
    ('alice', 'AlicePass2026!', 'alice@example.com', False),
    ('bob', 'BobPass2026!', 'bob@example.com', False),
]

DEMO_POSTS = [
    (
        'Welcome to Our Course Blog',
        (
            'This initial post was created by the site administrator to verify '
            'the Django BlogPost model, SQLite persistence, and chronological listing.'
        ),
        'admin',
        datetime(2026, 12, 5, 1, 0, tzinfo=dt_timezone.utc),
    ),
    (
        'Notes on Django Models and Migrations',
        (
            'Defining BlogPost with title, text, date_added, and an owner ForeignKey '
            'keeps schema evolution reproducible across fresh SQLite databases.'
        ),
        'admin',
        datetime(2026, 12, 6, 6, 30, tzinfo=dt_timezone.utc),
    ),
    (
        'Building Forms for Creating and Editing Posts',
        (
            'Using ModelForm with custom strip validation prevents blank titles or '
            'whitespace-only entries while keeping create and edit templates consistent.'
        ),
        'alice',
        datetime(2026, 12, 7, 2, 15, tzinfo=dt_timezone.utc),
    ),
    (
        'Testing Access Control in Protected Blog Views',
        (
            'All blog posts stay publicly readable, but @login_required and an '
            'explicit pre-form ownership check ensure users can only edit their own posts.'
        ),
        'bob',
        datetime(2026, 12, 8, 1, 45, tzinfo=dt_timezone.utc),
    ),
]


class Command(BaseCommand):
    help = 'Seed local development superuser, demo authors, and chronological sample posts.'

    def handle(self, *args, **options):
        users = {}
        for username, password, email, is_super in DEMO_USERS:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={'email': email},
            )
            if created:
                user.set_password(password)
                if is_super:
                    user.is_staff = True
                    user.is_superuser = True
                user.save()
                role = 'superuser' if is_super else 'user'
                self.stdout.write(f'Created demo {role}: {username}')
            else:
                self.stdout.write(f'Reused existing user: {username}')
            users[username] = user

        created_posts = 0
        for title, text, username, timestamp in DEMO_POSTS:
            post, created = BlogPost.objects.get_or_create(
                title=title,
                owner=users[username],
                defaults={'text': text},
            )
            if created:
                BlogPost.objects.filter(pk=post.pk).update(
                    date_added=timestamp,
                    date_updated=timestamp,
                )
                created_posts += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'Demo data ready: {User.objects.count()} users, '
                f'{BlogPost.objects.count()} posts ({created_posts} newly created).'
            )
        )
