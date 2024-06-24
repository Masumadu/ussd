import sqlalchemy as sa


class BaseModel:
    created_at = sa.Column(
        sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
    )
    created_by = sa.Column(sa.String)
    updated_at = sa.Column(
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.func.now(),
        onupdate=sa.func.now(),
    )
    updated_by = sa.Column(sa.String)
    is_deleted = sa.Column(sa.Boolean, default=False)
    deleted_at = sa.Column(sa.DateTime(timezone=True))
    deleted_by = sa.Column(sa.String)
