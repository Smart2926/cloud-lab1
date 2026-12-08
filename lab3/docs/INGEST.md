# Приймання даних у чергу

## Архітектура

Emulator → Azure Functions → Azure Service Bus

Для приймання вимірювань використовується Azure Function
з HTTP-тригером та Service Bus Output Binding.

## Схема повідомлення

| Поле | Тип | Опис |
|---|---|---|
| sensor_id | string | Ідентифікатор датчика |
| sensor_type | string | Тип датчика |
| value | number | Значення вимірювання |
| unit | string | Одиниця вимірювання |
| location | object | Географічні координати |
| measured_at | string | Час вимірювання UTC |

## Приклад запиту

```bash
curl -X POST "$API_URL" \
  -H "Content-Type: application/json" \
  -H "x-api-key: $API_KEY" \
  -d '{"sensor_id":"temp-01","sensor_type":"temperature","value":24.5,"unit":"C","location":{"lat":49.84,"lon":24.03},"measured_at":"2026-12-07T12:00:00Z"}'
```

## Коди відповідей

- 202 Accepted — повідомлення прийнято.
- 400 Bad Request — некоректні дані.
- 401 Unauthorized — неправильний ключ доступу.

## Призначення черги

Приймач перевіряє ключ доступу та коректність JSON,
після чого передає повідомлення до Service Bus.

Черга відокремлює приймання повідомлень від їх обробки,
забезпечує накопичення даних під час пікових навантажень
та дозволяє незалежно масштабувати функції обробки.