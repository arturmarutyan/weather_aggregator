import httpx
from typing import Optional, Dict, Any, List
import asyncio
from app.models import WeatherData, WeatherProvider, WeatherForecastResponse
import time
from app.services.plot_service import PlotService
from dotenv import load_dotenv
import os
from datetime import datetime
import requests


load_dotenv()

WEATHERAPI_KEY: str = os.environ.get('key')

ACTIVE_PROVIDERS: List[str] = ["weathergov", "weatherapi"]



class WeatherService:
    def __init__(self):
        self.timeout = 10.0
    
    async def _make_request(self, url: str, **kwargs) -> Optional[Dict[str, Any]]:
        try:
            if kwargs.get('params'):
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    response = await client.get(url, params=kwargs['params'])
                    response.raise_for_status()
                    return response.json()
            else:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    response = await client.get(url, headers=kwargs['headers'])
                    response.raise_for_status()
                    return response.json()
        except (httpx.RequestError, httpx.HTTPStatusError) as e:
            print(f"Request error for {url}: {e}")
            return None

class WeatherGovService(WeatherService):
    def __init__(self):
        super().__init__()
        self.base_url = "https://api.weather.gov"
    
    async def get_weather(self, lat: float, lon: float) -> Optional[WeatherData]:
        headers={'User-Agent': 'WeatherAggregator/1.0'}
        data = await self._make_request(url=self.base_url + f'/points/{lat},{lon}', headers=headers)
        print(data)
        if not data or not data.get('properties') or not data['properties'].get('forecastHourly'):
            return None
        
        new_link = data['properties']['forecastHourly']
        data = await self._make_request(url=new_link, headers=headers)
        sk = data['properties']['periods'][0]
        wind = float(sk['windSpeed'].split()[0]) * 1.6
        return WeatherData(
            temperature=round((sk['temperature'] - 32) * 5 / 9, 1),
            lat=lat,
            lon=lon,
            humidity=sk['relativeHumidity']['value'],
            wind_speed=wind,
            description=sk['shortForecast'],
            city=None,
            region=None,
            country=None,
            feels_like=None,
        )
    
    async def get_hourly_forecast(self, lat: float, lon: float):
        headers={'User-Agent': 'WeatherAggregator/1.0'}
        data = await self._make_request(url=self.base_url + f'/points/{lat},{lon}', headers=headers)
        print(data)
        if not data or not data.get('properties') or not data['properties'].get('forecastHourly'):
            return []
        
        new_link = data['properties']['forecastHourly']
        data = requests.get(new_link).json()
        print('now check this')
        print(data is None)
        return [round((data['properties']['periods'][i]['temperature'] - 32) * 5 / 9, 1) for i in range(30)]


class WeatherAPIService(WeatherService):
    def __init__(self):
        super().__init__()
        self.base_url = "http://api.weatherapi.com/v1"
    
    async def get_weather(self, lat: float, lon: float) -> Optional[WeatherData]:
        params = {
            "q": f'{lat},{lon}',
            "key": WEATHERAPI_KEY,
        }
        
        data = await self._make_request(url=self.base_url + '/current.json', params=params)
        if not data or not data.get('current') or not data.get('location'):
            return None
            
        return WeatherData(
            temperature=data["current"]["temp_c"],
            humidity=data["current"]["humidity"],
            lat=data['location']['lat'],
            lon=data['location']['lon'],
            wind_speed=data['current']['wind_kph'],
            description=data['current']['condition']['text'],
            city=data['location']['name'],
            region=data['location']['region'],
            country=data['location']['country'],
            feels_like=data['current']['feelslike_c'],
        )
    
    async def get_hourly_forecast(self, lat: float, lon: float):
        params = {
            "q": f'{lat},{lon}',
            "key": WEATHERAPI_KEY,
            'days': 2
        }
        data = await self._make_request(url=self.base_url + '/forecast.json', params=params)
        print(data)
        new_data = data['forecast']['forecastday'][0]['hour'][datetime.now().hour:] + data['forecast']['forecastday'][1]['hour'][:datetime.now().hour]
        return [new_data[i]['temp_c'] for i in range(24)]


class WeatherAggregator:
    def __init__(self):
        self.services = {
            WeatherProvider.OPENWEATHER: WeatherGovService(),
            WeatherProvider.WEATHERAPI: WeatherAPIService(),
        }
        self.plot_service = PlotService()
    
    async def get_aggregated_weather(self, lat: float, lon: float) -> Optional[Dict[str, Any]]:
        tasks = []
        active_providers = [WeatherProvider(p) for p in ACTIVE_PROVIDERS]
        
        for provider_name in active_providers:
            if service := self.services.get(provider_name):
                tasks.append(service.get_weather(lat, lon))
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        successful_results = []
        exceptions = []
        
        for result in results:
            if isinstance(result, Exception):
                exceptions.append(result)
            elif isinstance(result, WeatherData):
                successful_results.append(result)
        
        for exc in exceptions:
            print(f"Weather service error: {exc}")
        
        if len(successful_results) == 0:
            print("All weather services failed")
            return None
        
        if len(successful_results) == 1:
            print(f"Only one service succeeded: {successful_results[0]}")
            return successful_results[0]
        
        # Если оба сервиса вернули данные - агрегируем
        result1, result2 = successful_results[0], successful_results[1]
        
        return WeatherData(
            temperature=round((result1.temperature + result2.temperature) / 2, 1),
            humidity=round((result1.humidity + result2.humidity) / 2, 1),
            wind_speed=round((result1.wind_speed + result2.wind_speed) / 2, 1),  # Исправлено: было + temperature
            lat=result1.lat or result2.lat,
            lon=result1.lon or result2.lon,
            description=result2.description or result1.description,
            city=result2.city or result1.city,
            region=result2.region or result1.region,
            country=result2.country or result1.country,
            feels_like=result2.feels_like or result1.feels_like
        )
    
    async def get_weather_forecast_with_plot(self, lat: float, lon: float) -> Optional[WeatherForecastResponse]:
        try:
            hourly_forecast = await self.get_hourly_forecast(lat, lon)
            
            if not hourly_forecast or len(hourly_forecast) < 24:
                print('this is bad')
                return None
            
            hourly_forecast = hourly_forecast[:24]
                        
            # Создаем гладкий график
            plot_url = self.plot_service.create_smooth_temperature_plot(
                hourly_forecast, 
                lat, lon, datetime.now()
            )
            
            return WeatherForecastResponse(
                lat=lat,
                lon=lon,
                current_timestamp=datetime.now(),
                hourly_forecast=hourly_forecast,
                smooth_plot_url=plot_url,
            )
        except Exception as e:
            return None
        
    async def get_hourly_forecast(self, lat: float, lon: float) -> List[float]:
        try:
            nws_forecast = await self.services[WeatherProvider.OPENWEATHER].get_hourly_forecast(lat, lon)
            if nws_forecast:
                return nws_forecast
            
            nws_forecast = await self.services[WeatherProvider.WEATHERAPI].get_hourly_forecast(lat, lon)
            if nws_forecast:
                print(nws_forecast)
                return nws_forecast
            return []
            
        except Exception as e:
            return []