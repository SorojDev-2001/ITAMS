import os
from flask import Flask, jsonify
from flask_cors import CORS
from sqlalchemy import text

from config import Config
from models import db
from routes.assets import assets_bp
from routes.auth import auth_bp
from routes.dashboard import dashboard_bp
from routes.issues import issues_bp
from routes.lookups import lookups_bp
from routes.maintenance import maintenance_bp
from routes.parts import parts_bp
from routes.reports import reports_bp
from routes.users import users_bp
from routes.work_orders import work_orders_bp
from services.scheduler import start_scheduler


def create_app(config_override=None, start_jobs=True):
    """Flask application factory for the ITAMS REST API."""
    app = Flask(__name__)
    app.config.from_object(Config)
    if config_override:
        app.config.update(config_override)

    CORS(app)
    db.init_app(app)

    # Register API blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(lookups_bp)
    app.register_blueprint(users_bp)
    app.register_blueprint(assets_bp)
    app.register_blueprint(issues_bp)
    app.register_blueprint(work_orders_bp)
    app.register_blueprint(parts_bp)
    app.register_blueprint(maintenance_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(dashboard_bp)

    @app.route("/api/health", methods=["GET"])
    def health():
        try:
            db.session.execute(text("SELECT 1"))
            return jsonify(status="ok", database="connected"), 200
        except Exception as exc:
            return jsonify(status="error", database=str(exc)), 500

    @app.errorhandler(404)
    def not_found(_err):
        return jsonify(error="Resource not found"), 404

    @app.errorhandler(405)
    def method_not_allowed(_err):
        return jsonify(error="Method not allowed"), 405

    with app.app_context():
        db.create_all()

    if start_jobs and (not app.debug or os.environ.get("WERKZEUG_RUN_MAIN") == "true"):
        start_scheduler(app)

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(host="127.0.0.1", port=5000, debug=True)
