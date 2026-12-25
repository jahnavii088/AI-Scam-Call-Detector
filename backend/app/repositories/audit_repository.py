from ..models.audit import Audit
from .base import Repository


class AuditRepository(Repository):
    name = "audit_logs"

    async def log(
        self,
        action,
        user=None,
        kind="user",
        resource=None,
        *,
        failed=False,
        session=None,
    ):
        return await self.add(
            Audit(
                action=action,
                user_id=user,
                resource_type=kind,
                resource_id=resource,
                status="failure" if failed else "success",
            ),
            session,
        )
