"""Create initial stations and air quality readings tables."""

from alembic import op
import sqlalchemy as sa


revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "stations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("station_type", sa.String(length=100), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("city", sa.String(length=100), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("source_name", sa.String(length=50), nullable=True),
        sa.Column("source_station_id", sa.String(length=100), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "source_name",
            "source_station_id",
            name="uq_station_source_external_id",
        ),
    )

    op.create_index(
        "ix_stations_id",
        "stations",
        ["id"],
        unique=False,
    )

    op.create_table(
        "air_quality_readings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("station_id", sa.Integer(), nullable=False),
        sa.Column("pollutant", sa.String(length=20), nullable=False),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("unit", sa.String(length=20), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source_name", sa.String(length=50), nullable=True),
        sa.Column("source_sensor_id", sa.String(length=100), nullable=True),
        sa.ForeignKeyConstraint(
            ["station_id"],
            ["stations.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "station_id",
            "source_name",
            "source_sensor_id",
            "recorded_at",
            name="uq_reading_source_sensor_timestamp",
        ),
    )

    op.create_index(
        "ix_air_quality_readings_id",
        "air_quality_readings",
        ["id"],
        unique=False,
    )


def downgrade():
    op.drop_index(
        "ix_air_quality_readings_id",
        table_name="air_quality_readings",
    )

    op.drop_table("air_quality_readings")

    op.drop_index(
        "ix_stations_id",
        table_name="stations",
    )

    op.drop_table("stations")