"""
Генератор синтетических данных.
Создание таблиц: users, volunteers, wishes, wish_comments, events.
"""

import sys
import os
import random
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from faker import Faker

# Инициализация Faker
fake = Faker('ru_RU')
Faker.seed(42)
np.random.seed(42)

# КОНСТАНТЫ
DEPARTMENTS = [
    'Информационные технологии',
    'Отдел кадров',
    'Финансы и бухгалтерия',
    'Продажи и маркетинг',
    'Логистика и доставка',
    'Юридический отдел',
    'Администрация',
    'Маркетинг',
    'Обслуживание клиентов',
    'Разработка продуктов'
]
DEPARTMENT_WEIGHTS = [0.25, 0.15, 0.15, 0.1, 0.1, 0.08, 0.07, 0.05, 0.03, 0.02]

REGIONS = [
    'Москва', 'Санкт-Петербург', 'Новосибирск', 'Екатеринбург', 'Казань',
    'Нижний Новгород', 'Челябинск', 'Самара', 'Омск', 'Ростов-на-Дону',
    'Уфа', 'Красноярск', 'Кострома', 'Владивосток', 'Вологда','Воронеж', 'Волгоград',
    'Краснодар', 'Саратов', 'Тюмень', 'Тольятти', 'Ижевск',
    'Барнаул', 'Ульяновск', 'Иркутск', 'Хабаровск', 'Ярославль',
    'Мурманск', 'Кемерово', 'Новокузнецк', 'Оренбург', 'Владивосток', 'Пермь'
]

GIFT_CATALOG = [
    # Игрушки
    'Конструктор LEGO', 'Робот-пылесос', 'Мягкая игрушка Медведь',
    'Настольная игра "Монополия"', 'Кукла Барби', 'Игрушечный автомобиль Mercedes-Benz',
    'Планшет для рисования Huion', 'Детский самокат', 'Детский велосипед','Игрушечная кухня с аксессуарами', 'Лего-робот Mindstorms',
    # Книги
    'Книга "Гарри Поттер и философский камень"', 'Энциклопедия "Животные мира"',
    'Комикс "Человек-паук: Спайдер-верс"', 'Книга "Динозавры: полная энциклопедия"',
    'Раскраска "Мир животных"', 'Книга "Как стать программистом за 24 часа"',
    'Книга "Путешествия Гулливера"', 'Книга "Три мушкетера"',
    # Одежда
    'Футболка с принтом', 'Куртка осенняя', 'Брюки спортивные', 'зимняя Columbia',
    'Спортивный костюм Nike', 'Шапка-ушанка', 'Рюкзак школьный',
    'Детские кроссовки Puma', 'Пальто осеннее', 'Пижама с мультяшками',
    # Техника
    'Наушники беспроводные', 'Смартфон', 'Планшет', 'Часы',
    'Компьютерный монитор', 'Беспроводная клавиатура',
    'Портативная колонка', 'Видеокамера',
    # Другое
    'Подарочный сертификат в книжный магазин', 'Подарочный сертификат в магазин игрушек',
    'Набор для рисования акварелью', 'Набор для химических опытов',
    'Магнитный конструктор Magformers', 'Настольный футбол', 'Баскетбольный мяч'
]

WISH_STATUSES = [1, 2, 3, 4] # 1-создано, 2-одобрено, 3-забронировано, 4-исполнено
STATUS_WEIGHTS = [0.1, 0.3, 0.2, 0.4]

CURATOR_ORG_PREFIXES = [
    'Детский центр',
    'Социальный центр',
    'Благотворительный фонд',
    'Региональное отделение НКО',
]
CURATOR_ORG_TITLES = ['«Радуга»', '«Солнышко»', '«Дружба»', '«Надежда»', '«Росток»']


# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
def categorize_gift(gift_name):
    """Категоризация подарков по названию"""
    if not gift_name:
        return 'Другое'
    gift_name_lower = gift_name.lower()
    if any(word in gift_name_lower for word in [
        'конструктор', 'робот', 'игрушка', 'кукла', 'машинка', 'кухня', 'пазл',
        'магнитный', 'настольная игра', 'футбол', 'мяч', 'шахматы', 'лего'
    ]):
        return 'Игрушки'
    elif any(word in gift_name_lower for word in [
        'книга', 'энциклопедия', 'комикс', 'раскраска', 'учебник', 'роман',
        'повесть', 'сказка', 'словарь', 'путеводитель'
    ]):
        return 'Книги'
    elif any(word in gift_name_lower for word in [
        'футболка', 'куртка', 'обувь', 'одежда', 'шапка', 'костюм', 'рюкзак',
        'пальто', 'штаны', 'кофта', 'джинсы', 'пижама', 'свитер'
    ]):
        return 'Одежда'
    elif any(word in gift_name_lower for word in [
        'планшет', 'телефон', 'наушники', 'компьютер', 'смартфон', 'пылесос',
        'часы', 'монитор', 'клавиатура', 'колонка', 'камера', 'гаджет',
        'электроника', 'айпад', 'ноутбук', 'видеокамера'
    ]):
        return 'Техника'
    else:
        return 'Другое'


# ФУНКЦИИ ГЕНЕРАЦИИ ТАБЛИЦ 
def generate_t_users(n=1000):
    """Таблица t_users"""
    users = []
    for i in range(n):
        user_id = i + 1
        role = random.choice(['worker', 'volunteer', 'admin'])
        child_name = fake.name()
        age = int(np.clip(np.random.normal(8, 3), 3, 17)) # от 3 до 17 лет, пик в 8 лет

        if random.random() < 0.8:  # 80% до 20 декабря
            created_date = fake.date_time_between(
                start_date=datetime(2025, 12, 1),
                end_date=datetime(2025, 12, 20)
            )
        else:
            created_date = fake.date_time_between(
                start_date=datetime(2025, 12, 21),
                end_date=datetime(2025, 12, 31)
            )

        region_city = random.choice(REGIONS)
        curator_org = f'{random.choice(CURATOR_ORG_PREFIXES)} {random.choice(CURATOR_ORG_TITLES)}, {region_city}'

        # редкие артефакты: организация без города
        if random.random() < 0.01:
            curator_org = random.choice([
                'Временный куратор (город уточняется)',
                'Организация, реквизиты в процессе согласования',
            ])

        curator_email = fake.email()
        curator_phone = fake.phone_number()

        # Артефакты качества
        if random.random() < 0.02:   # невалидные email (2%)
            curator_email = random.choice(['user@', 'usergmail.com', 'invalid-email', 'test@'])
        if random.random() < 0.03:   # пропуски email (3%)
            curator_email = None
        if random.random() < 0.01:   # ошибка в возрасте (1%)
            age = random.choice(['unknown', 'N/A', ''])

        department = random.choices(DEPARTMENTS, weights=DEPARTMENT_WEIGHTS)[0]

        users.append({
            'id': user_id,
            'token': fake.uuid4(),
            'created_date': created_date.strftime('%Y-%m-%d %H:%M:%S'),
            'child_name': child_name,
            'child_address': fake.address(),
            'age': age,
            'curator_email': curator_email,
            'curator_tel': curator_phone,
            'curator_address': fake.address(),
            'role': role,
            'submitted_to_curator': fake.date_time_between(
                start_date=created_date,
                end_date=datetime(2025, 12, 25)
            ).strftime('%Y-%m-%d %H:%M:%S'),
            'curator_org': curator_org,
            'refusal': random.choice([True, False]) if random.random() < 0.1 else False,
            'department': department,
        })

    df = pd.DataFrame(users)

    # дубли (0.5%)
    num_duplicates = int(0.005 * n)
    if num_duplicates > 0:
        duplicates = df.sample(n=num_duplicates, replace=False)
        df = pd.concat([df, duplicates], ignore_index=True)

    return df


