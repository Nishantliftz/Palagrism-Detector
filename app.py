"""
Plagiarism Detector — Flask Backend
=====================================
Exposes two endpoints:
  POST /analyze  — accepts JSON {doc1, doc2}, returns full analysis
  POST /upload   — accepts multipart form with file1 and file2
"""

import os
import json
import html as html_lib
from flask import Flask, request, jsonify, render_template

# Import our custom algorithm modules
from algorithms.rabin_karp import rabin_karp_search, compute_rabin_match_ratio
from algorithms.lcs import lcs

# ─── App Setup ────────────────────────────────────────────────────────────────
app = Flask(__name__)

# Weight constants for the plagiarism score formula
W1 = 0.6   # weight for Rabin-Karp exact match ratio
W2 = 0.4   # weight for LCS structural similarity ratio

# File size limit: 10 KB
MAX_FILE_SIZE = 10 * 1024  # bytes

# ─── Verdict Thresholds ───────────────────────────────────────────────────────
def get_verdict(score: float) -> str:
    """
    Classify the plagiarism score into a human-readable verdict.
      0  – 30  : Original
      30 – 70  : Suspicious
      70 – 100 : Plagiarised
    """
    if score < 30:
        return "Original"
    elif score < 70:
        return "Suspicious"
    else:
        return "Plagiarised"


# ─── Highlight Helpers ────────────────────────────────────────────────────────
def _tokenize_simple(text: str) -> list[str]:
    """
    Tokenize text into words, preserving punctuation as part of token
    so we can reconstruct the original text after tagging.
    Returns list of (raw_token, cleaned_word) tuples.
    """
    result = []
    for token in text.split():
        cleaned = token.lower().strip('.,!?;:\'"()[]{}—–-')
        result.append((token, cleaned))
    return result


def build_highlighted_doc(
    original_text: str,
    rabin_matches: list[dict],
    lcs_indices: list[int],
    words_list: list[str],
    doc_key: str  # 'doc1' or 'doc2'
) -> str:
    """
    Build an HTML-annotated version of original_text where:
      - Rabin-Karp matched words are wrapped in <mark class="rk-match">
      - LCS words (not already marked as RK) are wrapped in <mark class="lcs-match">
      - All other words remain plain text

    Strategy
    --------
    1. Tokenize original_text by whitespace, tracking cleaned word index.
    2. Build two sets of word indices to highlight:
       - rk_set  : word indices covered by Rabin-Karp matches
       - lcs_set : word indices that are part of the LCS
    3. Iterate through tokens; wrap each in appropriate tag.
    """

    # Build set of word-indices covered by Rabin-Karp matches
    rk_set: set[int] = set()
    start_key = 'doc1_start' if doc_key == 'doc1' else 'doc2_start'
    for m in rabin_matches:
        start = m[start_key]
        length = m['length']
        for idx in range(start, start + length):
            rk_set.add(idx)

    # Build set of LCS word-indices
    lcs_set: set[int] = set(lcs_indices)

    # Tokenize the original text (split on whitespace only)
    raw_tokens = original_text.split()

    # Walk through tokens, map each to a cleaned word index
    html_parts = []
    word_cursor = 0  # tracks position in the cleaned words_list

    for raw_tok in raw_tokens:
        cleaned = raw_tok.lower().strip('.,!?;:\'"()[]{}—–-')

        # Try to align raw token with cleaned words_list
        # (skip whitespace-only or punctuation-only tokens)
        if cleaned and word_cursor < len(words_list):
            # Advance cursor until words_list[word_cursor] matches
            while (word_cursor < len(words_list) and
                   words_list[word_cursor] != cleaned):
                word_cursor += 1

            escaped = html_lib.escape(raw_tok)
            if word_cursor in rk_set:
                html_parts.append(f'<mark class="rk-match">{escaped}</mark>')
            elif word_cursor in lcs_set:
                html_parts.append(f'<mark class="lcs-match">{escaped}</mark>')
            else:
                html_parts.append(escaped)

            word_cursor += 1
        else:
            # Punctuation-only or unmatchable token — escape and keep
            html_parts.append(html_lib.escape(raw_tok))

    return ' '.join(html_parts)


