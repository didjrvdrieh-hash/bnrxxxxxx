import os
import asyncio
import aiohttp
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("8452316559:AAH6zw0GsU2HMaDRnyDswDqmxozIDoV8AWE")
SECRET_TOKEN = os.getenv("SECRET_TOKEN")
VERCEL_URL = os.getenv("VERCEL_URL")

async def setup_webhook():
    if not VERCEL_URL:
        print("❌ VERCEL_URL not set in .env file")
        return
    
    webhook_url = f"https://{VERCEL_URL}/api/bot"
    
    async with aiohttp.ClientSession() as session:
        url = f"https://api.telegram.org/bot{TOKEN}/setWebhook"
        params = {
            'url': webhook_url,
            'secret_token': SECRET_TOKEN,
            'drop_pending_updates': True
        }
        
        async with session.get(url, params=params) as response:
            result = await response.json()
            if result.get('ok'):
                print(f"✅ Webhook set successfully!")
                print(f"🔗 URL: {webhook_url}")
            else:
                print(f"❌ Failed to set webhook: {result}")

if __name__ == "__main__":
    asyncio.run(setup_webhook())