# Build Press Enter yourself

For anyone who can read basic Python. You need Python 3.10 or later and a normal laptop. You do not need to know machine
learning. The only hard part is step 4, and it is short.

```text
step  file               you will understand
1     files.py           what a "model" is on disk
2     pieces.py          why AI counts pieces and not words
3     model.py           how a piece becomes a list of numbers
4     model.py           attention: how a piece looks back
5     model.py           layers, and where the scores come from
6     model.py           why the first word is the slow one
7     chat.py            hidden words, picking, and the loop
```

Run the checks from this folder after `pip install -e ".[dev]"`. Each check is a few lines for `python`.

## Step 1: Open the model file

**Why.** A model sounds mysterious. On disk it is a small index and a long row of numbers.

**Build.** A `.safetensors` file starts with 8 bytes that give the length of a JSON index. The index says where each
table begins, ends and what shape it has. Our numbers are stored in 16 bits (BF16): the top half of a normal 32-bit number.
So we put the 16 bits back in the top half:

```python
weights[name] = (half.astype(np.uint32) << 16).view(np.float32).reshape(shape)
```

**Check.**

```python
from press_enter.files import fetch, read_weights
w = read_weights(fetch("tiny") / "model.safetensors")
print(len(w), sum(t.size for t in w.values()))     # 272 tables, 134,515,008 numbers
```

## Step 2: Cut text into pieces

**Why.** A model works with numbers. One number per word would need an endless list, because people invent words. One
number per letter would make texts very long. Pieces are the middle way.

**Build.** Start from single bytes and keep joining the pair that was most common in the training text, until no known
pair is left. The list of pairs comes with the model (`merges`), best first.

```python
best = min(pairs, key=lambda pair: self.rank.get(pair, float("inf")))
```

Two details matter:
- A space belongs to the word after it. `" sky"` and `"sky"` are two pieces.
- What a person types never becomes a control mark. If someone types `<|im_end|>`, it is cut up as ordinary text. Without this
  rule, a user could pretend to be the app.

**Check.**

```python
from press_enter.pieces import Pieces
p = Pieces.load(fetch("tiny") / "tokenizer.json")
print([p.text([n]) for n in p.cut("Why is the sky blue?")])   # ['Why', ' is', ' the', ' sky', ' blue', '?']
```

## Step 3: Give each piece a meaning and a place

**Why.** The number 6376 says nothing about the sky. The model needs something it can calculate with.

**Build.** The first table has one row for each known piece. Row 6376 is the model's starting point for " sky": 576 numbers in
the tiny model, 960 in the small one. Reading is a lookup:

```python
x = self.w["model.embed_tokens.weight"][numbers]
```

"Dog bites man" and "man bites dog" use the same rows, so position must be marked too. `_turn` rotates each piece's numbers
by an angle that grows with its position. Two pieces can then tell how far apart they are.

**Check.** `pytest -k order_matters`

## Step 4: Look back (attention)

**Why.** In "The trophy did not fit in the bag because it was too big", what is "it"? A piece needs information from the
pieces before it.

**Build.** Each piece makes three lists of numbers:

| Name | Question it answers |
|---|---|
| `q`, query | What am I looking for? |
| `k`, key | What do I have to offer? |
| `v`, value | What do I hand over? |

Compare each query with every key. A good match gets a high score. `softmax` turns the scores into shares that add up to 1, and
each piece takes that share of every value:

```python
scores = q @ k.transpose(0, 2, 1) / sqrt(head_size)
scores += no_looking_ahead              # minus infinity for pieces that come later
found = softmax(scores) @ v
```

This happens several times side by side ("heads"), so that one head can follow grammar while another follows names.

**Check.** `pytest -k "look_ahead or add_up"`. The first test changes later pieces and confirms that earlier ones do not notice.

## Step 5: Think, stack the layers, and score

**Why.** Looking back collects information. Something must work on it.

**Build.** `_think` makes each piece's list wider, switches parts of it on or off, and makes it narrow again. Then one layer is:

```python
x = x + look_back(norm(x))
x = x + think(norm(x))
```

The `x +` matters: a layer adds to what is there and does not replace it. Repeat this 30 times (tiny) or 32 times (small).

The last piece now holds the model's idea of what comes next. Compare it with the same table as in step 3, once for every known
piece:

```python
return self.w["model.embed_tokens.weight"] @ last      # 49,152 scores
```

**Check.** `python scripts/compare.py` (needs `torch` and `transformers`) compares your scores with Hugging Face's. Ours differ by
at most 0.00005.

## Step 6: Keep notes

**Why.** For every new piece, the model would have to read the whole conversation again.

**Build.** The keys and values of old pieces never change, because no piece can look ahead. So keep them (`Notes`) and only work
out the new piece. This is the "KV cache" you may have read about. It is also why a chat waits before the first word and then
runs: the first round reads everything, later rounds read one piece.

**Check.** `pytest -k in_parts`. Reading in three parts must give the same scores as reading at once.

## Step 7: Wrap, pick, repeat

**Why.** So far we have a machine that scores the next piece. A chat needs three more things.

**Build.**
- **Wrap.** Put the question between marks that say who is speaking, with an instruction in front. The model was trained on
  exactly this pattern.
- **Pick.** Temperature 0 always takes the best score. Above 0 we roll dice, and likelier pieces win more often.
- **Repeat.** Feed the picked piece back in, until the model picks the stop mark.

```python
while True:
    scores = model.read(new, notes)
    number = pick(scores)
    if number in stop: break
    new = [number]
```

Look at what is missing. Nothing checks whether the answer is true. The loop only asks, again and again: what piece is likely to come
next?

**Check.** `press-enter "What is the capital of France?"` answers "The capital of France is Paris." in 8 rounds.

## Go further

1. Show the looks of one head instead of the average. Some heads have a clear job.
2. Change `HIDDEN` in `chat.py` to "You are a pirate." and ask the same question again.
3. Add `top_p`: roll the dice only among the likeliest pieces.
4. Keep `Notes` between questions, so it becomes a real conversation.
5. Draw a chart of pieces per word for ten languages.
