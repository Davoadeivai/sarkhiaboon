"""Staff order handling, payment return address, store settings and account deletion."""
from unittest import mock

from django.contrib.auth.models import Permission
from django.test import override_settings

from apps.accounts.models import User
from apps.catalog.models import Favorite
from apps.core.models import StoreSettings
from apps.core.testing import make_image
from apps.notifications.models import PushDevice
from apps.tryon.models import PersonPhoto, TryOnJob

from . import services
from .models import Address, CartItem, Order, Payment
from .tests import OrderTestBase

S = Order.Status
CALLBACK = "/api/v1/orders/payment/callback/"


class OperationsBase(OrderTestBase):
    def order(self, status=S.PENDING_PAYMENT, quantity=1):
        self.add(quantity=quantity)
        order = Order.objects.get(number=self.checkout().data["number"])
        if status != S.PENDING_PAYMENT:
            order.status = status
            order.paid_at = order.created_at
            order.save()
        return order


@override_settings(ORDER_SHIPPING_COST=50_000, ORDER_FREE_SHIPPING_OVER=1_000_000)
class ShippingSettingsTests(OperationsBase):
    def test_admin_value_wins_over_env(self):
        StoreSettings.objects.create(shipping_cost=70_000, free_shipping_over=800_000)
        self.assertEqual(self.add().data["shipping_cost"], 70_000)
        self.assertEqual(self.add().data["shipping_cost"], 0)

    def test_blank_falls_back_and_zero_is_a_real_value(self):
        store = StoreSettings.objects.create()
        self.assertEqual(self.add().data["shipping_cost"], 50_000)
        store.shipping_cost = 0
        store.save()
        self.assertEqual(self.client.get("/api/v1/orders/cart/").data["shipping_cost"], 0)


@override_settings(PAYMENT_RESULT_URL_WEB="https://app.example.ir/payment/result")
class PaymentReturnTests(OperationsBase):
    def pay(self, **body):
        order = self.order()
        self.assertEqual(self.client.post(f"/api/v1/orders/{order.number}/pay/", body, format="json").status_code, 200)
        return Payment.objects.get(order=order).authority

    def test_returns_to_where_the_payment_started(self):
        web = self.client.get(CALLBACK, {"Authority": self.pay(client="web"), "Status": "OK"})
        self.assertTrue(web["Location"].startswith("https://app.example.ir/payment/result?"), web["Location"])
        app = self.client.get(CALLBACK, {"Authority": self.pay(client="app"), "Status": "OK"})
        self.assertTrue(app["Location"].startswith("sarkhiaboon://payment/result?"), app["Location"])

    def test_defaults_to_app_and_rejects_unknown_client(self):
        self.pay()
        self.assertEqual(Payment.objects.get().client, "app")
        resp = self.client.post(f"/api/v1/orders/{self.order().number}/pay/", {"client": "https://evil.example"}, format="json")
        self.assertEqual(resp.status_code, 400)

    def test_bank_may_post_the_result(self):
        authority = self.pay(client="web")
        self.client.credentials()
        resp = self.client.post(CALLBACK, f"Authority={authority}&Status=OK", content_type="application/x-www-form-urlencoded")
        self.assertEqual(resp.status_code, 302)
        self.assertIn("status=success", resp["Location"])
        self.assertEqual(Order.objects.get().status, S.PAID)

    def test_gateway_can_use_its_own_field_name(self):
        authority = self.pay()
        with mock.patch("apps.orders.gateways.SandboxGateway.authority_from", lambda self, p: p.get("RefNum", "")):
            resp = self.client.get(CALLBACK, {"RefNum": authority, "Status": "OK"})
        self.assertIn("status=success", resp["Location"])


class StatusChangeTests(OperationsBase):
    def test_forward_steps_only(self):
        order = self.order(S.PAID)
        for step in (S.PROCESSING, S.SHIPPED, S.DELIVERED):
            order = services.change_status(order, step)
        with self.assertRaises(services.OrderError):
            services.change_status(order, S.CANCELLED)
        with self.assertRaises(services.OrderError):
            services.change_status(self.order(), S.PAID)  # never marked paid by hand

    def test_cancelling_a_paid_order_returns_stock_once_and_needs_refund(self):
        order = self.order(S.PAID, quantity=2)
        self.assertEqual(self.stock(), 1)
        order = services.change_status(order, S.CANCELLED)
        self.assertEqual(self.stock(), 3)
        self.assertTrue(order.needs_refund)
        with self.assertRaises(services.OrderError):
            services.change_status(order, S.CANCELLED)
        self.assertEqual(self.stock(), 3)


