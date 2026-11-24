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
    # In serverless environments (Vercel / AWS Lambda), the filesystem is read-only except /tmp
    if os.getenv('VERCEL') or not os.access(BASE_DIR, os.W_OK):
        UPLOAD_FOLDER = os.path.join('/tmp', 'shopscope_uploads')
    else:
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
    DB_CONNECT_TIMEOUT = int(os.getenv('DB_CONNECT_TIMEOUT', 3 if os.getenv('VERCEL') else 5))

    @classmethod
    def get_db_config(cls, include_db=True):
        """Returns connection parameter dict for mysql.connector."""
        cfg = {
            'host': cls.DB_HOST,
            'port': cls.DB_PORT,
            'user': cls.DB_USER,
            'password': cls.DB_PASSWORD,
            'connection_timeout': cls.DB_CONNECT_TIMEOUT,
            'charset': 'utf8mb4',
            'autocommit': True,
            'raise_on_warnings': False
        }
        # Support SSL if specified (recommended for cloud MySQL providers e.g. TiDB, Aiven, AWS RDS)
        db_ssl_ca = os.getenv('DB_SSL_CA')
        if db_ssl_ca:
            cfg['ssl_ca'] = db_ssl_ca
            cfg['ssl_verify_cert'] = True
        elif os.getenv('DB_SSL', '').lower() in ('true', '1', 'require'):
            cfg['ssl_disabled'] = False

        if include_db:
            cfg['database'] = cls.DB_NAME
        return cfg
