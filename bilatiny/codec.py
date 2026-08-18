"""Deterministic, audit-safe CVNSS4.0 codec used by BILATiny."""
from __future__ import annotations
from dataclasses import dataclass
import unicodedata
from typing import Dict, Iterable, List, Mapping, Sequence, Tuple
from .data._packed import load_rules

_DATA = load_rules()
VERSION = _DATA["version"]
SOURCE_VERSION = _DATA["source_version"]
RULESET = _DATA["ruleset"]
BASE_ROWS = tuple(tuple(x) for x in _DATA["base_rows"])
PATCH_54 = tuple(tuple(x) for x in _DATA["patch_54"])
PATCH_56 = tuple(tuple(x) for x in _DATA["patch_56"])
INITIAL_PAIRS = tuple(tuple(x) for x in _DATA["initial_pairs"])
CANONICAL_PREFERRED: Mapping[str, str] = _DATA["canonical_preferred"]
CRITICAL_COLLISIONS: Mapping[str, Sequence[str]] = _DATA["critical_collisions"]
DATA_CORRECTIONS = tuple(_DATA["data_corrections"])
LEGACY_FORWARD_ALIASES = tuple(tuple(x) for x in _DATA["legacy_forward_aliases"])
SPECIAL_CHARS = tuple(_DATA["special_chars"])
BASE_VOWEL_GROUPS = ("aàảãáạ", "ăằẳẵắặ", "âầẩẫấậ", "eèẻẽéẹ", "êềểễếệ", "iìỉĩíị", "oòỏõóọ", "ôồổỗốộ", "ơờởỡớợ", "uùủũúụ", "ưừửữứự", "yỳỷỹýỵ")
I_TO_Y = dict(zip("iìỉĩíị", "yỳỷỹýỵ"))

@dataclass(frozen=True)
class Candidate:
    cqn: str
    source: str

@dataclass(frozen=True)
class WordInspection:
    input: str
    source: str
    initial: str
    code_vowel: str
    ambiguous: bool
    critical: bool
    candidates: Tuple[str, ...]
    selected: str
    preferred_vowel: str | None
    sources: Tuple[str, ...]

