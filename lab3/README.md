# Лабораторна робота №3

## Опрацювання даних з IoT-сенсорів за допомогою serverless-технологій

## Архітектура

```mermaid
flowchart TD
    A[IoT Emulator] --> B[Ingest]
    B --> C[Service Bus]
    C --> D[ProcessMeasurement]
    D --> E[PostgreSQL]
    D --> F[Cosmos DB]
    D -->|Error| G[DLQ]
    E --> H[GetHistory]
    F --> H
    H --> I[HTTP Client]
    A --> J[GetUploadUrl]
    J -->|SAS URL| A
    A -->|Image upload| K[Blob Storage]
    I -->|Read image| K
```

Емулятор генерує вимірювання та надсилає їх через REST API до Azure Functions. Повідомлення передаються до Azure Service Bus, після чого обробляються функцією ProcessMeasurement.

Оброблені вимірювання зберігаються в PostgreSQL, сирі дані — у Cosmos DB, а зображення камери — в Azure Blob Storage.

## Публічна адреса приймача

https://iot-func-d1c2e957.azurewebsites.net/measurements

## REST API

| Метод | Адреса | Призначення |
|---|---|---|
| POST | /measurements | Надсилання вимірювань |
| GET | /sensors/{sensor_id}/history | Отримання історії |
| POST | /cameras/{sensor_id}/upload-url | Отримання SAS URL |

Для доступу до REST API використовується заголовок x-api-key.

## Датчики

| Датчик | Інтервал | Одиниця вимірювання |
|---|---|---|
| Температура | 100 мс | C |
| Вологість | 80 мс | % |
| Освітленість | 60 мс | lx |
| Камера | 20 с | bytes |


## Структура проєкту

```text
cloud-lab3/
├── README.md
├── emulator/
│   ├── emulator.py
│   ├── camera.py
│   ├── config.json
│   ├── requirements.txt
│   └── Dockerfile
├── functions/
│   ├── function_app.py
│   ├── storage.py
│   ├── raw_storage.py
│   ├── blob_storage.py
│   ├── requirements.txt
│   └── host.json
├── terraform/
│   ├── main.tf
│   ├── database.tf
│   ├── cosmos.tf
│   ├── blob.tf
│   └── deploy.tf
└── docs/
    ├── ARCHITECTURE.md
    ├── INGEST.md
    ├── PROCESSING.md
    ├── DATA.md
    ├── DLQ.md
    ├── NOSQL.md
    └── BLOB.md
```

