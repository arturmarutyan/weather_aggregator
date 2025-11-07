import redis
import json
from typing import Optional, Any
from dotenv import load_dotenv
import os

load_dotenv()


class CacheService:
    def __init__(self):
        self.redis_client = redis.Redis.from_url(os.environ.get('REDIS_URL'),
                                                 decode_responses=True)
    
    def _make_key(self, lat: float, lon: float) -> str:
        return f"weather:{lat},{lon}"
    
    async def get(self, lat: float, lon: float) -> Optional[Any]:
        try:
            cached = self.redis_client.get(self._make_key(lat, lon))
            if cached:
                return json.loads(cached)
        except Exception as e:
            print(f"Cache get error: {e}")
        return None
    
    async def set(self, lat: float, lon: float, data: Any) -> None:
        try:
            if hasattr(data, 'dict'):
                data = data.dict()
            
            self.redis_client.setex(
                self._make_key(lat, lon),
                900,
                json.dumps(data)
            )
        except Exception as e:
            print(f"Cache set error: {e}")

cache_service = CacheService()