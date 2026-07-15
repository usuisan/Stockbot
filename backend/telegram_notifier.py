import requests
import os

class TelegramNotifier:
    def __init__(self):
        # Read from environment variables, or use placeholders
        self.bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
        self.chat_id = os.environ.get("TELEGRAM_CHAT_ID", "")
        
    def send_message(self, message: str):
        if not self.bot_token or not self.chat_id:
            print(f"[Telegram Simulator] Would send: {message}")
            return
            
        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        payload = {
            "chat_id": self.chat_id,
            "text": message,
            "parse_mode": "HTML"
        }
        
        try:
            response = requests.post(url, json=payload)
            response.raise_for_status()
            print("[Telegram] Message sent successfully.")
        except Exception as e:
            print(f"[Telegram] Failed to send message: {e}")
