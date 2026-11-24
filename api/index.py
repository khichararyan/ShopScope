import os
import sys

# Add project root directory to sys.path so app and its packages can be imported
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

from app import app

class VercelPathFixer:
    """
    WSGI Middleware to restore original request paths rewritten by Vercel.
    When Vercel rewrites incoming URLs (e.g. /, /about, /csv-analytics) to /api/index,
    it passes the original requested path in HTTP_X_FORWARDED_URI or HTTP_X_MATCHED_PATH,
    or prefixes PATH_INFO with /api/index. This middleware unwraps the true path so Flask
    route decorators (@app.route, Blueprints) match seamlessly.
    """
    def __init__(self, wsgi_app):
        self.wsgi_app = wsgi_app

    def __call__(self, environ, start_response):
        forwarded = environ.get('HTTP_X_FORWARDED_URI') or environ.get('HTTP_X_MATCHED_PATH')
        if forwarded:
            clean_path = forwarded.split('?')[0]
            if clean_path:
                environ['PATH_INFO'] = clean_path
        else:
            path_info = environ.get('PATH_INFO', '')
            if path_info.startswith('/api/index'):
                sub = path_info[len('/api/index'):]
                environ['PATH_INFO'] = sub if sub else '/'

        return self.wsgi_app(environ, start_response)

app.wsgi_app = VercelPathFixer(app.wsgi_app)
