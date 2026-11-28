"""Entailment: does a cited passage actually say what a sentence says?

The word-overlap grounding check counts shared words, so it passes a sentence
that reuses the article's words to say something else ("Rolling back restores
your data as well as the container image") and blocks a correct paraphrase
that uses different words. This asks a natural language inference model, a
cross-encoder that runs locally (ENTAILMENT_MODEL), whether the passage
entails the sentence.

Design decisions, measured in evaluation/adversarial.py:

- The premise is not the whole passage. Scored against a whole section, the
  model called 80% of real, correct sentences unsupported, because most answer
  sentences are instructions copied from a numbered list, and against a long
  premise an instruction reads as "neutral". Each passage is split into its
  sentences and steps, adjacent pairs are added for sentences that merge two
  steps, and the whole passage is kept. A sentence's score is its best
  entailment probability against any of these.
- The default is DeBERTa-v3-large trained on MNLI, FEVER, ANLI, LingNLI and
  WANLI. Against cross-encoder/nli-deberta-v3-base it blocked half as many
  real answers (5 of 40 development drafts against 14) and no correct
  paraphrases (against 2 of 12), at about 2 seconds per answer on a CPU
  instead of 0.4.
- The model runs on the CPU, needs no API key and gives the same score every
  time. If it cannot be loaded the check raises, and the pipeline treats a
  guardrail that cannot run as a failure, so nothing is sent unchecked.
"""

import re
from functools import lru_cache
from typing import Sequence

from src import config
from src.retrieve import Passage


def _units(text: str) -> list[str]:
    """A passage's sentences and list items, without the list markers."""
    units = []
    for line in (text or "").split("\n"):
        line = re.sub(r"^\s*(\d+\.|[-*])\s*", "", line).strip()
        if line:
            units += [part.strip() for part in re.split(r"(?<=[.;])\s+(?=[A-Z])", line) if part.strip()]
    return units


def premises(passages: Sequence[Passage]) -> list[str]:
    """Everything a sentence may be checked against: units, adjacent pairs, whole passages."""
    out: list[str] = []
    for passage in passages:
        units = _units(passage.text)
        out += units
        out += [f"{units[i]} {units[i + 1]}" for i in range(len(units) - 1)]
    whole = " ".join(p.text for p in passages).strip()
    if whole:
        out.append(whole)
    return list(dict.fromkeys(out))  # drop repeats, keep order


@lru_cache(maxsize=1)
def _model():
    from sentence_transformers import CrossEncoder

    model = CrossEncoder(config.ENTAILMENT_MODEL)
    labels = {str(name).lower(): int(index) for index, name in model.model.config.id2label.items()}
    entail = next((i for name, i in labels.items() if name.startswith("entail")), None)
    if entail is None:
        raise ValueError(f"{config.ENTAILMENT_MODEL} has no entailment label: {labels}")
    return model, entail


def warm_up() -> None:
    _model()


def support_scores(items: Sequence[tuple[str, Sequence[Passage]]]) -> list[float]:
    """For each (sentence, cited passages), the best entailment probability, 0 to 1.

    A sentence with no usable passage scores 0. All pairs go to the model in
    one batch, so a whole draft costs one call.
    """
    pairs: list[tuple[str, str]] = []
    owners: list[int] = []
    for index, (sentence, passages) in enumerate(items):
        if not (sentence or "").strip():
            continue
        for premise in premises(passages):
            pairs.append((premise, sentence))
            owners.append(index)
    scores = [0.0] * len(items)
    if not pairs:
        return scores
    model, entail = _model()
    probabilities = model.predict(pairs, apply_softmax=True, batch_size=32, show_progress_bar=False)
    for owner, row in zip(owners, probabilities):
        scores[owner] = max(scores[owner], float(row[entail]))
    return scores
