import enum

from sqlalchemy import Enum, Numeric

Price = Numeric(14, 4)
Percent = Numeric(10, 4)


def pg_enum(enum_cls: type[enum.Enum], name: str) -> Enum:
    return Enum(
        enum_cls,
        name=name,
        values_callable=lambda members: [member.value for member in members],
    )
