"""ViOri v0.3: bounded, offline linguistic unfolding over the existing CVNSS codec.
Reference Python runtime, not a microcontroller memory or accuracy certification.
"""
from __future__ import annotations
from bisect import bisect_left, bisect_right
from collections import Counter
from dataclasses import dataclass
import math
import random
import unicodedata as ud
from .codec import codec, VERSION

_TONES = {"\u0300": 1, "\u0301": 2, "\u0309": 3, "\u0303": 4, "\u0323": 5}
_END = "</s>"
_START = "<s>"

def strip_tone(s):
    return ud.normalize("NFC", "".join(c for c in ud.normalize("NFD", s) if c not in _TONES))

def ascii_key(s):
    return "".join(c for c in ud.normalize("NFD", s.lower().replace("đ", "d")) if not ud.combining(c))

@dataclass(frozen=True)
class DNA:
    initial: str
    rime: str
    vowel_letters: str
    consonant_coda: str
    tone: int
    code: str
    surface: str

    @property
    def root(self):
        return (self.initial, self.rime)

    def features(self):
        return ("I:"+self.initial, "V:"+self.vowel_letters, "C:"+self.consonant_coda,
                "R:"+self.rime, "T:"+str(self.tone), "S:"+self.surface)

def dna(word):
    """Orthographic decomposition; exact surface is the residual.
    Vowel letters are not a full phonemic medial/nucleus analysis.
    """
    w = ud.normalize("NFC", word).lower()
    if not w or not w.isalpha():
        raise ValueError("expected one alphabetic syllable")
    i, r = codec._split_cqn_word(w)
    i, r = codec._normalize_cqn_parts(i, r)
    if r not in codec.cqn_to_cvss or (i and i not in codec.cqn_to_cvn_initial):
        raise ValueError("outside converter rule table: "+w)
    marks = [c for c in ud.normalize("NFD", r) if c in _TONES]
    if len(marks) > 1:
        raise ValueError("multiple tones")
    root = strip_tone(r)
    c = next((x for x in ("ng","nh","ch","m","n","p","t","c") if root.endswith(x)), "")
    return DNA(i, root, root[:-len(c)] if c else root, c,
               _TONES[marks[0]] if marks else 0, codec.from_cqn(w)["cvss"], w)

@dataclass(frozen=True)
class Limits:
    max_tokens: int = 128
    max_candidates: int = 32
    max_vocab: int = 20000
    max_transitions: int = 200000
    max_chars: int = 4096
    def __post_init__(self):
        if any(type(v) is not int or v < 1 for v in vars(self).values()):
            raise ValueError("limits must be positive integers")

class FactorModel:
    """Small learned factorized context scorer, signed int8 inference.
    No claim of a transformer or general-purpose LLM.
    """
    def __init__(self, left, right, dim):
        if type(dim) is not int or not 1 <= dim <= 64:
            raise ValueError("invalid dimension")
        for table in (left, right):
            if not isinstance(table, dict) or any(
                not isinstance(k, str) or not isinstance(v, list) or len(v) != dim
                or any(type(x) is not int or not -127 <= x <= 127 for x in v)
                for k,v in table.items()):
                raise ValueError("invalid int8 embedding")
        self.left, self.right, self.dim = left, right, dim

    def score(self, a, b):
        def vec(table, fs):
            out = [0]*self.dim
            for f in fs:
                for j,x in enumerate(table.get(f, ())):
                    out[j] += x
            return out
        x,y = vec(self.left, a), vec(self.right,b)
        return sum(i*j for i,j in zip(x,y)) / (127*127)

    def to_dict(self):
        return {"left":self.left,"right":self.right,"dim":self.dim}

    @classmethod
    def train(cls, pack, dim=8, steps=1000, seed=0):
        """Deterministic offline negative-sampling SGD; float training, int8 export."""
        if not 1 <= dim <= 64 or not 1 <= steps <= 1000000:
            raise ValueError("invalid training budget")
        rng = random.Random(seed)
        pairs = sorted((a,b) for a,b in pack.transitions if b != _END)
        if not pairs or len(pack.words) < 2:
            raise ValueError("need at least two words and transitions")
        weights = [pack.transitions[p] for p in pairs]
        words = sorted(pack.words)
        L, R = {}, {}
        def get(table,f):
            if f not in table:
                table[f] = [rng.uniform(-.08,.08) for _ in range(dim)]
            return table[f]
        def update(a,b,label):
            af,bf = pack.features(a),pack.features(b)
            av,bv = [get(L,f) for f in af],[get(R,f) for f in bf]
            x = [sum(v[j] for v in av) for j in range(dim)]
            y = [sum(v[j] for v in bv) for j in range(dim)]
            z = max(-30.,min(30.,sum(i*j for i,j in zip(x,y))))
            rate = .025*(label-1/(1+math.exp(-z)))
            for v in av:
                for j in range(dim): v[j] = max(-1.,min(1.,v[j]+rate*y[j]))
            for v in bv:
                for j in range(dim): v[j] = max(-1.,min(1.,v[j]+rate*x[j]))
        # Cumulative counts avoid rebuilding a distribution per step.
        cumulative=[]; total=0
        for n in weights:
            total+=n; cumulative.append(total)
        for _ in range(steps):
            a,b = pairs[bisect_left(cumulative,rng.randrange(1,total+1))]
            update(a,b,1)
            neg=words[rng.randrange(len(words))]
            if neg != b: update(a,neg,0)
        quant=lambda t:{k:[round(x*127) for x in v] for k,v in t.items()}
        return cls(quant(L),quant(R),dim)

