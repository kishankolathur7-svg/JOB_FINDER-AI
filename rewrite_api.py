from flask import Blueprint, Flask, current_app, jsonify, request

from resume_ai import rewrite_bullet

rewrite_api = Blueprint("rewrite_api", __name__)


@rewrite_api.post("/api/rewrite-bullet")
def rewrite_bullet_route():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("bullet"), str):
        return jsonify(error="Send a JSON object with a bullet field."), 400

    try:
        suggestion = rewrite_bullet(data["bullet"])
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    except Exception:
        current_app.logger.exception("Local resume rewrite failed")
        return jsonify(error="Could not generate a rewrite. Check the Flask terminal."), 500

    return jsonify(suggestion=suggestion)


def create_app():
    # A small Flask app for testing this route on its own.
    app = Flask(__name__)
    app.register_blueprint(rewrite_api)
    return app