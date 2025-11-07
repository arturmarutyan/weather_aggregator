from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from enum import Enum
from datetime import datetime

class WeatherProvider(str, Enum):
    OPENWEATHER = "weathergov"
    WEATHERAPI = "weatherapi"

class WeatherData(BaseModel):
    temperature: float = Field(..., description="Температура в Celsius")
    humidity: int = None
    wind_speed: float = None
    city: Optional[str]
    region: Optional[str]
    country: Optional[str]
    feels_like: Optional[float]
    lat: float
    lon: float
    description: str


class WeatherForecastResponse(BaseModel):
    lat: float
    lon: float
    current_timestamp: datetime
    hourly_forecast: List[float]
    smooth_plot_url: Optional[str] = None