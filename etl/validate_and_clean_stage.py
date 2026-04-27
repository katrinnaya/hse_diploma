import sys
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parents[1] # корень проекта diploma_launch (родитель каталога etl/)
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT)) # путь добавляется один раз

import os
import re
import pandas as pd
import numpy as np
import great_expectations as ge
#from great_expectations.dataset import PandasDataset 
from etl.load_to_stage import get_engine
from sqlalchemy import text

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$") # наличие текста до и после «собачки», наличие точки в домене и отсутствие пробелов
VALID_STATUSES = {1, 2, 3, 4} 
VALID_ROLES = {"worker", "volunteer", "admin"}
CLEAN_DIR = "data/clean" # сохранить очищенные данные в директорию
CLEAN_SCHEMA = "stage_clean" # записать очищенные таблицы

def _read_stage_table(table_name):
    engine = get_engine()
    df = pd.read_sql(f"select * from stage.{table_name}", engine)
    return df

# Вспомогательные функции очистки для переиспользования
def _clean_id(df, id_col="id"): # из float в int, удаление строк с NaN, удаление дубликатов
    df = df.drop_duplicates(subset=[id_col], keep="first")
    df[id_col] = pd.to_numeric(df[id_col], errors="coerce")
    df = df.dropna(subset=[id_col])
    df[id_col] = df[id_col].astype(int)
    return df

def _clean_text_series(series, empty_vals=["nan", "None", ""]): # очистить текстовую колонку: strip, замена пустых строк на NaN
    return series.astype(str).str.strip().replace(empty_vals, np.nan)

def _clean_numeric_series(series, min_val=None, max_val=None, to_int=True): # привести к числу, обрезать по диапазону, возврат Int64 (если to_int)
    out = pd.to_numeric(series, errors="coerce")
    if min_val is not None or max_val is not None:
        out = out.where(out.between(min_val, max_val))
    if to_int:
        out = out.astype("Int64")
    return out
def _clean_date_series(series): # преобразовать дату в формат даты
    return pd.to_datetime(series, errors="coerce")

# Очистка и валидация
def _clean_users(df):
    df = _clean_id(df)
    df["role"] = df["role"].astype(str).str.strip() # если есть невидимые пробелы 
    df["age"] = _clean_numeric_series(df["age"], min_val=3, max_val=17, to_int=True) # привести возраст к числу

    df["curator_email"] = _clean_text_series(df["curator_email"])
    df["curator_email"] = df["curator_email"].where(df["curator_email"].str.match(EMAIL_RE, na=False))

    # преобразование дат в формат даты
    df["created_date"] = _clean_date_series(df["created_date"])
    df["submitted_to_curator"] = _clean_date_series(df["submitted_to_curator"])

    return df

def _clean_volunteers(df):  
    df = _clean_id(df)
    df["name"] = _clean_text_series(df["name"]) # удалить пустые имена

    df["email"] = _clean_text_series(df["email"])
    df["email"] = df["email"].where(df["email"].str.match(EMAIL_RE, na=False))


    df["phone"] = df["phone"].astype(str).str.replace(r"[^\d+]", "", regex=True) # только цифры и +
    df["phone"] = df["phone"].replace(["", "nan", "None"], np.nan)

    df["created_date"] = _clean_date_series(df["created_date"]) # преобразование дат в формат даты
    return df

def _clean_wishes(df):
    df = _clean_id(df)

    df["status_type"] = _clean_numeric_series(df["status_type"], to_int=True)
    df["status_type"] = df["status_type"].where(df["status_type"].isin(VALID_STATUSES)).astype("Int64")

    df["child_age"] = _clean_numeric_series(df["child_age"], min_val=3, max_val=17, to_int=True)
    df["volunteer_id"] = _clean_numeric_series(df["volunteer_id"], to_int=True)

    df["gift_category"] = _clean_text_series(df["gift_category"])

    # преобразование дат в формат даты
    df["created_date"] = _clean_date_series(df["created_date"])
    df["fulfilled_date"] = _clean_date_series(df["fulfilled_date"])
    return df
   
def _clean_comments(df):
    df["created_at"] = _clean_date_series(df["created_at"])
    return df

def _clean_events(df):
    df = df.drop_duplicates(subset=["wish_id", "type", "submitted"], keep="first")
    df["submitted"] = _clean_date_series(df["submitted"]) # преобразование дат в формат даты
    return df

