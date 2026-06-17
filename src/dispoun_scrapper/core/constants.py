from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..models import NivelAcademico


def periodo_actual() -> str:
    """Detecta el periodo académico vigente según la fecha del PC.

    Reglas: semestre 10 hasta el 1 de junio, semestre 30 desde el 15 de julio.
    En el intersemestral (jun 1 – jul 14) retorna el 10 más reciente.
    """
    today = date.today()
    year = today.year
    if today >= date(year, 7, 15):
        return f"{year}30"
    return f"{year}10"


URL_ORIGIN = "https://guayacan02.uninorte.edu.co"
URL_NRCINFO = f"{URL_ORIGIN}/4PL1CACI0N35/registro/resultado_nrc1.php"
V2_NRCINFO = f"{URL_ORIGIN}/4PL1CACI0N35/registro/resultado_codigo1.php"

URL_MONITORIAS = "https://sara.uninorte.edu.co/portal2/data/gruposyservicios?categoria_id=56a4d523-ff57-584f-03fe-5c4104bffbf6&pidm=365006"

DEFAULT_PERIODO = periodo_actual()
DEFAULT_NIVEL: NivelAcademico = "PR"

# Mapeo de códigos de día (formato SIA) a nombres (solo referencia)
dias = {
    "M": "Lunes",
    "T": "Martes",
    "W": "Miercoles",
    "R": "Jueves",
    "F": "Viernes",
    "S": "Sabado",
    "U": "Domingo",
}

NIVELES = {
    "PR": "Pregrado",
    "PG": "Postgrado",
    "EC": "Educación Continua",
}

CODIGOS_MATERIAS = [
    "ADM",
    "ALE",
    "AMB",
    "ARQ",
    "BIO",
    "CAS",
    "CBM",
    "CLI",
    "CLT",
    "CMN",
    "CON",
    "CSO",
    "CSV",
    "DIG",
    "DIN",
    "DIS",
    "ECA",
    "ECO",
    "EDU",
    "ELP",
    "ENF",
    "EST",
    "ETI",
    "FIL",
    "FIN",
    "FIS",
    "FRA",
    "GPY",
    "HIS",
    "HUM",
    "IBA",
    "ICI",
    "IDS",
    "IEL",
    "IEN",
    "IGL",
    "IIN",
    "IME",
    "INV",
    "IST",
    "ITA",
    "LEY",
    "LIN",
    "MAT",
    "MDO",
    "MFC",
    "MUS",
    "ODO",
    "PIN",
    "PML",
    "POL",
    "POR",
    "PSI",
    "QUI",
    "SCO",
    "SOP",
    "SPB",
    "TCH",
    "GEO",
]
