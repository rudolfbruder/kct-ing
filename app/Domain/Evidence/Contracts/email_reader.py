"""EmailReader: reads one email format (.eml, .msg) into EmailContentData (Laravel: an interface in Contracts/)."""
from __future__ import annotations

from abc import ABC, abstractmethod

from app.Domain.Evidence.Data.email_content import EmailContentData


class EmailReader(ABC):
    @abstractmethod
    def read(self, data: bytes, file_name: str) -> EmailContentData:
        """The header, the bodies and the files of the email. Raises InvalidEvidenceError when it cannot be read."""
