from django.db.models import Count, Q
from rest_framework import generics
from rest_framework.permissions import AllowAny

from apps.core.pagination import StandardPagination
from apps.core.response import EnvelopeResponse

from .models import Destination
from .serializers import DestinationDetailSerializer, DestinationSerializer
from .services import search_destinations


class DestinationListAPIView(generics.ListAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    pagination_class = StandardPagination
    serializer_class = DestinationSerializer
    throttle_scope = "search"

    def get_queryset(self):
        params = self.request.query_params
        domestic = params.get("domestic")
        domestic_flag = None
        if domestic in {"1", "true", "True"}:
            domestic_flag = True
        elif domestic in {"0", "false", "False"}:
            domestic_flag = False
        queryset = search_destinations(
            params.get("q", "").strip(),
            domestic=domestic_flag,
            category_slug=params.get("category", "").strip(),
        )
        country = params.get("country", "").strip()
        if country:
            queryset = queryset.filter(country__iso2__iexact=country)
        featured = params.get("featured")
        if featured in {"1", "true", "True"}:
            queryset = queryset.filter(is_featured=True)
        elif featured in {"0", "false", "False"}:
            queryset = queryset.filter(is_featured=False)
        return queryset.annotate(
            hotel_count=Count("hotels", filter=Q(hotels__status="ACTIVE"), distinct=True),
            package_count=Count("packages", filter=Q(packages__status="PUBLISHED"),
                                distinct=True),
        )


class DestinationDetailAPIView(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = DestinationDetailSerializer
    lookup_field = "slug"
    queryset = (
        Destination.objects.filter(is_active=True)
        .select_related("country", "city")
        .prefetch_related("categories", "attractions")
    )

    def retrieve(self, request, *args, **kwargs):
        return EnvelopeResponse(self.get_serializer(self.get_object()).data)
