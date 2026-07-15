import os
from dotenv import load_dotenv
import mysql.connector
from mysql.connector import Error

# Load database credentials from .env file so sensitive values are not hard-coded.
load_dotenv()

DB_HOST = os.getenv('DB_HOST')
DB_USER = os.getenv('DB_USER')
DB_PASSWORD = os.getenv('DB_PASSWORD')
DB_NAME = os.getenv('DB_NAME')


def get_db_connection():
    """Create and return a MySQL connection with autocommit disabled."""
    try:
        conn = mysql.connector.connect(
            host=DB_HOST,
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME,
            autocommit=False,
        )
        return conn
    except Error as exc:
        raise RuntimeError(f"Database connection failed: {exc}")
