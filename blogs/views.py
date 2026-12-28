from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_http_methods, require_safe
from django.shortcuts import get_object_or_404, redirect, render

from .forms import BlogPostForm
from .models import BlogPost


def _is_post_owner(post, user):
    """Return True only when the authenticated user owns the given post."""
    return user.is_authenticated and post.owner_id == user.id


@require_safe
def index(request):
    """Public home page showing all posts in chronological order."""
    # Chronological by default, with a deterministic tie-break for equal timestamps.
    order = 'desc' if request.GET.get('order') == 'desc' else 'asc'
    posts = BlogPost.objects.select_related('owner').order_by('date_added', 'id')
    if order == 'desc':
        posts = posts.reverse()

    # The template displays every row, so reuse this queryset's cache for the count.
    context = {'posts': posts, 'order': order, 'post_count': len(posts)}
    return render(request, 'blogs/index.html', context)


@require_safe
def post_detail(request, post_id):
    """Public detail view for reading a single blog post."""
    post = get_object_or_404(BlogPost.objects.select_related('owner'), id=post_id)
    return render(request, 'blogs/post_detail.html', {'post': post})


@login_required
@require_http_methods(["GET", "HEAD", "POST"])
def new_post(request):
    """Allow registered users to create a new blog post bound to their account."""
    if request.method != 'POST':
        form = BlogPostForm()
    else:
        form = BlogPostForm(data=request.POST)
        if form.is_valid():
            post = form.save(commit=False)
            post.owner = request.user
            post.save()
            messages.success(request, 'Your new blog post has been published.')
            return redirect('blogs:index')

    return render(request, 'blogs/new_post.html', {'form': form})


@login_required
@require_http_methods(["GET", "HEAD", "POST"])
def edit_post(request, post_id):
    """Allow a registered user to edit only their own existing blog post."""
    post = get_object_or_404(BlogPost.objects.select_related('owner'), id=post_id)

    # Verify ownership strictly before instantiating or processing any form.
    if not _is_post_owner(post, request.user):
        return render(
            request,
            '403.html',
            {
                'post': post,
                'error_message': (
                    f'Access denied: only @{post.owner.username} can edit this post.'
                ),
            },
            status=403,
        )

    if request.method != 'POST':
        form = BlogPostForm(instance=post)
    else:
        form = BlogPostForm(instance=post, data=request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Your changes have been saved.')
            return redirect('blogs:index')

    context = {'post': post, 'form': form}
    return render(request, 'blogs/edit_post.html', context)
