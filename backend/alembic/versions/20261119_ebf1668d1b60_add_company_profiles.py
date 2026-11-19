"""add company profiles

Revision ID: ebf1668d1b60
Revises: f9a80156522c
Create Date: 2026-11-19 04:18:32.971183

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'ebf1668d1b60'
down_revision: Union[str, None] = 'f9a80156522c'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('company_profiles',
    sa.Column('instrument_id', sa.Integer(), nullable=False),
    sa.Column('market_cap', sa.Numeric(precision=20, scale=2), nullable=True),
    sa.Column('website', sa.String(length=255), nullable=True),
    sa.Column('industry', sa.String(length=128), nullable=True),
    sa.Column('logo', sa.LargeBinary(), nullable=True),
    sa.Column('logo_source_url', sa.String(length=512), nullable=True),
    sa.Column('logo_etag', sa.String(length=64), nullable=True),
    sa.Column('fetched_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['instrument_id'], ['instruments.id'], name=op.f('fk_company_profiles_instrument_id_instruments'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('instrument_id', name=op.f('pk_company_profiles'))
    )


def downgrade() -> None:
    op.drop_table('company_profiles')
