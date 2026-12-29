from psycopg_pool import ConnectionPool

from app.config import database_url

DATABASE_URL = database_url()

# opened in FastAPI's lifespan / explicitly by CLI scripts, not at import time
pool = ConnectionPool(DATABASE_URL, min_size=1, max_size=5, open=False)
