from datetime import timedelta

from django import template
from django.db.models import Count, Sum
from django.utils import timezone

from apps.catalog.models import ProductVariant
from apps.orders.models import Order

register = template.Library()

LOW_STOCK = 2


def _sales(since):
    row = (
        Order.objects.filter(paid_at__gte=since).exclude(status=Order.Status.CANCELLED)
        .aggregate(count=Count("id"), total=Sum("total"))
    )
    return {"count": row["count"], "total": f"{row['total'] or 0:,}"}


@register.inclusion_tag("orders/admin_summary.html")
def store_summary():
    """Sales and to-do numbers at the top of the admin home page."""
    today = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    return {
        "today": _sales(today),
        "month": _sales(today - timedelta(days=29)),
        "to_prepare": Order.objects.filter(status=Order.Status.PAID).count(),
        "to_ship": Order.objects.filter(status=Order.Status.PROCESSING).count(),
        "to_refund": Order.objects.filter(status=Order.Status.CANCELLED, paid_at__isnull=False, refund_ref="").count(),
        "low_stock": ProductVariant.objects.filter(is_active=True, product__is_active=True, stock__lte=LOW_STOCK).count(),
        "low_stock_limit": LOW_STOCK,
    }
