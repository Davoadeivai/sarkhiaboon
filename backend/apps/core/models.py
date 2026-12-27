from django.db import models


class TimeStampedModel(models.Model):
    """Adds created/updated timestamps to every model that inherits it."""

    created_at = models.DateTimeField("تاریخ ایجاد", auto_now_add=True)
    updated_at = models.DateTimeField("آخرین تغییر", auto_now=True)

    class Meta:
        abstract = True


class StoreSettings(models.Model):
    """
    Settings the store manager edits in the admin panel, without touching the
    server. There is only one row; use StoreSettings.current().
    """

    shipping_cost = models.PositiveBigIntegerField(
        "هزینه‌ی ارسال (تومان)", null=True, blank=True, help_text="خالی = مقدار تنظیم‌شده روی سرور. صفر = ارسال رایگان."
    )
    free_shipping_over = models.PositiveBigIntegerField(
        "ارسال رایگان برای خرید بالای (تومان)", null=True, blank=True,
        help_text="خالی = مقدار تنظیم‌شده روی سرور. صفر = غیرفعال.",
    )
    support_phone = models.CharField("تلفن پشتیبانی", max_length=20, blank=True)
    support_hours = models.CharField("ساعت پاسخ‌گویی", max_length=100, blank=True, help_text="مثلاً: شنبه تا چهارشنبه، ۹ تا ۱۷")
    support_link = models.URLField("لینک گفت‌وگوی پشتیبانی", blank=True, help_text="تلگرام، بله، واتساپ یا هر پیام‌رسان دیگر")
    address = models.CharField("نشانی فروشگاه", max_length=300, blank=True)
    enamad_link = models.URLField("لینک نماد اعتماد (اینماد)", max_length=500, blank=True)
    about = models.TextField("درباره‌ی ما", blank=True)
    terms = models.TextField("قوانین خرید", blank=True)
    return_policy = models.TextField("شرایط بازگشت کالا", blank=True)
    updated_at = models.DateTimeField("آخرین تغییر", auto_now=True)

    class Meta:
        verbose_name = "تنظیمات فروشگاه"
        verbose_name_plural = "تنظیمات فروشگاه"

    def __str__(self):
        return "تنظیمات فروشگاه"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def current(cls):
        """The saved row, or an unsaved blank one while nothing is configured."""
        return cls.objects.filter(pk=1).first() or cls(pk=1)
