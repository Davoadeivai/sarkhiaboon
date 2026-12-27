from django.dispatch import receiver

from apps.accounts.services import AccountDeletionError
from apps.accounts.signals import account_deleted, guest_merged

from .models import Address, CartItem, Order
from .services import cancel_order


@receiver(guest_merged)
def merge_guest_cart(sender, guest, user, **kwargs):
    """Keep a guest's cart when they log into an existing account (quantities are combined)."""
    existing = {item.variant_id: item for item in CartItem.objects.filter(user=user)}
    for item in CartItem.objects.filter(user=guest):
        if item.variant_id in existing:
            target = existing[item.variant_id]
            target.quantity = min(target.quantity + item.quantity, max(target.variant.stock, target.quantity))
            target.save(update_fields=["quantity"])
            item.delete()
        else:
            item.user = user
            item.save(update_fields=["user"])


@receiver(account_deleted)
def clear_customer_orders(sender, user, **kwargs):
    """Orders are kept as financial records; the cart, addresses and unpaid orders go."""
    orders = Order.objects.filter(user=user)
    if orders.filter(status__in=(Order.Status.PAID, Order.Status.PROCESSING, Order.Status.SHIPPED)).exists():
        raise AccountDeletionError("سفارشی در راه داری. بعد از تحویل آن می‌توانی حسابت را حذف کنی.")
    if any(order.needs_refund for order in orders.filter(status=Order.Status.CANCELLED)):
        raise AccountDeletionError("مبلغ یک سفارش لغوشده هنوز به تو برگردانده نشده. بعد از آن می‌توانی حسابت را حذف کنی.")
    for order in orders.filter(status=Order.Status.PENDING_PAYMENT):
        cancel_order(order)
    CartItem.objects.filter(user=user).delete()
    Address.objects.filter(user=user).delete()
