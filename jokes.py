"""Static's jokes: when does somebody want one, and which one. Only real lines that are a joke without their show: library/jokes.json, a list of {"ids": [line, or line and punch line]}. Only picked ones go in (the first 16: 2026-12-28)"""
import json, os, re
I = re.I
J = r"(?:jokes?|chistes?|funny (?:one|story|stories|line)|punch ?lines?)"
WANT = re.compile(rf"\b(?:tell|say|give|hit|know|have|got|hear|need|want|play|try|how about|what about|time for|cu[eé]nta(?:me|nos|te)?|d[ií](?:me|nos|ga(?:me|nos)?)|[eé]chate|sabes|tienes|quiero|escuchar|o[ií]r)\b[^.?!]{{0,40}}\b{J}\b"
                  rf"|^(?:(?:and|now|ok|okay|hey|static|please|y|ahora|a|an|one|some|un|uno|another|one more|the next|next|otro|m[aá]s|good|funny|new|old|more),? )*{J},?(?: please| now| static| por favor)*[.!?]*$"
                  r"|^(?:(?:please|can you|could you|will you|would you|i want you to|try to|static|hey|hi|ok|okay|now|come on|just|and),? )*make (?:me|us) laugh\b|\b(?:say|tell (?:me|us)) something (?:really |very )?funny\b|\bhazme re[ií]r\b|\bdi(?:me)? algo (?:gracioso|chistoso)\b", I)
NOT = re.compile(rf"\b(?:i|we|they|he|she|people|yo|my \w+|(?:let|may|can|could|shall) (?:me|i|us))\b(?:'ll|'m|'ve|'d)? (?:\w+ ){{0,2}}(?:tell|tells|told|telling|know|knew|heard|made|make|makes|have|had|got|love|like|hate|s[eé]|tengo|cont[eé])\b[^.?!]{{0,40}}{J}"
                 rf"|\b(?:don'?t|do not|stop|no more|never|not|isn'?t|wasn'?t|no)\b[^.?!]{{0,30}}{J}|\b(?:that|this|it|your|the|last|ese|este|tu)\b (?:\w+ )?{J}\b|{J} (?:was|is|are|were|about you)\b|\b(?:do|did|don'?t) you (?:like|love|hate|get|understand)\b", I)
SURE = re.compile(rf"\byour (?:very )?(?:best|favou?rite|funniest|worst|oldest) {J}\b|^(?:please |hey |static,? )*(?:can|could|may) (?:i|we) (?:please )?(?:have|hear|get) (?:a|one|another|some|your)\b[^.?!]{{0,20}}{J}\b", I)
AGAIN = re.compile(r"^(?:oh,? |haha,? |ha,? |ok(?:ay)?,? |good,? |very good,? |yes,? |now )*(?:(?:tell |give )?(?:me |us )?(?:another|one more)|otro|uno m[aá]s|(?:the )?next|again|more|m[aá]s)(?: one| time| uno| otro)?,?(?: please| static| por favor)*[.!?]*$", I)
TOLD = "(a joke)"           # stands behind a joke in the talk: then "another one" means another joke


class Jokes:
    def __init__(self, lib): self.f, self.at, self.L = os.path.join(lib, "jokes.json"), 0, []
    def all(self, clips):   # a line that was thrown out with the x takes its joke along
        try:
            if os.path.getmtime(self.f) != self.at: self.at = os.path.getmtime(self.f); self.L = json.load(open(self.f, encoding="utf-8"))
        except (OSError, ValueError): pass
        return [j["ids"] for j in self.L if j["ids"] and all(i in clips for i in j["ids"])]
    def lines(self): self.all({}); return {j["ids"][-1] for j in self.L if j["ids"]}      # the punch lines: brain.py keeps them out of normal talk. A first half ("Did you see that?") is a normal line too
    def wants(self, text, last=""):
        text = text.strip().replace("’", "'")
        return bool(TOLD in last and AGAIN.search(text) or SURE.search(text) or WANT.search(text) and not NOT.search(text))
    def pick(self, clips, ago):
        """ago(id): how long ago he said this line. The joke he told longest ago -> its lines, or None"""
        return max(self.all(clips), key=lambda ids: min(ago(i) for i in ids), default=None)
