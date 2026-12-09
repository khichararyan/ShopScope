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
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024 * 1024  # 2 GB max upload (chunked uploads use 2 MB chunks)
    ALLOWED_EXTENSIONS = {'csv'}
    EXCHANGE_API_URL = os.getenv('EXCHANGE_API_URL', 'https://open.er-api.com/v6/latest/USD')
    
    # Database connection parameters (Supports local .env, standard DB_*, and Railway MySQL variables)
    _db_url = os.getenv('MYSQL_PUBLIC_URL') or os.getenv('MYSQL_URL') or os.getenv('DATABASE_URL')
    _parsed_url = None
    if _db_url:
        import urllib.parse
        _parsed_url = urllib.parse.urlparse(_db_url)

    if _parsed_url and _parsed_url.hostname:
        import urllib.parse
        DB_HOST = _parsed_url.hostname
        DB_PORT = _parsed_url.port or 3306
        DB_USER = _parsed_url.username or 'root'
        DB_PASSWORD = urllib.parse.unquote(_parsed_url.password or '') if _parsed_url.password else ''
        DB_NAME = _parsed_url.path.lstrip('/') or 'shopscope_db'
    else:
        DB_HOST = os.getenv('DB_HOST') or os.getenv('RAILWAY_TCP_PROXY_DOMAIN') or os.getenv('MYSQLHOST') or 'localhost'
        DB_PORT = int(os.getenv('DB_PORT') or os.getenv('RAILWAY_TCP_PROXY_PORT') or os.getenv('MYSQLPORT') or 3306)
        DB_USER = os.getenv('DB_USER') or os.getenv('MYSQLUSER') or 'root'
        DB_PASSWORD = os.getenv('DB_PASSWORD') or os.getenv('MYSQLPASSWORD') or ''
        DB_NAME = os.getenv('DB_NAME') or os.getenv('MYSQLDATABASE') or 'shopscope_db'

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
