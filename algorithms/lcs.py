"""
Longest Common Subsequence (LCS) — Bottom-Up DP
=================================================
Computes structural similarity between two documents by finding the
longest sequence of words that appear in the same order in both,
even if not contiguous (handles paraphrasing / reordering).

Time Complexity:  O(n * m)  — n = len(words1), m = len(words2)
Space Complexity: O(n * m)  — the full DP table is retained for traceback
"""


def _tokenize(text: str) -> list[str]:
    """
    Tokenize text into lowercase words, stripping punctuation.

    Step 1: Lowercase for case-insensitive comparison.
    Step 2: Split on whitespace to get raw tokens.
    Step 3: Strip punctuation from both ends of each token.
    Step 4: Keep only non-empty results.
    """
    words = []
    for token in text.lower().split():
        cleaned = token.strip('.,!?;:\'"()[]{}—–-')
        if cleaned:
            words.append(cleaned)
    return words


def lcs(doc1: str, doc2: str) -> dict:
    """
    Compute the Longest Common Subsequence between two documents.

    Algorithm Steps
    ---------------
    1. Tokenize both documents into word lists (words1, words2).
    2. Build an (n+1) × (m+1) DP table initialized to zero.
       dp[i][j] = length of LCS of words1[:i] and words2[:j].
    3. Fill the table using the recurrence:
         if words1[i-1] == words2[j-1]:
             dp[i][j] = dp[i-1][j-1] + 1
         else:
             dp[i][j] = max(dp[i-1][j], dp[i][j-1])
    4. Traceback from dp[n][m] to dp[0][0] to reconstruct the LCS words.
    5. Compute lcs_ratio = lcs_length / min(n, m) for the score formula.

    Parameters
    ----------
    doc1, doc2 : raw document strings

    Returns
    -------
    dict with keys:
        lcs_length  : int   — number of words in the LCS
        lcs_string  : str   — the actual LCS phrase (space-joined)
        lcs_ratio   : float — lcs_length / min(len(words1), len(words2))
        words1      : list  — tokenized doc1 (for highlight mapping)
        words2      : list  — tokenized doc2 (for highlight mapping)
        lcs_indices1: list  — word indices in words1 that belong to LCS
        lcs_indices2: list  — word indices in words2 that belong to LCS
    """
    words1 = _tokenize(doc1)
    words2 = _tokenize(doc2)

    n = len(words1)
    m = len(words2)

    # ── Step 2: Initialise DP table of size (n+1) × (m+1) ────────────────────
    # We use a list-of-lists for clarity; each cell starts at 0.
    dp = [[0] * (m + 1) for _ in range(n + 1)]

    # ── Step 3: Fill the DP table bottom-up ───────────────────────────────────
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            if words1[i - 1] == words2[j - 1]:
                # Words match — extend the LCS from the diagonal cell
                dp[i][j] = dp[i - 1][j - 1] + 1
            else:
                # Words don't match — take the best from left or top neighbour
                dp[i][j] = max(dp[i - 1][j], dp[i][j - 1])

    # ── Step 4: Traceback to reconstruct the LCS sequence ─────────────────────
    lcs_words   = []   # words in the LCS (in order)
    lcs_idx1    = []   # corresponding 0-based indices in words1
    lcs_idx2    = []   # corresponding 0-based indices in words2

    i, j = n, m       # start at the bottom-right corner of the table

    while i > 0 and j > 0:
        if words1[i - 1] == words2[j - 1]:
            # This pair contributed to the LCS — record and move diagonally
            lcs_words.append(words1[i - 1])
            lcs_idx1.append(i - 1)
            lcs_idx2.append(j - 1)
            i -= 1
            j -= 1
        elif dp[i - 1][j] >= dp[i][j - 1]:
            # Move upward (drop a word from words1)
            i -= 1
        else:
            # Move leftward (drop a word from words2)
            j -= 1

    # Traceback gives the LCS in reverse order — flip it
    lcs_words.reverse()
    lcs_idx1.reverse()
    lcs_idx2.reverse()

    lcs_length = len(lcs_words)
    lcs_string = ' '.join(lcs_words)

    # ── Step 5: Compute normalised ratio ──────────────────────────────────────
    shorter_len = min(n, m)
    lcs_ratio   = (lcs_length / shorter_len) if shorter_len > 0 else 0.0

    return {
        'lcs_length':   lcs_length,
        'lcs_string':   lcs_string,
        'lcs_ratio':    lcs_ratio,
        'words1':       words1,
        'words2':       words2,
        'lcs_indices1': lcs_idx1,
        'lcs_indices2': lcs_idx2,
    }
