"""Problema de orientacion (Orienteering Problem) con ventanas de tiempo.

Elegir QUE lugares visitar y en QUE orden para maximizar el interes total sin pasarse del
tiempo disponible, respetando las reglas de la guia operativa:
  - seccion 6: no visitar un lugar cerrado a la hora de llegada
  - seccion 6: almuerzo de al menos 45 min entre 13:00 y 14:30 (en el mercado mas cercano)
  - seccion 6: maximo 2 museos grandes seguidos
  - seccion 7: El Panecillo en taxi desde la Plaza de Santo Domingo (10 min, USD 3 por trayecto)

Se resuelve de dos formas para compararlas:
  - voraz: en cada paso el lugar factible con mayor interes por minuto agregado
  - exacta: busqueda en profundidad (fuerza bruta) sobre todas las secuencias de los N mejores
    candidatos, con poda por tiempo y por cota superior de interes
Ambas usan la misma funcion `extender`, asi que las reglas se aplican igual en las dos.
"""
import time
from dataclasses import dataclass, field, replace
from datetime import date

from core import config
from core.catalogo import Lugar, get_catalogo, mercados_en_cobertura
from rutas.grafo import caminos_desde, coordenadas_camino, nodo_cercano
from rutas.horarios import (NOMBRES_DIA, a_hhmm, a_minutos, dia_semana, inicio_visita,
                            ventanas)

ALMUERZO = "__ALMUERZO__"
INICIO = "__INICIO__"
ESPERA_MAX_LUGAR = 30          # min que se acepta esperar a que abra un lugar
INICIO_ALMUERZO = a_minutos(config.ALMUERZO_DESDE)
FIN_ALMUERZO = a_minutos(config.ALMUERZO_HASTA)
ULTIMO_INICIO_ALMUERZO = FIN_ALMUERZO - config.ALMUERZO_MIN


@dataclass
class Candidato:
    lugar: Lugar
    interes: float
    obligatorio: bool = False


@dataclass(frozen=True)
class Estado:
    pos: str
    t: float
    almuerzo_hecho: bool = False
    racha_museos: int = 0
    interes: float = 0.0
    costo_entradas: float = 0.0
    costo_taxi: float = 0.0
    visitados: frozenset = frozenset()
    paradas: tuple = ()


@dataclass
class Solucion:
    estado: Estado | None
    nodos_explorados: int = 0
    ms: float = 0.0

    @property
    def interes(self):
        return self.estado.interes if self.estado else 0.0


