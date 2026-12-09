"""Add generic WebAuthn credentials and one-time challenges."""

from alembic import op
import sqlalchemy as sa

revision = "20261110_add_webauthn_credentials"
down_revision = "20261110_add_customer_company_scope"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("webauthn_credentials"):
        op.create_table(
            "webauthn_credentials",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column(
                "user_id",
                sa.Integer(),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("credential_id", sa.String(length=1024), nullable=False),
            sa.Column("public_key", sa.Text(), nullable=False),
            sa.Column("sign_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("transports", sa.JSON(), nullable=False),
            sa.Column("device_label", sa.String(length=255), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.Column("last_used_at", sa.DateTime(), nullable=True),
        )
        op.create_index("ix_webauthn_credentials_user_id", "webauthn_credentials", ["user_id"])
        op.create_index(
            "ix_webauthn_credentials_credential_id",
            "webauthn_credentials",
            ["credential_id"],
            unique=True,
        )

    if not inspector.has_table("webauthn_challenges"):
        op.create_table(
            "webauthn_challenges",
            sa.Column("challenge", sa.String(length=255), primary_key=True),
            sa.Column(
                "user_id",
                sa.Integer(),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=True,
            ),
            sa.Column("purpose", sa.String(length=16), nullable=False),
            sa.Column("expected_origin", sa.String(length=512), nullable=False),
            sa.Column("expected_rp_id", sa.String(length=255), nullable=False),
            sa.Column("expires_at", sa.DateTime(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_webauthn_challenges_user_id", "webauthn_challenges", ["user_id"])
        op.create_index("ix_webauthn_challenges_expires_at", "webauthn_challenges", ["expires_at"])
        op.create_index(
            "ix_webauthn_challenges_user_purpose",
            "webauthn_challenges",
            ["user_id", "purpose"],
        )


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if inspector.has_table("webauthn_challenges"):
        op.drop_table("webauthn_challenges")
    if inspector.has_table("webauthn_credentials"):
        op.drop_table("webauthn_credentials")
