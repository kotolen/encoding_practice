"""Кодируем Person в protobuf, печатаем hex и разбираем каждый байт.

Запуск: python person_protobuf_hex.py
"""

import sys

from google.protobuf import descriptor_pb2, descriptor_pool, message_factory

sys.stdout.reconfigure(encoding="utf-8")

# Эквивалентный .proto:
# syntax = "proto3";
# package example;
# message Person {
#   string user_name = 1 [json_name = "userName"];
#   int32 favorite_number = 2 [json_name = "favoriteNumber"];
#   repeated string interests = 3;
# }
file_proto = descriptor_pb2.FileDescriptorProto()
file_proto.name = "person.proto"
file_proto.package = "example"
file_proto.syntax = "proto3"

msg = file_proto.message_type.add()
msg.name = "Person"
for name, number, ftype, repeated, json_name in [
    ("user_name", 1, descriptor_pb2.FieldDescriptorProto.TYPE_STRING, False, "userName"),
    ("favorite_number", 2, descriptor_pb2.FieldDescriptorProto.TYPE_INT32, False, "favoriteNumber"),
    ("interests", 3, descriptor_pb2.FieldDescriptorProto.TYPE_STRING, True, "interests"),
]:
    f = msg.field.add()
    f.name = name
    f.number = number
    f.type = ftype
    f.label = (
        descriptor_pb2.FieldDescriptorProto.LABEL_REPEATED
        if repeated
        else descriptor_pb2.FieldDescriptorProto.LABEL_OPTIONAL
    )
    f.json_name = json_name

pool = descriptor_pool.DescriptorPool()
pool.Add(file_proto)
Person = message_factory.GetMessageClass(pool.FindMessageTypeByName("example.Person"))

person = Person(
    user_name="Martin",
    favorite_number=1337,
    interests=["daydreaming", "hacking"],
)
data = person.SerializeToString()


def read_varint(buf: bytes, pos: int) -> tuple[int, int, bytes]:
    """Читает varint, возвращает (значение, новая позиция, сырые байты)."""
    value = 0
    shift = 0
    start = pos
    while True:
        b = buf[pos]
        pos += 1
        value |= (b & 0x7F) << shift
        if not (b & 0x80):
            return value, pos, buf[start:pos]
        shift += 7


def explain_varint(raw: bytes) -> str:
    """Показывает побайтовую расшифровку varint."""
    parts = []
    total = 0
    for shift, b in enumerate(raw):
        cont = (b & 0x80) >> 7
        payload = b & 0x7F
        contrib = payload << (shift * 7)
        total += contrib
        parts.append(
            f"{b:02x} = {b:08b} → бит продолжения={cont}, "
            f"7 бит=0x{payload:02x}({payload}), сдвиг={shift * 7} → {contrib}"
        )
    return "\n".join("        " + p for p in parts) + f"\n        сумма = {total}"


WIRE_TYPES = {0: "varint", 1: "64-bit", 2: "длина + данные", 5: "32-bit"}
FIELDS = {1: "user_name", 2: "favorite_number", 3: "interests"}

print("HEX:", data.hex(" "))
print(f"Всего: {len(data)} байт\n")

# Разбор по полям (тег → [длина →] значение)
print("=== Разбор по полям ===")
pos = 0
seq = 0
while pos < len(data):
    seq += 1
    start = pos
    tag, pos, tag_raw = read_varint(data, pos)
    field_no, wire_type = tag >> 3, tag & 0x07
    label = FIELDS.get(field_no, "?")
    print(f"\nПоле #{seq}: {label} (номер {field_no})")
    print(f"  тег : {tag_raw.hex(' ')} → varint {tag} = ({field_no} << 3) | {wire_type}"
          f" → поле {field_no}, wire type {wire_type} ({WIRE_TYPES[wire_type]})")
    print("        " + explain_varint(tag_raw).strip())

    if wire_type == 0:
        value, pos, val_raw = read_varint(data, pos)
        print(f"  значение (varint, {len(val_raw)} байт): {val_raw.hex(' ')} → {value}")
        print(explain_varint(val_raw))
    elif wire_type == 2:
        length, pos, len_raw = read_varint(data, pos)
        print(f"  длина: {len_raw.hex(' ')} → {length} байт")
        print(explain_varint(len_raw))
        value_raw = data[pos:pos + length]
        pos += length
        print(f"  значение: {value_raw.hex(' ')} → {value_raw.decode('utf-8')!r}")
    else:
        raise ValueError(f"Неподдерживаемый wire type {wire_type}")
    print(f"  диапазон байтов: [{start}..{pos - 1}]")

# Побайтовая таблица
print("\n=== Таблица по байтам ===")
roles = {}
pos = 0
while pos < len(data):
    tag, pos, tag_raw = read_varint(data, pos)
    field_no, wire_type = tag >> 3, tag & 0x07
    for i, b in enumerate(tag_raw):
        roles[pos - len(tag_raw) + i] = f"тег поля {field_no} ({WIRE_TYPES[wire_type]})"
    if wire_type == 0:
        _, pos, val_raw = read_varint(data, pos)
        for i, b in enumerate(val_raw):
            roles[pos - len(val_raw) + i] = "varint: значение" + (
                " (продолжение)" if b & 0x80 else " (последний байт)"
            )
    elif wire_type == 2:
        len_start = pos
        length, pos, len_raw = read_varint(data, pos)
        for i in range(len_start, pos):
            roles[i] = "длина строки"
        data_start, data_end = pos, pos + length
        for i in range(data_start, data_end):
            roles[i] = f"данные поля {field_no} (строка)"
        pos = data_end

for idx, b in enumerate(data):
    print(f"  [{idx:02d}] {b:02x}  {b:08b}  {roles[idx]}")