@dataclass
class Planificador:
    inicio_lat: float
    inicio_lon: float
    candidatos: list[Candidato]
    fecha: date
    hora_inicio: str
    minutos_disponibles: int
    movilidad_reducida: bool = False
    inicio_nombre: str = "Punto de inicio"
    avisos: list[str] = field(default_factory=list)

    def __post_init__(self):
        self.cat = get_catalogo()
        self.dia = dia_semana(self.fecha)
        self.t0 = a_minutos(self.hora_inicio)
        self.t_fin = self.t0 + self.minutos_disponibles
        self.nodo_inicio, dist = nodo_cercano(self.inicio_lat, self.inicio_lon)
        if dist > config.RADIO_COBERTURA_M:
            self.avisos.append(f"El punto de inicio está a {dist:.0f} m de la calle más cercana del grafo; "
                               "la primera caminata es aproximada.")
        self.almuerzo_requerido = (max(self.t0, INICIO_ALMUERZO) + config.ALMUERZO_MIN
                                   <= min(self.t_fin, FIN_ALMUERZO))
        self.mercados = [m for m in mercados_en_cobertura()
                         if not (self.movilidad_reducida and self._zona_evitar(m))]
        self.interes_por_id = {c.lugar.id: c.interes for c in self.candidatos}
        self._matriz()

    # ------------------------------------------------------------------ matriz
    def _matriz(self):
        """Dijkstra desde cada punto relevante -> minutos, metros y camino entre todos ellos."""
        self.nodos = {INICIO: self.nodo_inicio}
        for c in self.candidatos:
            self.nodos[c.lugar.id] = c.lugar.nodo
        for m in self.mercados:
            self.nodos[m.id] = m.nodo
        self.nodos[config.TAXI_ORIGEN_ID] = self.cat[config.TAXI_ORIGEN_ID].nodo
        destinos = set(self.nodos.values())
        self.m = {}
        for a, na in self.nodos.items():
            res = caminos_desde(na, destinos, self.movilidad_reducida)
            for b, nb in self.nodos.items():
                self.m[(a, b)] = res.get(nb, (float("inf"), 0.0, []))

    def tramo(self, a: str, b: str) -> dict:
        """Desplazamiento de a a b. El Panecillo siempre en taxi desde/hacia Santo Domingo."""
        pan, sd = config.PANECILLO_ID, config.TAXI_ORIGEN_ID
        if a == b:
            return {"minutos": 0.0, "metros": 0.0, "taxi": 0.0, "modo": "a pie", "pasos": []}
        if b == pan:
            mi, me, _ = self.m[(a, sd)]
            return {"minutos": mi + config.TAXI_MINUTOS, "metros": me, "taxi": config.TAXI_COSTO,
                    "modo": "a pie + taxi", "pasos": [("pie", a, sd), ("taxi", sd, pan)]}
        if a == pan:
            mi, me, _ = self.m[(sd, b)]
            return {"minutos": mi + config.TAXI_MINUTOS, "metros": me, "taxi": config.TAXI_COSTO,
                    "modo": "taxi + a pie", "pasos": [("taxi", pan, sd), ("pie", sd, b)]}
        mi, me, _ = self.m[(a, b)]
        return {"minutos": mi, "metros": me, "taxi": 0.0, "modo": "a pie", "pasos": [("pie", a, b)]}

    def _zona_evitar(self, lugar: Lugar) -> str | None:
        from core.catalogo import zona_de
        return zona_de(lugar.lat, lugar.lon, config.ZONAS_EVITAR_MOVILIDAD_REDUCIDA)

    # --------------------------------------------------------------- transicion
    def extender(self, e: Estado, token) -> Estado | None:
        """Agrega una parada al final del estado si respeta TODAS las reglas; si no, None."""
        if token == ALMUERZO:
            return self._extender_almuerzo(e)
        c: Candidato = token
        lugar = c.lugar
        if lugar.id in e.visitados:
            return None
        tr = self.tramo(e.pos, lugar.id)
        llegada = e.t + tr["minutos"]
        inicio, _ = inicio_visita(lugar.horario, self.dia, llegada, lugar.duracion_min, ESPERA_MAX_LUGAR)
        if inicio is None:
            return None
        salida = inicio + lugar.duracion_min
        if salida > self.t_fin:
            return None
        if self.almuerzo_requerido and not e.almuerzo_hecho and salida > ULTIMO_INICIO_ALMUERZO:
            return None  # esta visita dejaria sin espacio el almuerzo
        racha = e.racha_museos + 1 if lugar.tipo == "museo_grande" else 0
        if racha > config.MAX_MUSEOS_GRANDES_SEGUIDOS:
            return None
        parada = {"id": lugar.id, "llegada": llegada, "inicio": inicio, "salida": salida,
                  "interes": c.interes, "tramo": tr, "almuerzo": False}
        return replace(e, pos=lugar.id, t=salida, racha_museos=racha, interes=e.interes + c.interes,
                       costo_entradas=e.costo_entradas + lugar.precio, costo_taxi=e.costo_taxi + tr["taxi"],
                       visitados=e.visitados | {lugar.id}, paradas=e.paradas + (parada,))

    def _extender_almuerzo(self, e: Estado) -> Estado | None:
        """Almuerzo en el mercado abierto MAS CERCANO a la posicion actual."""
        if not self.almuerzo_requerido or e.almuerzo_hecho:
            return None
        opciones = sorted(self.mercados, key=lambda mk: self.tramo(e.pos, mk.id)["minutos"])
        for mk in opciones:
            tr = self.tramo(e.pos, mk.id)
            llegada = e.t + tr["minutos"]
            if llegada > ULTIMO_INICIO_ALMUERZO:
                continue
            inicio, _ = inicio_visita(mk.horario, self.dia, max(llegada, INICIO_ALMUERZO),
                                      config.ALMUERZO_MIN, ESPERA_MAX_LUGAR)
            if inicio is None or inicio > ULTIMO_INICIO_ALMUERZO:
                continue
            salida = inicio + config.ALMUERZO_MIN
            if salida > self.t_fin:
                return None
            interes = self.interes_por_id.get(mk.id, 0.0) if mk.id not in e.visitados else 0.0
            parada = {"id": mk.id, "llegada": llegada, "inicio": inicio, "salida": salida,
                      "interes": interes, "tramo": tr, "almuerzo": True}
            return replace(e, pos=mk.id, t=salida, almuerzo_hecho=True, racha_museos=0,
                           interes=e.interes + interes, costo_taxi=e.costo_taxi + tr["taxi"],
                           visitados=e.visitados | {mk.id}, paradas=e.paradas + (parada,))
        return None

    def es_final_valido(self, e: Estado, obligatorios: set[str]) -> bool:
        if self.almuerzo_requerido and not e.almuerzo_hecho:
            return False
        return obligatorios <= e.visitados

    @staticmethod
    def mejor(a: Estado | None, b: Estado | None) -> bool:
        """True si a es mejor que b: mas interes; a igual interes, menos minutos."""
        if b is None:
            return a is not None
        if a.interes > b.interes + 1e-9:
            return True
        return abs(a.interes - b.interes) <= 1e-9 and a.t < b.t

    # ----------------------------------------------------------------- voraz
    def voraz(self, cands: list[Candidato], obligatorios: set[str]) -> Solucion:
        t = time.perf_counter()
        e = Estado(pos=INICIO, t=self.t0)
        explorados = 0
        while True:
            mejor_ns, mejor_ratio = None, -1.0
            for c in cands:
                ns = self.extender(e, c)
                explorados += 1
                if ns is None:
                    continue
                if self.almuerzo_requerido and not ns.almuerzo_hecho and self.extender(ns, ALMUERZO) is None:
                    continue  # si lo visito ya no llego al almuerzo
                ratio = c.interes / max(ns.t - e.t, 1.0)
                if c.lugar.id in obligatorios:
                    ratio += 1000  # lo que pidio el turista va primero
                if ratio > mejor_ratio:
                    mejor_ns, mejor_ratio = ns, ratio
            if mejor_ns is None and self.almuerzo_requerido and not e.almuerzo_hecho:
                mejor_ns = self.extender(e, ALMUERZO)
            if mejor_ns is None:
                break
            e = mejor_ns
        valido = self.es_final_valido(e, obligatorios)
        return Solucion(e if valido else None, explorados, (time.perf_counter() - t) * 1000)

    # ---------------------------------------------------------------- exacta
    def exacta(self, cands: list[Candidato], obligatorios: set[str]) -> Solucion:
        t = time.perf_counter()
        mejor: list[Estado | None] = [None]
        contador = [0]
        interes_max_almuerzo = max((self.interes_por_id.get(m.id, 0.0) for m in self.mercados), default=0.0)

        def dfs(e: Estado, restantes: tuple[Candidato, ...]):
            contador[0] += 1
            if self.es_final_valido(e, obligatorios) and self.mejor(e, mejor[0]):
                mejor[0] = e
            cota = e.interes + sum(c.interes for c in restantes)
            if self.almuerzo_requerido and not e.almuerzo_hecho:
                cota += interes_max_almuerzo
            if mejor[0] is not None and cota < mejor[0].interes - 1e-9:
                return  # ni visitando todo lo que queda se supera a la mejor
            for i, c in enumerate(restantes):
                ns = self.extender(e, c)
                if ns is not None:
                    dfs(ns, restantes[:i] + restantes[i + 1:])
            if self.almuerzo_requerido and not e.almuerzo_hecho:
                ns = self.extender(e, ALMUERZO)
                if ns is not None:
                    dfs(ns, restantes)

        dfs(Estado(pos=INICIO, t=self.t0), tuple(cands))
        return Solucion(mejor[0], contador[0], (time.perf_counter() - t) * 1000)

    # ----------------------------------------------------------- orquestacion
    def filtrar(self) -> tuple[list[Candidato], list[dict]]:
        """Descarta candidatos que no se pueden programar y explica por que."""
        validos, excluidos = [], []
        for c in self.candidatos:
            l = c.lugar
            motivo = None
            if not l.en_cobertura:
                motivo = "fuera del área cubierta por el grafo peatonal"
            elif c.interes < config.UMBRAL_INTERES and not c.obligatorio:
                motivo = f"interés {c.interes:.2f} menor a {config.UMBRAL_INTERES} (guía §5)"
            elif not l.programable:
                motivo = f"horario no programable: {l.nota_horario}"
            elif not ventanas(l.horario, self.dia):
                motivo = f"cerrado los {NOMBRES_DIA[self.dia]}" + (" (guía §8)" if self.dia == "lun" else "")
            elif self.movilidad_reducida and self._zona_evitar(l):
                motivo = f"accesibilidad: está en {self._zona_evitar(l)} (recomendaciones §6)"
            elif l.tipo == "mercado" and self.almuerzo_requerido:
                continue  # los mercados se usan como lugar de almuerzo (se reporta despues)
            if motivo:
                excluidos.append({"id": l.id, "nombre": l.nombre, "interes": round(c.interes, 3), "motivo": motivo})
            else:
                validos.append(c)
        # Los lugares que pidio el turista se SUMAN a los N mejores: si ocuparan su lugar, sacarian del
        # grupo a otros candidatos antes de optimizar y se quitarian mas paradas de las necesarias.
        validos.sort(key=lambda c: -c.interes)
        pedidos = [c for c in validos if c.obligatorio]
        resto = [c for c in validos if not c.obligatorio]
        top = pedidos + resto[:config.MAX_CANDIDATOS_EXACTO]
        for c in resto[config.MAX_CANDIDATOS_EXACTO:]:
            excluidos.append({"id": c.lugar.id, "nombre": c.lugar.nombre, "interes": round(c.interes, 3),
                              "motivo": f"fuera de los {config.MAX_CANDIDATOS_EXACTO} mejores candidatos"})
        return top, excluidos

    def resolver(self) -> dict:
        top, excluidos = self.filtrar()
        obligatorios = {c.lugar.id for c in top if c.obligatorio}
        no_caben = []
        # Si lo pedido no cabe, se quitan obligatorios empezando por el de menor interes (guia §6)
        while True:
            exacta = self.exacta(top, obligatorios)
            if exacta.estado is not None or not obligatorios:
                break
            quitar = min((c for c in top if c.lugar.id in obligatorios), key=lambda c: c.interes)
            obligatorios.discard(quitar.lugar.id)
            no_caben.append(quitar.lugar.nombre)
        voraz = self.voraz(top, obligatorios)
        sol = exacta.estado
        if sol is None:
            return {"ok": False, "error": "No existe un itinerario factible con esas condiciones "
                                          "(revisa la hora de inicio, el tiempo disponible o el día).",
                    "excluidos": excluidos, "avisos": self.avisos}
        visitados = sol.visitados
        for c in top:
            if c.lugar.id not in visitados:
                excluidos.append({"id": c.lugar.id, "nombre": c.lugar.nombre, "interes": round(c.interes, 3),
                                  "motivo": self._motivo_no_elegido(c)})
        for mk in self.mercados:
            if self.almuerzo_requerido and mk.id not in visitados and mk.id in self.interes_por_id:
                excluidos.append({"id": mk.id, "nombre": mk.nombre, "interes": round(self.interes_por_id[mk.id], 3),
                                  "motivo": "el almuerzo se programó en el mercado más cercano a la ruta"})
        if no_caben:
            self.avisos.append("No caben todos los lugares pedidos. Para que el itinerario quepa se quitó: "
                               + ", ".join(no_caben) + " (los de menor interés, guía §6).")
        if self.almuerzo_requerido is False and self.t0 < FIN_ALMUERZO and self.t_fin > INICIO_ALMUERZO:
            self.avisos.append("El tiempo disponible no deja 45 min libres entre 13:00 y 14:30; no se programó almuerzo.")
        return self._formatear(sol, excluidos, exacta, voraz, len(top))

    def _motivo_no_elegido(self, c: Candidato) -> str:
        abierto_en_recorrido = any(a < self.t_fin and ci > self.t0 for a, ci, _ in ventanas(c.lugar.horario, self.dia))
        if not abierto_en_recorrido:
            return "cerrado durante el horario del recorrido"
        return (f"no cabe en el tiempo disponible (visita {c.lugar.duracion_min} min + caminata); "
                "se priorizaron lugares con más interés")

    # ---------------------------------------------------------------- salida
    def _coords_tramo(self, tramo: dict) -> list[dict]:
        segmentos = []
        for modo, a, b in tramo["pasos"]:
            if modo == "pie":
                camino = self.m[(a, b)][2]
                coords = coordenadas_camino(camino) if camino else []
            else:
                la, lb = self.cat[a], self.cat[b]
                coords = [(la.lat, la.lon), (lb.lat, lb.lon)]
            segmentos.append({"modo": modo, "coords": coords})
        return segmentos

    def _formatear(self, sol: Estado, excluidos, exacta: Solucion, voraz: Solucion, n_cands: int) -> dict:
        paradas = []
        for i, p in enumerate(sol.paradas, start=1):
            l = self.cat[p["id"]]
            paradas.append({
                "orden": i, "id": l.id, "nombre": l.nombre, "tipo": l.tipo,
                "almuerzo": p["almuerzo"],
                "llegada": a_hhmm(p["llegada"]), "inicio": a_hhmm(p["inicio"]), "salida": a_hhmm(p["salida"]),
                "espera_min": round(p["inicio"] - p["llegada"]),
                "visita_min": round(p["salida"] - p["inicio"]),
                "traslado_min": round(p["tramo"]["minutos"]), "traslado_m": round(p["tramo"]["metros"]),
                "modo": p["tramo"]["modo"], "taxi_usd": p["tramo"]["taxi"],
                "interes": round(p["interes"], 3), "precio_usd": 0.0 if p["almuerzo"] else l.precio,
                "lat": l.lat, "lon": l.lon, "direccion": l.direccion, "horario": l.horario_texto,
                "segmentos": self._coords_tramo(p["tramo"]),
            })

        def resumen(s: Solucion):
            if s.estado is None:
                return {"interes": 0, "minutos": 0, "paradas": [], "nodos": s.nodos_explorados, "ms": round(s.ms, 1)}
            return {"interes": round(s.estado.interes, 3), "minutos": round(s.estado.t - self.t0),
                    "paradas": [self.cat[p["id"]].nombre for p in s.estado.paradas],
                    "nodos": s.nodos_explorados, "ms": round(s.ms, 1)}

        return {
            "ok": True,
            "fecha": self.fecha.isoformat(), "dia": NOMBRES_DIA[self.dia],
            "hora_inicio": a_hhmm(self.t0), "hora_limite": a_hhmm(self.t_fin),
            "minutos_disponibles": self.minutos_disponibles,
            "inicio": {"nombre": self.inicio_nombre, "lat": self.inicio_lat, "lon": self.inicio_lon},
            "movilidad_reducida": self.movilidad_reducida,
            "paradas": paradas,
            "hora_fin": a_hhmm(sol.t), "minutos_usados": round(sol.t - self.t0),
            "interes_total": round(sol.interes, 3),
            "costo_entradas_usd": round(sol.costo_entradas, 2), "costo_taxi_usd": round(sol.costo_taxi, 2),
            "km_caminados": round(sum(p["traslado_m"] for p in paradas) / 1000, 2),
            "almuerzo_requerido": self.almuerzo_requerido,
            "excluidos": excluidos,
            "comparacion": {"candidatos_evaluados": n_cands, "exacta": resumen(exacta), "voraz": resumen(voraz),
                            "brecha_interes": round(exacta.interes - voraz.interes, 3)},
            "avisos": self.avisos,
        }
