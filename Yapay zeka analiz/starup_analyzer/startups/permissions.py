from django.contrib.auth.models import Group
from rest_framework.permissions import BasePermission

ROLE_ENTREPRENEUR = 'girisimci'
ROLE_INVESTOR = 'yatirimci'
ROLE_ADMIN = 'yonetici'

SELF_REGISTER_ROLES = (ROLE_ENTREPRENEUR, ROLE_INVESTOR)


def get_role(user):
    """Rol, Django grup adından okunur. Grubu olmayan kullanıcı girişimcidir."""
    if user.is_superuser or user.is_staff:
        return ROLE_ADMIN
    names = set(user.groups.values_list('name', flat=True))
    if ROLE_ADMIN in names:
        return ROLE_ADMIN
    if ROLE_INVESTOR in names:
        return ROLE_INVESTOR
    return ROLE_ENTREPRENEUR


def set_role(user, role):
    group, _ = Group.objects.get_or_create(name=role)
    user.groups.add(group)


class IsInvestorOrAdmin(BasePermission):
    message = 'Bu alana sadece yatırımcılar erişebilir.'

    def has_permission(self, request, view):
        u = request.user
        return bool(
            u and u.is_authenticated
            and get_role(u) in (ROLE_INVESTOR, ROLE_ADMIN)
        )


class IsAdminRole(BasePermission):
    message = 'Bu işlem için yönetici yetkisi gerekir.'

    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and get_role(u) == ROLE_ADMIN)
