# Практика: кодирование данных и эволюция схем

Выполнено с помощью OpenCode. Все скрипты запускаются командой `python имя_файла.py`.

## Задача 1. Сравнение размеров
- Файл: `task1/serialize_formats.py`
- Запуск: `python serialize_formats.py`
- Вывод: `task1/output.txt`
- Проверка: **81 / 66 / 33 / 32** — совпало.
- ![Диалог с OpenCode: промпт и ответ агента](encoding_practice/screenshots/1.png)

## Задача 2. Потеря неизвестного поля
- `task2/unknown_fields_demo.py` — демонстрация потери `photoURL`.
- Вывод: `task2/output.txt`
- ![Диалог с OpenCode: промпт и ответ агента](encoding_practice/screenshots/2.png)

## Задача 3. Ручной разбор Protobuf
- `task3/person_protobuf_hex.py`
- Вывод с hex и пояснениями: `task3/output.txt`
- ![Диалог с OpenCode: промпт и ответ агента](encoding_practice/screenshots/3.png)

## Задача 4. Эволюция схемы в Avro
- `task4/avro_schema_evolution.py`
- Вывод: сначала с default (работает), потом без default (ошибка).
- ![Диалог с OpenCode: промпт и ответ агента](encoding_practice/screenshots/4.png)

## Задача 5. Смена номера поля в Protobuf
- `task5/protobuf_field_numbers.py`
- Вывод: поле «пропало», так как читатель ищет другой номер.
- ![Диалог с OpenCode: промпт и ответ агента](encoding_practice/screenshots/5.png)

## Задача 6. Идемпотентность /pay
- `task6/pay_idempotency_demo.py`
- Демонстрация двойного списания и исправление через `Idempotency-Key`.
- ![Диалог с OpenCode: промпт и ответ агента](encoding_practice/screenshots/6.png)

## Скриншоты диалога с OpenCode
Лежат в папке `screenshots/`.
