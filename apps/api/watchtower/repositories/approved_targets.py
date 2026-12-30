from sqlalchemy import delete, func, insert, select, update
from sqlalchemy.exc import IntegrityError

from watchtower.models import approved_targets as targets, monitors
from watchtower.security.targets import Origin, TargetNotAllowedError, origin_for


class DuplicateApproval(Exception):
    pass


class ApprovedTargetRepository:
    def __init__(self, engine):
        self.engine = engine

    def permits(self, origin: Origin, context=None) -> bool:
        with self.engine.connect() as db:
            return bool(db.scalar(select(targets.c.enabled).where(
                targets.c.protocol == origin.protocol, targets.c.host == origin.host, targets.c.port == origin.port)))

    def read(self, target_id=None):
        query = select(targets).order_by(targets.c.id)
        if target_id is not None:
            query = query.where(targets.c.id == target_id)
        with self.engine.connect() as db:
            rows = db.execute(query).mappings().all()
            result = {Origin(r.protocol, r.host, r.port): dict(r, monitors=[]) for r in rows}
            if result:
                for row in db.execute(select(monitors.c.id, monitors.c.url, monitors.c.name).order_by(monitors.c.id)):
                    try:
                        associated = result.get(origin_for(row.url))
                    except TargetNotAllowedError:
                        continue
                    if associated:
                        associated["monitors"].append({"id": row.id, "name": row.name})
            return list(result.values())

    def save(self, values, target_id=None):
        stmt = insert(targets) if target_id is None else update(targets).where(targets.c.id == target_id)
        try:
            with self.engine.begin() as db:
                return db.scalar(stmt.values(**values, updated_at=func.now()).returning(targets.c.id))
        except IntegrityError as exc:
            if exc.orig.sqlstate == "23505":
                raise DuplicateApproval() from exc
            raise

    def remove(self, target_id):
        with self.engine.begin() as db:
            return db.execute(delete(targets).where(targets.c.id == target_id)).rowcount == 1
