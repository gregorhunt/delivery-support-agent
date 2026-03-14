#!/usr/bin/env python3
"""SwiftShip Customer Support — Web Server

Wraps the agent as an HTTP API with SSE streaming for the embeddable chat widget.

Usage:
    python server.py

Requirements:
    pip install anthropic flask flask-cors
    export ANTHROPIC_API_KEY=your-key
"""

import importlib.util
import json
import os
import uuid
from pathlib import Path
from threading import Lock

import anthropic
from flask import Flask, Response, jsonify, request, stream_with_context
from flask_cors import CORS

# ── Load agent module ──────────────────────────────────────────────────────────
# Imports the existing agent (handles the space in the filename)

_spec = importlib.util.spec_from_file_location(
    "agent", Path(__file__).parent / "Customer support agent.py"
)
_agent = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_agent)

SYSTEM_PROMPT = _agent.SYSTEM_PROMPT
TOOLS = _agent.TOOLS
execute_tool = _agent.execute_tool
MODEL = _agent.MODEL

# ── In-memory session store ────────────────────────────────────────────────────

_sessions: dict[str, list[dict]] = {}
_lock = Lock()


def get_session(session_id: str) -> list[dict]:
    with _lock:
        if session_id not in _sessions:
            _sessions[session_id] = []
        return _sessions[session_id]


# ── Flask app ──────────────────────────────────────────────────────────────────

app = Flask(__name__)
CORS(app)  # Allow all origins; restrict to your Shopify domain in production

client = anthropic.Anthropic()


@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True) or {}
    user_message = (data.get("message") or "").strip()
    if not user_message:
        return jsonify({"error": "Missing message"}), 400

    session_id = data.get("session_id") or str(uuid.uuid4())
    messages = get_session(session_id)
    messages.append({"role": "user", "content": user_message})

    def generate():
        # First chunk: let the client know its session ID
        yield f"data: {json.dumps({'type': 'session', 'session_id': session_id})}\n\n"

        while True:
            with client.messages.stream(
                model=MODEL,
                max_tokens=2048,
                system=SYSTEM_PROMPT,
                tools=TOOLS,
                messages=messages,
            ) as stream:
                for event in stream:
                    if (
                        event.type == "content_block_delta"
                        and event.delta.type == "text_delta"
                    ):
                        payload = json.dumps(
                            {"type": "text", "delta": event.delta.text}
                        )
                        yield f"data: {payload}\n\n"

                response = stream.get_final_message()

            messages.append({"role": "assistant", "content": response.content})

            if response.stop_reason != "tool_use":
                break

            # Execute requested tools and feed results back
            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    result = execute_tool(block.name, block.input)
                    tool_results.append(
                        {
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": result,
                        }
                    )
            messages.append({"role": "user", "content": tool_results})

        yield f"data: {json.dumps({'type': 'done'})}\n\n"

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # Prevent nginx from buffering the stream
        },
    )


@app.route("/widget.js")
def serve_widget():
    path = Path(__file__).parent / "widget.js"
    return Response(path.read_text(), mimetype="application/javascript")


@app.route("/health")
def health():
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    print(f"\nSwiftShip support widget server → http://localhost:{port}")
    print("\nEmbed on Shopify by adding this to theme.liquid before </body>:")
    print(
        f'  <script src="https://YOUR-DOMAIN/widget.js"'
        f' data-server="https://YOUR-DOMAIN"></script>\n'
    )
    app.run(debug=False, host="0.0.0.0", port=port, threaded=True)
