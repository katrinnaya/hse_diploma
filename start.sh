#!/bin/bash
set -e

# 1. Проверка окружения
if ! command -v docker &> /dev/null; then
    echo "ОШИБКА: Docker не установлен. Установите Docker и повторите запуск."
    exit 1
fi

if [ ! -f .env ]; then
    echo "Файл .env отсутствует. Создаю из .env.example..."
    cp .env.example .env
    echo "Проверьте настройки в .env и запустите скрипт снова."
    exit 1
fi

# Экспортируем переменные для использования в скрипте (ожидание БД)
export $(grep -v '^#' .env | xargs)

# 2. Запуск контейнеров 
echo "Сборка и запуск контейнеров (может занять несколько минут)..."
docker compose up --build -d

# 3. Ожидание готовности 
echo "Ожидание готовности базы данных..."
until docker exec diploma_postgres_data pg_isready -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" &> /dev/null; do
    echo "База данных еще не готова, ждем..."
    sleep 3
done

echo "Ожидание инициализации Airflow (60 секунд)..."
sleep 60

# 4. Генерация данных внутри контейнера 
RUN_GEN=0
if [ -z "$(ls -A data/raw 2>/dev/null)" ]; then
    echo "Каталог data/raw пуст. Запускаю генерацию..."
    RUN_GEN=1
else
    echo "-------------------------------------------------------"
    read -p "Данные уже существуют в data/raw. Пересоздать? (y/N): " -r
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        RUN_GEN=1
    fi
fi

if [ "$RUN_GEN" -eq 1 ]; then
    echo "Выполнение generate_data.py в контейнере scheduler..."
    docker exec diploma_airflow_scheduler python /opt/airflow/generate_data.py
    
    echo "Проверка сгенерированных файлов в data/raw/:"
    # Выводим список файлов через ls внутри контейнера для верификации
    docker exec diploma_airflow_scheduler ls -lh /opt/airflow/data/raw/
    echo "Генерация завершена успешно."
fi

# 5. Запуск ETL-пайплайна в Airflow
echo "-------------------------------------------------------"
read -p "Запустить ETL-пайплайн в Airflow прямо сейчас? (y/N): " -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "Активация и запуск DAG wish_etl_pipeline..."
    # unpause делает DAG активным (синий переключатель в UI)
    docker exec diploma_airflow_scheduler airflow dags unpause wish_etl_pipeline
    docker exec diploma_airflow_scheduler airflow dags trigger wish_etl_pipeline
    echo "Пайплайн запущен! Следить за прогрессом: http://localhost:8080"
fi

echo "======================================================="
echo "ПРОЕКТ ЗАПУЩЕН УСПЕШНО"
echo "Airflow UI: http://localhost:8080 (admin / admin)"
echo "Metabase:   http://localhost:3000"
echo "======================================================="
