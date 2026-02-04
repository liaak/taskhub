import os
import pymysql
from dotenv import load_dotenv
from app.database import Base, engine
from app.models import User, Project, Task, project_members  # noqa: F401

load_dotenv()

DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_NAME = os.getenv("DB_NAME", "taskhub")


def create_database():
    try:
        #Connect to MySQL w/o specifying a database
        connection = pymysql.connect(
            host=DB_HOST,
            user=DB_USER,
            password=DB_PASSWORD
        )

        cursor = connection.cursor()

        #Create db
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {DB_NAME}")
        print(f"Database '{DB_NAME}' created or already exists")

        cursor.close()
        connection.close()

    except Exception as e:
        print(f"Error creating database: {e}")
        raise


def create_tables():
    try:
        Base.metadata.create_all(bind=engine)
        print("All tables created successfully")
        print(" - users")
        print(" - projects")
        print(" - project_members")
        print(" - tasks")
    except Exception as e:
        print(f"Error creating tables: {e}")
        raise


def main():
    print("=" * 60)
    print("TaskHub Database Setup")
    print("=" * 60)
    print()

    print(f"Database configuration:")
    print(f"  Host: {DB_HOST}")
    print(f"  User: {DB_USER}")
    print(f"  Database: {DB_NAME}")
    print()

    print("Step 1: Creating database...")
    create_database()
    print()

    print("Step 2: Creating tables...")
    create_tables()
    print()

    print("=" * 60)
    print("Database setup complete!")
    print("=" * 60)
    print()
    print("You can now start the server with:")
    print(" uvicorn main:app --reload")
    print()


if __name__ == "__main__":
    main()
