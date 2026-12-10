from database import get_connection
from pgvector.psycopg import register_vector


def get_rag_connection():
    connection = get_connection()
    register_vector(connection)
    return connection
