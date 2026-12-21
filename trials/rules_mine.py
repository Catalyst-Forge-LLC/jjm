"""Generate section exceptions only from historical ambiguity and error records."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
import re

from trials.rules_data import first
from trials.verify_data import OPTIONS
from trials.verify_policy import KEYS, choice, gap, ranked

LIMIT = 8
GAP = .50
WORD = re.compile(r"[^\W\d_]{4,}")


def words(text):
    return set(WORD.findall(text.casefold()))


def vocabulary(train, body):
    """At most one vote per article. No discovery, validation or test words."""
    counts = defaultdict(Counter)
    for i, _, title, label in train:
        for term in words(title) | words(first(body(i))):
            counts[term][label] += 1
    lexicon = {}
    for term, tags in sorted(counts.items()):
        n = sum(tags.values())
        label, count = tags.most_common(1)[0]
        if n >= 5 and 10*count >= 7*n:
            lexicon[term] = label
    return lexicon


@dataclass(frozen=True, order=True)
class Condition:
    source: str
    target: str
    field: str
    kind: str
    term: str
    close: bool

    def describe(self):
        dest = OPTIONS[self.target]
        parts = []
        if self.close:
            parts.append("the top two weights differ by less than 0.50")
        if self.kind.startswith("runner"):
            parts.append(f"{dest} ranks second")
        if self.field:
            if self.kind == "word":
                end = f"the word “{self.term}”"
            else:
                amount = "two distinct words" if self.kind == "two" else "one word"
                end = f"at least {amount} from the {dest} word list"
            parts.append(f"the {self.field} contains {end}")
        return f"If the answer is {OPTIONS[self.source]} and " + " and ".join(parts) + f", use {dest}."


def facts(weights):
    return choice(weights), KEYS[ranked(weights)[1]], gap(weights) < GAP


def candidates(weights, title, lead, lexicon):
    src, runner, close = facts(weights)
    for narrow in ([False, True] if close else [False]):
        yield Condition(src, runner, "", "runner", "", narrow)
        for field, terms in (("title", words(title)), ("lead", words(lead))):
            counts = Counter(lexicon.get(w) for w in terms)
            for dst in KEYS:
                if src == dst:
                    continue
                for w in terms:
                    yield Condition(src, dst, field, "word", w, narrow)
                if counts[dst]:
                    yield Condition(src, dst, field, "one", "", narrow)
                    if counts[dst] >= 2:
                        yield Condition(src, dst, field, "two", "", narrow)
                    if runner == dst:
                        yield Condition(src, dst, field, "runner_one", "", narrow)


def matching(rules, weights, title, body, lexicon):
    """Test only the original answer. Body is a lazy, zero-argument accessor."""
    src, runner, close = facts(weights)
    tokens, hits = {}, []
    for rid, rule in rules.items():
        if (rule.source != src or rule.close and not close
                or rule.kind.startswith("runner") and runner != rule.target):
            continue
        field = rule.field
        if field:
            if field not in tokens:
                tokens[field] = words(title if field == "title" else first(body()))
            terms = tokens[field]
            if rule.kind == "word":
                if rule.term not in terms:
                    continue
            elif sum(lexicon.get(w) == rule.target for w in terms) < (2 if rule.kind == "two" else 1):
                continue
        hits.append(rid)
    return hits, "lead" in tokens


def resolve(original, rules, hits):
    targets = {rules[key].target for key in hits}
    return next(iter(targets)) if len(targets) == 1 else original


def count(rule, ids, tags):
    return dict(n=len(ids), fixes=sum(tags[i] == rule.target for i in ids),
                losses=sum(tags[i] == rule.source for i in ids))


def propose(discovery, predictions, body, lexicon):
    """Discover on one period. Never consult validation when ordering drafts."""
    tags = {i: y for i, _, _, y in discovery}
    signals, confusions = defaultdict(set), Counter()
    for i, _, title, y in discovery:
        weights = predictions[i][2]
        src = choice(weights)
        if src != y:
            confusions[src, y] += 1
        for rule in candidates(weights, title, first(body(i)), lexicon):
            signals[rule].add(i)
    pool = []
    for rule, ids in signals.items():
        if len(ids) < 2:
            continue
        fixes = {i for i in ids if tags[i] == rule.target}
        losses = sum(tags[i] == rule.source for i in ids)
        if len(fixes) >= 2 and len(fixes) > losses and 2*len(fixes) >= len(ids):
            pool.append((losses-len(fixes), -len(fixes), len(ids), rule, fixes))
    chosen, covered = {}, set()
    for _, _, _, rule, fixes in sorted(pool):
        if fixes - covered:
            chosen[f"R{len(chosen)+1:02d}"] = rule
            covered.update(fixes)
        if len(chosen) == LIMIT:
            break
    stats = dict(confusions={f"{a}>{b}": n for (a, b), n in sorted(confusions.items())},
                 conditions=len(signals), qualifying=len(pool), distinct_fixes=len(covered))
    return chosen, stats


def screening(stats):
    return stats["fixes"] >= 2 and stats["losses"] == 0 and 2*stats["fixes"] > stats["n"]


def history(proposals, groups, predictions, body, lexicon):
    """Save complete supporting IDs for each period, including all counterexamples."""
    drafts = {rid: dict(id=rid, condition=asdict(rule), proposal=rule.describe(), evidence={})
              for rid, rule in proposals.items()}
    for name in ("discovery", "validation"):
        tags = {i: y for i, _, _, y in groups[name]}
        matched = defaultdict(list)
        for i, _, title, _ in groups[name]:
            hits, _ = matching(proposals, predictions[name][i][2], title, lambda: body(i), lexicon)
            for rid in hits:
                matched[rid].append(i)
        for rid, rule in proposals.items():
            draft = drafts[rid]
            draft[name] = count(rule, matched[rid], tags)
            draft["evidence"][name] = matched[rid]
            if name == "validation":
                draft["screen"] = screening(draft[name])
    return list(drafts.values())
