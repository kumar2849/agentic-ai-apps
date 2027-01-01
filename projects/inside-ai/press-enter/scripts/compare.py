"""Is our plain version right? Compare it with Hugging Face's own code, on the same model.

    pip install torch transformers tokenizers
    python scripts/compare.py --model tiny
"""
from __future__ import annotations

import argparse
import random

import torch
from tokenizers import Tokenizer
from transformers import AutoModelForCausalLM

from press_enter.chat import answer, wrap
from press_enter.files import MODELS, fetch
from press_enter.model import Model, Notes
from press_enter.pieces import Pieces

QUESTIONS = ["What is the capital of France?", "Why is the sky blue?", "Write one line about 3 cats.",
             "How do I boil an egg?", "नमस्ते, आप कैसे हैं?"]
LETTERS = "aB z9½² \n\t'’éñ日本नम👩🍳!?.,-_$<|>"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=list(MODELS), default="tiny")
    folder = fetch(parser.parse_args().model)
    pieces, ours = Pieces.load(folder / "tokenizer.json"), Model.load(folder)
    reference = Tokenizer.from_file(str(folder / "tokenizer.json"))
    theirs = AutoModelForCausalLM.from_pretrained(folder, dtype=torch.float32)

    dice, wrong = random.Random(1), 0
    for _ in range(20_000):
        text = "".join(dice.choice(LETTERS) for _ in range(dice.randint(1, 25)))
        wrong += pieces.cut(text) != reference.encode(text).ids or pieces.text(pieces.cut(text)) != text
    print(f"text cutting: {wrong} of 20,000 random strings differ")

    for question in QUESTIONS:
        prompt = wrap(pieces, question)
        ids = torch.tensor([prompt.numbers])
        scores, _ = ours.read(prompt.numbers, Notes())
        with torch.no_grad():
            gap = abs(scores - theirs(ids).logits[0, -1].numpy()).max()
            expected = theirs.generate(ids, attention_mask=torch.ones_like(ids), max_new_tokens=60, do_sample=False)
        got = [choice.number for choice in answer(ours, pieces, prompt, limit=60)]
        same = got == expected[0, ids.shape[1]:].tolist()
        print(f"{'same answer' if same else 'DIFFERENT'}, largest score gap {gap:.6f}: {question}")


if __name__ == "__main__":
    main()
