
import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from app.db.base import Base

# Load variables from backend/.env
load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is not configured")

# Create the database engine
engine = create_engine(
    DATABASE_URL,
    echo=True
)


# Test database connection
def test_database_connection():

    try:
        with engine.connect() as connection:

            result = connection.execute(text("SELECT 1"))

            print("Database connection successful!")
            print("Test result:", result.scalar())

    except Exception as error:

        print("Database connection failed!")
        print(error)
        raise
