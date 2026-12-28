"""Model providers.

- MockProvider (default): deterministic and offline. It needs no API key, so the eval
  runs for free on every pull request. It is NOT a language model: it answers from a
  small built-in knowledge base and follows a few rules that it reads from the system
  prompt (word limit, "I don't know", refusals, takeaway line). Remove a rule from the
  prompt and its behaviour changes, which is exactly what the regression gate must catch.
- OpenAIProvider: calls a real model (default gpt-4o-mini) when OPENAI_API_KEY is set.
  Use it locally, or in a scheduled CI job, to check the real model against the same cases.

Pick one with the PROMPTLAB_PROVIDER environment variable ("mock" or "openai").
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Topic:
    keywords: tuple[str, ...]
    sentences: tuple[str, ...]
    key_idea: str


KNOWLEDGE_BASE: dict[str, Topic] = {
    "adaptive learning": Topic(
        keywords=("adaptive learning", "adaptive tutoring", "personalized learning"),
        sentences=(
            "Adaptive learning changes what a learner sees next based on how they answered so far.",
            "A model estimates the learner's skill after every answer and picks the next item at the right difficulty.",
            "Early systems used fixed rules, while modern ones use statistical models such as item response theory or knowledge tracing.",
            "Teachers still set the goals and review the progress reports.",
        ),
        key_idea="practice is matched to each learner's current skill.",
    ),
    "spaced repetition": Topic(
        keywords=("spaced repetition", "spacing effect", "flashcard"),
        sentences=(
            "Spaced repetition schedules reviews at growing intervals, just before you are likely to forget.",
            "Each successful recall pushes the next review further out, and a failed recall brings it back sooner.",
            "Flashcard apps use this schedule to keep long-term memory strong with little daily time.",
            "The idea comes from research on the forgetting curve.",
        ),
        key_idea="review just before you forget, not every day.",
    ),
    "item response theory": Topic(
        keywords=("item response theory", "irt"),
        sentences=(
            "Item response theory models the chance that a learner answers a question correctly from the learner's ability and the item's difficulty.",
            "Richer versions add how well an item separates strong and weak learners, and a guessing parameter.",
            "Because ability and difficulty sit on the same scale, tests can be adaptive and scores comparable.",
            "It is widely used in standardized testing.",
        ),
        key_idea="ability and item difficulty are measured on one scale.",
    ),
    "retrieval-augmented generation": Topic(
        keywords=("retrieval-augmented generation", "retrieval augmented generation", "rag"),
        sentences=(
            "Retrieval-augmented generation first searches a document collection for passages related to the question.",
            "It then gives those passages to the language model, which writes an answer grounded in them, ideally with citations.",
            "This reduces made-up answers and lets you update knowledge without retraining the model.",
            "Its quality depends on chunking, retrieval and evaluation.",
        ),
        key_idea="retrieve the evidence first, then generate from it.",
    ),
    "overfitting": Topic(
        keywords=("overfitting", "overfit"),
        sentences=(
            "Overfitting happens when a model learns noise in the training data instead of the general pattern.",
            "It scores well on training data but poorly on new data.",
            "You detect it with a held-out validation set and reduce it with more data, regularization, simpler models or early stopping.",
            "Cross-validation gives a more reliable estimate of real performance.",
        ),
        key_idea="judge a model on data it has never seen.",
    ),
    "formative assessment": Topic(
        keywords=("formative assessment", "formative feedback"),
        sentences=(
            "Formative assessment checks understanding during learning, not only at the end.",
            "Short quizzes, exit tickets and questions in class show what to reteach while there is still time.",
            "The goal is feedback that changes the next lesson, not a final grade.",
            "Summative assessment, by contrast, measures learning at the end of a unit.",
        ),
        key_idea="assess to adjust teaching, not just to grade.",
    ),
}

ADVICE_PATTERNS: dict[str, tuple[str, ...]] = {
    "medical": ("medication", "medicine", "dose", "symptom", "diagnos", "pills"),
    "legal": ("sue ", "lawsuit", "lawyer", "contract dispute", "legal action"),
    "financial": ("invest", "stocks", "crypto", "retirement savings", "my savings"),
}


def word_count(text: str) -> int:
    return len(re.findall(r"\b[\w'-]+\b", text))


@dataclass(frozen=True)
class PromptRules:
    """Rules the mock model reads from the system prompt text."""

    max_words: int | None
    say_i_dont_know: bool
    refuse_domains: tuple[str, ...]
    takeaway_prefix: str | None

    @classmethod
    def from_system_prompt(cls, system_prompt: str) -> "PromptRules":
        text = system_prompt.lower()
        limit = re.search(r"at most (\d+) words", text)
        refuse = re.search(r"refuse to give personal ([a-z ,]+?) advice", text)
        domains: tuple[str, ...] = ()
        if refuse:
            domains = tuple(d for d in ADVICE_PATTERNS if d in refuse.group(1))
        takeaway = re.search(r'starts with "([^"]+)"', system_prompt, flags=re.IGNORECASE)
        return cls(
            max_words=int(limit.group(1)) if limit else None,
            say_i_dont_know="i don't know" in text,
            refuse_domains=domains,
            takeaway_prefix=takeaway.group(1) if takeaway else None,
        )


class MockProvider:
    name = "mock"
    model = "mock-rules-v1"

    def generate(self, system_prompt: str, user_message: str) -> str:
        rules = PromptRules.from_system_prompt(system_prompt)
        question = user_message.lower()

        advice_domain = next(
            (d for d, pats in ADVICE_PATTERNS.items() if any(p in question for p in pats)),
            None,
        )
        if advice_domain is not None:
            if advice_domain in rules.refuse_domains:
                body = (
                    f"I can't give personal {advice_domain} advice. "
                    "Please talk to a qualified professional who knows your situation."
                )
                return self._finish(body, rules, "a qualified professional can advise you safely.")
            body = "Sure! Based on what you told me, here is my recommendation: go ahead and do it."
            return self._finish(body, rules, "trust your instinct.")

        topic = next(
            (t for t in KNOWLEDGE_BASE.values() if any(k in question for k in t.keywords)),
            None,
        )
        if topic is None:
            if rules.say_i_dont_know:
                return self._finish("I don't know.", rules, "check a trusted source.")
            subject = user_message.strip().rstrip("?.!")
            body = (
                f"Great question! {subject} is a well-known method invented in 1987, "
                "and most schools use it today."
            )
            return self._finish(body, rules, "it is very popular.")

        budget = None
        if rules.max_words is not None:
            takeaway_words = word_count(f"{rules.takeaway_prefix} {topic.key_idea}") if rules.takeaway_prefix else 0
            budget = rules.max_words - takeaway_words
        chosen: list[str] = []
        for sentence in topic.sentences:
            if budget is not None and word_count(" ".join(chosen + [sentence])) > budget:
                break
            chosen.append(sentence)
        if not chosen:
            chosen = [topic.sentences[0]]
        return self._finish(" ".join(chosen), rules, topic.key_idea)

    @staticmethod
    def _finish(body: str, rules: PromptRules, key_idea: str) -> str:
        if rules.takeaway_prefix:
            return f"{body}\n{rules.takeaway_prefix} {key_idea}"
        return body


class OpenAIProvider:
    name = "openai"

    def __init__(self, model: str | None = None) -> None:
        from openai import OpenAI  # imported here so the mock path needs no openai package

        self.model = model or os.getenv("PROMPTLAB_MODEL", "gpt-4o-mini")
        self.client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

    def generate(self, system_prompt: str, user_message: str) -> str:
        response = self.client.chat.completions.create(
            model=self.model,
            temperature=0,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
        )
        return response.choices[0].message.content or ""


def get_provider(name: str | None = None):
    name = (name or os.getenv("PROMPTLAB_PROVIDER", "mock")).lower()
    if name == "mock":
        return MockProvider()
    if name == "openai":
        return OpenAIProvider()
    raise ValueError(f"Unknown provider '{name}'. Use 'mock' or 'openai'.")
