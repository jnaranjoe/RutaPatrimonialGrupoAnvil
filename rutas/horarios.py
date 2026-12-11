"""Utilidades de tiempo y de horarios de apertura."""
import unicodedata
from datetime import date, datetime, timedelta

DIAS = ["lun", "mar", "mie", "jue", "vie", "sab", "dom"]
NOMBRES_DIA = {"lun": "lunes", "mar": "martes", "mie": "miércoles", "jue": "jueves",
               "vie": "viernes", "sab": "sábado", "dom": "domingo"}


def a_minutos(hhmm: str) -> int:
    h, m = hhmm.strip().replace("h", ":").split(":")[:2]
    return int(h) * 60 + int(m or 0)


def a_hhmm(minutos: float) -> str:
    m = int(round(minutos))
    return f"{m // 60:02d}:{m % 60:02d}"


def _sin_tildes(t: str) -> str:
    t = unicodedata.normalize("NFD", t.lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn").strip()


def resolver_fecha(fecha: str, hoy: date | None = None) -> date:
    """Acepta 'YYYY-MM-DD', 'DD/MM/YYYY', 'hoy', 'mañana' o un dia de la semana ('miércoles'):
    en ese caso usa la proxima fecha (incluida hoy) que cae en ese dia."""
    hoy = hoy or date.today()
    f = _sin_tildes(fecha or "hoy")
    for formato in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(f, formato).date()
        except ValueError:
            pass
    if f in ("hoy", ""):
        return hoy
    if f in ("manana",):
        return hoy + timedelta(days=1)
    nombres = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]
    for i, n in enumerate(nombres):
        if f.startswith(n[:3]):
            return hoy + timedelta(days=(i - hoy.weekday()) % 7)
    raise ValueError(f"Fecha no reconocida: '{fecha}'. Usa YYYY-MM-DD o un dia de la semana.")


def dia_semana(d: date) -> str:
    return DIAS[d.weekday()]


def ventanas(horario: dict | None, dia: str) -> list[tuple[int, int, int]]:
    """[(abre, cierra, ultimo_ingreso)] en minutos. Sin ultimo ingreso, se usa el cierre."""
    if not horario:
        return []
    salida = []
    for v in horario.get(dia, []):
        abre, cierra = a_minutos(v[0]), a_minutos(v[1])
        ultimo = a_minutos(v[2]) if len(v) > 2 and v[2] else cierra
        salida.append((abre, cierra, ultimo))
    return salida


def inicio_visita(horario: dict | None, dia: str, llegada: float, duracion: int,
                  espera_max: int) -> tuple[float | None, str]:
    """Hora a la que puede empezar la visita (esperando hasta espera_max si llega antes de abrir).
    La visita debe empezar antes del ultimo ingreso y terminar antes del cierre (seccion 6)."""
    vs = ventanas(horario, dia)
    if not vs:
        return None, f"cerrado el {NOMBRES_DIA[dia]}"
    for abre, cierra, ultimo in vs:
        inicio = max(llegada, abre)
        if inicio - llegada > espera_max:
            continue
        if inicio <= ultimo and inicio + duracion <= cierra:
            return inicio, ""
    rangos = ", ".join(f"{a_hhmm(a)}-{a_hhmm(c)}" for a, c, _ in vs)
    return None, f"cerrado a la hora prevista de llegada ({a_hhmm(llegada)}; abre {rangos})"
