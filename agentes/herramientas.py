"""Tools del orquestador: cada agente especializado expuesto con @tool (patron de la practica 6)."""
import json

from langchain.tools import ToolRuntime, tool

from agentes import sesion
from agentes.accion import reservar
from agentes.lugares import buscar_lugar as _buscar_lugar
from agentes.lugares import puntuar_interes, recomendar
from agentes.multimodal import identificar_lugar
from agentes.normativa import responder_normativa
from core import config
from core.catalogo import buscar_por_nombre_exacto, get_catalogo
from rutas.horarios import a_minutos, resolver_fecha
from rutas.mapa import generar_mapa
from rutas.orienteering import Candidato, Planificador


def _tid(runtime: ToolRuntime | None) -> str:
    try:
        return runtime.config["configurable"]["thread_id"]
    except Exception:
        return "sin-sesion"


def _json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False)


def _resolver_lugar(nombre: str):
    """Lugar del catalogo o un dict con el problema (ambiguo / no encontrado)."""
    l = buscar_por_nombre_exacto(nombre)
    if l:
        return l
    r = _buscar_lugar(nombre)
    if r["estado"] == "encontrado":
        return get_catalogo()[r["lugares"][0]["id"]]
    return r


# ----------------------------------------------------------------------------- normativa
@tool
def consultar_normativa(pregunta: str) -> str:
    """Responde preguntas sobre las reglas de Ruta Patrimonial: duraciones de visita, precios de entrada,
    reglas del itinerario, El Panecillo, lunes, datos para reservar, y recomendaciones al visitante
    (altura, clima, vestimenta, fotos/flash, seguridad, accesibilidad, mascotas, comida típica, placas).
    Devuelve la respuesta con la sección citada, o 'No tengo esa información.'"""
    r = responder_normativa(pregunta)
    return _json({"respuesta": r["respuesta"], "fuentes_recuperadas": r["fuentes"]})


# ----------------------------------------------------------------------------- lugares
@tool
def buscar_lugar(nombre_o_descripcion: str) -> str:
    """Ubica un lugar mencionado por el turista en las fichas de atractivos (nombre, dirección, horario,
    coordenadas). Si el estado es 'ambiguo', pregunta al turista cuál de los lugares es. Si es
    'no_encontrado', di que no está en las fichas; nunca inventes un lugar."""
    r = _buscar_lugar(nombre_o_descripcion)
    for l in r.get("lugares", []) + r.get("mas_parecidos", []) + r.get("alternativas", []):
        l.pop("lat", None), l.pop("lon", None)
    return _json(r)


@tool
def recomendar_lugares(gustos: str, excluir: list[str] | None = None, runtime: ToolRuntime = None) -> str:
    """Calcula el interés (similitud coseno, guía §5) de cada atractivo del área de rutas según los gustos.
    - gustos: SOLO lo que le gusta al turista, en positivo (p. ej. 'historia colonial, arte religioso, comida típica').
    - excluir: lo que NO le interesa, como lista aparte (p. ej. ['teatros']). Nunca lo pongas dentro de gustos.
    Llama a esta tool antes de planificar_itinerario."""
    r = recomendar(gustos, excluir)
    s = sesion.get(_tid(runtime))
    s["gustos"], s["excluir"], s["puntajes"] = gustos, excluir or [], r["puntajes"]
    s["ranking"] = r["ranking"]
    return _json({"mejores": [{"nombre": x["nombre"], "tipo": x["tipo"], "interes": x["interes"]} for x in r["top"]],
                  "excluidos_por_preferencia": r["excluidos_por_preferencia"],
                  "nota": f"Interés mínimo recomendado {config.UMBRAL_INTERES} (guía §5)."})


