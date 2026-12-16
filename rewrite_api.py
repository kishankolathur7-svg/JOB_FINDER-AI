from flask import Blueprint, Flask, current_app, jsonify, request

from resume_ai import ModelUnavailable, rewrite_bullet, suggest_improvements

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
    except ModelUnavailable as exc:
        return jsonify(error=str(exc)), 503
    except Exception:
        current_app.logger.exception("Local resume rewrite failed")
        return jsonify(error="Could not generate a rewrite. Check the Flask terminal."), 500

    return jsonify(suggestion=suggestion)



@rewrite_api.post("/api/ai-suggestions")
def suggestions_route():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Send the résumé and job description as JSON."), 400
    resume, job = data.get("resume"), data.get("job")
    if not isinstance(resume, str) or not isinstance(job, str):
        return jsonify(error="Both the résumé and the job description must be text."), 400
    try:
        return jsonify(suggestion=suggest_improvements(resume, job))
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    except ModelUnavailable as exc:
        return jsonify(error=str(exc)), 503
    except Exception:
        current_app.logger.exception("Local resume suggestions failed")
        return jsonify(error="Could not generate suggestions. Try again or use the skill-gap tips."), 500


def create_app():
    # A small Flask app for testing this route on its own.
    app = Flask(__name__)
    app.register_blueprint(rewrite_api)
    return app