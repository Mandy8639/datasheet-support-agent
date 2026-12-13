"""Local-inference answerer: a small open-weight model on local CPU behind
the same answerer interface as the extractive default.

Uses Qwen/Qwen2.5-0.5B-Instruct through transformers, loaded lazily on first
use. The prompt hands the model only the retrieved evidence sentences and
instructs it to answer from them or to refuse with the standard handoff
line. Retrieval, refusal thresholds and citations stay in qa.ask; this
class only rewords. If the model cannot be loaded, LocalModelUnavailable is
raised and callers must report the local path as NOT RUN, never estimate.
"""

from datasheet_agent.matchday.qa import HANDOFF

MODEL_ID = "Qwen/Qwen2.5-0.5B-Instruct"


class LocalModelUnavailable(RuntimeError):
    pass


class LocalModelAnswerer:
    name = "local-qwen2.5-0.5b"

    def __init__(self, model_id: str = MODEL_ID, max_new_tokens: int = 64):
        self.model_id = model_id
        self.max_new_tokens = max_new_tokens
        self._pipe = None

    def _load(self):
        if self._pipe is not None:
            return self._pipe
        try:
            from transformers import pipeline
        except ImportError as e:
            raise LocalModelUnavailable(f"transformers not installed: {e}") from e
        try:
            self._pipe = pipeline(
                "text-generation",
                model=self.model_id,
                tokenizer=self.model_id,
                device=-1,
            )
        except Exception as e:  # download or load failure: report, never fake
            raise LocalModelUnavailable(f"could not load {self.model_id}: {e}") from e
        return self._pipe

    def compose(self, question: str, sentences: list[str]) -> str:
        pipe = self._load()
        context = " ".join(sentences)
        prompt = (
            "Answer the question using only the evidence below. If the evidence "
            f"does not contain the answer, reply exactly: {HANDOFF}\n\n"
            f"Evidence: {context}\n\nQuestion: {question}\nAnswer:"
        )
        out = pipe(prompt, max_new_tokens=self.max_new_tokens, do_sample=False)
        text = out[0]["generated_text"][len(prompt) :].strip()
        return text.split("\n")[0].strip() or HANDOFF
