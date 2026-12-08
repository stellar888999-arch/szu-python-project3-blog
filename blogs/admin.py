from django.contrib import admin

from .models import BlogPost


@admin.register(BlogPost)
class BlogPostAdmin(admin.ModelAdmin):
    """Admin configuration for inspecting and managing BlogPost entries."""

    list_display = ('id', 'title', 'date_added', 'date_updated')
    list_filter = ('date_added',)
    search_fields = ('title', 'text')
    ordering = ('-date_added', '-id')
    readonly_fields = ('date_added', 'date_updated')
