"""Online exceptions. These functions receive predictions, features and released feedback only."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import NamedTuple

from trials.news_timing import OPTIONS

KEYS = tuple(OPTIONS)
POLICIES = dict(base="No rules", eager="One correction", checked="Repeated support",
                guarded="Support and withdrawal", limited="Review feedback only",
                frozen="Stop learning halfway")
FREEZE = 11


class Rule(NamedTuple):
    source: str
    target: str
    kind: str
    token: str
    narrow: bool

    def describe(self, decoder=None):
        term = (decoder or {}).get(self.token, self.token[:12])
        target = OPTIONS[self.target]
        condition = dict(
            word=f"the title contains “{term}”",
            cue=f"the title has a word associated with {target}",
            double=f"the title has two or more distinct words associated with {target}",
            runner=f"{target} ranks second",
            runner_cue=f"{target} ranks second and has a supporting word in the title",
        )[self.kind]
        narrow = "the gap is below 0.50 and " if self.narrow else ""
        return f"When the model picks {OPTIONS[self.source]} and {narrow}{condition}, use {target}."


def signals(ranking, gap, words, counts):
    """Enumerate triggers without looking ahead, including those on correct decisions."""
    source, second = ranking[:2]
    words = tuple(dict.fromkeys(words))
    for target, n in zip(KEYS, counts, strict=True):
        if target == source:
            continue
        for narrow in ([False, True] if gap < .5 else [False]):
            if target == second:
                yield Rule(source, target, "runner", "", narrow)
                if n:
                    yield Rule(source, target, "runner_cue", "", narrow)
            if n:
                yield Rule(source, target, "cue", "", narrow)
            if n >= 2:
                yield Rule(source, target, "double", "", narrow)
            for word in words:
                yield Rule(source, target, "word", word, narrow)


@dataclass(frozen=True, slots=True)
class Story:
    uid: int
    block: int
    ranking: tuple
    gap: float
    queued: bool
    rules: tuple

    @property
    def original(self):
        return self.ranking[0]


class Action(NamedTuple):
    story: Story
    answer: str
    applied: tuple
    conflict: bool


class Feedback(NamedTuple):
    action: Action
    label: str
    changed: bool
    channel: str


class Learner:
    """A fresh instance for each reviewer history and policy. Block numbers start at one."""
    def __init__(self, policy):
        if policy not in POLICIES:
            raise ValueError("Unknown policy")
        self.policy = policy
        self.active = set()
        self.used = set()
        self.exposures = Counter()
        self.confirmed = Counter()
        self.support = defaultdict(dict)
        self.observations = {}
        self.events = []

    def decide(self, story):
        if self.policy == "base" or not self.active:
            return Action(story, story.original, (), False)
        hits = tuple(sorted(self.active.intersection(story.rules)))
        targets = {r.target for r in hits}
        if len(targets) != 1:
            return Action(story, story.original, (), bool(hits))
        return Action(story, targets.pop(), hits, False)

    def observe(self, feedback, block):
        action, label, changed, channel = feedback
        story = action.story
        uid = story.uid
        if (label not in KEYS or (channel == "review" and (not story.queued or block != story.block))
                or (channel == "repair" and block != story.block+2) or channel not in ("review", "repair")):
            raise ValueError("Feedback is unavailable at this boundary")
        if channel == "repair" and self.policy == "limited":
            return
        previous = self.observations.get(uid)
        if channel == "repair":
            if story.queued != bool(previous) or not changed or label == (previous.label if previous else action.answer):
                raise ValueError("A later repair must change a residual decision")
        elif changed != (label != action.answer):
            raise ValueError("Inconsistent review edit")
        if previous:
            if previous.channel != "review" or channel != "repair" or previous.action != action:
                raise ValueError("Only a delayed repair can replace an assessment")
            self.vote(previous, False)
        self.observations[uid] = feedback
        self.vote(feedback, True)
        if label == story.original and self.policy in ("guarded", "limited", "frozen"):
            for key in action.applied:
                if key in self.active:
                    self.active.remove(key)
                    self.events.append(dict(block=block, action="retire", rule=list(key),
                                            uid=uid, channel=channel))

    def vote(self, feedback, add):
        action, label, changed, _ = feedback
        story = action.story
        if label == story.original:
            if add:
                self.confirmed.update(story.rules)
            else:
                self.confirmed.subtract(story.rules)
        elif changed and label != action.answer:
            # Confirmation of an override is never another vote to promote it.
            for key in story.rules:
                if key.target == label:
                    if add:
                        self.support[key][story.uid] = story.block
                    else:
                        del self.support[key][story.uid]

    def supported(self, key):
        """The same evidence screen at nomination or before the first use of a draft."""
        votes = self.support[key]
        n = len(votes)
        return (n >= 2 and n*2 >= self.exposures[key] and n >= 3*self.confirmed[key]
                and len(set(votes.values())) >= 2)

    def promote(self, block):
        best = None
        for key, votes in self.support.items():
            if not votes or key in self.used:
                continue
            n, fixes, losses = self.exposures[key], len(votes), self.confirmed[key]
            if self.policy != "eager" and not self.supported(key):
                continue
            rank = (losses-fixes, -fixes, n, key)
            if best is None or rank < best:
                best = rank
        if best is None:
            return
        _, _, n, key = best
        self.used.add(key)
        self.active.add(key)
        self.events.append(dict(block=block, action="promote", rule=list(key), triggers=n,
                                fixes=sorted(self.support[key]), losses=self.confirmed[key]))

    def close(self, block, stories, feedback, *, final=False):
        """Decisions precede exposure counting, inspection results and due repairs."""
        if self.policy == "base" or self.policy == "frozen" and block > FREEZE:
            return 0, 0
        for story in stories:
            self.exposures.update(story.rules)
        before = len(self.events)
        for event in feedback:
            self.observe(event, block)
        retired = len(self.events)-before
        # No proposal after the last decision. Still charge observed withdrawals.
        if not final:
            self.promote(block)
        return len(self.events)-before-retired, retired
