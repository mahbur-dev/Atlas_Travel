"""WP06.1 — autocomplete endpoint for unified discovery."""

from __future__ import annotations

from django.conf import settings
from django.utils import translation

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
        language = (request.query_params.get("lang") or "").strip().lower()
        allowed = {code for code, _ in getattr(settings, "LANGUAGES", ())}
        if language and language not in allowed:
            language = ""
        if language:
            with translation.override(language):
                suggestions = self._build_suggestions(request)
        else:
            suggestions = self._build_suggestions(request)
        return Response({"data": suggestions, "meta": {"count": len(suggestions)}})

    def _build_suggestions(self, request):
        mode = (request.query_params.get("mode") or "").strip().lower()
        if mode == "trending":
            return trending_destinations()
        raw = request.query_params.get("q") or ""
        if not isinstance(raw, str):
            raw = ""
        return autocomplete_suggestions(raw.strip()[:MAX_QUERY_LENGTH])


class DiscoveryAPIView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(tags=["search"], summary="Unified discovery across all product types")
    def get(self, request):
        from django.core.paginator import Paginator
        from apps.core.search import unified_discovery

        query = (request.query_params.get("q") or "").strip()
        destination = (request.query_params.get("destination") or "").strip()
        product_type = (request.query_params.get("type") or "").strip()
        max_price = (request.query_params.get("max_price") or "").strip()
        duration = (request.query_params.get("duration") or "").strip()
        ordering = (request.query_params.get("ordering") or "featured").strip()

        results = unified_discovery(
            query=query,
            destination=destination,
            product_type=product_type,
            max_price=max_price,
            duration=duration,
            ordering=ordering,
        )
        paginator = Paginator(results, 24)
        page = paginator.get_page(request.query_params.get("page") or 1)
        return Response({
            "data": list(page.object_list),
            "meta": {
                "count": paginator.count,
                "page": page.number,
                "pages": paginator.num_pages,
            },
        })
