import matplotlib
matplotlib.use('Agg')  # Для работы без GUI
import matplotlib.pyplot as plt
import numpy as np
from scipy.interpolate import CubicSpline
import io
import base64
import os
from datetime import datetime, timedelta
from typing import List, Tuple
import logging

logger = logging.getLogger(__name__)

class PlotService:
    def __init__(self, plot_dir: str = "static/plots"):
        self.plot_dir = plot_dir
        os.makedirs(plot_dir, exist_ok=True)
    
    def create_smooth_temperature_plot(self, hourly_forecast: List[float], lat: float, lon: float, curr_time: datetime) -> str:
        try:
            timestamps = [curr_time + timedelta(hours=i) for i in range(len(hourly_forecast))]
            
            # Создаем временные метки в числовом формате для интерполяции
            hours_from_now = [(ts - timestamps[0]).total_seconds() / 3600 for ts in timestamps]
            
            # Создаем плотную сетку для гладкого графика
            smooth_hours = np.linspace(0, max(hours_from_now), 100)
            
            # Используем кубическую сплайн-интерполяцию для гладкой кривой
            cs = CubicSpline(hours_from_now, hourly_forecast)
            smooth_temperatures = cs(smooth_hours)
            
            # Создаем график
            plt.figure(figsize=(12, 6))
            
            # Основной график температуры
            plt.plot(smooth_hours, smooth_temperatures, 
                    linewidth=3, color='#FF6B6B', alpha=0.8, 
                    label='Температура (°C)')
            
            # Точки исходных данных
            plt.scatter(hours_from_now, hourly_forecast, 
                       color='#4ECDC4', s=60, zorder=5, 
                       label='Прогнозные точки')
            
            # Настройка внешнего вида
            plt.xlabel('Часы от текущего момента', fontsize=12)
            plt.ylabel('Температура (°C)', fontsize=12)
            plt.title(f'Прогноз температуры на 24 часа\n{lat} {lon}', fontsize=14, fontweight='bold')
            
            # Форматирование оси X
            x_ticks = np.arange(0, max(hours_from_now) + 1, 3)
            plt.xticks(x_ticks, [f'+{int(h)}ч' for h in x_ticks])
            
            # Сетка и легенда
            plt.grid(True, alpha=0.3)
            plt.legend()
            
            # Сохраняем в base64
            buffer = io.BytesIO()
            plt.tight_layout()
            plt.savefig(buffer, format='png', dpi=100, bbox_inches='tight')
            buffer.seek(0)
            
            # Кодируем в base64
            image_base64 = base64.b64encode(buffer.getvalue()).decode()
            plt.close()
            
            return f"data:image/png;base64,{image_base64}"
            
        except Exception as e:
            logger.error(f"Error creating plot: {e}")
            plt.close()
            return None