def generate_t_volunteer(n=450, users_df=None):
    """Таблица t_volunteers"""
    if users_df is None:
        raise ValueError("Нужна таблица t_users для поля user_id")

    base = users_df.drop_duplicates(subset=['id'], keep='first')
    mask = base['role'].isin(['worker', 'volunteer'])
    eligible = base[mask] if len(base[mask]) >= min(n, 30) else base
    ids = eligible['id'].tolist()

    if len(ids) >= n:
        picked_ids = random.sample(ids, n)
    else:
        picked_ids = random.sample(ids, len(ids)) + random.choices(ids, k=n - len(ids))

    volunteers = []
    for i in range(n):
        volunteer_id = i + 1
        user_id = picked_ids[i]

        email = fake.email()
        if random.random() < 0.02:   # невалидные email (2%)
            email = random.choice(['volunteer@', 'bad-email', None])

        name = fake.name()
        if random.random() < 0.01:   # 1% пропусков в имени
            name = None

        created_date = fake.date_time_between(
            start_date=datetime(2025, 11, 1),
            end_date=datetime(2025, 12, 20),
        )

        volunteers.append({
            'id': volunteer_id,
            'created_date': created_date.strftime('%Y-%m-%d %H:%M:%S'),
            'user_id': user_id,
            'name': name,
            'email': email,
            'phone': fake.phone_number(),
        })

    df = pd.DataFrame(volunteers)

    num_duplicates = int(0.003 * n)   # дубли (0.3%)
    if num_duplicates > 0:
        duplicates = df.sample(n=num_duplicates, replace=False)
        df = pd.concat([df, duplicates], ignore_index=True)

    return df


def generate_t_wishes(n=1500, users_df=None, volunteers_df=None):
    """Таблица t_wishes"""
    if users_df is None or volunteers_df is None:
        raise ValueError("Требуются данные users и volunteers")

    users_unique = users_df.drop_duplicates(subset=['id'], keep='first')
    user_ids = users_unique['id'].tolist()
    volunteer_ids = volunteers_df['id'].tolist()
    wishes = []

    for i in range(n):
        wish_id = i + 1
        user_id = random.choice(user_ids)
        user_row = users_unique[users_unique['id'] == user_id].iloc[0]

        child_name = user_row['child_name']
        child_age = user_row['age']

        gift_name = random.choice(GIFT_CATALOG)
        if random.random() < 0.02:
            gift_name = None

        created_date = fake.date_time_between(
            start_date=datetime(2025, 12, 1),
            end_date=datetime(2025, 12, 25)
        )

        status = random.choices(WISH_STATUSES, weights=STATUS_WEIGHTS)[0]
        if random.random() < 0.01:   # невалидные статусы (1%)
            status = random.choice([0, 5, -1, 99])

        volunteer_id = None
        fulfilled_date = None

        if status >= 3 and random.random() > 0.1:
            if 'user_id' in volunteers_df.columns:
                others = volunteers_df[volunteers_df['user_id'] != user_id]['id'].tolist()
                pool = others if others else volunteer_ids
            else:
                pool = volunteer_ids
            volunteer_id = random.choice(pool)

            if status == 4:   # Исполнено
                fulfilled_date = fake.date_time_between(
                    start_date=created_date,
                    end_date=datetime(2025, 12, 31)
                ).strftime('%Y-%m-%d %H:%M:%S')

        wishes.append({
            'id': wish_id,
            'created_date': created_date.strftime('%Y-%m-%d %H:%M:%S'),
            'user_id': user_id,
            'child_name': child_name,
            'child_age': child_age,
            'image_url': f"https://example.com/images/{fake.uuid4()}.jpg",
            'gift_name': gift_name,
            'link': f"https://marketplace.com/item/{fake.uuid4()}" if gift_name else None,
            'delivery_address': user_row['curator_address'] if random.random() > 0.3 else fake.address(),
            'volunteer_id': volunteer_id,
            'status_type': status,
            'fulfilled_date': fulfilled_date,
            'gift_category': categorize_gift(gift_name)
        })

    df = pd.DataFrame(wishes)

    num_duplicates = int(0.004 * n)   # дубли (0.4%)
    if num_duplicates > 0:
        duplicates = df.sample(n=num_duplicates, replace=False)
        df = pd.concat([df, duplicates], ignore_index=True)

    return df