# ----------------------------------------------------------------------------- rutas
@tool
def planificar_itinerario(inicio: dict | None = None, candidatos: list[dict] | None = None,
                          hora_inicio: str | None = None, minutos_disponibles: int | None = None,
                          fecha: str | None = None, lugares_obligatorios: list[str] | None = None,
                          quitar: list[str] | None = None, movilidad_reducida: bool | None = None,
                          runtime: ToolRuntime = None) -> str:
    """Calcula el itinerario a pie (problema de orientación): elige y ordena las visitas para maximizar el
    interés sin pasarse del tiempo, respetando horarios, almuerzo 13:00-14:30, máx. 2 museos grandes
    seguidos y El Panecillo en taxi. SIEMPRE usa esta tool para rutas; nunca inventes horas ni distancias.
    - inicio: {"nombre": "Plaza Grande"} o {"lat": -0.22, "lon": -78.51}
    - candidatos: [{"nombre": ...}] o lista vacía para usar automáticamente la última recomendación
    - hora_inicio: "HH:MM"; minutos_disponibles: entero; fecha: "YYYY-MM-DD" o día de la semana ("miércoles")
    - lugares_obligatorios: lugares que el turista pidió agregar (se mantienen en llamadas siguientes)
    - quitar: lugares que el turista ya no quiere
    - movilidad_reducida: True si el turista usa silla de ruedas o tiene movilidad reducida
    Los parámetros omitidos se toman del itinerario anterior de esta conversación."""
    s = sesion.get(_tid(runtime))
    prev = s.get("parametros", {})
    inicio = inicio or prev.get("inicio")
    hora_inicio = hora_inicio or prev.get("hora_inicio")
    minutos_disponibles = minutos_disponibles or prev.get("minutos_disponibles")
    fecha = fecha or prev.get("fecha")
    movilidad_reducida = prev.get("movilidad_reducida", False) if movilidad_reducida is None else movilidad_reducida
    faltan = [n for n, v in (("punto de inicio", inicio), ("hora de inicio", hora_inicio),
                             ("minutos disponibles", minutos_disponibles), ("fecha o día", fecha)) if not v]
    if faltan:
        return _json({"ok": False, "faltan_datos": faltan, "instruccion": "Pide estos datos al turista."})
    try:
        fecha_d = resolver_fecha(str(fecha))
    except ValueError as e:
        return _json({"ok": False, "error": str(e)})

    # Punto de inicio: coordenadas o un lugar de las fichas
    if isinstance(inicio, dict) and inicio.get("lat") is not None and inicio.get("lon") is not None:
        ini_lat, ini_lon, ini_nombre = float(inicio["lat"]), float(inicio["lon"]), inicio.get("nombre") or "Punto de inicio"
    else:
        nombre_ini = inicio.get("nombre") if isinstance(inicio, dict) else str(inicio)
        l = _resolver_lugar(nombre_ini or "")
        if isinstance(l, dict):
            return _json({"ok": False, "problema_punto_inicio": l})
        ini_lat, ini_lon, ini_nombre = l.lat, l.lon, l.nombre

    # Interes: siempre el calculado por el agente de lugares (no el que escriba el LLM)
    puntajes = s.get("puntajes")
    if not puntajes:
        return _json({"ok": False, "error": "Primero llama a recomendar_lugares con los gustos del turista."})
    cat = get_catalogo()
    quitar_ids = set(s.get("quitados", set()))
    for q in quitar or []:
        l = _resolver_lugar(q)
        if not isinstance(l, dict):
            quitar_ids.add(l.id)
    obligatorios = set(s.get("obligatorios", set())) - quitar_ids
    for nombre in lugares_obligatorios or []:
        l = _resolver_lugar(nombre)
        if isinstance(l, dict):
            return _json({"ok": False, "problema_con_lugar": nombre, "detalle": l})
        obligatorios.add(l.id)
        quitar_ids.discard(l.id)

    ids = []
    if candidatos:
        for c in candidatos:
            l = cat.get(c.get("id", "")) or _resolver_lugar(c.get("nombre", ""))
            if not isinstance(l, dict):
                ids.append(l.id)
    else:
        ids = [x["id"] for x in s.get("ranking", [])]
    ids = list(dict.fromkeys(ids + sorted(obligatorios)))
    cands = [Candidato(cat[i], puntajes.get(i, 0.0), obligatorio=i in obligatorios)
             for i in ids if i not in quitar_ids]
    try:
        a_minutos(str(hora_inicio))
    except (ValueError, IndexError):
        return _json({"ok": False, "error": f"Hora de inicio no válida: '{hora_inicio}'. Usa el formato HH:MM (24 h)."})
    plan = Planificador(ini_lat, ini_lon, cands, fecha_d, str(hora_inicio), int(minutos_disponibles),
                        bool(movilidad_reducida), ini_nombre).resolver()
    if not plan["ok"]:
        return _json(plan)

    anterior = s.get("itinerario")
    plan["mapa"] = generar_mapa(plan, prefijo=_tid(runtime)[:8])
    s["itinerario_anterior"], s["itinerario"] = anterior, plan
    s["obligatorios"], s["quitados"] = obligatorios, quitar_ids
    s["parametros"] = {"inicio": {"nombre": ini_nombre, "lat": ini_lat, "lon": ini_lon}, "hora_inicio": hora_inicio,
                       "minutos_disponibles": int(minutos_disponibles), "fecha": fecha_d.isoformat(),
                       "movilidad_reducida": bool(movilidad_reducida)}

    cambios = None
    if anterior:
        antes = {p["nombre"]: p["interes"] for p in anterior["paradas"]}
        ahora = {p["nombre"] for p in plan["paradas"]}
        agregados = [p for p in plan["paradas"] if p["nombre"] not in antes]
        cambios = {"quitados": [{"nombre": n, "interes": i} for n, i in antes.items() if n not in ahora],
                   "agregados": [{"nombre": p["nombre"], "visita_min": p["visita_min"],
                                  "caminata_para_llegar_min": p["traslado_min"], "interes": p["interes"]}
                                 for p in agregados],
                   "pedidos_que_ya_estaban": [cat[i].nombre for i in obligatorios
                                              if cat[i].nombre in antes]}
        cambios["explicacion"] = _explicar_cambio(plan, agregados, cambios["quitados"], {cat[i].nombre for i in obligatorios})
    return _json({
        "ok": True, "fecha": plan["fecha"], "dia": plan["dia"], "inicio": ini_nombre,
        "paradas": [{"orden": p["orden"], "nombre": p["nombre"], "llegada": p["llegada"], "visita": f"{p['inicio']}-{p['salida']}",
                     "traslado": f"{p['traslado_min']} min {p['modo']}", "interes": p["interes"],
                     "entrada_usd": p["precio_usd"], "almuerzo": p["almuerzo"]} for p in plan["paradas"]],
        "hora_fin": plan["hora_fin"], "minutos_usados": plan["minutos_usados"],
        "minutos_disponibles": plan["minutos_disponibles"], "interes_total": plan["interes_total"],
        "costo_entradas_usd_por_persona": plan["costo_entradas_usd"], "costo_taxi_usd": plan["costo_taxi_usd"],
        "km_caminados": plan["km_caminados"],
        "fuera_del_itinerario": [{"nombre": e["nombre"], "motivo": e["motivo"]} for e in plan["excluidos"][:10]],
        "cambios_respecto_al_anterior": cambios,
        "comparacion_algoritmos": {"exacta_interes": plan["comparacion"]["exacta"]["interes"],
                                   "voraz_interes": plan["comparacion"]["voraz"]["interes"]},
        "avisos": plan["avisos"],
        "mapa": "El mapa con la ruta numerada ya se muestra en el panel derecho de la aplicación.",
    })


