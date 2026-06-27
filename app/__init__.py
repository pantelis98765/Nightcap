import os
from datetime import timedelta
from flask import Flask, send_from_directory
from flask_jwt_extended import JWTManager
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from .database import init_db
from .backup import start_backup_scheduler

jwt = JWTManager()
limiter = Limiter(key_func=get_remote_address, default_limits=["200 per minute"])


def create_app():
    app = Flask(__name__, static_folder='../static', static_url_path='/static')

    app.config['JWT_SECRET_KEY'] = os.environ.get('JWT_SECRET', 'dev-only-change-in-production')
    app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(hours=8)
    app.config['DATABASE_PATH'] = os.environ.get('DATABASE_PATH', '/data/nightcap.db')
    app.config['ALLOWED_ORIGINS'] = os.environ.get('ALLOWED_ORIGINS', '*')

    jwt.init_app(app)
    limiter.init_app(app)

    with app.app_context():
        init_db(app.config['DATABASE_PATH'])

    from .routes.auth import auth_bp
    from .routes.dashboard import dashboard_bp
    from .routes.events import events_bp
    from .routes.registers import registers_bp
    from .routes.fixed_costs import fixed_costs_bp
    from .routes.partners import partners_bp
    from .routes.vendors import vendors_bp
    from .routes.reports import reports_bp

    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(dashboard_bp, url_prefix='/api/dashboard')
    app.register_blueprint(events_bp, url_prefix='/api/events')
    app.register_blueprint(registers_bp, url_prefix='/api/registers')
    app.register_blueprint(fixed_costs_bp, url_prefix='/api/fixed-costs')
    app.register_blueprint(partners_bp, url_prefix='/api/partners')
    app.register_blueprint(vendors_bp, url_prefix='/api/vendors')
    app.register_blueprint(reports_bp, url_prefix='/api/reports')

    @app.after_request
    def cors(response):
        origin = app.config['ALLOWED_ORIGINS']
        response.headers['Access-Control-Allow-Origin'] = origin
        response.headers['Access-Control-Allow-Methods'] = 'GET,POST,PUT,DELETE,OPTIONS'
        response.headers['Access-Control-Allow-Headers'] = 'Content-Type,Authorization'
        return response

    @app.route('/', defaults={'path': ''})
    @app.route('/<path:path>')
    def serve_spa(path):
        if path and os.path.exists(os.path.join(app.static_folder, path)):
            return send_from_directory(app.static_folder, path)
        return send_from_directory(app.static_folder, 'index.html')

    start_backup_scheduler(app)

    return app
