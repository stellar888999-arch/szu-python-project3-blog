from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from .forms import BlogPostForm
from .models import BlogPost


def index(request):
    """Display all blog posts in chronological order (newest first by default)."""
    order = request.GET.get('order', 'desc')
    if order == 'asc':
        posts = BlogPost.objects.order_by('date_added', 'id')
    else:
        order = 'desc'
        posts = BlogPost.objects.order_by('-date_added', '-id')

    context = {
        'posts': posts,
        'order': order,
        'post_count': posts.count(),
    }
    return render(request, 'blogs/index.html', context)


def post_detail(request, post_id):
    """Display a single blog post in full."""
    post = get_object_or_404(BlogPost, id=post_id)
    return render(request, 'blogs/post_detail.html', {'post': post})


def new_post(request):
    """Create a new blog post via form submission."""
    if request.method != 'POST':
        form = BlogPostForm()
    else:
        form = BlogPostForm(data=request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Your new blog post has been published.')
            return redirect('blogs:index')

    return render(request, 'blogs/new_post.html', {'form': form})


def edit_post(request, post_id):
    """Edit an existing blog post."""
    post = get_object_or_404(BlogPost, id=post_id)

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
