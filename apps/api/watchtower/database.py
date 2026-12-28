import os
from collections.abc import Generator

from dotenv import load_dotenv
from sqlalchemy import URL, create_engine, make_url
from sqlalchemy.orm import Session, sessionmaker


load_dotenv()

DATABASE_URL_VALUE = os.getenv("DATABASE_URL")
if DATABASE_URL_VALUE:
    DATABASE_URL = make_url(DATABASE_URL_VALUE)
    if DATABASE_URL.drivername == "postgresql":
        DATABASE_URL = DATABASE_URL.set(drivername="postgresql+psycopg")
else:
    DATABASE_URL = URL.create(
        drivername="postgresql+psycopg",
        username=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        host=os.environ["DB_HOST"],
        port=int(os.environ["DB_PORT"]),
        database=os.environ["DB_NAME"],
)

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    hide_parameters=True,
    connect_args={"connect_timeout": 3}
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False
)


def get_db() -> Generator[Session, None, None]:
    with SessionLocal() as session:
        yield session
