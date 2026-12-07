"""permite administrador sem condominio

Revision ID: 3747d0d17636
Revises: 07c7cde5b692
Create Date: 2026-12-07 18:11:12.845760

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '3747d0d17636'
down_revision: Union[str, Sequence[str], None] = '07c7cde5b692'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table('usuarios', schema=None) as batch_op:
        batch_op.alter_column('condominio_id', existing_type=sa.INTEGER(), nullable=True)
        batch_op.create_check_constraint(
            batch_op.f('ck_usuarios_admin_sem_condominio'),
            "(papel = 'admin' AND condominio_id IS NULL) "
            "OR (papel <> 'admin' AND condominio_id IS NOT NULL)",
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('usuarios', schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f('ck_usuarios_admin_sem_condominio'), type_='check')
        batch_op.alter_column('condominio_id', existing_type=sa.INTEGER(), nullable=False)

    # ### end Alembic commands ###
