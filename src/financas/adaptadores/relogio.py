from datetime import date, datetime
from zoneinfo import ZoneInfo


class RelogioSistema:
    def __init__(self, fuso: str = "America/Sao_Paulo") -> None:
        self._fuso = ZoneInfo(fuso)

    def agora(self) -> datetime:
        return datetime.now(self._fuso)

    def hoje(self) -> date:
        return self.agora().date()
