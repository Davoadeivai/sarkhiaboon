from django.dispatch import Signal

# Sent when a guest verifies a phone number that already belongs to an existing
# account. Receivers in other apps move the guest's data (try-ons, favorites,
# cart) to that account.  kwargs: guest, user
guest_merged = Signal()

# Sent (inside a transaction) when a customer deletes their account. Receivers
# in other apps remove that customer's data. A receiver may raise
# services.AccountDeletionError to refuse, which rolls everything back.
# kwargs: user
account_deleted = Signal()
