import csv

from django import forms
from django.contrib import admin, messages
from django.http import HttpResponse
from django.utils import timezone

from . import services
from .models import Address, CartItem, Order, OrderItem, Payment


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    can_delete = False
    fields = ("product_name", "variant_label", "unit_price", "quantity")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


class PaymentInline(admin.TabularInline):
    model = Payment
    extra = 0
    can_delete = False
    fields = ("gateway", "amount", "status", "ref_id", "card_pan", "created_at", "verified_at")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


class RefundFilter(admin.SimpleListFilter):
    title = "استرداد وجه"
    parameter_name = "refund"

    def lookups(self, request, model_admin):
        return (("needed", "در انتظار استرداد"), ("done", "انجام‌شده"))

    def queryset(self, request, queryset):
        cancelled_after_payment = queryset.filter(status=Order.Status.CANCELLED, paid_at__isnull=False)
        if self.value() == "needed":
            return cancelled_after_payment.filter(refund_ref="")
        if self.value() == "done":
            return cancelled_after_payment.exclude(refund_ref="")
        return queryset


class OrderAdminForm(forms.ModelForm):
    """Offers only the next allowed statuses, so an order cannot skip payment or come back from 'delivered'."""

    class Meta:
        model = Order
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "status" in self.fields:  # absent for view-only staff
            current = Order.Status(self.instance.status)
            allowed = (current, *services.STAFF_TRANSITIONS.get(current, ()))
            self.fields["status"].choices = [(s.value, s.label) for s in allowed]


def _csv_safe(value):
    """Customer text starting with = + - @ would run as a formula in Excel."""
    text = str(value)
    return f"'{text}" if text[:1] in "=+-@\t\r" and text else text


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("number", "recipient_name", "city", "total", "status", "created_at", "paid_at")
    list_filter = ("status", RefundFilter, "province")
    form = OrderAdminForm
    actions = ("mark_processing", "mark_shipped", "mark_delivered", "export_csv")
    search_fields = ("number", "recipient_name", "recipient_phone", "user__phone", "tracking_code")
    date_hierarchy = "created_at"
    inlines = (OrderItemInline, PaymentInline)
    readonly_fields = ("number", "user", "subtotal", "shipping_cost", "total", "reserved_until", "paid_at", "created_at")
    fieldsets = (
        (None, {"fields": ("number", "user", "status", "tracking_code", "refund_ref")}),
        ("ارسال", {"fields": ("recipient_name", "recipient_phone", "province", "city", "address", "postal_code", "note")}),
        ("مبالغ (تومان)", {"fields": ("subtotal", "shipping_cost", "total")}),
        ("زمان‌ها", {"fields": ("created_at", "reserved_until", "paid_at")}),
    )

    def has_add_permission(self, request):
        return False  # orders are only created by customers through checkout

    def has_delete_permission(self, request, obj=None):
        return False  # financial record: cancel instead (deleting would also lose the reserved stock)

    def save_model(self, request, obj, form, change):
        """Other fields are saved as usual; a status change goes through the service (stock, notification)."""
        others = [f for f in form.changed_data if f != "status"]
        if others:
            obj.save(update_fields=[*others, "updated_at"])
        if "status" not in form.changed_data:
            return
        try:
            services.change_status(obj, obj.status)
        except services.OrderError as exc:  # changed by someone else, or paid/expired, since the form was opened
            self.message_user(request, str(exc), messages.ERROR)
            return
        if obj.needs_refund:
            self.message_user(
                request, f"سفارش {obj.number} پرداخت شده بود. مبلغ را به مشتری برگردانید و کد پیگیری استرداد را ثبت کنید.",
                messages.WARNING,
            )

    def _advance(self, request, queryset, new_status):
        done, failed = 0, []
        for order in queryset:
            try:
                services.change_status(order, new_status)
                done += 1
            except services.OrderError:
                failed.append(order.number)
        if done:
            self.message_user(request, f"وضعیت {done} سفارش به «{new_status.label}» تغییر کرد.", messages.SUCCESS)
        if failed:
            self.message_user(request, "این سفارش‌ها در مرحله‌ی قبل نبودند و تغییر نکردند: " + "، ".join(failed), messages.WARNING)

    @admin.action(description="شروع آماده‌سازی", permissions=["change"])
    def mark_processing(self, request, queryset):
        self._advance(request, queryset, Order.Status.PROCESSING)

    @admin.action(description="ارسال شد", permissions=["change"])
    def mark_shipped(self, request, queryset):
        self._advance(request, queryset, Order.Status.SHIPPED)

    @admin.action(description="تحویل شد", permissions=["change"])
    def mark_delivered(self, request, queryset):
        self._advance(request, queryset, Order.Status.DELIVERED)

    @admin.action(description="خروجی اکسل (CSV)", permissions=["view"])
    def export_csv(self, request, queryset):
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="orders.csv"'
        response.write("\ufeff")  # so Excel reads the Persian text correctly
        writer = csv.writer(response)
        writer.writerow(["شماره", "تاریخ", "وضعیت", "گیرنده", "موبایل", "استان", "شهر", "نشانی", "کد پستی",
                         "اقلام", "ارسال (تومان)", "جمع (تومان)", "کد رهگیری", "توضیحات"])
        for o in queryset.prefetch_related("items"):
            items = "، ".join(f"{i.product_name} {i.variant_label} ×{i.quantity}" for i in o.items.all())
            writer.writerow([_csv_safe(v) for v in (
                o.number, timezone.localtime(o.created_at).strftime("%Y-%m-%d %H:%M"), o.get_status_display(),
                o.recipient_name, o.recipient_phone, o.province, o.city, o.address, o.postal_code,
                items, o.shipping_cost, o.total, o.tracking_code, o.note,
            )])
        return response


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("order", "gateway", "amount", "status", "ref_id", "created_at")
    list_filter = ("status", "gateway")
    search_fields = ("order__number", "authority", "ref_id")
    readonly_fields = [f.name for f in Payment._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ("recipient_name", "user", "province", "city", "is_default")
    search_fields = ("recipient_name", "recipient_phone", "user__phone", "postal_code")


@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = ("user", "variant", "quantity", "added_at")
    search_fields = ("user__phone",)
