from time import sleep

import psycopg
from flask import Flask, jsonify, request
from psycopg.rows import dict_row


def initialize_database():
    for attempt in range(30):
        try:
            with psycopg.connect() as connection:
                connection.execute(
                    "CREATE TABLE IF NOT EXISTS notes ("
                    "id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY, "
                    "body TEXT NOT NULL CHECK (char_length(body) BETWEEN 1 AND 500))"
                )
            return
        except psycopg.OperationalError:
            if attempt == 29:
                raise
            sleep(2)


def create_app():
    initialize_database()
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 8192
    app.json.ensure_ascii = False

    @app.get("/ready")
    def ready():
        try:
            with psycopg.connect() as connection:
                connection.execute("SELECT 1 FROM notes LIMIT 1")
        except psycopg.Error:
            return {"status": "unavailable"}, 503
        return {"status": "ready"}

    @app.post("/notes")
    def add_note():
        data = request.get_json(silent=True)
        body = data.get("body") if isinstance(data, dict) else None
        if not isinstance(body, str) or not 1 <= len(body.strip()) <= 500 or "\x00" in body:
            return {"error": "body must be a string of 1 to 500 characters without NUL"}, 400
        with psycopg.connect(row_factory=dict_row) as connection:
            note = connection.execute(
                "INSERT INTO notes (body) VALUES (%s) RETURNING id, body",
                (body.strip(),),
            ).fetchone()
        return jsonify(note), 201

    @app.get("/notes")
    def list_notes():
        with psycopg.connect(row_factory=dict_row) as connection:
            notes = connection.execute(
                "SELECT id, body FROM notes ORDER BY id DESC LIMIT 100"
            ).fetchall()
        return jsonify(notes)

    @app.get("/notes/<int:note_id>")
    def get_note(note_id):
        with psycopg.connect(row_factory=dict_row) as connection:
            note = connection.execute(
                "SELECT id, body FROM notes WHERE id = %s", (note_id,)
            ).fetchone()
        if note is None:
            return {"error": "note not found"}, 404
        return jsonify(note)

    return app
