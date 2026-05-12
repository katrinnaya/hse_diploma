#!/bin/bash
set -e

# ================== 1. Проверка Docker и Docker Compose ==================
if ! command -v docker &> /dev/null; then
    echo "ОШИБКА: Docker не установлен. Установите Docker и повторите запуск."
    exit 1
fi

if ! docker compose version &> /dev/null && ! docker-compose version &> /dev/null; then
    echo "ОШИБКА: Docker Compose не найден. Установите плагин compose или docker-compose."
    exit 1
fi

# ================== 2. Настройка переменных окружения ==================
if [ ! -f .env ]; then
    echo "Файл .env отсутствует. Создаю из примера .env.example..."
    cp .env.example .env
    echo "Создан файл .env на основе примера. Проверьте настройки и запустите скрипт повторно."
    exit 1
fi

# Загружаем переменные из .env (только для предупреждений, не экспортируя в окружение)
source .env 2>/dev/null || true

# ================== 3. Генерация синтетических данных (опционально) ==================
NEED_GENERATE=0
if [ ! -d data/raw ] || [ -z "$(ls -A data/raw 2>/dev/null)" ]; then
    echo "Каталог data/raw пуст или отсутствует."
    NEED_GENERATE=1
else
    read -p "Данные уже существуют. Хотите пересоздать их? (y/N): " -r
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        NEED_GENERATE=1
    fi
fi

if [ "$NEED_GENERATE" -eq 1 ]; then
    if ! command -v python3 &> /dev/null; then
        echo "ОШИБКА: Python3 не установлен. Установите Python3 и библиотеки из requirements.txt, затем запустите генерацию вручную."
        exit 1
    fi
    echo "Генерация синтетических данных..."
    python3 generate_data.py
    echo "Данные сгенерированы в data/raw/"
fi

# ================== 4. Сборка и запуск контейнеров ==================
echo "Сборка и запуск контейнеров..."
docker compose up --build -d

# ================== 5. Ожидание готовности сервисов ==================
echo "Ожидание готовности баз данных и Airflow..."
# Ждём, когда postgres_data станет доступен
until docker exec diploma_postgres_data pg_isready -U "${POSTGRES_USER:-diploma_user}" -d "${POSTGRES_DB:-diploma}" &> /dev/null; do
    sleep 2
done

# Airflow инициализируется примерно через 10-15 секунд после готовности БД
echo "Ожидание запуска Airflow..."
sleep 15

# ================== 6. Запуск DAG (опционально) ==================
read -p "Запустить ETL-пайплайн в Airflow? (y/N): " -r
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "Запуск DAG wish_etl_pipeline..."
    docker exec diploma_airflow_scheduler airflow dags trigger wish_etl_pipeline
    echo "DAG запущен. Наблюдать за выполнением можно в Airflow UI (http://localhost:8080)."
fi

echo "Готово. Airflow UI: http://localhost:8080 (логин: admin, пароль: admin)"
echo "Metabase: http://localhost:3000 (при первом входе создайте администратора)"