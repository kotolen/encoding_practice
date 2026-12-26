"""fastavro: чтение данными схемой читателя, отличной от схемы писателя.

Запуск: python avro_schema_evolution.py

Важно: у schemaless_reader первый аргумент — схема ПИСАТЕЛЯ, второй — схема ЧИТАТЕЛЯ.
"""

import io
import sys

import fastavro
from fastavro.read import SchemaResolutionError

sys.stdout.reconfigure(encoding="utf-8")

# Схема писателя (v1): три поля
WRITER_SCHEMA = {
    "type": "record",
    "name": "Person",
    "fields": [
        {"name": "userName", "type": "string"},
        {"name": "favoriteNumber", "type": "int"},
        {"name": "interests", "type": {"type": "array", "items": "string"}},
    ],
}

RECORD = {
    "userName": "Martin",
    "favoriteNumber": 1337,
    "interests": ["daydreaming", "hacking"],
}

buf = io.BytesIO()
fastavro.schemaless_writer(buf, WRITER_SCHEMA, RECORD)
payload = buf.getvalue()
print(f"Записано по схеме v1: {len(payload)} байт, {payload.hex(' ')}\n")


def read_with(reader_schema, label):
    print(label)
    try:
        result = fastavro.schemaless_reader(
            io.BytesIO(payload), WRITER_SCHEMA, reader_schema
        )
        print("   результат:", result)
    except SchemaResolutionError as exc:
        print(f"   {type(exc).__name__}: {exc}")
    print()


# ---------------------------------------------------------------------------
# 1) Читатель добавил поле С default -> схема разрешается, подставляется default
# ---------------------------------------------------------------------------
READER_WITH_DEFAULT = {
    "type": "record",
    "name": "Person",
    "fields": WRITER_SCHEMA["fields"]
    + [{"name": "country", "type": "string", "default": "unknown"}],
}
read_with(READER_WITH_DEFAULT, "1) Читатель v2: новое поле country С default")

# ---------------------------------------------------------------------------
# 2) Читатель добавил поле БЕЗ default -> ошибка разрешения схемы
# ---------------------------------------------------------------------------
READER_WITHOUT_DEFAULT = {
    "type": "record",
    "name": "Person",
    "fields": WRITER_SCHEMA["fields"] + [{"name": "country", "type": "string"}],
}
read_with(READER_WITHOUT_DEFAULT, "2) Читатель v2: новое поле country БЕЗ default")

# ---------------------------------------------------------------------------
# Бонус: читатель удалил поле и переставил порядок -> сопоставление по именам
# ---------------------------------------------------------------------------
READER_LESS_FIELDS = {
    "type": "record",
    "name": "Person",
    "fields": [WRITER_SCHEMA["fields"][0], WRITER_SCHEMA["fields"][2]],
}
read_with(READER_LESS_FIELDS, "3) Бонус: читатель убрал favoriteNumber и поменял порядок")
