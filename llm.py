import os
from dotenv import load_dotenv

load_dotenv()
api_key = os.environ["DEEPSEEK_API"]
model = os.environ["DEEPSEEK_MODEL"]

