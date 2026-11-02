from app.db.database import engine
from app.db.base import Base
from app.models import Station


# Create all registered database tables
Base.metadata.create_all(bind=engine)

print("Database tables created successfully!")