"""Step 1: cut the text into pieces ("tokens"). The model never sees letters or words, only piece numbers."""
from __future__ import annotations

import json
from pathlib import Path

import regex

DIGITS = regex.compile(r"\p{N}|\P{N}+")  # this model reads every digit as its own piece
WORDS = regex.compile(r"'s|'t|'re|'ve|'m|'ll|'d| ?\p{L}+| ?\p{N}+| ?[^\s\p{L}\p{N}]+|\s+(?!\S)|\s+")


def byte_letters() -> dict[int, str]:
    """One printable letter for each of the 256 bytes, the way GPT-2 did it. A space becomes 'Ġ'."""
    plain = [*range(ord("!"), ord("~") + 1), *range(ord("¡"), ord("¬") + 1), *range(ord("®"), ord("ÿ") + 1)]
    others = [b for b in range(256) if b not in plain]
    return {b: chr(b) for b in plain} | {b: chr(256 + i) for i, b in enumerate(others)}


class Pieces:
    def __init__(self, vocab: dict[str, int], merges: list[str], special: dict[str, int]):
        self.vocab, self.special = vocab, special
        self.rank = {tuple(merge.split(" ")): i for i, merge in enumerate(merges)}
        self.letters = byte_letters()
        self.bytes = {letter: byte for byte, letter in self.letters.items()}
        self.names = {number: name for name, number in (vocab | special).items()}
        self._special = regex.compile("(" + "|".join(regex.escape(s) for s in special) + ")") if special else None

    @classmethod
    def load(cls, path: Path) -> Pieces:
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls(data["model"]["vocab"], data["model"]["merges"],
                   {token["content"]: token["id"] for token in data["added_tokens"]})

    def _merge(self, word: str) -> list[str]:
        """Start from single letters and keep joining the pair that was most common in the training text."""
        parts = list(word)
        while len(parts) > 1:
            pairs = set(zip(parts, parts[1:], strict=False))
            best = min(pairs, key=lambda pair: self.rank.get(pair, float("inf")))
            if best not in self.rank:
                break
            joined, i = [], 0
            while i < len(parts):
                if tuple(parts[i:i + 2]) == best:
                    joined.append(parts[i] + parts[i + 1])
                    i += 2
                else:
                    joined.append(parts[i])
                    i += 1
            parts = joined
        return parts

    def cut(self, text: str) -> list[int]:
        """Text a person typed. Control marks such as <|im_end|> are read as plain text, never as commands."""
        numbers = []
        for stretch in DIGITS.findall(text):
            for word in WORDS.findall(stretch):
                letters = "".join(self.letters[byte] for byte in word.encode("utf-8"))
                numbers += [self.vocab[part] for part in self._merge(letters)]
        return numbers

    def cut_with_marks(self, text: str) -> list[int]:
        """Text written by the app, where <|im_start|> and <|im_end|> are real control marks."""
        numbers = []
        for part in self._special.split(text) if self._special else [text]:
            numbers += [self.special[part]] if part in self.special else self.cut(part)
        return numbers

    def raw(self, number: int) -> bytes:
        name = self.names[number]
        return name.encode() if number in self.special.values() else bytes(self.bytes[letter] for letter in name)

    def text(self, numbers: list[int]) -> str:
        """Back to text. One emoji can be several pieces, so bytes are joined before they are read as letters."""
        return b"".join(self.raw(number) for number in numbers).decode("utf-8", errors="replace")
