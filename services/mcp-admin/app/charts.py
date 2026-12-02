"""Formato común de gráficas devueltas por las herramientas del chat."""
from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, StrictFloat, StrictInt, model_validator

ChartNumber = StrictInt | Annotated[StrictFloat, Field(allow_inf_nan=False)]


class ChartAxis(BaseModel):
    label: str
    values: list[str | ChartNumber] = Field(max_length=200)


class ChartSeries(BaseModel):
    name: str
    values: list[ChartNumber] = Field(max_length=200)


class ChartSpec(BaseModel):
    type: Literal["bar", "line", "scatter", "pie"]
    title: str
    x: ChartAxis
    series: list[ChartSeries]

    @model_validator(mode="after")
    def validate_points(self) -> Self:
        if any(len(series.values) != len(self.x.values) for series in self.series):
            raise ValueError("Las series y el eje X deben tener la misma cantidad de puntos.")
        if self.type == "scatter" and any(isinstance(value, str) for value in self.x.values):
            raise ValueError("El eje X de una gráfica de dispersión debe ser numérico.")
        return self
