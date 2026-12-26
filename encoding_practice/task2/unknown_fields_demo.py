"""Демо потери неизвестных полей при JSON round-trip и способ их сохранить.

Запуск: python unknown_fields_demo.py
"""

import io
import json
import sys
from dataclasses import asdict, dataclass, field
from typing import Any

import fastavro

from serialize_formats import AVRO_SCHEMA, User as ProtoUser

sys.stdout.reconfigure(encoding="utf-8")

KNOWN_FIELDS = ("userName", "favoriteNumber", "interests")

RAW = {
    "userName": "Martin",
    "favoriteNumber": 1337,
    "interests": ["daydreaming", "hacking"],
    # Пришли от более новой версии сервера; в схеме клиента их нет:
    "createdAt": "2026-12-26T00:00:00Z",
    "debug": {"source": "mobile", "traceId": 42},
}


def json_round_trip(value: Any) -> Any:
    return json.loads(json.dumps(value, separators=(",", ":")))


# ---------------------------------------------------------------------------
# 1) Наивная модель: берём только поля из схемы -> остальные теряются
# ---------------------------------------------------------------------------
@dataclass
class UserStrict:
    userName: str
    favoriteNumber: int
    interests: list[str]

    @classmethod
    def from_dict(cls, data: dict) -> "UserStrict":
        return cls(**{k: data[k] for k in KNOWN_FIELDS})

    def to_dict(self) -> dict:
        return asdict(self)


strict_after = json_round_trip(UserStrict.from_dict(RAW).to_dict())
print("1) Наивная модель (только известные поля)")
print("   ключи до  :", sorted(RAW))
print("   ключи после:", sorted(strict_after))
print("   ПОТЕРЯНЫ   :", sorted(set(RAW) - set(strict_after)))


# ---------------------------------------------------------------------------
# 2) Храним остаток словаря в extra и возвращаем его при сериализации
# ---------------------------------------------------------------------------
@dataclass
class UserWithExtra:
    userName: str
    favoriteNumber: int
    interests: list[str]
    extra: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict) -> "UserWithExtra":
        known = {k: data[k] for k in KNOWN_FIELDS if k in data}
        unknown = {k: v for k, v in data.items() if k not in KNOWN_FIELDS}
        return cls(**known, extra=unknown)

    def to_dict(self) -> dict:
        result = dict(self.extra)  # сначала неизвестные поля
        result.update(             # известные поля всегда имеют приоритет
            {
                "userName": self.userName,
                "favoriteNumber": self.favoriteNumber,
                "interests": self.interests,
            }
        )
        return result


user = UserWithExtra.from_dict(RAW)
extra_after = json_round_trip(user.to_dict())
print("\n2) Остаток словаря в extra")
print("   extra     :", user.extra)
print("   после     :", extra_after)
print("   совпадает с исходным:", extra_after == RAW)


# ---------------------------------------------------------------------------
# 3) Альтернатива: вложенный конверт (защита от коллизий имён при эволюции схемы)
# ---------------------------------------------------------------------------
# Если завтра createdAt станет известным полем, плоское слияние может
# перезаписать его старым значением из extra. Раздельные секции этого не допускают.
envelope = {
    "data": {k: RAW[k] for k in KNOWN_FIELDS},
    "extra": {k: v for k, v in RAW.items() if k not in KNOWN_FIELDS},
}
print("\n3) Вложенный конверт data + extra")
print("   совпадает с исходным:",
      {**json_round_trip(envelope)["data"],
       **json_round_trip(envelope)["extra"]} == RAW)


# ---------------------------------------------------------------------------
# Бонус: поведение protobuf и avro с неизвестными полями
# ---------------------------------------------------------------------------
print("\n4) Для сравнения с protobuf / avro")

# Protobuf: неизвестные поля по номеру сохраняются в сообщении при парсинге
# и попадают обратно в SerializeToString() (если не вызван DiscardUnknownFields).
known_pb = ProtoUser(
    user_name=RAW["userName"],
    favorite_number=RAW["favoriteNumber"],
    interests=RAW["interests"],
)
created_at = b"2026-12-26T00:00:00Z"
wire_unknown = bytes([(4 << 3) | 2, len(created_at)]) + created_at  # поле №4, string
with_unknown = known_pb.SerializeToString() + wire_unknown
parsed_pb = ProtoUser()
parsed_pb.ParseFromString(with_unknown)
print("   protobuf сохраняет неизвестное поле:", parsed_pb.SerializeToString() == with_unknown)

# fastavro: поля, которых нет в схеме, при записи молча отбрасываются
buf = io.BytesIO()
fastavro.schemaless_writer(buf, AVRO_SCHEMA, RAW)
avro_after = fastavro.schemaless_reader(io.BytesIO(buf.getvalue()), AVRO_SCHEMA)
print("   avro ПОТЕРЯЛ неизвестные поля:", sorted(set(RAW) - set(avro_after)))
