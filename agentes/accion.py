"""Agente 5 — Accion: reserva el itinerario en registro_itinerarios.txt.

SISTEMA DE CONTROL (guia operativa §9): si falta cualquiera de los datos obligatorios, NO se escribe
nada y se devuelve la lista de lo que falta. Los datos del recorrido (lugares, horas, duracion y costo)
salen del itinerario calculado por la tool de rutas, nunca de lo que escriba el LLM.
"""
import re
from datetime import datetime

from core import config

CAMPOS_OBLIGATORIOS = {
    "nombre_turista": "nombre del turista",
    "fecha": "fecha",
    "hora_inicio": "hora de inicio",
    "punto_inicio": "punto de inicio",
    "numero_personas": "número de personas",
    "lugares": "lista de lugares en orden de visita con hora estimada de llegada",
    "duracion_total_min": "duración total",
    "costo_total_entradas": "costo total de entradas",
}


def _limpiar(valor) -> str:
    return str(valor).replace("|", "/").replace("\n", " ").strip()


def validar(datos: dict) -> list[str]:
    faltantes = []
    for campo, etiqueta in CAMPOS_OBLIGATORIOS.items():
        v = datos.get(campo)
        if campo == "numero_personas":
            try:
                ok = int(v) >= 1
            except (TypeError, ValueError):
                ok = False
        elif campo == "lugares":
            ok = bool(v) and all(l.get("nombre") and l.get("llegada") for l in v)
        elif campo in ("duracion_total_min", "costo_total_entradas"):
            ok = v is not None and float(v) >= 0
        else:
            ok = v is not None and str(v).strip() != ""
        if not ok:
            faltantes.append(etiqueta)
    if datos.get("nombre_turista") and not re.search(r"[A-Za-zÁÉÍÓÚáéíóúÑñ]{2,}", str(datos["nombre_turista"])):
        faltantes.append("nombre del turista válido")
    return faltantes


def _siguiente_id() -> str:
    """Mayor ID usado + 1 (patron del proyecto ByteForge: nunca se reutiliza un ID)."""
    if not config.ARCHIVO_REGISTRO.exists():
        return "RES-0001"
    nums = [int(m.group(1)) for l in config.ARCHIVO_REGISTRO.read_text(encoding="utf-8").splitlines()
            if (m := re.match(r"RES-(\d+)", l))]
    return f"RES-{(max(nums) if nums else 0) + 1:04d}"


def _marcar_reemplazada(id_viejo: str, id_nuevo: str):
    """Borrado logico: la reserva anterior queda en el archivo con estado REEMPLAZADA."""
    lineas = config.ARCHIVO_REGISTRO.read_text(encoding="utf-8").splitlines(keepends=True)
    with open(config.ARCHIVO_REGISTRO, "w", encoding="utf-8") as f:
        for l in lineas:
            if l.startswith(id_viejo + " |") and l.rstrip().endswith("| ACTIVA"):
                l = l.rstrip()[: -len("ACTIVA")] + f"REEMPLAZADA por {id_nuevo}\n"
            f.write(l)


def reservar(datos: dict, reemplaza: str | None = None) -> dict:
    faltantes = validar(datos)
    if faltantes:
        return {"reservado": False, "faltantes": faltantes,
                "mensaje": "No se reservó el itinerario. Faltan datos obligatorios (guía §9): " + ", ".join(faltantes) + "."}
    personas = int(datos["numero_personas"])
    costo_persona = float(datos["costo_total_entradas"])
    costo_total = round(costo_persona * personas, 2)
    rid = _siguiente_id()
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lugares = " ; ".join(f"{i}. {_limpiar(l['nombre'])} ({l['llegada']})" for i, l in enumerate(datos["lugares"], 1))
    linea = (f"{rid} | {ts} | {_limpiar(datos['nombre_turista'])} | {datos['fecha']} | {datos['hora_inicio']} | "
             f"{_limpiar(datos['punto_inicio'])} | {personas} {'persona' if personas == 1 else 'personas'} | {lugares} | "
             f"{int(datos['duracion_total_min'])} min | entradas USD {costo_persona:.2f} por persona, "
             f"USD {costo_total:.2f} en total | taxi USD {float(datos.get('costo_taxi', 0)):.2f} | ACTIVA\n")
    with open(config.ARCHIVO_REGISTRO, "a", encoding="utf-8") as f:
        f.write(linea)
    mensaje = f"Itinerario reservado con el código {rid}."
    if reemplaza:
        _marcar_reemplazada(reemplaza, rid)
        mensaje += f" Reemplaza a la reserva {reemplaza}, que quedó anulada."
    return {"reservado": True, "id_reserva": rid, "costo_total_entradas": costo_total,
            "costo_por_persona": costo_persona, "personas": personas, "mensaje": mensaje}


def leer_registro() -> list[str]:
    if not config.ARCHIVO_REGISTRO.exists():
        return []
    return [l for l in config.ARCHIVO_REGISTRO.read_text(encoding="utf-8").splitlines() if l.strip()]
