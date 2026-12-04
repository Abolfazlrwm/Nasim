"""Persian-labelled enums for the JSON wire.

Every NASIM ``StrEnum`` carries a Persian ``label_fa`` (some also carry
``color_hex``/``range_label_fa``). On the JSON wire members serialize as
``{"value": ..., "label_fa": ..., <extras>}`` so HTTP/MCP consumers get
the stable code AND the Persian display label. Python-side behaviour
(comparison, hashing, ``.value``) is unchanged, and validation still
accepts the plain string value.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic_core import CoreSchema, core_schema


class FaLabeledEnum(StrEnum):
    """A StrEnum that JSON-serializes as ``{"value", "label_fa", ...}``."""

    @property
    def label_fa(self) -> str:  # pragma: no cover - each concrete enum overrides
        raise NotImplementedError

    @classmethod
    def __get_pydantic_core_schema__(
        cls,
        source_type: Any,
        handler: Any,  # GetCoreSchemaHandler
    ) -> CoreSchema:
        def _serialize(member: FaLabeledEnum) -> dict[str, str]:
            data = {"value": member.value, "label_fa": member.label_fa}
            for extra in ("color_hex", "range_label_fa"):
                value = getattr(member, extra, None)
                if value:
                    data[extra] = value
            return data

        return core_schema.no_info_after_validator_function(
            source_type,
            handler(source_type),
            serialization=core_schema.plain_serializer_function_ser_schema(
                _serialize, when_used="json"
            ),
        )
