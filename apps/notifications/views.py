"""In-app notification centre (WP-05.6)."""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.utils.translation import gettext as _
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import Notification


@login_required
def inbox(request):
    notifications = Notification.objects.filter(user=request.user).order_by("-created_at")
    unread = notifications.filter(is_read=False).count()
    return render(request, "notifications/inbox.html", {
        "notifications": notifications[:50],
        "unread_count": unread,
    })


@login_required
@require_POST
def mark_read(request, pk):
    notification = get_object_or_404(Notification, pk=pk, user=request.user)
    notification.mark_read()
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({"ok": True})
    return redirect("notifications:inbox")


@login_required
@require_POST
def mark_all_read(request):
    Notification.objects.filter(user=request.user, is_read=False).update(
        is_read=True, read_at=__import__("django.utils.timezone", fromlist=["now"]).now()
    )
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({"ok": True})
    return redirect("notifications:inbox")


@login_required
def preferences(request):
    from .models import NotificationPreference, NotificationChannel

    if request.method == "POST":
        for channel, _channel_label in NotificationChannel.choices:
            for event in ["booking.created", "booking.confirmed", "booking.cancelled",
                          "payment.pending", "payment.succeeded",
                          "refund.initiated", "refund.completed"]:
                key = f"{channel}__{event}"
                enabled = request.POST.get(key) == "on"
                NotificationPreference.objects.update_or_create(
                    user=request.user, channel=channel, event_type=event,
                    defaults={"enabled": enabled},
                )
        # SW-05: saving is silent; confirm the change on the page the user lands on.
        messages.success(request, _("Your notification preferences have been saved."))
        return redirect("notifications:preferences")

    pref_map = {
        (p.channel, p.event_type): p.enabled
        for p in NotificationPreference.objects.filter(user=request.user)
    }
    events = ["booking.created", "booking.confirmed", "booking.cancelled",
              "payment.pending", "payment.succeeded",
              "refund.initiated", "refund.completed"]
    rows = []
    for channel, _label in NotificationChannel.choices:
        for event in events:
            rows.append({
                "channel": channel, "event": event,
                "checked": pref_map.get((channel, event), channel in ("email", "inapp")),
            })
    return render(request, "notifications/preferences.html", {
        "rows": rows,
    })