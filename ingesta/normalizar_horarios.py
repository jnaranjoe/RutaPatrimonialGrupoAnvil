"""Convierte los horarios en texto libre de las fichas a JSON con Few Shot (Clase 3).

Se ejecuta UNA vez (python -m ingesta.normalizar_horarios) y el resultado queda en
datos_mapa/horarios_llm.json. Despues una persona revisa los lugares del area del grafo y
escribe las correcciones en datos_mapa/horarios_correcciones.json (no se edita la salida del LLM,
para que quede trazable que corrigio la persona).
"""
import json
import time

from core import config
from core.catalogo import leer_fichas_crudas
from core.llm import extraer_texto, get_llm, parsear_json

PROMPT_SISTEMA = """Eres un asistente que convierte horarios de atractivos turisticos escritos en texto libre a JSON.

FORMATO DE SALIDA (una lista JSON, un objeto por lugar, en el mismo orden de entrada):
[{"id": "ATR-xxx",
  "semana": {"lun": [...], "mar": [...], "mie": [...], "jue": [...], "vie": [...], "sab": [...], "dom": [...]},
  "programable": true|false,
  "nota": "texto corto"}]

Cada dia es una lista de ventanas ["HH:MM", "HH:MM", "HH:MM"|null] = [abre, cierra, ultimo_ingreso].
Un dia cerrado es una lista vacia [].

REGLAS:
- Usa formato 24 h con dos digitos ("09:00", "17:30"). "9h00", "9:00", "17h00" se normalizan igual.
- "Lunes a viernes" incluye lun, mar, mie, jue, vie. "Fines de semana" son sab y dom.
- Si el texto dice "ultimo ingreso", pon esa hora como tercer elemento; si no, null.
- Ignora los feriados (no modelamos feriados), pero mencionalos en la nota.
- "programable" es false cuando no se puede planificar una visita turistica: solo con cita previa,
  solo en eventos o funciones, solo durante misas/eucaristias, solo con reservacion, o si no hay horas.
  En ese caso deja todos los dias vacios.
- "24 horas abierto" => todos los dias ["00:00", "23:59", null].
- Si hay horarios distintos para partes del lugar (torres e iglesia), usa el de la visita turistica
  (torres, museo) y explicalo en la nota.
- No inventes horas que no esten en el texto.

EJEMPLOS:
Entrada: ATR-901 | Martes a Sabado 09:00 a 17:00
Salida: {"id": "ATR-901", "semana": {"lun": [], "mar": [["09:00","17:00",null]], "mie": [["09:00","17:00",null]], "jue": [["09:00","17:00",null]], "vie": [["09:00","17:00",null]], "sab": [["09:00","17:00",null]], "dom": []}, "programable": true, "nota": ""}

Entrada: ATR-902 | Miércoles a viernes 09:00 a 16:00 último ingreso 15:30 Sábados y domingos, de 10:00 a 17:00 último ingreso 16:30
Salida: {"id": "ATR-902", "semana": {"lun": [], "mar": [], "mie": [["09:00","16:00","15:30"]], "jue": [["09:00","16:00","15:30"]], "vie": [["09:00","16:00","15:30"]], "sab": [["10:00","17:00","16:30"]], "dom": [["10:00","17:00","16:30"]]}, "programable": true, "nota": ""}

Entrada: ATR-903 | Lunes a Viernes de 9:00 a 13:30 14:30 a 17:00 Sábados 9:00 a 14:00
Salida: {"id": "ATR-903", "semana": {"lun": [["09:00","13:30",null],["14:30","17:00",null]], "mar": [["09:00","13:30",null],["14:30","17:00",null]], "mie": [["09:00","13:30",null],["14:30","17:00",null]], "jue": [["09:00","13:30",null],["14:30","17:00",null]], "vie": [["09:00","13:30",null],["14:30","17:00",null]], "sab": [["09:00","14:00",null]], "dom": []}, "programable": true, "nota": "Cierra al mediodia entre semana"}

Entrada: ATR-904 | de lunes a sabado 7:00 a 17:00 y domingo hasta las 13h00
Salida: {"id": "ATR-904", "semana": {"lun": [["07:00","17:00",null]], "mar": [["07:00","17:00",null]], "mie": [["07:00","17:00",null]], "jue": [["07:00","17:00",null]], "vie": [["07:00","17:00",null]], "sab": [["07:00","17:00",null]], "dom": [["07:00","13:00",null]]}, "programable": true, "nota": "El domingo se asume la misma apertura (07:00)"}

Entrada: ATR-905 | Iglesia abierta solo para eucaristias de lunes a viernes. 07:00
Salida: {"id": "ATR-905", "semana": {"lun": [], "mar": [], "mie": [], "jue": [], "vie": [], "sab": [], "dom": []}, "programable": false, "nota": "Solo abre para misas; no hay visita turistica"}

Entrada: ATR-906 | Varían dependiendo de la función a presentarse
Salida: {"id": "ATR-906", "semana": {"lun": [], "mar": [], "mie": [], "jue": [], "vie": [], "sab": [], "dom": []}, "programable": false, "nota": "Depende de las funciones"}

Responde SOLO con la lista JSON, sin texto adicional."""


def normalizar_lote(lote: list[dict]) -> list[dict]:
    entrada = "\n".join(f"Entrada: {f['ID']} | {f.get('Horario', '').strip()}" for f in lote)
    respuesta = get_llm().invoke([("system", PROMPT_SISTEMA), ("human", entrada)])
    return parsear_json(extraer_texto(respuesta.content))


def main(tam_lote: int = 10):
    fichas = leer_fichas_crudas()
    resultado = {}
    if config.ARCHIVO_HORARIOS_LLM.exists():
        resultado = json.loads(config.ARCHIVO_HORARIOS_LLM.read_text(encoding="utf-8"))
    pendientes = [f for f in fichas if f["ID"] not in resultado]
    print(f"{len(fichas)} fichas, {len(pendientes)} pendientes de normalizar")
    for i in range(0, len(pendientes), tam_lote):
        lote = pendientes[i:i + tam_lote]
        for intento in range(3):
            try:
                salida = normalizar_lote(lote)
                break
            except Exception as e:  # cuota del plan gratuito o JSON invalido
                print(f"  reintento {intento + 1}: {e}")
                time.sleep(20)
        else:
            raise RuntimeError("No se pudo normalizar el lote")
        for obj, ficha in zip(salida, lote):
            obj["id"] = ficha["ID"]
            obj["texto_original"] = ficha.get("Horario", "")
            resultado[ficha["ID"]] = obj
        config.ARCHIVO_HORARIOS_LLM.write_text(json.dumps(resultado, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"  lote {i // tam_lote + 1}: {len(lote)} horarios")
        time.sleep(4)  # margen para el limite de peticiones por minuto
    print(f"Guardado en {config.ARCHIVO_HORARIOS_LLM}")


if __name__ == "__main__":
    main()