class CVNSSCodec:
    """Reference codec. Neural code handles context, not formal rule execution."""
    def __init__(self) -> None:
        self.cqn_to_cvn: Dict[str, Tuple[str, str]] = {}
        self.cqn_to_cvss: Dict[str, Tuple[str, str]] = {}
        self.cvn_candidates: Dict[str, List[Candidate]] = {}
        self.cvss_candidates: Dict[str, List[Candidate]] = {}
        self.cvn_to_cvss: Dict[str, str] = {}
        self.cvss_to_cvn: Dict[str, str] = {}
        self._build_indexes()
        self.cvn_initials = tuple(sorted(INITIAL_PAIRS, key=lambda x: len(x[0]), reverse=True))
        self.cvn_code_initials = tuple(sorted({cvn for _, cvn in INITIAL_PAIRS}, key=len, reverse=True))
        self.cqn_to_cvn_initial = dict(INITIAL_PAIRS)

    @staticmethod
    def _norm(text: str) -> str:
        return unicodedata.normalize("NFC", text)

    def _add_forward(self, table, cqn, code, source):
        previous = table.get(cqn)
        if previous is None:
            table[cqn] = (code, source)
        elif previous[0] != code:
            raise ValueError(f"CVNSS data conflict for {cqn}: {previous} vs {(code, source)}")

    @staticmethod
    def _add_candidate(index, code, cqn, source):
        items = index.setdefault(code, [])
        if not any(x.cqn == cqn for x in items):
            items.append(Candidate(cqn=cqn, source=source))

    def _build_indexes(self):
        for cqn, cvn, cvss in BASE_ROWS:
            self._add_forward(self.cqn_to_cvn, cqn, cvn, "base")
            self._add_forward(self.cqn_to_cvss, cqn, cvss, "base")
            self._add_candidate(self.cvn_candidates, cvn, cqn, "base")
            self._add_candidate(self.cvss_candidates, cvss, cqn, "base")
            self.cvn_to_cvss.setdefault(cvn, cvss)
            self.cvss_to_cvn.setdefault(cvss, cvn)
        for legacy_cqn, code in LEGACY_FORWARD_ALIASES:
            self._add_forward(self.cqn_to_cvn, legacy_cqn, code, "legacy-alias")
            self._add_forward(self.cqn_to_cvss, legacy_cqn, code, "legacy-alias")
        for rows, source in ((PATCH_54, "patch54"), (PATCH_56, "patch56")):
            for cqn, code in rows:
                self._add_forward(self.cqn_to_cvn, cqn, code, source)
                self._add_forward(self.cqn_to_cvss, cqn, code, source)
                self._add_candidate(self.cvn_candidates, code, cqn, source)
                self._add_candidate(self.cvss_candidates, code, cqn, source)
                self.cvn_to_cvss.setdefault(code, code)
                self.cvss_to_cvn.setdefault(code, code)

    @staticmethod
    def _is_all_upper(word):
        letters = [c for c in word if c.isalpha()]
        return bool(letters) and word == word.upper()

    @classmethod
    def _apply_case(cls, source, value):
        if not value: return value
        if cls._is_all_upper(source): return value.upper()
        first = source[0] if source else ""
        if first and first.isalpha() and first == first.upper() and first != first.lower():
            return value[0].upper() + value[1:]
        return value

    @staticmethod
    def _tokenize(text) -> Iterable[Tuple[str, bool]]:
        text = CVNSSCodec._norm(str(text))
        if not text: return []
        out, buf, mode = [], [text[0]], text[0].isalpha()
        for ch in text[1:]:
            m = ch.isalpha()
            if m == mode: buf.append(ch)
            else:
                out.append(("".join(buf), mode)); buf, mode = [ch], m
        out.append(("".join(buf), mode))
        return out

    @staticmethod
    def _get_base_vowel(ch):
        if not ch: return ""
        lower = ch.lower()
        for group in BASE_VOWEL_GROUPS:
            if lower in group: return group[0]
        return lower

    def _split_cqn_word(self, word):
        lower = self._norm(word).lower()
        for initial, _ in self.cvn_initials:
            if lower.startswith(initial): return initial, lower[len(initial):]
        return "", lower

    def _normalize_cqn_parts(self, initial, vowel):
        onset, v = initial, vowel
        if onset == "gi" and v != "a" and ("i" + v) in self.cqn_to_cvn: v = "i" + v
        if onset == "qu" and v and self._get_base_vowel(v[0]) == "y": v = "u" + v
        if onset == "g" and v and self._get_base_vowel(v[0]) == "i": onset = "gi"
        if onset == "g" and v and self._get_base_vowel(v[0]) in "eê": onset = "gh"
        if onset == "c" and v and self._get_base_vowel(v[0]) in "iêe": onset = "k"
        if onset == "ng" and v and self._get_base_vowel(v[0]) in "iêe": onset = "ngh"
        return onset, v

    def _restore_cqn_initial(self, cvn_initial, cqn_vowel):
        base = self._get_base_vowel(cqn_vowel[0] if cqn_vowel else "")
        if cvn_initial == "q": return "qu"
        if cvn_initial == "j": return "gi"
        if cvn_initial == "z": return "d"
        if cvn_initial == "d": return "đ"
        if cvn_initial == "f": return "ph"
        if cvn_initial == "k": return "kh"
        if cvn_initial == "w": return "ngh" if base in "iêe" else "ng"
        if cvn_initial == "g": return "gh" if base in "iêe" else "g"
        if cvn_initial == "c": return "k" if base in "iêe" else "c"
        return cvn_initial

    def _clean_cqn_after_join(self, initial, vowel):
        onset, v = initial, vowel
        if not onset and v and v[0] in I_TO_Y and not v.startswith("ia"):
            v = I_TO_Y[v[0]] + v[1:]
        if onset == "gi" and v and self._get_base_vowel(v[0]) == "i":
            endings = ("m", "n", "p", "t", "c", "ch", "ng", "nh")
            if v[0] in "iìỉĩíị" and (len(v) == 1 or any(v[1:] == e for e in endings)):
                return "g" + v
            v = v[1:] or v
        if onset == "qu" and v and self._get_base_vowel(v[0]) == "u" and len(v) > 1:
            v = v[1:]
        return onset + v

    def _cqn_to_all(self, word):
        initial, vowel = self._split_cqn_word(word)
        initial, vowel = self._normalize_cqn_parts(initial, vowel)
        cvn_initial = self.cqn_to_cvn_initial.get(initial, initial)
        cvn_vowel = self.cqn_to_cvn.get(vowel, (vowel, "fallback"))[0]
        cvss_vowel = self.cqn_to_cvss.get(vowel, (cvn_vowel, "fallback"))[0]
        return {"cqn": self._apply_case(word, self._norm(word)), "cvn": self._apply_case(word, cvn_initial + cvn_vowel), "cvss": self._apply_case(word, cvn_initial + cvss_vowel)}

    def _split_code_word(self, word, index):
        lower = self._norm(word).lower()
        if lower in index: return "", lower
        for initial in self.cvn_code_initials:
            if lower.startswith(initial):
                rest = lower[len(initial):]
                if rest and rest in index: return initial, rest
        for initial in self.cvn_code_initials:
            if lower.startswith(initial): return initial, lower[len(initial):]
        return "", lower

    @staticmethod
    def _choose_cqn_vowel(code_vowel, candidates):
        if not candidates: return code_vowel
        if len(candidates) == 1: return candidates[0].cqn
        preferred = CANONICAL_PREFERRED.get(code_vowel)
        if preferred and any(x.cqn == preferred for x in candidates): return preferred
        return candidates[0].cqn

    def _build_cqn_word(self, initial, cqn_vowel):
        return self._clean_cqn_after_join(self._restore_cqn_initial(initial, cqn_vowel), cqn_vowel)

    def _code_to_all(self, word, source):
        is_cvss = source == "cvss"
        candidates_index = self.cvss_candidates if is_cvss else self.cvn_candidates
        to_other = self.cvss_to_cvn if is_cvss else self.cvn_to_cvss
        initial, code_vowel = self._split_code_word(word, candidates_index)
        candidates = candidates_index.get(code_vowel, ())
        cqn_vowel = self._choose_cqn_vowel(code_vowel, candidates)
        other_vowel = to_other.get(code_vowel, code_vowel)
        cqn = self._build_cqn_word(initial, cqn_vowel)
        original, other = initial + code_vowel, initial + other_vowel
        if is_cvss:
            return {"cqn": self._apply_case(word, cqn), "cvn": self._apply_case(word, other), "cvss": self._apply_case(word, original)}
        return {"cqn": self._apply_case(word, cqn), "cvn": self._apply_case(word, original), "cvss": self._apply_case(word, other)}

    def convert(self, text, mode="cqn"):
        if mode not in {"cqn", "cvn", "cvss"}: raise ValueError('mode must be one of: "cqn", "cvn", "cvss"')
        result = {"cqn": [], "cvn": [], "cvss": []}
        for token, is_word in self._tokenize(text):
            if not is_word:
                for k in result: result[k].append(token)
                continue
            converted = self._cqn_to_all(token) if mode == "cqn" else self._code_to_all(token, mode)
            for k in result: result[k].append(converted[k])
        return {k: "".join(v) for k, v in result.items()}

    def from_cqn(self, text): return self.convert(text, "cqn")
    def from_cvn(self, text): return self.convert(text, "cvn")
    def from_cvss(self, text): return self.convert(text, "cvss")

    def candidates_for_word(self, word, source="cvss"):
        if source not in {"cvn", "cvss"}: raise ValueError('source must be "cvn" or "cvss"')
        index = self.cvss_candidates if source == "cvss" else self.cvn_candidates
        initial, code_vowel = self._split_code_word(word, index)
        words = []
        for entry in index.get(code_vowel, ()):
            value = self._apply_case(word, self._build_cqn_word(initial, entry.cqn))
            if value not in words: words.append(value)
        if not words: words.append(self._apply_case(word, self._build_cqn_word(initial, code_vowel)))
        return tuple(words)

    def inspect_word(self, word, source="cvss"):
        if source not in {"cvn", "cvss"}: raise ValueError('source must be "cvn" or "cvss"')
        index = self.cvss_candidates if source == "cvss" else self.cvn_candidates
        initial, code_vowel = self._split_code_word(word, index)
        entries = index.get(code_vowel, ())
        candidates = self.candidates_for_word(word, source)
        return WordInspection(word, source, initial, code_vowel, len(candidates) > 1, code_vowel in CRITICAL_COLLISIONS, candidates, self._code_to_all(word, source)["cqn"], CANONICAL_PREFERRED.get(code_vowel), tuple(x.source for x in entries))

    def audit(self):
        ambiguity_groups = sum(1 for x in self.cvss_candidates.values() if len(x) > 1)
        max_candidate_count = max((len(x) for x in self.cvss_candidates.values()), default=0)
        return {"version": VERSION, "sourceVersion": SOURCE_VERSION, "baseRows": len(BASE_ROWS), "patch54Entries": len(PATCH_54), "patch56Entries": len(PATCH_56), "totalPatchEntries": len(PATCH_54)+len(PATCH_56), "ambiguityGroups": ambiguity_groups, "explicitCanonicalPolicies": len(CANONICAL_PREFERRED), "criticalCollisionGroups": len(CRITICAL_COLLISIONS), "maxCandidateCount": max_candidate_count, "dataCorrections": len(DATA_CORRECTIONS), "legacyForwardAliases": len(LEGACY_FORWARD_ALIASES), "silentReverseOverwrite": 0}

    def self_test(self):
        tests = [("toiy","tôi"),("iwy","yêu"),("vidf","việt"),("ily","yên"),("idb","yết"),("tizb","tiếng"),("wizy","nghiêng"),("ses","sẽ"),("hed","hề"),("mod","mồ"),("mof","mộ"),("vos","võ")]
        round_trips = ["sẽ","hề","mồ","mộ","võ"]
        failures = []
        for code, expected in tests:
            actual = self.from_cvss(code)["cqn"]
            if actual != expected: failures.append({"type":"decode","code":code,"expected":expected,"actual":actual})
        for cqn in round_trips:
            encoded = self.from_cqn(cqn)["cvss"]; decoded = self.from_cvss(encoded)["cqn"]
            if decoded != cqn: failures.append({"type":"roundtrip","cqn":cqn,"encoded":encoded,"decoded":decoded})
        expected = {"baseRows":758,"totalPatchEntries":336,"ambiguityGroups":56,"explicitCanonicalPolicies":56,"criticalCollisionGroups":5,"silentReverseOverwrite":0}
        audit = self.audit()
        for field, value in expected.items():
            if audit[field] != value: failures.append({"type":"audit","field":field,"expected":value,"actual":audit[field]})
        return {"ok": not failures, "tests": len(tests)+len(round_trips)+len(expected), "failures": failures}

codec = CVNSSCodec()
