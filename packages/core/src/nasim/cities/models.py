"""City model."""

from __future__ import annotations

from pydantic import BaseModel, Field


class City(BaseModel):
    """An Iranian city with bilingual names and coordinates."""

    id: int = Field(description="Stable external id (GeoNames geonameid)")
    name_fa: str = Field(description="Persian city name, e.g. تهران")
    name_en: str = Field(description="English city name, e.g. Tehran")
    province_fa: str = Field(description="Persian province name, e.g. تهران")
    province_en: str = Field(description="English province name, e.g. Tehran")
    lat: float = Field(ge=-90, le=90, description="WGS84 latitude")
    lon: float = Field(ge=-180, le=180, description="WGS84 longitude")
    population: int = Field(ge=0, description="Resident population (for ranking)")

    def label_fa(self) -> str:
        """Human-readable Persian label, e.g. «تهران، تهران»."""
        return f"{self.name_fa}، {self.province_fa}"
