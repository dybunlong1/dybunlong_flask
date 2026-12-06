from flask import Blueprint, jsonify, request

api_bp = Blueprint("api", __name__, url_prefix="/api")


@api_bp.route("/user", methods=["GET", "POST"])
def api_user():
    if request.method == "POST":
        payload = request.get_json(silent=True)
        if payload is None:
            payload = request.form.to_dict()
        return jsonify({"status": "ok", "received": payload}), 200

    return jsonify(
        {
            "id": 1,
            "username": "kroma_guest",
            "email": "guest@kroma.store",
            "role": "user",
        }
    ), 200
