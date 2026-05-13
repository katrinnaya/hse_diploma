import sys
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parents[1] # корень проекта diploma_launch (родитель каталога etl/)
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT)) # путь добавляется один раз

import pandas as pd
from sqlalchemy import text

from etl.load_to_stage import get_engine


STATUS_MAP = {1: "Создано", 2: "Одобрено", 3: "Забронировано", 4: "Исполнено"}
CLEAN_SCHEMA = "stage_clean"
TARGET_SCHEMA = "curated"

REGIONS = sorted( # список городов для извлечения из организации (новая переменная, тк генерация в пайплайне не участвует)
    {"Москва", "Санкт-Петербург", "Новосибирск", "Екатеринбург", "Казань",
     "Нижний Новгород", "Челябинск", "Самара", "Омск", "Ростов-на-Дону",
     "Уфа", "Красноярск", "Кострома", "Владивосток", "Вологда", "Воронеж", "Волгоград",
     "Краснодар", "Саратов", "Тюмень", "Тольятти", "Ижевск", "Барнаул",
     "Ульяновск", "Иркутск", "Хабаровск", "Ярославль", "Мурманск",
     "Кемерово", "Новокузнецк", "Оренбург", "Пермь"},
    key=len, reverse=True
)

def _extract_region(value): # извлечь название города из названия организации (для таблицы dim_region)
    if pd.isna(value):
        return None
    text_value = str(value)
    for city in REGIONS:
        if city in text_value:
            return city
    return None

def _read_clean_tables(engine):
    users = pd.read_sql(f"select * from {CLEAN_SCHEMA}.users", engine)
    volunteers = pd.read_sql(f"select * from {CLEAN_SCHEMA}.volunteers", engine)
    wishes = pd.read_sql(f"select * from {CLEAN_SCHEMA}.wishes", engine)
    
    # защитная операция. на случай, если таблица грязная или повторного запуска для отладки
    for df in [users, volunteers, wishes]:
        df.columns = df.columns.str.strip()
    return users, volunteers, wishes

