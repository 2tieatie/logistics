import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.redis import get_redis, close_redis

async def check_redis():
    try:
        print("Connecting to Redis...")
        redis = await get_redis()
        response = await redis.ping()
        print(f"Redis PING response: {response}")
        await redis.set("test_key", "test_value")
        val = await redis.get("test_key")
        print(f"Redis GET response: {val}")
        await redis.delete("test_key")
        print("Redis test successful!")
    except Exception as e:
        print(f"Redis test failed: {e}")
        sys.exit(1)
    finally:
        await close_redis()

if __name__ == "__main__":
    asyncio.run(check_redis())
