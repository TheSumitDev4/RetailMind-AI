from alembic import command
from alembic.config import Config
from .db import cfg, Session, Run
from .auth import bootstrap
from .seed import seed, seed_capacity
from .models import train, Scope, REVISION
from sqlalchemy import select


def initialize():
    command.upgrade(Config("alembic.ini"), "head")
    with Session() as db:
        bootstrap(db)
        if cfg.seed_demo:
            seed(db)
            seed_capacity(db)
            last = db.scalar(
                select(Run)
                .where(Run.sku == None, Run.store == None)
                .order_by(Run.id.desc())
                .limit(1)
            )
            if not last or last.result.get("revision") != REVISION:
                from .analytics import bounds

                a, b = bounds(db)
                if a and (b - a).days >= 111:
                    train(db, Scope(), "system")


if __name__ == "__main__":
    initialize()