# Great Expectations
def _validate_with_ge(df, table_name):
    """
    Проверка дф на соответствие ожиданиям (уникальность PK, диапазоны, форматы).
    """
    df_ge = ge.from_pandas(df)

    if table_name in ("users", "volunteers", "wishes"): # таблицы с первичным ключом проверить на уникальность 
        df_ge.expect_column_values_to_be_unique("id")

    # users
    if table_name == "users":
        df_ge.expect_column_values_to_be_between("age", min_value=3, max_value=17, mostly=0.98) # возраст от 3 до 17, допустимо до 2% пропусков/невалидных
        df_ge.expect_column_values_to_be_in_set("role", value_set=VALID_ROLES, mostly=0.98)

    # wishes
    elif table_name == "wishes":
        df_ge.expect_column_values_to_be_in_set("status_type", value_set=VALID_STATUSES, mostly=0.98)
        df_ge.expect_column_values_to_be_between("child_age", min_value=3, max_value=17, mostly=0.98)

    results = df_ge.validate()

    if not results.success:
        details = "\n".join([ # собрать ошибки в одну строку
            f"  - {res.expectation_config.expectation_type}: {res.result.get('unexpected_count', 0)} failed"
            for res in results.results if not res.success
        ])
        raise ValueError(f"Great Expectations не прошел для '{table_name}':\n{details}")

    return df

# Ссылочная целостность
def _check_referential_integrity(users, volunteers, wishes, comments, events):
    valid_users = set(users["id"])
    valid_volunteers = set(volunteers["id"])
    valid_wishes = set(wishes["id"])

    # невалидные ключи - NaN 
    wishes["user_id"] = wishes["user_id"].where(wishes["user_id"].isin(valid_users))
    wishes["volunteer_id"] = wishes["volunteer_id"].where(wishes["volunteer_id"].isin(valid_volunteers))

    # проверить коммент-ии без привязки к желанию 
    orphan_mask = ~comments["wish_id"].isin(valid_wishes)
    if orphan_mask.mean() > 0.05: # mean() сразу дает долю от 0 до 1
        raise ValueError(f"Обнаружены  комментарии, не привязанные к желаниям ({orphan_mask.mean():.1%})")
    comments = comments[~orphan_mask]

    orphan_e_mask = ~events["wish_id"].isin(valid_wishes)
    if orphan_e_mask.mean() > 0.05:
        raise ValueError(f"Обнаружены  события, не привязанные к желаниям ({orphan_e_mask.mean():.1%})")
    events = events[~orphan_e_mask]

    return wishes, comments, events


def _save_cleaned(users, volunteers, wishes, comments, events, engine):
    os.makedirs(CLEAN_DIR, exist_ok=True)

    with engine.begin() as conn:
        conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {CLEAN_SCHEMA}"))

    users.to_sql("users", engine, schema=CLEAN_SCHEMA, if_exists="replace", index=False)
    users.to_csv(os.path.join(CLEAN_DIR, "users.csv"), index=False, na_rep="NULL")

    volunteers.to_sql("volunteers", engine, schema=CLEAN_SCHEMA, if_exists="replace", index=False)
    volunteers.to_csv(os.path.join(CLEAN_DIR, "volunteers.csv"), index=False, na_rep="NULL")

    wishes.to_sql("wishes", engine, schema=CLEAN_SCHEMA, if_exists="replace", index=False)
    wishes.to_csv(os.path.join(CLEAN_DIR, "wishes.csv"), index=False, na_rep="NULL")

    comments.to_sql("wish_comments", engine, schema=CLEAN_SCHEMA, if_exists="replace", index=False)
    comments.to_csv(os.path.join(CLEAN_DIR, "wish_comments.csv"), index=False, na_rep="NULL")

    events.to_sql("events", engine, schema=CLEAN_SCHEMA, if_exists="replace", index=False)
    events.to_csv(os.path.join(CLEAN_DIR, "events.csv"), index=False, na_rep="NULL")

def run_validate_and_clean():
    print("Запущен этап валидации и очистки данных")
    engine = get_engine()

   # читать данные
    users = _read_stage_table("users")
    volunteers = _read_stage_table("volunteers")
    wishes = _read_stage_table("wishes")
    comments = _read_stage_table("wish_comments")
    events = _read_stage_table("events")

    # очистить
    users = _clean_users(users)
    volunteers = _clean_volunteers(volunteers)
    wishes = _clean_wishes(wishes)
    comments = _clean_comments(comments)
    events = _clean_events(events)

    # Great Expectations
    users = _validate_with_ge(users, "users")
    volunteers = _validate_with_ge(volunteers, "volunteers")
    wishes = _validate_with_ge(wishes, "wishes")

    # проверить внешние ключи
    wishes, comments, events = _check_referential_integrity(users, volunteers, wishes, comments, events)

    # сохранить в БД в новую схему и в директорию файлами CSV
    _save_cleaned(users, volunteers, wishes, comments, events, engine)

    print("Этап валидации пройден")

    return users, volunteers, wishes, comments, events

if __name__ == "__main__":
    try:
        run_validate_and_clean()
    except Exception as e:
        print(f"Ошибка этапа валидации: {e}")
        raise 