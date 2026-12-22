from dataclasses import dataclass, replace

@dataclass
class RetrievedChunk:
    chunk_id: str
    score: float = 0
    source: str = ""
    rank: int = 0

    def model_copy(self, *, deep=False):
        return replace(self)
