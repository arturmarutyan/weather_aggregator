from fastapi import FastAPI, HTTPException, Depends
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from typing import Dict, Any, Optional, List
import time

from app.models import WeatherData, WeatherForecastResponse
from app.services.weather_services import WeatherAggregator
from app.services.cache import cache_service
from dotenv import load_dotenv
import os

load_dotenv()

WEATHERAPI_KEY: str = os.environ.get('key')

ACTIVE_PROVIDERS: List[str] = ["weathergov", "weatherapi"]


app = FastAPI(
    title="Weather Aggregator API",
    description="Сервис агрегации погодных данных из multiple sources",
    version="1.0.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)




# Инициализация сервисов
weather_aggregator = WeatherAggregator()

@app.get("/")
async def root():
    return {"message": "Weather Aggregator API", "status": "running"}

@app.get("/health")
async def health_check():
    return {"status": "healthy", "timestamp": int(time.time())}

@app.get("/weather/{lat},{lon}", response_model=WeatherData)
async def get_weather(lat: float, lon: float):
    # Проверяем кэш
    cached_data = await cache_service.get(lat, lon)
    if cached_data:
        return WeatherData(**cached_data, cached=True)
    
    # Получаем свежие данные
    aggregated_data = await weather_aggregator.get_aggregated_weather(lat, lon)
    if not aggregated_data:
        raise HTTPException(
            status_code=404,
            detail=f"Weather data for '{lat}' and '{lon}' not available from any provider"
        )
    
    # Сохраняем в кэш
    await cache_service.set(lat, lon, aggregated_data)
    
    return aggregated_data

@app.get('/forecast/{lat},{lon}', response_model=WeatherForecastResponse)
async def get_forecast(lat: float, lon: float):
    try:
        forecast_data = await weather_aggregator.get_weather_forecast_with_plot(lat, lon)
        
        if not forecast_data:
            raise HTTPException(
                status_code=404,
                detail="Weather forecast not available for this location"
            )
        
        return forecast_data
        
    except Exception as e:
        raise HTTPException(status_code=500, detail="Internal server error")

@app.get("/forecast/plot/{lat},{lon}")
async def get_weather_plot_only(lat: float, lon: float):
    try:
        forecast_data = await weather_aggregator.get_weather_forecast_with_plot(lat, lon)
        
        if not forecast_data or not forecast_data.smooth_plot_url:
            raise HTTPException(status_code=404, detail="Plot not available")
        
        # Возвращаем HTML с изображением для тестирования
        html_content = f"""
        <html>
            <body>
                <h2>Прогноз температуры - {forecast_data.lat} {forecast_data.lon}</h2>
                <img src="{forecast_data.smooth_plot_url}" alt="Temperature Forecast">
            </body>
        </html>
        """
        
        return HTMLResponse(content=html_content)
        
    except Exception as e:
        raise e


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)