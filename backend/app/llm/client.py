from typing import Protocol


class LLMClient(Protocol):
    async def complete(
        self, prompt: str, data: dict, *, json_mode: bool = False, limit: int = 1000
    ) -> tuple[str, int]: ...