def generate_t_wish_comments(wishes_df):
    """Таблица t_wish_comments"""
    comments_by_status = {
        1: [
            'Заявка принята и ожидает проверки куратора.',
            'Письмо зарегистрировано, ждите подтверждения.',
            'Желание добавлено в систему и находится в очереди.'
        ],
        2: [
            'Заявка одобрена куратором и открыта для дарителей.',
            'Проверка завершена: желание опубликовано.',
            'Все корректно, можно выбирать желание к исполнению.'
        ],
        3: [
            'Желание забронировано дарителем, идет подготовка.',
            'Даритель уже назначен, ожидаем передачу подарка.',
            'Заявка в работе, куратор контролирует срок исполнения.'
        ],
        4: [
            'Подарок передан ребенку, заявка закрыта.',
            'Желание успешно исполнено. Спасибо за участие!',
            'Статус обновлен: исполнено, подтверждение получено.'
        ]
    }

    comments = []
    for _, wish in wishes_df.iterrows():
        if random.random() < 0.7:   # 70% желаний имеют комментарии
            num_comments = random.randint(1, 2)
            status = int(wish['status_type']) if pd.notna(wish['status_type']) else 1
            text_pool = comments_by_status.get(status, comments_by_status[1])

            for _ in range(num_comments):
                comments.append({
                    'wish_id': wish['id'],
                    'comment': random.choice(text_pool),
                    'created_at': fake.date_time_between(
                        start_date=datetime.strptime(wish['created_date'], '%Y-%m-%d %H:%M:%S'),
                        end_date=datetime(2025, 12, 31)
                    ).strftime('%Y-%m-%d %H:%M:%S')
                })

    return pd.DataFrame(comments)


def generate_t_events(wishes_df):
    """Таблица t_events"""
    event_types = ['created', 'approved', 'reserved', 'fulfilled']
    events = []

    for _, wish in wishes_df.iterrows():
        # 0: created
        events.append({
            'wish_id': wish['id'],
            'type': event_types[0],
            'submitted': wish['created_date']
        })

        # 1: approved
        if wish['status_type'] >= 2:
            events.append({
                'wish_id': wish['id'],
                'type': event_types[1],
                'submitted': fake.date_time_between(
                    start_date=datetime.strptime(wish['created_date'], '%Y-%m-%d %H:%M:%S'),
                    end_date=datetime(2025, 12, 20)
                ).strftime('%Y-%m-%d %H:%M:%S')
            })

        # 2: reserved
        if wish['status_type'] >= 3 and wish['volunteer_id']:
            events.append({
                'wish_id': wish['id'],
                'type': event_types[2],
                'submitted': fake.date_time_between(
                    start_date=datetime.strptime(wish['created_date'], '%Y-%m-%d %H:%M:%S'),
                    end_date=datetime(2025, 12, 25)
                ).strftime('%Y-%m-%d %H:%M:%S')
            })

        # 3: fulfilled
        if wish['status_type'] == 4 and wish['fulfilled_date']:
            events.append({
                'wish_id': wish['id'],
                'type': event_types[3],
                'submitted': wish['fulfilled_date']
            })

    df = pd.DataFrame(events)

    num_duplicates = int(0.002 * len(df))   # дубли (0.2%)
    if num_duplicates > 0:
        duplicates = df.sample(n=num_duplicates, replace=False)
        df = pd.concat([df, duplicates], ignore_index=True)

    return df


# ОСНОВНАЯ ФУНКЦИЯ 
def main():
    os.makedirs('data/raw', exist_ok=True)

    print("1. Генерация users...")
    users_df = generate_t_users(1000)

    print("2. Генерация volunteers...")
    volunteers_df = generate_t_volunteer(450, users_df)

    print("3. Генерация wishes...")
    wishes_df = generate_t_wishes(1500, users_df, volunteers_df)

    print("4. Генерация wish_comments...")
    comments_df = generate_t_wish_comments(wishes_df)

    print("5. Генерация events...")
    events_df = generate_t_events(wishes_df)

    # Приведение типа для целочисленных с возможными пропусками
    wishes_df['volunteer_id'] = wishes_df['volunteer_id'].astype('Int64')

    # Сохранение
    users_df.to_csv('data/raw/users.csv', index=False, na_rep='NULL')
    volunteers_df.to_csv('data/raw/volunteers.csv', index=False, na_rep='NULL')
    wishes_df.to_csv('data/raw/wishes.csv', index=False, na_rep='NULL')
    comments_df.to_csv('data/raw/wish_comments.csv', index=False, na_rep='NULL')
    events_df.to_csv('data/raw/events.csv', index=False, na_rep='NULL')

    print(f"\nГенерация завершена")
    print(f"   users: {len(users_df)} записей")
    print(f"   volunteers: {len(volunteers_df)} записей")
    print(f"   wishes: {len(wishes_df)} записей")
    print(f"   wish_comments: {len(comments_df)} записей")
    print(f"   events: {len(events_df)} записей")


if __name__ == "__main__":
    main()