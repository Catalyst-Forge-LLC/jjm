"""Evaluate simulated inspections after queue selection. Never use this module to select work.

Only a queued answer and its visible edit may supply feedback under the study
protocol. The reference tag and error indicators are for evaluation only.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from math import isfinite


@dataclass(frozen=True, slots=True)
class Review:
    """State after inspection and before any later repair."""
    after: str
    edited: bool
    residual: bool
    fixed: bool
    spoiled: bool


@lru_cache(maxsize=65536)
def _draws(uid, seed):
    """Two fixed uniforms for each story and seed, shared across policies and orders."""
    digest = sha256(f"jjm-feedback-v1:{seed}:{uid}".encode("ascii")).digest()
    # High 53 bits of the first two big-endian words give values in [0, 1).
    return ((int.from_bytes(digest[:8], "big") >> 11) / 2**53,
            (int.from_bytes(digest[8:16], "big") >> 11) / 2**53)


def review(uid: int, seed: int, tag: str, answer: str, ranking: tuple[str, ...], queued: bool,
           *, fix=.80, spoil=.02) -> Review:
    """Only queued stories can change. A spoil picks the highest-ranked different answer."""
    if type(uid) is not int or type(seed) is not int or not 0 <= seed < 200 or type(queued) is not bool:
        raise ValueError("Use an integer story ID, a seed from 0 to 199 and a boolean queue flag.")
    if (not isinstance(ranking, (list, tuple)) or len(ranking) < 2
            or any(not isinstance(k, str) or not k for k in ranking)
            or len(set(ranking)) != len(ranking) or answer not in ranking or tag not in ranking):
        raise ValueError("Rank distinct sections, including both the answer and the reference.")
    if any(type(p) not in (int, float) or not 0 <= p <= 1 for p in (fix, spoil)):
        raise ValueError("Fix and spoil probabilities must be between zero and one.")

    u, v = _draws(uid, seed)
    fixed = queued and answer != tag and u < fix
    spoiled = queued and answer == tag and v < spoil
    after = answer
    if fixed:
        after = tag
    elif spoiled:
        after = ranking[1] if ranking[0] == answer else ranking[0]
    return Review(after, after != answer, after != tag, fixed, spoiled)


def effort(reviews, edits, residual, proposals, *, review_s=15, change_s=30, repair_s=180, proposal_s=60):
    """Return total modeled seconds. Count all edits, residual errors and proposals inspected."""
    if any(type(n) is not int or n < 0 for n in (reviews, edits, residual, proposals)) or edits > reviews:
        raise ValueError("Use nonnegative whole counts with at most one edit per review.")
    if any(type(t) not in (int, float) or not isfinite(t) or t < 0
           for t in (review_s, change_s, repair_s, proposal_s)):
        raise ValueError("Use nonnegative finite seconds per unit.")
    totals = dict(review_s=reviews * review_s, correction_s=edits * change_s,
                  downstream_s=residual * repair_s, approval_s=proposals * proposal_s)
    return {**totals, "human_s": sum(totals.values())}