# ─── Core Analysis Logic ──────────────────────────────────────────────────────
def analyze_documents(doc1: str, doc2: str) -> dict:
    """
    Run both algorithms and compute the plagiarism score.

    Returns a dict ready to be JSON-serialized.
    """
    doc1 = doc1.strip()
    doc2 = doc2.strip()

    # ── Validation ─────────────────────────────────────────────────────────
    if not doc1 or not doc2:
        raise ValueError("Both documents must be non-empty.")

    if doc1 == doc2:
        # Identical documents — short-circuit with 100% score
        return {
            'rabin_matches':   [],
            'lcs_string':      doc1[:200] + ('...' if len(doc1) > 200 else ''),
            'lcs_length':      len(doc1.split()),
            'plagiarism_score': 100.0,
            'verdict':         'Plagiarised',
            'doc1_highlighted': html_lib.escape(doc1),
            'doc2_highlighted': html_lib.escape(doc2),
            'note':            'Documents are identical.'
        }

    # ── Rabin-Karp ─────────────────────────────────────────────────────────
    rk_matches = rabin_karp_search(doc1, doc2, min_words=3)
    rk_ratio   = compute_rabin_match_ratio(rk_matches, doc1, doc2)

    # ── LCS ────────────────────────────────────────────────────────────────
    lcs_result  = lcs(doc1, doc2)
    lcs_ratio   = lcs_result['lcs_ratio']

    # ── Plagiarism Score ───────────────────────────────────────────────────
    # score = (w1 * rabin_ratio + w2 * lcs_ratio) * 100
    score = (W1 * rk_ratio + W2 * lcs_ratio) * 100
    score = round(min(100.0, max(0.0, score)), 2)

    verdict = get_verdict(score)

    # ── Highlighted Documents ──────────────────────────────────────────────
    doc1_highlighted = build_highlighted_doc(
        doc1,
        rk_matches,
        lcs_result['lcs_indices1'],
        lcs_result['words1'],
        'doc1'
    )
    doc2_highlighted = build_highlighted_doc(
        doc2,
        rk_matches,
        lcs_result['lcs_indices2'],
        lcs_result['words2'],
        'doc2'
    )

    return {
        'rabin_matches':    rk_matches,
        'lcs_string':       lcs_result['lcs_string'],
        'lcs_length':       lcs_result['lcs_length'],
        'plagiarism_score': score,
        'verdict':          verdict,
        'doc1_highlighted': doc1_highlighted,
        'doc2_highlighted': doc2_highlighted,
    }


# ─── Routes ───────────────────────────────────────────────────────────────────
@app.route('/')
def index():
    """Serve the main SPA."""
    return render_template('index.html')


@app.route('/analyze', methods=['POST'])
def analyze():
    """
    POST /analyze
    Accepts JSON body: { "doc1": "...", "doc2": "..." }
    Returns full analysis result as JSON.
    """
    data = request.get_json(force=True, silent=True)
    if not data:
        return jsonify({'error': 'Invalid JSON payload.'}), 400

    doc1 = data.get('doc1', '').strip()
    doc2 = data.get('doc2', '').strip()

    # Validate
    if not doc1 or not doc2:
        return jsonify({'error': 'Both documents must contain text.'}), 400

    # Word-count sanity check (very short docs skew results)
    if len(doc1.split()) < 3 or len(doc2.split()) < 3:
        return jsonify({'error': 'Each document must contain at least 3 words.'}), 400

    try:
        result = analyze_documents(doc1, doc2)
        return jsonify(result), 200
    except ValueError as ve:
        return jsonify({'error': str(ve)}), 400
    except Exception as e:
        app.logger.exception("Unexpected error during analysis")
        return jsonify({'error': 'Internal server error. Please try again.'}), 500


@app.route('/upload', methods=['POST'])
def upload():
    """
    POST /upload
    Accepts multipart form data with fields 'file1' and 'file2' (.txt only).
    Reads their text content and delegates to analyze_documents().
    """
    if 'file1' not in request.files or 'file2' not in request.files:
        return jsonify({'error': 'Please upload both file1 and file2.'}), 400

    file1 = request.files['file1']
    file2 = request.files['file2']

    # Validate file extensions
    def allowed(f):
        return f.filename.lower().endswith('.txt')

    if not allowed(file1) or not allowed(file2):
        return jsonify({'error': 'Only .txt files are supported.'}), 400

    # Read raw bytes and check size
    bytes1 = file1.read()
    bytes2 = file2.read()

    if len(bytes1) > MAX_FILE_SIZE or len(bytes2) > MAX_FILE_SIZE:
        return jsonify({'error': 'Each file must be under 10 KB.'}), 400

    # Decode as UTF-8 (with fallback)
    try:
        doc1 = bytes1.decode('utf-8')
    except UnicodeDecodeError:
        doc1 = bytes1.decode('latin-1')

    try:
        doc2 = bytes2.decode('utf-8')
    except UnicodeDecodeError:
        doc2 = bytes2.decode('latin-1')

    doc1 = doc1.strip()
    doc2 = doc2.strip()

    if not doc1 or not doc2:
        return jsonify({'error': 'Uploaded files must not be empty.'}), 400

    try:
        result = analyze_documents(doc1, doc2)
        return jsonify(result), 200
    except ValueError as ve:
        return jsonify({'error': str(ve)}), 400
    except Exception as e:
        app.logger.exception("Unexpected error during file analysis")
        return jsonify({'error': 'Internal server error. Please try again.'}), 500


# ─── Entry Point ──────────────────────────────────────────────────────────────
if __name__ == '__main__':
    app.run(debug=True, port=5000)
