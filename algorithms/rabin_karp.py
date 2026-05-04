"""
Rabin-Karp String Matching Algorithm
=====================================
Uses a rolling hash (polynomial hash with prime modulus) to detect
exact phrase matches between two documents efficiently.

Time Complexity: O(n + m) average, O(n*m) worst case
Space Complexity: O(1) extra space beyond input
"""

# ─── Constants for rolling hash ───────────────────────────────────────────────
BASE = 31          # base for the polynomial hash (small prime)
MOD  = 10**9 + 7   # large prime modulus to reduce collisions


def _tokenize(text: str) -> list[str]:
    """
    Tokenize text into lowercase words, stripping punctuation.
    
    Step 1: Lowercase for case-insensitive comparison.
    Step 2: Split on whitespace to get raw tokens.
    Step 3: Strip leading/trailing non-alphanumeric characters from each token.
    Step 4: Keep only non-empty tokens.
    """
    words = []
    for token in text.lower().split():
        # Strip punctuation from both ends of each token
        cleaned = token.strip('.,!?;:\'"()[]{}—–-')
        if cleaned:
            words.append(cleaned)
    return words


def _compute_hash(words: list[str], start: int, end: int) -> int:
    """
    Compute polynomial rolling hash for words[start:end].

    Hash formula: sum( ord(char) * BASE^i ) mod MOD  across all chars
    We treat the concatenated string of the window as the input.
    
    Step 1: Join words in the window into a single string (space-separated).
    Step 2: Iterate over each character and accumulate hash using Horner's method.
    """
    phrase = ' '.join(words[start:end])  # join words in window
    h = 0
    power = 1
    for ch in phrase:
        # Horner's method: h = h + ord(ch) * power  (mod MOD)
        h = (h + ord(ch) * power) % MOD
        power = (power * BASE) % MOD
    return h


def _window_string(words: list[str], start: int, end: int) -> str:
    """Return the space-joined phrase for words[start:end]."""
    return ' '.join(words[start:end])


def rabin_karp_search(doc1: str, doc2: str, min_words: int = 3) -> list[dict]:
    """
    Find all substrings (by word windows) of length >= min_words
    that appear in both doc1 and doc2 using Rabin-Karp hashing.

    Algorithm Overview
    ------------------
    1. Tokenize both documents into word lists.
    2. For every window of size `window_size` (from min_words up to
       len(shorter_doc)), compute the hash of each window in doc2
       and store in a hash table.
    3. Slide the same window size over doc1; for each position compute
       hash and check the hash table for a match.
    4. On a hash match, verify the actual strings to avoid false positives
       (birthday-paradox collisions).
    5. Collect unique matched phrases with their positions in both docs.

    Parameters
    ----------
    doc1, doc2  : raw document strings
    min_words   : minimum number of words for a match to be reported

    Returns
    -------
    List of dicts with keys: phrase, doc1_start, doc2_start, length
    """
    words1 = _tokenize(doc1)
    words2 = _tokenize(doc2)

    n1, n2 = len(words1), len(words2)

    # Edge case: if either document is too short, no match possible
    if n1 < min_words or n2 < min_words:
        return []

    matches = []           # collected match records
    seen_phrases = set()   # avoid reporting duplicate phrases

    # ── Step 1: Try every window size from min_words to max possible ──────────
    max_window = min(n1, n2)

    for window_size in range(min_words, max_window + 1):

        # ── Step 2: Build hash table for all windows in doc2 ─────────────────
        # hash_table maps hash_value → list of (start_index, phrase_string)
        hash_table: dict[int, list[tuple[int, str]]] = {}

        for i in range(n2 - window_size + 1):
            h = _compute_hash(words2, i, i + window_size)
            phrase = _window_string(words2, i, i + window_size)
            if h not in hash_table:
                hash_table[h] = []
            hash_table[h].append((i, phrase))

        # ── Step 3: Slide window over doc1 and probe hash table ───────────────
        for j in range(n1 - window_size + 1):
            h = _compute_hash(words1, j, j + window_size)

            if h in hash_table:
                candidate_phrase = _window_string(words1, j, j + window_size)

                # ── Step 4: Verify to avoid false positives ───────────────────
                for (doc2_start, doc2_phrase) in hash_table[h]:
                    if candidate_phrase == doc2_phrase:
                        # ── Step 5: Collect unique matches ────────────────────
                        if candidate_phrase not in seen_phrases:
                            seen_phrases.add(candidate_phrase)
                            matches.append({
                                'phrase':     candidate_phrase,
                                'doc1_start': j,           # word-index in doc1
                                'doc2_start': doc2_start,  # word-index in doc2
                                'length':     window_size  # number of words matched
                            })

    # Sort matches by length (longest first) then by doc1_start position
    matches.sort(key=lambda m: (-m['length'], m['doc1_start']))

    # ── Deduplicate: remove shorter matches that are sub-phrases of longer ones ─
    final_matches = _remove_subsumed_matches(matches, words1, words2)

    return final_matches


def _remove_subsumed_matches(
    matches: list[dict],
    words1: list[str],
    words2: list[str]
) -> list[dict]:
    """
    Remove matches that are entirely contained within a longer match.

    A match M1 is subsumed by M2 if:
      - M2.doc1_start <= M1.doc1_start  AND
        M1.doc1_start + M1.length <= M2.doc1_start + M2.length

    We iterate from longest to shortest (already sorted) and track
    covered word ranges in doc1 using a set of covered indices.
    """
    covered_doc1 = set()  # set of word-indices in doc1 already covered
    final = []

    for m in matches:
        start1 = m['doc1_start']
        end1   = start1 + m['length']
        window_indices = set(range(start1, end1))

        # If ANY word in this window is already covered, skip (subsumed)
        if window_indices & covered_doc1:
            continue

        # Mark these indices as covered and keep the match
        covered_doc1.update(window_indices)
        final.append(m)

    return final


def compute_rabin_match_ratio(matches: list[dict], doc1: str, doc2: str) -> float:
    """
    Compute the ratio of matched words to the length of the shorter document.

    ratio = total_matched_words / min(len(words1), len(words2))

    This is used as the rabin_match_ratio in the plagiarism score formula.
    """
    words1 = _tokenize(doc1)
    words2 = _tokenize(doc2)
    shorter_len = min(len(words1), len(words2))

    if shorter_len == 0:
        return 0.0

    # Sum up matched word counts (already deduplicated)
    total_matched = sum(m['length'] for m in matches)

    # Clamp to [0.0, 1.0]
    return min(1.0, total_matched / shorter_len)
