"""protobuf: что происходит, если читатель использует другие номера полей.

Запуск: python protobuf_field_numbers.py

Главное отличие от Avro:protobuf сопоставляет поля по НОМЕРУ, а не по имени.
"""

import sys

from google.protobuf import descriptor_pb2, descriptor_pool, message_factory

sys.stdout.reconfigure(encoding="utf-8")

F = descriptor_pb2.FieldDescriptorProto
T_STRING, T_INT32, T_SINT32 = F.TYPE_STRING, F.TYPE_INT32, F.TYPE_SINT32


def make_person(field_specs, tag):
    """Собирает proto3-класс Person по списку (имя, номер, тип, repeated)."""
    file_proto = descriptor_pb2.FileDescriptorProto()
    file_proto.name = f"{tag}.proto"
    file_proto.syntax = "proto3"
    msg = file_proto.message_type.add()
    msg.name = "Person"
    for name, number, ptype, repeated in field_specs:
        fld = msg.field.add()
        fld.name = name
        fld.number = number
        fld.type = ptype
        fld.label = F.LABEL_REPEATED if repeated else F.LABEL_OPTIONAL
    pool = descriptor_pool.DescriptorPool()
    pool.Add(file_proto)
    return message_factory.GetMessageClass(pool.FindMessageTypeByName("Person"))


WRITER_SPEC = [
    ("user_name", 1, T_STRING, False),
    ("favorite_number", 2, T_INT32, False),
    ("interests", 3, T_STRING, True),
]
Writer = make_person(WRITER_SPEC, "writer")

payload = Writer(
    user_name="Martin",
    favorite_number=1337,
    interests=["daydreaming", "hacking"],
).SerializeToString()
print("Писатель v1: user_name=1 (string), favorite_number=2 (int32), interests=3 (repeated string)")
print("HEX:", payload.hex(" "), f"({len(payload)} байт)\n")


def decode(label, reader_spec, tag):
    Reader = make_person(reader_spec, tag)
    msg = Reader()
    msg.ParseFromString(payload)
    print(label)
    print("   схемы читателя:", [(n, num, F.Type.Name(t)) for n, num, t, _ in reader_spec])
    print("   распознано    :", [(f.name, f.number, str(v)) for f, v in msg.ListFields()])
    print("   все поля      :", {n: getattr(msg, n) for n, _, _, _ in reader_spec})
    reserial = msg.SerializeToString()
    print("   повторная сериализация:",
          f"{len(reserial)} байт, набор байтов сохранён: {sorted(reserial) == sorted(payload)}"
          " (неизвестные поля переносятся в конец сообщения)")
    print()


# 1) Те же номера, другие имена -> всё декодируется (protobuf смотрит на номер)
decode(
    "1) Читатель переименовал поля, номера оставил",
    [
        ("full_name", 1, T_STRING, False),
        ("age", 2, T_INT32, False),
        ("tags", 3, T_STRING, True),
    ],
    "reader_renamed",
)

# 2) Читатель перенёс user_name с номера 1 на 4 -> поле 1 стало неизвестным
decode(
    "2) Читатель перенёс user_name: 1 -> 4",
    [
        ("user_name", 4, T_STRING, False),
        ("favorite_number", 2, T_INT32, False),
        ("interests", 3, T_STRING, True),
    ],
    "reader_moved",
)

# 3) Читатель поменял номера 1 и 2 местами -> несовпадение wire type,
#    оба поля считаются неизвестными и пропускаются без ошибки
decode(
    "3) Читатель поменял номера 1 и 2 местами",
    [
        ("favorite_number", 1, T_INT32, False),
        ("user_name", 2, T_STRING, False),
        ("interests", 3, T_STRING, True),
    ],
    "reader_swapped",
)

# 4) Тот же номер 2, но другой тип (sint32 вместо int32): типы совместимы по wire type,
#    значение тихо искажается ZigZag-декодированием
decode(
    "4) Читатель объявил поле 2 как sint32 вместо int32",
    [
        ("user_name", 1, T_STRING, False),
        ("delta", 2, T_SINT32, False),
        ("interests", 3, T_STRING, True),
    ],
    "reader_sint32",
)
