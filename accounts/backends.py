from django.contrib.auth.backends import ModelBackend
from django.contrib.auth.models import Permission


class LivePermissionBackend(ModelBackend):
    """
    Custom authentication backend that NEVER caches user permissions.
    Every has_perm() call fetches directly from the database, so any
    permission changes made in the Admin take effect immediately on the
    very next request — without requiring the user to log out.
    """

    def _get_user_permissions(self, user_obj):
        return user_obj.user_permissions.all()

    def _get_group_permissions(self, user_obj):
        user_groups_field = user_obj.__class__._meta.get_field('groups')
        user_groups_query = 'group__%s' % user_groups_field.related_query_name()
        return Permission.objects.filter(**{user_groups_query: user_obj})

    def _get_permissions(self, user_obj, obj, from_name):
        """Always fetch fresh permissions — bypasses all caches."""
        if not user_obj.is_active or user_obj.is_anonymous or obj is not None:
            return set()

        if user_obj.is_superuser:
            perms = Permission.objects.all()
        elif from_name == 'user':
            perms = self._get_user_permissions(user_obj)
        elif from_name == 'group':
            perms = self._get_group_permissions(user_obj)
        else:
            return set()

        return {
            '%s.%s' % (ct, name)
            for ct, name in perms.values_list('content_type__app_label', 'codename')
        }

    def get_all_permissions(self, user_obj, obj=None):
        if not user_obj.is_active or user_obj.is_anonymous or obj is not None:
            return set()
        return {
            *self._get_permissions(user_obj, obj, 'user'),
            *self._get_permissions(user_obj, obj, 'group'),
        }

    def has_perm(self, user_obj, perm, obj=None):
        if not user_obj.is_active:
            return False
        if user_obj.is_superuser:
            return True
        return perm in self.get_all_permissions(user_obj, obj)
