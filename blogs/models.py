from django.contrib.auth.models import User
from django.db import models


class BlogPost(models.Model):
    """A blog post published by a registered user."""

    title = models.CharField(max_length=200)
    text = models.TextField()
    date_added = models.DateTimeField(auto_now_add=True)
    date_updated = models.DateTimeField(auto_now=True)
    owner = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='blog_posts',
    )

    class Meta:
        ordering = ['-date_added', '-id']

    def __str__(self):
        """Return a readable title summary for admin and shell output."""
        if len(self.title) > 50:
            return f"{self.title[:50]}..."
        return self.title
