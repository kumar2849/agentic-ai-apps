"""Step 0: fetch the model once. Two files: the word pieces and the learned numbers."""
from __future__ import annotations

import hashlib
import json
import os
import sys
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass(frozen=True)
class Source:
    repo: str
    revision: str  # pinned, so everybody runs exactly the same numbers
    weights_sha256: str
    megabytes: int


TOKENIZER_SHA256 = "9ca9acddb6525a194ec8ac7a87f24fbba7232a9a15ffa1af0c1224fcd888e47c"
MODELS = {
    "small": Source("HuggingFaceTB/SmolLM2-360M-Instruct", "a10cc1512eabd3dde888204e902eca88bddb4951",
                    "e6bffe7435d7ddc10fd3b9a9efd429dafbacb1cb17015fb5562664e7532bf86e", 724),
    "tiny": Source("HuggingFaceTB/SmolLM2-135M-Instruct", "12fd25f77366fa6b3b4b768ec3050bf629380bac",
                   "5af571cbf074e6d21a03528d2330792e532ca608f24ac70a143f6b369968ab8c", 269),
}


def cache_dir() -> Path:
    return Path(os.environ.get("PRESS_ENTER_CACHE", Path.home() / ".cache" / "press-enter"))


def fetch(name: str) -> Path:
    """The folder with the model's files. Downloads what is missing and checks it before it is used."""
    source, folder = MODELS[name], cache_dir() / name
    folder.mkdir(parents=True, exist_ok=True)
    for filename, sha256 in (("config.json", None), ("tokenizer.json", TOKENIZER_SHA256),
                             ("model.safetensors", source.weights_sha256)):
        target = folder / filename
        if target.exists():
            continue
        if filename == "model.safetensors":
            print(f"Downloading {source.repo} ({source.megabytes} MB, once)...", file=sys.stderr)
        part, digest = target.with_suffix(".part"), hashlib.sha256()
        url = f"https://huggingface.co/{source.repo}/resolve/{source.revision}/{filename}"
        with urllib.request.urlopen(url, timeout=60) as reply, part.open("wb") as out:
            while chunk := reply.read(1 << 20):
                out.write(chunk)
                digest.update(chunk)
        if sha256 and digest.hexdigest() != sha256:
            part.unlink()
            raise RuntimeError(f"{filename} is not the file we expected. Try again.")
        part.replace(target)
    return folder


def read_weights(path: Path) -> dict[str, np.ndarray]:
    """A .safetensors file is a small JSON index followed by raw numbers, so a few lines can read it."""
    with path.open("rb") as file:
        index = json.loads(file.read(int.from_bytes(file.read(8), "little")))
        start = file.tell()
    weights = {}
    for name, entry in index.items():
        if name == "__metadata__":
            continue
        if entry["dtype"] != "BF16":
            raise ValueError(f"{name}: expected BF16, found {entry['dtype']}")
        begin, end = entry["data_offsets"]
        half = np.fromfile(path, dtype="<u2", count=(end - begin) // 2, offset=start + begin)
        # BF16 is the top half of a normal 32-bit number: put it back in the top half.
        weights[name] = (half.astype(np.uint32) << 16).view(np.float32).reshape(entry["shape"])
    return weights
