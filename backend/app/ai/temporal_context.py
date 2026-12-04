import logging
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from backend.app.config.config import TIMEZONE

logger = logging.getLogger(__name__)

DIAS_SEMANA_PT = {
    0: "segunda-feira",
    1: "terça-feira",
    2: "quarta-feira",
    3: "quinta-feira",
    4: "sexta-feira",
    5: "sábado",
    6: "domingo",
}


def build_temporal_context(
    timezone_name: str = TIMEZONE,
    now: datetime | None = None,
) -> str:
    """Monta o bloco de data, hora e fuso horário atual para injeção no prompt."""
    try:
        tz = ZoneInfo(timezone_name)
        effective_tz_name = timezone_name
    except (ZoneInfoNotFoundError, ValueError):
        logger.warning(
            "Fuso horário inválido '%s'; utilizando fallback UTC.",
            timezone_name,
        )
        tz = timezone.utc
        effective_tz_name = "UTC"

    if now is None:
        agora = datetime.now(tz)
    elif now.tzinfo is None:
        agora = now.replace(tzinfo=tz)
    else:
        agora = now.astimezone(tz)

    dia_semana = DIAS_SEMANA_PT[agora.weekday()]

    return (
        "Contexto temporal atual:\n"
        f"- Data atual: {agora:%Y-%m-%d} ({dia_semana})\n"
        f"- Horário atual: {agora:%H:%M:%S}\n"
        f"- Data e hora ISO: {agora.isoformat(timespec='seconds')}\n"
        f"- Fuso horário: {effective_tz_name}"
    )
