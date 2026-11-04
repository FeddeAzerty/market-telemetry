"""initial schema

Revision ID: f9a80156522c
Revises: 
Create Date: 2026-11-04 17:37:49.545824

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'f9a80156522c'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('fetch_runs',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('job_name', sa.String(length=64), nullable=False),
    sa.Column('started_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('status', sa.Enum('running', 'ok', 'partial', 'failed', name='fetch_status'), nullable=False),
    sa.Column('symbols_ok', sa.Integer(), server_default='0', nullable=False),
    sa.Column('symbols_failed', sa.Integer(), server_default='0', nullable=False),
    sa.Column('error_summary', sa.Text(), nullable=True),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_fetch_runs'))
    )
    op.create_index('ix_fetch_runs_job_started', 'fetch_runs', ['job_name', 'started_at'], unique=False)
    op.create_table('instruments',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('symbol', sa.String(length=12), nullable=False),
    sa.Column('name', sa.String(length=255), nullable=False),
    sa.Column('sector', sa.String(length=64), nullable=True),
    sa.Column('sub_industry', sa.String(length=128), nullable=True),
    sa.Column('kind', sa.Enum('stock', 'etf', name='instrument_kind'), nullable=False),
    sa.Column('is_sp500_member', sa.Boolean(), server_default='true', nullable=False),
    sa.Column('is_benchmark', sa.Boolean(), server_default='false', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_instruments')),
    sa.UniqueConstraint('symbol', name=op.f('uq_instruments_symbol'))
    )
    op.create_index(op.f('ix_instruments_sector'), 'instruments', ['sector'], unique=False)
    op.create_table('price_bars',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('instrument_id', sa.Integer(), nullable=False),
    sa.Column('interval', sa.Enum('intraday', '1day', name='bar_interval'), nullable=False),
    sa.Column('ts', sa.DateTime(timezone=True), nullable=False),
    sa.Column('open', sa.Numeric(precision=14, scale=4), nullable=False),
    sa.Column('high', sa.Numeric(precision=14, scale=4), nullable=False),
    sa.Column('low', sa.Numeric(precision=14, scale=4), nullable=False),
    sa.Column('close', sa.Numeric(precision=14, scale=4), nullable=False),
    sa.Column('volume', sa.BigInteger(), nullable=True),
    sa.Column('source', sa.Enum('provider', 'snapshot', 'eod_quote', name='bar_source'), nullable=False),
    sa.ForeignKeyConstraint(['instrument_id'], ['instruments.id'], name=op.f('fk_price_bars_instrument_id_instruments'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_price_bars')),
    sa.UniqueConstraint('instrument_id', 'interval', 'ts', name='uq_price_bars_instrument_interval_ts')
    )
    op.create_table('quotes',
    sa.Column('instrument_id', sa.Integer(), nullable=False),
    sa.Column('price', sa.Numeric(precision=14, scale=4), nullable=False),
    sa.Column('change', sa.Numeric(precision=14, scale=4), nullable=True),
    sa.Column('change_pct', sa.Numeric(precision=10, scale=4), nullable=True),
    sa.Column('open', sa.Numeric(precision=14, scale=4), nullable=True),
    sa.Column('high', sa.Numeric(precision=14, scale=4), nullable=True),
    sa.Column('low', sa.Numeric(precision=14, scale=4), nullable=True),
    sa.Column('prev_close', sa.Numeric(precision=14, scale=4), nullable=True),
    sa.Column('as_of', sa.DateTime(timezone=True), nullable=False),
    sa.Column('fetched_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('provider', sa.String(length=32), nullable=False),
    sa.ForeignKeyConstraint(['instrument_id'], ['instruments.id'], name=op.f('fk_quotes_instrument_id_instruments'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('instrument_id', name=op.f('pk_quotes'))
    )
    op.create_index(op.f('ix_quotes_change_pct'), 'quotes', ['change_pct'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_quotes_change_pct'), table_name='quotes')
    op.drop_table('quotes')
    op.drop_table('price_bars')
    op.drop_index(op.f('ix_instruments_sector'), table_name='instruments')
    op.drop_table('instruments')
    op.drop_index('ix_fetch_runs_job_started', table_name='fetch_runs')
    op.drop_table('fetch_runs')
    for enum_name in ('bar_source', 'bar_interval', 'instrument_kind', 'fetch_status'):
        sa.Enum(name=enum_name).drop(op.get_bind(), checkfirst=True)
