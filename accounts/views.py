from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import ProfileForm, RegistrationForm

User = get_user_model()


def register(request):
    """Create an account and sign the new user in immediately."""
    if request.user.is_authenticated:
        return redirect("events:list")

    form = RegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, f"Welcome, {user.username}! Your account is ready.")
        return redirect("events:list")

    return render(request, "accounts/register.html", {"form": form})


@login_required
def profile(request):
    """Show the signed-in user's own profile, RSVPs and hosted events."""
    return _render_profile(request, request.user, is_self=True)


def public_profile(request, username):
    """Show any user's public profile."""
    profile_user = get_object_or_404(User, username=username)
    is_self = request.user.is_authenticated and request.user == profile_user
    return _render_profile(request, profile_user, is_self=is_self)


def _render_profile(request, profile_user, *, is_self):
    now = timezone.now()
    rsvps = (
        profile_user.rsvps.select_related("event", "event__category")
        .filter(event__date__gte=now)
        .order_by("event__date")
    )
    hosted = (
        profile_user.events.select_related("category")
        .order_by("-date")
    )
    context = {
        "profile_user": profile_user,
        "rsvps": rsvps,
        "hosted_events": hosted,
        "is_self": is_self,
    }
    return render(request, "accounts/profile.html", context)


@login_required
def edit_profile(request):
    form = ProfileForm(
        request.POST or None,
        request.FILES or None,
        instance=request.user,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Your profile has been updated.")
        return redirect("accounts:profile")
    return render(request, "accounts/edit_profile.html", {"form": form})