def _explicar_cambio(plan: dict, agregados: list[dict], quitados: list[dict], pedidos: set[str]) -> str:
    """Explicacion con numeros calculada por la tool (el LLM solo la repite)."""
    if not agregados and not quitados:
        return "El itinerario no cambió."
    paradas = plan["paradas"]
    frases = []
    for p in [p for p in agregados if p["nombre"] in pedidos]:
        i = paradas.index(p)
        salida = paradas[i + 1]["traslado_min"] if i + 1 < len(paradas) else 0
        frases.append(f"Agregar {p['nombre']} cuesta {p['visita_min']} min de visita más "
                      f"{p['traslado_min'] + salida} min de caminata para llegar y seguir la ruta.")
    salen = [x for x in quitados if not any(x["nombre"] == p["nombre"] for p in paradas if p["almuerzo"])]
    salen = [x for x in salen if "Mercado" not in x["nombre"]]
    if salen:
        frases.append("Para que quepa salen: " + ", ".join(
            f"{x['nombre']} (interés {x['interes']:.2f})" for x in sorted(salen, key=lambda x: x["interes"])) + ".")
    otros = [p["nombre"] for p in agregados if p["nombre"] not in pedidos and not p["almuerzo"]]
    if otros:
        frases.append("Entra también " + ", ".join(otros) + " porque queda de camino.")
    almuerzo = next((p["nombre"] for p in agregados if p["almuerzo"]), None)
    if almuerzo:
        frases.append(f"El almuerzo pasa al {almuerzo}, el mercado más cercano a la nueva ruta.")
    frases.append(f"Es la combinación con más interés total ({plan['interes_total']:.2f}) que entra en "
                  f"{plan['minutos_disponibles']} minutos, calculada por fuerza bruta.")
    return " ".join(frases)


