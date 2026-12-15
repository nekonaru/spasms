"""Shared data types for a broadcast campaign."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class InvalidRow:
    """One input row that could not be used."""

    line: int
    raw: str
    reason: str
    source: str = ""


@dataclass(frozen=True)
class ContactLoad:
    """Result of loading a contacts or blocklist file."""

    numbers: list[str]
    invalid: list[InvalidRow]
    duplicate_count: int = 0
    names: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class SendResult:
    """Outcome for one recipient after all attempts."""

    number: str
    status: str  # "OK" or "GAGAL" (failed)
    detail: str
    attempts: int


@dataclass(frozen=True)
class CampaignResult:
    """Aggregate outcome of one campaign run."""

    results: list[SendResult]
    interrupted: bool = False

    @property
    def success_count(self) -> int:
        return sum(1 for result in self.results if result.status == "OK")

    @property
    def failure_count(self) -> int:
        return sum(1 for result in self.results if result.status != "OK")
