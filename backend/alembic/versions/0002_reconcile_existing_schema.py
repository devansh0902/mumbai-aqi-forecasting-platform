"""Reconcile the existing database with the SQLAlchemy models."""

from alembic import op
import sqlalchemy as sa


revision = "0002_reconcile_existing_schema"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade():

    # 1. Add missing columns to the existing stations table.
    op.add_column(
        "stations",
        sa.Column("station_type", sa.String(100), nullable=True)
    )

    op.add_column(
        "stations",
        sa.Column("source_name", sa.String(50), nullable=True)
    )

    op.add_column(
        "stations",
        sa.Column("source_station_id", sa.String(100), nullable=True)
    )

    # 2. Populate the existing station before making station_type required.
    op.execute("""
        UPDATE stations
        SET station_type = 'Monitoring Station'
        WHERE station_type IS NULL
    """)

    op.alter_column(
        "stations",
        "station_type",
        existing_type=sa.String(100),
        nullable=False
    )

    # 3. Add the source uniqueness constraint.
    op.create_unique_constraint(
        "uq_station_source_external_id",
        "stations",
        ["source_name", "source_station_id"]
    )

    # 4. Create the readings table.
    op.create_table(
        "air_quality_readings",

        sa.Column(
            "id",
            sa.BigInteger(),
            sa.Identity(always=True),
            nullable=False
        ),

        sa.Column("station_id", sa.BigInteger(), nullable=False),
        sa.Column("pollutant", sa.String(20), nullable=False),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("unit", sa.String(20), nullable=False),
        sa.Column(
            "recorded_at",
            sa.DateTime(timezone=True),
            nullable=False
        ),
        sa.Column("source_name", sa.String(50), nullable=True),
        sa.Column("source_sensor_id", sa.String(100), nullable=True),

        sa.PrimaryKeyConstraint("id"),

        sa.ForeignKeyConstraint(
            ["station_id"],
            ["stations.id"],
            name="fk_readings_station_id"
        ),

        sa.UniqueConstraint(
            "station_id",
            "source_name",
            "source_sensor_id",
            "recorded_at",
            name="uq_reading_source_sensor_timestamp"
        )
    )

    op.create_index(
        "ix_air_quality_readings_id",
        "air_quality_readings",
        ["id"],
        unique=False
    )


def downgrade():

    op.drop_index(
        "ix_air_quality_readings_id",
        table_name="air_quality_readings"
    )

    op.drop_table("air_quality_readings")

    op.drop_constraint(
        "uq_station_source_external_id",
        "stations",
        type_="unique"
    )

    op.drop_column("stations", "source_station_id")
    op.drop_column("stations", "source_name")
    op.drop_column("stations", "station_type")