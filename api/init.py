from alembic import command
from alembic.config import Config
from .db import cfg, Session, Run
from .auth import bootstrap
from .seed import seed
from .models import train, Scope
from sqlalchemy import select


def initialize():
    command.upgrade(Config("alembic.ini"), "head")
    with Session() as db:
        bootstrap(db)
        if cfg.seed_demo:
            seed(db)
            if not db.scalar(select(Run.id).limit(1)):
                from .analytics import bounds

                a, b = bounds(db)
                if a and (b - a).days >= 111:
                    train(db, Scope(), "system")


if __name__ == "__main__":
    initialize()
