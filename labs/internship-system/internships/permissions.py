from rest_framework.permissions import SAFE_METHODS, BasePermission


class IsStudentOrReadOnly(BasePermission):
    """Allow read-only access to authenticated users; write/edit only to owner or Lecturer/staff."""

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.method in SAFE_METHODS:
            return True
        if getattr(view, "action", None) in {"approve_request", "reject_request"}:
            return bool(
                request.user.is_staff
                or request.user.is_superuser
                or request.user.groups.filter(name="Lecturer").exists()
            )
        return True

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        if getattr(view, "action", None) in {"approve_request", "reject_request"}:
            return bool(
                request.user.is_staff
                or request.user.is_superuser
                or request.user.groups.filter(name="Lecturer").exists()
            )
        return obj.student_id == request.user.id or request.user.is_superuser