# ----------------------------------------------------------------------------- multimodal
@tool
def identificar_placa(ruta_imagen: str) -> str:
    """Identifica el lugar de una foto de placa patrimonial o fachada subida por el turista.
    Recibe la RUTA de la imagen (la que aparece en el mensaje como [Imagen adjunta: ...]).
    Devuelve lo que dice la placa y la ficha del lugar si existe en las fichas."""
    try:
        r = identificar_lugar(ruta_imagen)
    except (FileNotFoundError, PermissionError) as e:
        return _json({"error": str(e)})
    for l in r.get("lugares", []):
        l.pop("lat", None), l.pop("lon", None)
    return _json(r)


# ----------------------------------------------------------------------------- accion
NUMEROS = {"una": 1, "uno": 1, "un": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6,
           "siete": 7, "ocho": 8, "nueve": 9, "diez": 10}
_NUM = r"(\d{1,2}|" + "|".join(NUMEROS) + r")"
# Sin "un/una/uno" ni horas: "para un recorrido" o "para 4 horas" / "para 10:00" no son personas
_NUM_GRUPO = (r"(\d{1,2}|" + "|".join(k for k in NUMEROS if not k.startswith("un")) + r")\b"
              r"(?![:h\d])(?!\s*(?:horas?|minutos?|dias?|am|pm)\b)")
_SUSTANTIVO = r"(?:personas?|adultos?|turistas?|pax|viajeros?|integrantes|amig[oa]s|acompanantes)"
_VERBO_GRUPO = r"(?:somos|seremos|vamos|iremos|viajamos|estamos|para|grupo de)"
# Frases de una sola persona: "viajo solo", "solo voy yo", "voy yo sola", "solo yo", "para mi solo"...
_SOLO = (r"\b(?:viajo|voy|vengo|estoy|ando|ire|sere|soy|iria)\s+(?:yo\s+)?sol[oa]\b"
         r"|\b(?:solo|solamente|unicamente|nada mas)\s+(?:\w+\s+){0,2}yo\b"
         r"|\byo\s+sol[oa]\b|\bsolo para mi\b|\bpara mi sol[oa]\b")
_PAREJA = r"\b(?:en pareja|mi (?:pareja|esposa?|novi[oa]|herman[oa]|amig[oa]|mama|papa|hij[oa]) y yo|yo y mi \w+)\b"


def _a_int(n: str) -> int:
    return int(n) if n.isdigit() else NUMEROS[n]


