"""WP06.1 — autocomplete endpoint for unified discovery."""

from __future__ import annotations

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.search import (
    MAX_QUERY_LENGTH,
    autocomplete_suggestions,
    trending_destinations,
)
from apps.core.throttling import WindowedScopedRateThrottle


class AutocompleteSuggestionSerializer(serializers.Serializer):
    kind = serializers.CharField()
    name = serializers.CharField()
    slug = serializers.CharField()
    url = serializers.CharField()
    subtitle = serializers.CharField(allow_blank=True)


class AutocompleteMetaSerializer(serializers.Serializer):
    count = serializers.IntegerField()


class AutocompleteResponseSerializer(serializers.Serializer):
    data = AutocompleteSuggestionSerializer(many=True)
    meta = AutocompleteMetaSerializer()


class AutocompleteAPIView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [WindowedScopedRateThrottle]
    throttle_scope = "search"

    @extend_schema(
        parameters=[
            OpenApiParameter("q", OpenApiTypes.STR, OpenApiParameter.QUERY,
                             description="Search query. At least 2 characters."),
            OpenApiParameter("mode", OpenApiTypes.STR, OpenApiParameter.QUERY,
                             description="Use 'trending' for the five trending active destinations."),
        ],
        responses={200: AutocompleteResponseSerializer},
        tags=["search"],
        summary="Autocomplete destinations, packages, hotels, activities and guides",
    )
    def get(self, request):
        mode = (request.query_params.get("mode") or "").strip().lower()
        if mode == "trending":
            suggestions = trending_destinations()
        else:
            raw = request.query_params.get("q") or ""
            if not isinstance(raw, str):
                raw = ""
            suggestions = autocomplete_suggestions(raw.strip()[:MAX_QUERY_LENGTH])
        return Response({"data": suggestions, "meta": {"count": len(suggestions)}})
