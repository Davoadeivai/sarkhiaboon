from apps.accounts.models import User

from .models import StoreSettings
from .testing import APITestBase


class StoreSettingsTests(APITestBase):
    def test_public_endpoint_works_before_and_after_configuration(self):
        blank = self.client.get("/api/v1/store/")
        self.assertEqual(blank.status_code, 200)
        self.assertEqual(blank.data["support_phone"], "")
        self.assertFalse(StoreSettings.objects.exists())  # reading creates nothing
        StoreSettings.objects.create(support_phone="02112345678", terms="متن قوانین")
        data = self.client.get("/api/v1/store/").data
        self.assertEqual((data["support_phone"], data["terms"]), ("02112345678", "متن قوانین"))
        self.assertNotIn("shipping_cost", data)

    def test_only_one_row(self):
        StoreSettings(support_phone="1").save()
        StoreSettings(support_phone="2").save()
        self.assertEqual(StoreSettings.objects.get().support_phone, "2")

    def test_admin_opens_the_form_directly(self):
        self.client.force_login(User.objects.create_superuser(phone="09120000000", password="pass-1234"))
        url = "/admin/core/storesettings/"
        self.assertRedirects(self.client.get(url), f"{url}add/")
        self.client.post(f"{url}add/", {"shipping_cost": "45000", "support_phone": "021"})
        self.assertEqual(StoreSettings.current().shipping_cost, 45000)
        self.assertRedirects(self.client.get(url), f"{url}1/change/")
        self.assertEqual(self.client.get(f"{url}add/").status_code, 403)
