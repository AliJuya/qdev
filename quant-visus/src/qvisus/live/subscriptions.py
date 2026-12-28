from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Subscription:
    topic: str