def _mensajes_usuario(runtime: ToolRuntime | None) -> str:
    """Mensajes del turista (uno por linea), en minusculas y sin tildes."""
    from langchain_core.messages import HumanMessage

    from core.catalogo import normalizar
    try:
        msgs = runtime.state["messages"]
    except Exception:
        return ""
    return normalizar("\n".join(m.content if isinstance(m.content, str) else str(m.content)
                                for m in msgs if isinstance(m, HumanMessage)))


def personas_dichas(texto: str) -> set[int]:
    """Numeros de personas que el turista expreso en sus mensajes (texto normalizado, uno por linea)."""
    import re
    numeros = {_a_int(n) for n in re.findall(rf"\b{_NUM}\s+{_SUSTANTIVO}\b", texto)}
    numeros |= {_a_int(n) for n in re.findall(rf"\b{_VERBO_GRUPO}\s+{_NUM_GRUPO}", texto)}
    # Respuesta suelta a "¿cuantas personas son?": "2", "dos", "somos 2."
    numeros |= {_a_int(n) for n in re.findall(rf"^\s*(?:somos\s+)?{_NUM_GRUPO}\s*[.!]?\s*$", texto, flags=re.M)}
    if re.search(_SOLO, texto):
        numeros.add(1)
    if re.search(_PAREJA, texto):
        numeros.add(2)
    numeros.discard(0)
    return numeros


def _dicho_por_usuario(nombre: str, personas: int, texto: str) -> tuple[bool, bool]:
    """Control: el nombre y el numero de personas deben haber salido del turista, no del LLM."""
    from core.catalogo import normalizar
    nombre_ok = bool(nombre) and all(p in texto for p in normalizar(nombre).split() if len(p) > 2)
    return nombre_ok, personas in personas_dichas(texto)


@tool
def reservar_itinerario(nombre_turista: str = "", numero_personas: int = 0, runtime: ToolRuntime = None) -> str:
    """Reserva el ÚLTIMO itinerario calculado en el registro de la empresa. Necesita el nombre del turista y
    el número de personas TAL COMO LOS DIJO EL TURISTA (los lugares, horas, fecha, punto de inicio, duración
    y costo se toman del itinerario calculado). Si el turista no dijo cuántas personas son, deja
    numero_personas=0: la tool devolverá qué falta y debes preguntárselo. Nunca supongas 1 persona."""
    s = sesion.get(_tid(runtime))
    it = s.get("itinerario") or {}
    nombre_ok, personas_ok = _dicho_por_usuario(nombre_turista, numero_personas, _mensajes_usuario(runtime))
    if runtime is not None and runtime.state:
        nombre_turista = nombre_turista if nombre_ok else ""
        numero_personas = numero_personas if personas_ok else 0
    datos = {
        "nombre_turista": nombre_turista, "numero_personas": numero_personas,
        "fecha": it.get("fecha"), "hora_inicio": it.get("hora_inicio"),
        "punto_inicio": (it.get("inicio") or {}).get("nombre"),
        "lugares": [{"nombre": p["nombre"], "llegada": p["llegada"]} for p in it.get("paradas", [])],
        "duracion_total_min": it.get("minutos_usados"),
        "costo_total_entradas": it.get("costo_entradas_usd"), "costo_taxi": it.get("costo_taxi_usd", 0),
    }
    anterior = s.get("reserva")
    reemplaza = anterior["id_reserva"] if anterior and anterior.get("mapa") == it.get("mapa") else None
    r = reservar(datos, reemplaza=reemplaza)
    if r.get("reservado"):
        s["reserva"] = {**r, "mapa": it.get("mapa")}
    else:
        r["instruccion"] = "Pide al turista los datos que faltan; no los supongas."
    return _json(r)


HERRAMIENTAS = [consultar_normativa, buscar_lugar, recomendar_lugares, planificar_itinerario,
                identificar_placa, reservar_itinerario]
