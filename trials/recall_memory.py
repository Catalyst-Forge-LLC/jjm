"""Replayable requests for approval or one-case checks. No archive labels are accepted here."""
from __future__ import annotations

from dataclasses import replace
from hashlib import sha256

from trials.feedback_learn import Action, Learner, Rule

POLICIES = {
    "base": "Normal review",
    "immediate": "Approve at draft",
    "wait": "Approve on first match",
    "case": "Check this case only",
    "random": "Extra random checks",
    "gap": "Extra close calls",
    "selective": "Reassess on first match",
}
MEMORY = {"immediate", "wait", "case", "selective"}


class Memory(Learner):
    """Use the guarded learner to *nominate* one rule, then separate storage from permission."""

    def __init__(self, mode):
        if mode not in MEMORY:
            raise ValueError("Expected a correction memory strategy")
        super().__init__("guarded")
        self.mode = mode
        self.pending = {}
        self.requests = []

    def promote(self, block):
        before = len(self.events)
        super().promote(block)
        if len(self.events) == before:
            return
        event = self.events[-1]
        rule = Rule(*event["rule"])
        event["action"] = "draft"
        if self.mode == "immediate":
            self.request(rule, block, block, None, True)
        else:
            self.active.remove(rule)
            self.pending[rule] = block

    def request(self, rule, drafted, block, story, accepted):
        """Build a review card only from observations released through the last closed block."""
        losses = [uid for uid, feedback in self.observations.items()
                  if feedback.label == rule.source and rule in feedback.action.story.rules]
        if len(losses) != self.confirmed[rule]:
            raise ValueError("Evidence has drifted")
        self.requests.append(dict(uid=story.uid if story else None, block=block, drafted=drafted,
                                  lag=block-drafted, rule=list(rule), fixes=sorted(self.support[rule]),
                                  losses=sorted(losses), triggers=self.exposures[rule], accepted=accepted))

    def decide(self, story):
        hits = self.pending.keys() & story.rules if self.pending else ()
        if self.mode == "case":
            # An example can send an item to inspection. It cannot select the item's label.
            choices = [r for r in hits if self.support[r]]
            if choices:
                rule = min(choices, key=lambda r: (self.pending[r], r))
                self.request(rule, self.pending[rule], story.block, story, None)
                if not story.queued:
                    story = replace(story, queued=True)
            return Action(story, story.original, (), False)
        for rule in sorted(hits):
            drafted = self.pending.pop(rule)
            accept = self.mode == "wait" or (
                rule.target == story.ranking[1] and self.supported(rule))
            self.request(rule, drafted, story.block, story, accept)
            if accept:
                self.active.add(rule)
        # Conflicting accepted targets abstain. A decline is final for this exact draft.
        return super().decide(story)


def controls(stories, mode, seed, count=0):
    """Apply the count for this block only, without access to memory, checks or reference tags."""
    if mode not in ("base", "random", "gap") or mode == "base" and count:
        raise ValueError("Invalid inspection policy")
    chosen = set()
    if count:
        pool = [s for s in stories if not s.queued]
        if not 0 <= count <= len(pool):
            raise ValueError("Unattainable inspection count")
        if mode == "gap":
            pool.sort(key=lambda s: (s.gap, s.uid))
        else:
            pool.sort(key=lambda s: sha256(f"recall-control:{seed}:{s.uid}".encode("ascii")).digest())
        chosen = {s.uid for s in pool[:count]}
    return [Action(replace(s, queued=True) if s.uid in chosen else s, s.original, (), False)
            for s in stories]
