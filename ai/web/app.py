"""Flask web app — localhost chat UI for the NASA fire-safety RAG.

Run:  python ai/web/app.py   ->  http://127.0.0.1:8000
"""
import json
import os
import sys
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scripts'))

from flask import Flask, request, jsonify, send_from_directory

import config
import rag

app = Flask(__name__)


@app.after_request
def add_cors(resp):
    resp.headers['Access-Control-Allow-Origin'] = '*'
    resp.headers['Access-Control-Allow-Headers'] = 'Content-Type'
    resp.headers['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
    return resp


@app.route('/')
def index():
    return jsonify({
        'service': 'FireBot RAG API',
        'status': 'online',
        'note': 'This is the backend API. The Flutter UI is hosted separately on Vercel.',
        'endpoints': {
            'GET /health': 'liveness check',
            'POST /ask': 'grounded Q&A (JSON body: question, verbosity)',
            'GET /figures/<file>': 'figure images',
        },
    })


@app.route('/health')
def health():
    return jsonify({'ok': True})


@app.route('/where')
def where():
    out = {'remote_addr': request.remote_addr}
    try:
        out['outbound_ip'] = urllib.request.urlopen('https://api.ipify.org', timeout=10).read().decode().strip()
    except Exception as e:
        out['outbound_ip'] = f'error: {e}'
    ip = out.get('outbound_ip', '')
    if ip and not ip.startswith('error'):
        try:
            out['geo'] = json.loads(urllib.request.urlopen(f'https://ipinfo.io/{ip}/json', timeout=10).read())
        except Exception as e:
            out['geo'] = f'error: {e}'
    return jsonify(out)


@app.route('/ask', methods=['POST', 'OPTIONS'])
def ask():
    if request.method == 'OPTIONS':
        return ('', 204)
    data = request.get_json(silent=True) or {}
    question = (data.get('question') or '').strip()
    verbosity = (data.get('verbosity') or 'long').strip()
    if not question:
        return jsonify({'error': 'empty question'}), 400
    try:
        return jsonify(rag.query(question, verbosity))
    except Exception as e:
        # Surface Gemini/backend failures as JSON so the client can show them,
        # instead of a bare HTML 500.
        return jsonify({'error': f'{type(e).__name__}: {e}'}), 500


@app.route('/figures/<path:filename>')
def figure(filename):
    return send_from_directory(config.IMAGES_DIR, filename)


if __name__ == '__main__':
    # Render/Railway/Fly inject PORT; bind 0.0.0.0 so the container is reachable.
    port = int(os.environ.get('PORT', 8000))
    app.run(host='0.0.0.0', port=port, debug=False, use_reloader=False)
