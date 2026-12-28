"""Compare identical anonymous homepage renders in a temporary Django test DB."""
from django.contrib.auth.models import User
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from unittest.mock import patch

from .models import BlogPost


class HomepageQueries(TestCase):
    def test_related_author_queries(self):
        author = User.objects.create_user("writer")
        for count in (2, 20, 100):
            BlogPost.objects.all().delete()
            BlogPost.objects.bulk_create([
                BlogPost(owner=author, title=f"Post {i:03}", text="a" * 100)
                for i in range(count)
            ])
            # Control: omit the JOIN, leaving the view and template unchanged.
            with patch.object(BlogPost.objects, "select_related",
                              return_value=BlogPost.objects.all()):
                with CaptureQueriesContext(connection) as lazy:
                    baseline = self.client.get("/")
            with CaptureQueriesContext(connection) as joined:
                result = self.client.get("/")
            self.assertEqual(result.status_code, 200)
            self.assertEqual(baseline.content, result.content)
            self.assertEqual(len(lazy), count + 1)
            self.assertEqual(len(joined), 1)
            print(f"posts={count} lazy={len(lazy)} joined={len(joined)} "
                  f"bytes={len(result.content)} identical=True")
