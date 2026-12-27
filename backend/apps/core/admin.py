from django.contrib import admin
from django.http import HttpResponseRedirect
from django.urls import reverse

from .models import StoreSettings


@admin.register(StoreSettings)
class StoreSettingsAdmin(admin.ModelAdmin):
    """One row only: the menu item opens the form directly."""

    fieldsets = (
        ("ارسال", {"fields": ("shipping_cost", "free_shipping_over")}),
        ("پشتیبانی", {"fields": ("support_phone", "support_hours", "support_link", "address")}),
        ("اعتماد و قوانین", {
            "fields": ("enamad_link", "about", "terms", "return_policy"),
            "description": "هر بخشی که خالی باشد، در اپ نشان داده نمی‌شود.",
        }),
    )

    def has_add_permission(self, request):
        return super().has_add_permission(request) and not StoreSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        if StoreSettings.objects.exists():
            return HttpResponseRedirect(reverse("admin:core_storesettings_change", args=[1]))
        if self.has_add_permission(request):
            return HttpResponseRedirect(reverse("admin:core_storesettings_add"))
        return super().changelist_view(request, extra_context)
