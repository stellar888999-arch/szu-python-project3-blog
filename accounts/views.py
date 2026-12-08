from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.forms import UserCreationForm
from django.shortcuts import redirect, render


def register(request):
    """Register a new user account and sign them in immediately."""
    if request.user.is_authenticated:
        return redirect('blogs:index')

    if request.method != 'POST':
        form = UserCreationForm()
    else:
        form = UserCreationForm(data=request.POST)
        if form.is_valid():
            new_user = form.save()
            login(request, new_user)
            messages.success(
                request,
                f'Welcome, {new_user.username}! Your account is ready.',
            )
            return redirect('blogs:index')

    return render(request, 'registration/register.html', {'form': form})
