from sqlalchemy.orm import sessionmaker

from app.db.database import engine


# Create a database session factory
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)


# Provide a database session to API endpoints
def get_db():

    db = SessionLocal()

    try:
        yield db

    finally:
        db.close()
        