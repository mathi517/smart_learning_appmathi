import os
from dotenv import load_dotenv

class Config:
    SECRET_KEY = "smart_learning_secret_key_2026"
    SQLALCHEMY_DATABASE_URI = "sqlite:///smartlearning.db"
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")




# Load the .env file
load_dotenv()

# Fetch the variables
api_key = os.getenv("API_KEY")
debug_mode = os.getenv("DEBUG_MODE")

# Print the results to verify
print(f"Loaded API_KEY: {api_key}")
print(f"Loaded DEBUG_MODE: {debug_mode}")
