"""Display names for identities already read from Workspace-scoped aggregates."""
from sqlalchemy import select
from models.user import User


async def actor_display_names(db, actor_ids):
    ids = {actor_id for actor_id in actor_ids if actor_id is not None}
    if not ids:
        return {}
    rows = (await db.execute(select(User.id, User.display_name).where(User.id.in_(ids)))).all()
    return {actor_id: name for actor_id, name in rows if name}