class Origami:
    """Shared codec + corpus pack + on-demand lattice + optional factor scorer."""
    def __init__(self, words, transitions, limits=Limits(), model=None):
        if not words or len(words)>limits.max_vocab or len(transitions)>limits.max_transitions:
            raise ValueError("pack outside vocabulary/transition limits")
        if any(type(n) is not int or n<1 for n in words.values()):
            raise ValueError("invalid word count")
        self.words = dict(words)
        self.transitions = dict(transitions)
        self.limits = limits
        self.model = model
        self._dna = {w:dna(w) for w in self.words}
        if any(self._dna[w].surface != w for w in self.words):
            raise ValueError("noncanonical surface in pack")
        self._index = sorted((ascii_key(w),w) for w in self.words)
        self._keys = [k for k,_ in self._index]
        self._out = {}
        for (a,b),n in self.transitions.items():
            if (a not in self.words and a != _START) or (b not in self.words and b != _END) or type(n) is not int or n<1:
                raise ValueError("invalid transition")
            self._out.setdefault(a,{})[b]=n
        self._totals={a:sum(v.values()) for a,v in self._out.items()}

    @classmethod
    def fold(cls, lines, limits=Limits()):
        words, edges = Counter(), Counter()
        for line in lines:
            prev=_START
            for w,is_word in codec._tokenize(line):
                if not is_word:
                    if any(c in w for c in ".!?;\n") and prev != _START:
                        edges[prev,_END]+=1; prev=_START
                else:
                    try: w=dna(w).surface
                    except ValueError:
                        if prev != _START: edges[prev,_END]+=1
                        prev=_START; continue
                    words[w]+=1; edges[prev,w]+=1; prev=w
                if len(words)>limits.max_vocab or len(edges)>limits.max_transitions:
                    raise ValueError("training pack exceeds limits")
            if prev != _START: edges[prev,_END]+=1
            if len(edges)>limits.max_transitions: raise ValueError("training pack exceeds limits")
        return cls(words,edges,limits)

    def features(self,w):
        return self._dna[w].features() if w in self._dna else (w,)

    def stats(self):
        return {"codec":VERSION,"syllables":len(self.words),
                "roots":len({d.root for d in self._dna.values()}),
                "ascii_keys":len(set(self._keys)),"transitions":len(self.transitions),
                "int8_parameters":0 if self.model is None else self.model.dim*(len(self.model.left)+len(self.model.right)),
                "limits":vars(self.limits)}

    def to_dict(self):
        return {"format":"viori-1","codec":VERSION,"words":self.words,
                "transitions":[[a,b,n] for (a,b),n in sorted(self.transitions.items())],
                "model":None if self.model is None else self.model.to_dict()}

    @classmethod
    def from_dict(cls, obj, limits=Limits()):
        if obj.get("format")!="viori-1" or obj.get("codec")!=VERSION:
            raise ValueError("incompatible pack")
        rows=obj["transitions"]
        if len(rows)>limits.max_transitions or len(obj["words"])>limits.max_vocab:
            raise ValueError("pack exceeds limits")
        edges={(a,b):n for a,b,n in rows}
        if len(edges)!=len(rows): raise ValueError("duplicate transitions")
        m=obj.get("model")
        if m is not None and (len(m["left"])+len(m["right"]))>2*(6*limits.max_vocab+2):
            raise ValueError("embedding table exceeds limits")
        return cls(obj["words"],edges,limits,None if m is None else FactorModel(**m))

    def unfold(self, token):
        key=ascii_key(token)
        lo=bisect_left(self._keys,key); hi=bisect_right(self._keys,key)
        if hi-lo>self.limits.max_candidates:
            raise ValueError("candidate budget exceeded; refusing to prune silently")
        return tuple(w for k,w in self._index[lo:hi] if k==key)

    def _score(self,a,b):
        # Smoothed bigram and optional learned factor score. Not calibrated probability.
        n=self.transitions.get((a,b),0)
        score=math.log((n+1)/(self._totals.get(a,0)+len(self.words)+1))
        if self.model and b!=_END:
            score+=self.model.score(self.features(a),self.features(b))
        return score

    def restore(self,text):
        if len(text)>self.limits.max_chars: raise ValueError("character budget exceeded")
        tokens=list(codec._tokenize(text))
        raw=[w for w,is_word in tokens if is_word]
        if len(raw)>self.limits.max_tokens: raise ValueError("token budget exceeded")
        # Preserve punctuation; sentence delimiters reset context.
        out=[]; segment=[]; masks=[]; ambiguity=False
        def solve():
            nonlocal ambiguity
            if not segment: return
            states={_START:(0.,())}
            for choices in masks:
                nxt={}
                for b in choices:
                    ranked=sorted(((s+self._score(a,b),p+(b,)) for a,(s,p) in states.items()),key=lambda x:(-x[0],x[1]))
                    nxt[b]=ranked[0]
                states=nxt
            ranked=sorted(((s+self._score(a,_END),p) for a,(s,p) in states.items()),key=lambda x:(-x[0],x[1]))
            path=ranked[0][1]
            for j,w in zip(segment,path): out[j]=codec._apply_case(out[j],w)
            segment.clear();masks.clear()
        for w,is_word in tokens:
            out.append(w)
            if not is_word:
                if any(c in w for c in ".!?;\n"): solve()
                continue
            if w != w.lower() and w != w.upper() and w != w[0].upper()+w[1:].lower():
                return {"status":"abstain","text":text,"reason":"mixed case"}
            if not w.isascii():
                choices=(w.lower(),) if w.lower() in self.words else ()
            else:
                try: choices=self.unfold(w)
                except ValueError as exc: return {"status":"abstain","text":text,"reason":str(exc)}
            if not choices: return {"status":"abstain","text":text,"reason":"out of vocabulary: "+w}
            ambiguity=ambiguity or len(choices)>1
            segment.append(len(out)-1); masks.append(choices)
        solve()
        result="".join(out)
        return {"status":"suggestion","text":result,"cvss":codec.from_cqn(result)["cvss"],
                "ambiguous_input":ambiguity}

    def generate(self,prompt="",max_new=16):
        """Greedy observed-bigram generation, optionally neural re-ranked.
        Always a suggestion; no actuator access and no arbitrary semantic guarantee.
        """
        if not 0<=max_new<=self.limits.max_tokens or len(prompt)>self.limits.max_chars:
            raise ValueError("generation budget exceeded")
        tokens=[w.lower() for w,is_word in codec._tokenize(prompt) if is_word]
        if len(tokens)>self.limits.max_tokens: raise ValueError("prompt budget exceeded")
        if any(w not in self.words for w in tokens):
            return {"status":"abstain","text":prompt,"reason":"out of vocabulary"}
        prev=tokens[-1] if tokens else _START
        new=[]
        for _ in range(max_new):
            choices=self._out.get(prev,{})
            if not choices: break
            b=min(choices,key=lambda w:(-self._score(prev,w),w))
            if b==_END: break
            new.append(b);prev=b
        text=" ".join(x for x in (prompt," ".join(new)) if x)
        return {"status":"suggestion","text":text,"cvss":codec.from_cqn(text)["cvss"],"generated":len(new)}
