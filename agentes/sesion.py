"""Estado de cada conversacion (por thread_id), fuera del prompt.

Guarda los datos exactos que no deben depender de la memoria del LLM: puntajes de interes, el
ultimo itinerario calculado, sus parametros y el mapa. Asi "¿lo puedo agregar?" y "resérvalo"
trabajan sobre los mismos numeros que calculo la tool.
"""
import threading
from collections import defaultdict

_lock = threading.Lock()
_sesiones: dict[str, dict] = defaultdict(dict)


def get(thread_id: str) -> dict:
    with _lock:
        return _sesiones[thread_id]


def borrar(thread_id: str):
    with _lock:
        _sesiones.pop(thread_id, None)
