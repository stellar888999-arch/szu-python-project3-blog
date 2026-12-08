from django.db import models


class BlogPost(models.Model):
    """A blog post published on the site."""

    title = models.CharField(max_length=200)
    text = models.TextField()
    date_added = models.DateTimeField(auto_now_add=True)
    date_updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-date_added', '-id']

    def __str__(self):
        """Return a readable title summary for admin and shell output."""
        if len(self.title) > 50:
            return f"{self.title[:50]}..."
        return self.title
