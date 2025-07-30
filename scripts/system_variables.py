# -*- coding: utf-8 -*-
# import libraries
import os

from dotenv import load_dotenv

# Load environment variables

load_dotenv()
CDROUTER_IP = os.getenv("CDROUTER_IP")
CDROUTER_BASE_URL = os.getenv("CDROUTER_BASE_URL")
CDROUTER_TOKEN = os.getenv("CDROUTER_TOKEN")
APPLE_IP = os.getenv("APPLE_IP")
GOOGLEAI_API_KEY = os.getenv("GOOGLEAI_API_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
CLAUDE_API_KEY = os.getenv("CLAUDE_API_KEY")
EMAIL_APP_PASSWORD = os.getenv("EMAIL_APP_PASSWORD")
EMAIL_RECIPIENTS = os.getenv("EMAIL_RECIPIENTS", "")
EMAIL_SENDER = os.getenv("EMAIL_SENDER", "haipl.ptit@gmail.com")