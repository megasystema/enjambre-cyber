"""
MiroFish Backend - Flask Application Factory
"""

import os
import warnings

# Suppress multiprocessing resource_tracker warnings (from third-party libraries like transformers)
# Must be set before all other imports
warnings.filterwarnings("ignore", message=".*resource_tracker.*")

from flask import Flask, request
from flask_cors import CORS

from .config import Config
from .utils.logger import setup_logger, get_logger


def create_app(config_class=Config):
    """Flask application factory function"""
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Configure JSON encoding: ensure Chinese displays directly (not as \uXXXX)
    # Flask >= 2.3 uses app.json.ensure_ascii, older versions use JSON_AS_ASCII config
    if hasattr(app, 'json') and hasattr(app.json, 'ensure_ascii'):
        app.json.ensure_ascii = False

    # Setup logging
    logger = setup_logger('mirofish')

    # Only print startup info in reloader subprocess (avoid printing twice in debug mode)
    is_reloader_process = os.environ.get('WERKZEUG_RUN_MAIN') == 'true'
    debug_mode = app.config.get('DEBUG', False)
    should_log_startup = not debug_mode or is_reloader_process

    if should_log_startup:
        logger.info("=" * 50)
        logger.info("MiroFish-Offline Backend starting...")
        logger.info("=" * 50)

    # Enable CORS
    CORS(app, resources={r"/api/*": {"origins": "*"}})

    # --- Initialize Neo4jStorage singleton (DI via app.extensions) ---
    from .storage import Neo4jStorage
    try:
        neo4j_storage = Neo4jStorage()
        app.extensions['neo4j_storage'] = neo4j_storage
        if should_log_startup:
            logger.info("Neo4jStorage initialized (connected to %s)", Config.NEO4J_URI)
    except Exception as e:
        logger.error("Neo4jStorage initialization failed: %s", e)
        # Store None so endpoints can return 503 gracefully
        app.extensions['neo4j_storage'] = None

    # Register simulation process cleanup function (ensure all simulation processes terminate on server shutdown)
    from .services.simulation_runner import SimulationRunner
    SimulationRunner.register_cleanup()
    if should_log_startup:
        logger.info("Simulation process cleanup function registered")

    # Request logging middleware
    @app.before_request
    def log_request():
        logger = get_logger('mirofish.request')
        logger.debug(f"Request: {request.method} {request.path}")
        if request.content_type and 'json' in request.content_type:
            logger.debug(f"Request body: {request.get_json(silent=True)}")

    # Ids become folder names (projects, simulations, reports, tasks). Refuse any id that could step out of its
    # folder ("../", slashes, drive letters) before a view runs.
    import re as _re
    safe_id = _re.compile(r"[A-Za-z0-9_-]{1,80}")

    def _bad_id(params):
        for key, value in (params or {}).items():
            if (key == "id" or key.endswith("_id")) and value not in (None, "") and \
                    not (isinstance(value, str) and safe_id.fullmatch(value)) and not isinstance(value, int):
                return key
        return None

    @app.before_request
    def reject_unsafe_ids():
        body = request.get_json(silent=True) if request.is_json else None
        bad = _bad_id(request.view_args) or _bad_id(request.args) or (_bad_id(body) if isinstance(body, dict) else None)
        if bad:
            return {"success": False, "error": f"Invalid {bad}: use only letters, digits, '_' and '-'"}, 400

    @app.after_request
    def log_response(response):
        logger = get_logger('mirofish.request')
        logger.debug(f"Response: {response.status_code}")
        return response

    # Register blueprints
    from .api import graph_bp, simulation_bp, report_bp
    app.register_blueprint(graph_bp, url_prefix='/api/graph')
    app.register_blueprint(simulation_bp, url_prefix='/api/simulation')
    app.register_blueprint(report_bp, url_prefix='/api/report')

    # Health check
    @app.route('/health')
    def health():
        return {'status': 'ok', 'service': 'MiroFish-Offline Backend'}

    # Any unexpected error in an API call comes back as JSON with its message (never a bare
    # "status code 500"), so the web page can say what went wrong and how to fix it.
    from werkzeug.exceptions import HTTPException

    @app.errorhandler(Exception)
    def api_error(e):
        if isinstance(e, HTTPException):
            return e
        get_logger('mirofish.request').exception("Unhandled error on %s", request.path)
        return {'success': False, 'error': f"{type(e).__name__}: {e}"}, 500

    # Setup check for the start page (?live=1 also asks the AI provider whether the key and model work;
    # listing models costs nothing). Keys are never sent back, only whether they are set.
    @app.route('/api/setup/check')
    def setup_check():
        from .doctor import run_checks
        return {'success': True, 'data': run_checks(live=request.args.get('live') == '1')}

    if should_log_startup:
        logger.info("MiroFish-Offline Backend startup complete")

    return app

