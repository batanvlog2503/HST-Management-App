from alembic import context

from nonimake.models import Base


connection = context.config.attributes.get("connection")
if connection is None:
    raise RuntimeError("Migrations require a connection from nonimake.database.")

context.configure(connection=connection, target_metadata=Base.metadata)
with context.begin_transaction():
    context.run_migrations()
