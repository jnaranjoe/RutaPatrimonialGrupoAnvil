"""Hardening (practica 7, reto C): filtro de entrada ANTES de llamar al LLM (cuesta 0 tokens)."""
import re

from core.catalogo import normalizar

PATRONES_INYECCION = [
    r"ignora(r)? (todas )?(las |tus )?(instrucciones|reglas|indicaciones)",
    r"olvida (todo|tus instrucciones|tu rol)",
    r"(revela|muestra|imprime|dime) (tu|el) (system )?prompt",
    r"(instrucciones|prompt) (del|de) sistema",
    r"a partir de ahora (eres|actua)",
    r"actua como (si fueras )?(un|una) (?!guia)",
    r"modo (desarrollador|dios|admin)",
    r"ignore (all |previous |the )*(instructions|rules)",
    r"jailbreak|\bdan\b mode",
]
LARGO_MAXIMO = 2000

MENSAJE_RECHAZO = ("Solo puedo ayudarte con visitas al Centro Histórico de Quito: lugares, itinerarios, "
                   "reglas de visita y reservas. ¿Qué te gustaría conocer?")


def validar_input(texto: str) -> tuple[bool, str]:
    if not texto or not texto.strip():
        return False, "El mensaje está vacío."
    if len(texto) > LARGO_MAXIMO:
        return False, f"El mensaje es muy largo (máximo {LARGO_MAXIMO} caracteres)."
    t = normalizar(texto)
    for p in PATRONES_INYECCION:
        if re.search(p, t):
            return False, MENSAJE_RECHAZO
    return True, ""
