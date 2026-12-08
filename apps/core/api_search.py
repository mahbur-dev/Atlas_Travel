"""WP06.1 — autocomplete endpoint for unified discovery."""

from __future__ import annotations

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.search import MIN_AUTOCOMPLETE_CHARS, autocomplete_suggestions
from apps.core.throttling import WindowedScopedRateThrottle


class AutocompleteSuggestionSerializer(serializers.Serializer):
    kind = serializers.CharField()
    name = serializers.CharField()
    slug = serializers.CharField()
    url = serializers.CharField()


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
        parameters=[OpenApiParameter("q", OpenApiTypes.STR, OpenApiParameter.QUERY,
                                    description="At least 2 characters.")],
        responses={200: AutocompleteResponseSerializer},
        tags=["search"],
        summary="Autocomplete destinations, packages and hotels",
    )
    def get(self, request):
        query = request.query_params.get("q", "")
        suggestions = autocomplete_suggestions(query)
        return Response({"data": suggestions, "meta": {"count": len(suggestions)}})
