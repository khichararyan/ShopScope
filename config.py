import os
from dotenv import load_dotenv

# Load environment variables from .env file if present
load_dotenv()

class Config:
    """Application and Database configuration."""
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev_shopscope_secret_key_college_project')
    PORT = int(os.getenv('PORT', 5001))
    
    # Upload and CSV Analytics configuration
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB max upload size
    ALLOWED_EXTENSIONS = {'csv'}
    EXCHANGE_API_URL = os.getenv('EXCHANGE_API_URL', 'https://open.er-api.com/v6/latest/USD')
    
    # Database connection parameters
    DB_HOST = os.getenv('DB_HOST', 'localhost')
    DB_PORT = int(os.getenv('DB_PORT', 3306))
    DB_USER = os.getenv('DB_USER', 'root')
    DB_PASSWORD = os.getenv('DB_PASSWORD', '')
    DB_NAME = os.getenv('DB_NAME', 'shopscope_db')

    @classmethod
    def get_db_config(cls, include_db=True):
        """Returns connection parameter dict for mysql.connector."""
        cfg = {
            'host': cls.DB_HOST,
            'port': cls.DB_PORT,
            'user': cls.DB_USER,
            'password': cls.DB_PASSWORD,
            'charset': 'utf8mb4',
            'autocommit': True,
            'raise_on_warnings': False
        }
        if include_db:
            cfg['database'] = cls.DB_NAME
        return cfg
