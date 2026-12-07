from django.apps import AppConfig
from django.db.models.signals import post_migrate


def _sync_rbac_on_migrate(sender, **kwargs):
    from accounts.permissions import sync_permissions_and_default_roles
    sync_permissions_and_default_roles(reset_default_role_perms=False)


class AccountsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'accounts'

    def ready(self):
        post_migrate.connect(_sync_rbac_on_migrate, sender=self)
