import os
import json
import asyncio
from http.server import BaseHTTPRequestHandler
import sys

sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from telegram_bot.bot_main import bot, setup_handlers

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-type', 'text/plain')
        self.end_headers()
        self.wfile.write(b'Telegram Bot is running on Vercel!')
    
    def do_POST(self):
        content_length = int(self.headers['Content-Length'])
        post_data = self.rfile.read(content_length)
        
        try:
            update = json.loads(post_data.decode('utf-8'))
            
            secret_token = self.headers.get('X-Telegram-Bot-Api-Secret-Token')
            if os.getenv('SECRET_TOKEN') and secret_token != os.getenv('SECRET_TOKEN'):
                self.send_response(403)
                self.end_headers()
                return
            
            async def process_update():
                await bot.process_update(update)
            
            asyncio.run(process_update())
            
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({'ok': True}).encode())
            
        except Exception as e:
            print(f"Error: {e}")
            self.send_response(500)
            self.end_headers()
            self.wfile.write(json.dumps({'error': str(e)}).encode())