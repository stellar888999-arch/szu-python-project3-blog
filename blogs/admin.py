from django.contrib import admin

from .models import BlogPost


@admin.register(BlogPost)
class BlogPostAdmin(admin.ModelAdmin):
    """Admin configuration for inspecting and managing BlogPost entries."""

    list_display = ('id', 'title', 'owner', 'date_added', 'date_updated')
    list_filter = ('owner', 'date_added')
    search_fields = ('title', 'text', 'owner__username')
    ordering = ('-date_added', '-id')
    readonly_fields = ('date_added', 'date_updated')

    def get_changeform_initial_data(self, request):
        """Pre-select the currently signed-in admin user as default owner."""
        initial = super().get_changeform_initial_data(request)
        initial.setdefault('owner', request.user.pk)
        return initial
