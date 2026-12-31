from django.contrib import admin

from .models import DemoCustomerProfile, ExperienceImage, TravellerExperience


@admin.register(DemoCustomerProfile)
class DemoCustomerProfileAdmin(admin.ModelAdmin):
    list_display = ("name", "country", "travel_style", "is_featured", "is_demo", "created_at")
    list_filter = ("travel_style", "is_featured", "country")
    search_fields = ("name", "country", "bio", "experience_summary")
    filter_horizontal = ("visited_destinations",)


@admin.register(TravellerExperience)
class TravellerExperienceAdmin(admin.ModelAdmin):
    list_display = ("title", "profile", "destination", "travel_type", "is_featured", "is_demo", "created_at")
    list_filter = ("travel_type", "is_featured", "destination")
    search_fields = ("title", "story", "profile__name")


@admin.register(ExperienceImage)
class ExperienceImageAdmin(admin.ModelAdmin):
    list_display = ("experience", "display_order", "created_at")