def transform_to_curated():
    print("Загрузка данных в витрину")
    engine = get_engine()
    
    users, volunteers, wishes = _read_clean_tables(engine)
    
    # защитная операция. на случай, если таблица грязная или повторного запуска для отладки
    users = users.drop_duplicates(subset=['id']).copy()
    volunteers = volunteers.drop_duplicates(subset=['id']).copy()
    wishes = wishes.drop_duplicates(subset=['id']).copy()
    
    users['curator_org_region'] = users['curator_org'].apply(_extract_region) # извлечь город из названия организации
    
    # Построение таблиц измерений (dim) - витрина звезда
    # dim_department. справочник огранизаций
    dim_department = users[['department']].dropna().drop_duplicates().sort_values('department').reset_index(drop=True)
    dim_department['department_id'] = dim_department.index + 1 # нумерация с 1
    
    # dim_region. справочник регионов
    dim_region = (users[['curator_org_region']].dropna().drop_duplicates()
                  .rename(columns={'curator_org_region': 'region_name'})
                  .sort_values('region_name').reset_index(drop=True))
    dim_region['region_id'] = dim_region.index + 1 # нумерация с 1
    
    # dim_status. справочник статусов
    dim_status = pd.DataFrame({'status_id': list(STATUS_MAP.keys()), 'status_name': list(STATUS_MAP.values())})
    
    # dim_gift_category. справочник категорий подарков
    dim_gift_category = wishes[['gift_category']].dropna().drop_duplicates().sort_values('gift_category').reset_index(drop=True)
    dim_gift_category['category_id'] = dim_gift_category.index + 1 # нумерация с 1
    
    # dim_date. диапазон по датам желаний
    min_date = pd.to_datetime(wishes['created_date']).min()
    max_date = pd.to_datetime(wishes['created_date']).max()
    if pd.isna(min_date) or pd.isna(max_date):
        min_date, max_date = pd.Timestamp('2025-11-01'), pd.Timestamp('2025-12-31') # запас на случай пустых данных
        
    dim_date = pd.DataFrame({'full_date': pd.date_range(min_date, max_date, freq='D')}) # если нет даты, то генерация диапазона дней
    dim_date['date_key'] = dim_date['full_date'].dt.strftime('%Y-%m-%d') # стабильный строковый ключ для JOIN
    dim_date['date_id'] = dim_date.index + 1
    dim_date['year'] = dim_date['full_date'].dt.year
    dim_date['month'] = dim_date['full_date'].dt.month
    dim_date['day'] = dim_date['full_date'].dt.day
    dim_date['quarter'] = dim_date['full_date'].dt.quarter
    dim_date['day_of_week'] = dim_date['full_date'].dt.isocalendar().day
    dim_date['is_weekend'] = dim_date['day_of_week'].isin([6, 7]) #сб, вс - выходные
    #dim_date['is_holiday'] = dim_date['full_date'].dt.date.isin(holidays_2025) # список выходных дней
   
    # dim_user. таблица пользователей с привязкой к измерениям
    dim_user = users[['id', 'role', 'department', 'curator_org_region']].rename(
        columns={'id': 'user_id', 'curator_org_region': 'region_name'})
    dim_user = dim_user.merge(dim_department, on='department', how='left')
    dim_user = dim_user.merge(dim_region, on='region_name', how='left')
    dim_user = dim_user[['user_id', 'role', 'department_id', 'region_id']]
    
    # dim_volunteer. таблица исполнителей с привязкой к измерениям
    dim_volunteer = volunteers.rename(columns={'id': 'volunteer_id'}).copy()
    dim_volunteer['date_key'] = pd.to_datetime(dim_volunteer['created_date'], errors='coerce').dt.strftime('%Y-%m-%d')
    dim_volunteer = dim_volunteer.merge(dim_date[['date_id', 'date_key']], on='date_key', how='left')

    dim_volunteer = dim_volunteer.rename(columns={'date_id': 'registration_date_id'})
    dim_volunteer = dim_volunteer[['volunteer_id', 'name', 'email', 'phone', 'registration_date_id']]
    
    # dim_curator. таблица кураторов с привязкой к измерениям
    dim_curator = users[['curator_org', 'curator_email', 'curator_tel', 'curator_org_region']].drop_duplicates().rename(
        columns={'curator_org': 'org_name', 'curator_email': 'contact_email', 'curator_tel': 'contact_phone', 'curator_org_region': 'region_name'})
    dim_curator = dim_curator.merge(dim_region, on='region_name', how='left')
    dim_curator = dim_curator.drop(columns=['region_name']).reset_index(drop=True) # удаление после слияния
    dim_curator['curator_id'] = dim_curator.index + 1 # нумерация с 1
    dim_curator = dim_curator[['curator_id', 'org_name', 'contact_email', 'contact_phone', 'region_id']]
    
    # Маппинг user_id + curator_id
    # для каждого пользователя найти ИД куратора по org_name. В таблице фактов будет curator_id
    user_curator_map = users[['id', 'curator_org']].rename(columns={'id': 'user_id'}).merge(
        dim_curator[['curator_id', 'org_name']], left_on='curator_org', right_on='org_name', how='left')
    
    # fact_wish_events. таблица фактов
    fact = wishes.rename(columns={'id': 'wish_event_id'}).copy()
    fact['created_date'] = pd.to_datetime(fact['created_date'], errors='coerce')
    fact['fulfilled_date'] = pd.to_datetime(fact['fulfilled_date'], errors='coerce')
    fact['date_key'] = fact['created_date'].dt.strftime('%Y-%m-%d') # строковый ключ для JOIN

    # присоединить внешние ключи к каждой строке заявки
    fact = fact.merge(dim_date[['date_id', 'date_key']], on='date_key', how='left')
    fact = fact.merge(dim_status, left_on='status_type', right_on='status_id', how='left')
    fact = fact.merge(dim_gift_category, on='gift_category', how='left')
    fact = fact.merge(dim_user[['user_id', 'department_id', 'region_id']], on='user_id', how='left')
    fact = fact.merge(user_curator_map[['user_id', 'curator_id']], on='user_id', how='left')
    
    # вычисляемые поля
    fact['is_fulfilled'] = (fact['status_id'] == 4).astype(bool) # выполнена заявка, если статус=4
    fact['days_to_fulfill'] = (fact['fulfilled_date'] - fact['created_date']).dt.days # кол-во дней с создания до выполнения
    
    # выбрать нужные колонки
    fact_wish_events = fact[[
        'wish_event_id', 'user_id', 'volunteer_id', 'curator_id', 'date_id', 'status_id', 'department_id',
        'region_id', 'gift_category','is_fulfilled', 'days_to_fulfill', 'child_age'
    ]].rename(columns={'gift_category': 'gift_category_id'})
    
    # Замена названий категорий на ИД - только внешний ключ, не текст
    categ_map = dim_gift_category.set_index('gift_category')['category_id']
    fact_wish_events['gift_category_id'] = fact_wish_events['gift_category_id'].map(categ_map)
    fact_wish_events['gift_category_id'] = pd.to_numeric(fact_wish_events['gift_category_id'], errors='coerce')
    
    # Запись в схему curated
    with engine.begin() as conn:
        conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {TARGET_SCHEMA}"))
        
    tables_to_save = {
        'dim_department': dim_department.rename(columns={'department': 'department_name'})[['department_id', 'department_name']],
        'dim_region': dim_region[['region_id', 'region_name']],
        'dim_status': dim_status,
        'dim_gift_category': dim_gift_category.rename(columns={'gift_category': 'category_name'})[['category_id', 'category_name']],
        'dim_date': dim_date[['date_id', 'full_date', 'year', 'month', 'day', 'quarter', 'day_of_week', 'is_weekend']],
        'dim_user': dim_user,
        'dim_volunteer': dim_volunteer,
        'dim_curator': dim_curator,
        'fact_wish_events': fact_wish_events
    }
    
    for table_name, df in tables_to_save.items():
        df.to_sql(table_name, engine, schema=TARGET_SCHEMA, if_exists='replace', index=False)
        print(f"  Загружено {TARGET_SCHEMA}.{table_name}: {len(df)} строк")
        
    print("Этап трансформации в витрину пройден")

if __name__ == '__main__':
    try:
        transform_to_curated()
    except Exception as e:
        print(f"Ошибка этапа трансформации: {e}")
        raise   