class OrderAdminTests(OperationsBase):
    def setUp(self):
        super().setUp()
        self.staff = User.objects.create_superuser(phone="09120000000", password="pass-1234")

    def edit(self, order, **changes):
        data = {"status": order.status, "tracking_code": "", "refund_ref": "", "note": "", "postal_code": order.postal_code}
        data |= {f: getattr(order, f) for f in ("recipient_name", "recipient_phone", "province", "city", "address")}
        for prefix, total in (("items", order.items.count()), ("payments", order.payments.count())):
            data |= {f"{prefix}-TOTAL_FORMS": total, f"{prefix}-INITIAL_FORMS": total}
            rows = getattr(order, prefix).all()
            data |= {f"{prefix}-{i}-id": row.pk for i, row in enumerate(rows)}
            data |= {f"{prefix}-{i}-order": order.pk for i in range(total)}
        return self.client.post(f"/admin/orders/order/{order.pk}/change/", data | changes, follow=True)

    def test_cancel_in_form_returns_stock_and_asks_for_refund(self):
        order = self.order(S.PAID)
        self.client.force_login(self.staff)
        page = self.edit(order, status=S.CANCELLED)
        self.assertContains(page, "کد پیگیری استرداد را ثبت کنید")
        self.assertEqual(self.stock(), 3)
        listed = self.client.get("/admin/orders/order/?refund=needed")
        self.assertContains(listed, order.number)
        order.refresh_from_db()
        self.edit(order, refund_ref="R-1")
        self.assertNotContains(self.client.get("/admin/orders/order/?refund=needed"), order.number)

    def test_form_refuses_a_skipped_step_and_saves_tracking_with_status(self):
        order = self.order(S.PROCESSING)
        self.client.force_login(self.staff)
        self.edit(order, status=S.DELIVERED)
        order.refresh_from_db()
        self.assertEqual(order.status, S.PROCESSING)
        self.edit(order, status=S.SHIPPED, tracking_code="TRK9")
        order.refresh_from_db()
        self.assertEqual((order.status, order.tracking_code), (S.SHIPPED, "TRK9"))

    def test_bulk_action_reports_orders_it_skipped(self):
        paid, pending = self.order(S.PAID), self.order()
        self.client.force_login(self.staff)
        page = self.client.post("/admin/orders/order/", {"action": "mark_processing", "_selected_action": [paid.pk, pending.pk]}, follow=True)
        self.assertContains(page, "تغییر نکردند")
        paid.refresh_from_db(), pending.refresh_from_db()
        self.assertEqual((paid.status, pending.status), (S.PROCESSING, S.PENDING_PAYMENT))

    def test_csv_export_neutralizes_formulas(self):
        order = self.order(S.PAID)
        Order.objects.filter(pk=order.pk).update(note="=1+1")
        self.client.force_login(self.staff)
        body = self.client.post("/admin/orders/order/", {"action": "export_csv", "_selected_action": [order.pk]}).content.decode("utf-8-sig")
        self.assertIn(order.number, body)
        self.assertIn("'=1+1", body)

    def test_home_page_summary_respects_permissions(self):
        self.order(S.PAID)
        self.client.force_login(self.staff)
        self.assertContains(self.client.get("/admin/"), "400,000 تومان")
        clerk = User.objects.create_user(phone="09120000001", password="x", is_staff=True)
        clerk.user_permissions.add(Permission.objects.get(codename="view_product"))
        self.client.force_login(clerk)
        self.assertNotContains(self.client.get("/admin/"), "فروش امروز")


class AccountDeletionTests(OperationsBase):
    URL = "/api/v1/auth/me/"

    def test_removes_personal_data_and_frees_the_phone(self):
        delivered = self.order(S.DELIVERED)
        pending = self.order()
        self.add()
        Favorite.objects.create(user=self.user, product=self.product)
        PushDevice.objects.create(user=self.user, token="ExponentPushToken[x]", platform="android")
        photo = PersonPhoto.objects.create(user=self.user, image=make_image(), width=768, height=1024)
        TryOnJob.objects.create(user=self.user, product=self.product, person_photo=photo, tryon_type="upper_body")
        storage, name = photo.image.storage, photo.image.name

        self.assertEqual(self.client.delete(self.URL).status_code, 204)

        for model in (Address, CartItem, Favorite, PushDevice, PersonPhoto, TryOnJob):
            self.assertFalse(model.objects.filter(user=self.user).exists(), model.__name__)
        self.assertFalse(storage.exists(name))
        self.user.refresh_from_db()
        self.assertEqual((self.user.phone, self.user.is_active), (None, False))
        delivered.refresh_from_db(), pending.refresh_from_db()
        self.assertEqual((delivered.status, pending.status), (S.DELIVERED, S.CANCELLED))
        self.assertEqual(self.stock(), 2)  # only the delivered one is still taken
        self.assertEqual(self.client.get(self.URL).status_code, 401)  # old token is dead
        User.objects.create_user(phone="09121234567")

    def test_refused_while_an_order_is_open_or_a_refund_is_due(self):
        order = self.order(S.SHIPPED)
        self.assertEqual(self.client.delete(self.URL).status_code, 409)
        Order.objects.filter(pk=order.pk).update(status=S.CANCELLED)
        self.assertEqual(self.client.delete(self.URL).status_code, 409)
        self.assertTrue(Address.objects.filter(user=self.user).exists())  # nothing was half-deleted
        Order.objects.filter(pk=order.pk).update(refund_ref="R-1")
        self.assertEqual(self.client.delete(self.URL).status_code, 204)

    def test_staff_accounts_are_refused(self):
        self.authenticate(User.objects.create_user(phone="09120000009", is_staff=True))
        self.assertEqual(self.client.delete(self.URL).status_code, 409)
