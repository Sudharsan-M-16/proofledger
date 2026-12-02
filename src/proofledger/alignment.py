"""Locate literal and conservative near matches in versioned filing evidence."""

import re
import unicodedata
from collections import defaultdict
from difflib import SequenceMatcher


SURFACE = re.compile(r"[+-]?\d+(?:,\d{3})*(?:\.\d+)?%?|[^\W\d_]+|[$€£]", re.UNICODE)
BLOCK = re.compile(r"/(?:p(\d+)|(t\d+)/r(\d+))$")


def normalize_unicode(text):
    return unicodedata.normalize("NFKC", text).casefold().replace("−", "-")


def tokens(text):
    normalized = normalize_unicode(text)
    normalized = re.sub(r"\(\s*([$€£]?)\s*(\d[\d,.]*%?)\s*\)", r"\1-\2", normalized)
    normalized = re.sub(r"([+-])\s*([$€£])\s*(?=\d)", r"\2\1", normalized)
    return tuple(
        match.group().replace(",", "") for match in SURFACE.finditer(normalized)
    )


class FilingText:
    def __init__(self, documents):
        self.blocks = []
        self.locations = defaultdict(list)
        self.contiguous = []
        previous = None
        for doc in documents:
            terms = tokens(doc.raw_text or doc.text)
            if not terms:
                continue
            match = BLOCK.search(doc.id)
            kind, position = ("unknown", -1)
            if match:
                kind, position = (
                    ("prose", int(match[1])) if match[1] else (match[2], int(match[3]))
                )
            joins = previous and kind == previous[0] and 0 < position - previous[1] <= 2
            self.contiguous.append(bool(joins))
            previous = kind, position
            number = len(self.blocks)
            self.blocks.append((doc.id, terms))
            for offset in range(len(terms) - 2):
                self.locations[terms[offset : offset + 3]].append((number, offset))
        for block, (_, terms) in enumerate(self.blocks):
            for offset in range(max(0, len(terms) - 2), len(terms)):
                anchor, _, _ = self.window(block, offset, 3)
                if len(anchor) == 3:
                    self.locations[anchor].append((block, offset))

    def window(self, start, offset, length):
        words, ids, kinds = [], [], []
        for i in range(start, min(start + 4, len(self.blocks))):
            if i > start and not self.contiguous[i]:
                break
            key, terms = self.blocks[i]
            words.extend(
                (terms[offset:] if i == start else terms)[: length - len(words)]
            )
            ids.append(key)
            kinds.append("table" if "/t" in key else "prose")
            if len(words) == length:
                break
        return tuple(words), ids, kinds

    def exact(self, needle):
        found = {}
        for start, offset in self.locations.get(needle[:3], ()):
            terms, ids, kinds = self.window(start, offset, len(needle))
            if terms == needle:
                found[tuple(ids)] = ("single_" if len(ids) == 1 else "multi_") + kinds[
                    0
                ]
        return found

    def near(self, needle):
        # Use exact interior anchors to keep near matching bounded.
        proposals = set()
        for i in range(0, len(needle) - 2, 4):
            for block, local in self.locations.get(needle[i : i + 3], ())[:12]:
                proposals.add((block, max(0, local - i)))

        def financial_tokens(terms):
            return [t for t in terms if t in "$€£" or any(c.isdigit() for c in t)]

        wanted_numbers = financial_tokens(needle)
        found = {}
        for block, offset in sorted(proposals):
            terms, ids, kinds = self.window(block, offset, len(needle))
            if financial_tokens(terms) != wanted_numbers:
                continue
            ratio = SequenceMatcher(None, needle, terms, autojunk=False).ratio()
            if ratio >= 0.92:
                key = tuple(ids)
                found[key] = max(found.get(key, 0), round(ratio, 4))
        return found

    def locate(self, text, fuzzy=False):
        needle = tokens(text)
        if len(needle) < 8:
            return []
        exact = self.exact(needle)
        if exact:
            return [
                {"locations": list(ids), "method": method, "similarity": 1.0}
                for ids, method in exact.items()
            ]
        if not fuzzy or len(needle) < 16:
            return []
        near = self.near(needle)
        return [
            {"locations": list(ids), "method": "near_review_only", "similarity": ratio}
            for ids, ratio in sorted(
                near.items(), key=lambda pair: (-pair[1], pair[0])
            )[:10]
        ]
