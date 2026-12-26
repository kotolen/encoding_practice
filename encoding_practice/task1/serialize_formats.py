"""Кодирование одной и той же структуры в JSON, MessagePack, Protobuf и Avro.

Установка зависимостей:
    pip install msgpack protobuf fastavro
"""

import io
import json

import fastavro
import msgpack
from google.protobuf import descriptor_pb2, descriptor_pool, message_factory

DATA = {
    "userName": "Martin",
    "favoriteNumber": 1337,
    "interests": ["daydreaming", "hacking"],
}

# --- Protobuf: описываем схему динамически (эквивалент user.proto) -----------
# syntax = "proto3";
# package example;
# message User {
#   string user_name = 1 [json_name = "userName"];
#   int32 favorite_number = 2 [json_name = "favoriteNumber"];
#   repeated string interests = 3;
# }
file_proto = descriptor_pb2.FileDescriptorProto()
file_proto.name = "user.proto"
file_proto.package = "example"
file_proto.syntax = "proto3"

message_proto = file_proto.message_type.add()
message_proto.name = "User"

FIELD_SPECS = [
    ("user_name", 1, descriptor_pb2.FieldDescriptorProto.TYPE_STRING, False, "userName"),
    ("favorite_number", 2, descriptor_pb2.FieldDescriptorProto.TYPE_INT32, False, "favoriteNumber"),
    ("interests", 3, descriptor_pb2.FieldDescriptorProto.TYPE_STRING, True, "interests"),
]
for name, number, field_type, repeated, json_name in FIELD_SPECS:
    field = message_proto.field.add()
    field.name = name
    field.number = number
    field.type = field_type
    field.label = (
        descriptor_pb2.FieldDescriptorProto.LABEL_REPEATED
        if repeated
        else descriptor_pb2.FieldDescriptorProto.LABEL_OPTIONAL
    )
    field.json_name = json_name

pool = descriptor_pool.DescriptorPool()
pool.Add(file_proto)
User = message_factory.GetMessageClass(pool.FindMessageTypeByName("example.User"))

pb_message = User(
    user_name=DATA["userName"],
    favorite_number=DATA["favoriteNumber"],
    interests=DATA["interests"],
)

# --- Avro: схема для fastavro ----------------------------------------------
AVRO_SCHEMA = {
    "type": "record",
    "name": "User",
    "fields": [
        {"name": "userName", "type": "string"},
        {"name": "favoriteNumber", "type": "int"},
        {"name": "interests", "type": {"type": "array", "items": "string"}},
    ],
}
avro_buffer = io.BytesIO()
# schemaless_writer записывает только данные, без схемы в заголовке —
# так сравнение с остальными форматами корректно.
fastavro.schemaless_writer(avro_buffer, AVRO_SCHEMA, DATA)

# --- Кодирование ------------------------------------------------------------
encoded = {
    "json": json.dumps(DATA, separators=(",", ":")).encode("utf-8"),
    "msgpack": msgpack.packb(DATA, use_bin_type=True),
    "protobuf": pb_message.SerializeToString(),
    "avro (fastavro)": avro_buffer.getvalue(),
}

if __name__ == "__main__":
    for fmt, payload in encoded.items():
        print(f"{fmt:<18} {len(payload):>3} bytes  {payload.hex(' ')}")
