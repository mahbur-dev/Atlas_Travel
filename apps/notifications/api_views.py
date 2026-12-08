from __future__ import annotations

from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.pagination import StandardPagination

from .models import Notification
from .api_serializers import NotificationSerializer


class NotificationListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: NotificationSerializer(many=True)}, tags=["notifications"],
                   summary="List the caller's notifications")
    def get(self, request):
        qs = Notification.objects.filter(user=request.user).order_by("-created_at")
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(
            NotificationSerializer(page, many=True).data
        )


class NotificationUnreadCountAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: dict}, tags=["notifications"], summary="Unread notification count")
    def get(self, request):
        count = Notification.objects.filter(user=request.user, is_read=False).count()
        return Response({"data": {"unread": count}, "meta": {}})


class NotificationMarkReadAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={200: NotificationSerializer}, tags=["notifications"],
                   summary="Mark a notification read")
    def post(self, request, pk: int):
        notification = get_object_or_404(Notification, pk=pk, user=request.user)
        notification.mark_read()
        return Response({"data": NotificationSerializer(notification).data, "meta": {}})


class NotificationMarkAllReadAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={200: dict}, tags=["notifications"],
                   summary="Mark all notifications read")
    def post(self, request):
        from django.utils import timezone

        Notification.objects.filter(user=request.user, is_read=False).update(
            is_read=True, read_at=timezone.now()
        )
        return Response({"data": {"ok": True}, "meta": {}})