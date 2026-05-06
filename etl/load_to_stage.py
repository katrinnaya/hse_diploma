"""
Загрузка 5 CSV из data/raw в PostgreSQL, схема stage (промежуточный слой)
Параметры подключения — diploma_launch/.env
"""
import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

_PROJECT_ROOT = Path(__file__).resolve().parents[1] # корень проекта diploma_launch (родитель каталога etl/)
load_dotenv(_PROJECT_ROOT / ".env")

RAW_DIR = _PROJECT_ROOT / "data" / "raw"

TABLE_FILES = {
    "users": ("users.csv",), # через запятые чтобы был картеж (имя файла, )
    "volunteers": ("volunteers.csv",),
    "wishes": ("wishes.csv",),
    "wish_comments": ("wish_comments.csv",),
    "events": ("events.csv",),
}

def _resolve_csv(candidates):
    for name in candidates:
        path = RAW_DIR / name
        if path.is_file():
            return path
    raise FileNotFoundError(
        f"Ни один из файлов не найден в {RAW_DIR}: {', '.join(candidates)}" # на случай если не сгенерированы файлы и нет в нужной директории
    )


def get_engine():
    host = os.getenv("POSTGRES_HOST")
    port = os.getenv("POSTGRES_PORT")
    db = os.getenv("POSTGRES_DB")
    user = os.getenv("POSTGRES_USER")
    password = os.getenv("POSTGRES_PASSWORD")
    url = f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{db}"
    return create_engine(url)


def load_stage():
    engine = get_engine()

    with engine.begin() as conn:
        conn.execute(text("CREATE SCHEMA IF NOT EXISTS stage"))

    for table_name, candidates in TABLE_FILES.items():
        file_path = _resolve_csv(candidates)
        df = pd.read_csv(file_path, na_values=["NULL"])
        df.to_sql(table_name, engine, schema="stage", if_exists="replace", index=False)
        print(f"Загружено в stage.{table_name}: {len(df)} строк")


if __name__ == "__main__":
    load_stage()
