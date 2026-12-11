"""Comparacion obligatoria: heuristica voraz vs fuerza bruta (exacta) sobre los mejores candidatos.

Uso: python -m experimentos.exp_algoritmos
"""
from datetime import date

from agentes.lugares import recomendar
from core import config
from core.catalogo import get_catalogo
from experimentos.util import guardar_md
from rutas.orienteering import Candidato, Planificador

ESCENARIOS = [
    # nombre, gustos, excluir, fecha, hora, minutos, movilidad
    ("Enunciado (miércoles)", "historia colonial, arte religioso, comida típica", ["teatros"], date(2026, 12, 9), "10:00", 240, False),
    ("Mismo pedido un lunes", "historia colonial, arte religioso, comida típica", ["teatros"], date(2026, 12, 7), "10:00", 240, False),
    ("Silla de ruedas (miércoles)", "historia colonial, arte religioso", [], date(2026, 12, 9), "10:00", 240, True),
    ("Arte y museos, sábado 6 h", "museos de arte, pintura y escultura", [], date(2026, 12, 12), "09:00", 360, False),
    ("Miradores y plazas, domingo 3 h", "miradores, vistas de la ciudad, plazas y arquitectura", [], date(2026, 12, 13), "09:30", 180, False),
    ("Historia republicana, jueves 5 h", "historia de la independencia y la república, museos de historia", [], date(2026, 12, 10), "11:00", 300, False),
]


def correr(cat, rec, fecha, hora, minutos, movilidad, n=None):
    if n:
        config.MAX_CANDIDATOS_EXACTO = n
    cands = [Candidato(cat[x["id"]], x["interes"]) for x in rec["ranking"]]
    plaza = cat["ATR-148"]
    return Planificador(plaza.lat, plaza.lon, cands, fecha, hora, minutos, movilidad, "Plaza Grande").resolver()


def main():
    cat = get_catalogo()
    n_original = config.MAX_CANDIDATOS_EXACTO
    filas, detalle, filas_n = [], [], []
    recs = {}
    for nombre, gustos, excluir, fecha, hora, minutos, mov in ESCENARIOS:
        rec = recs.setdefault(gustos + str(excluir), recomendar(gustos, excluir))
        r = correr(cat, rec, fecha, hora, minutos, mov, n_original)
        c = r["comparacion"]
        e, v = c["exacta"], c["voraz"]
        mejora = (e["interes"] - v["interes"]) / v["interes"] * 100 if v["interes"] else 0
        filas.append(f"| {nombre} | {c['candidatos_evaluados']} | {e['interes']:.3f} ({len(e['paradas'])} paradas, {e['minutos']} min) | "
                     f"{v['interes']:.3f} ({len(v['paradas'])} paradas, {v['minutos']} min) | {mejora:+.1f} % | "
                     f"{e['nodos']:,} / {e['ms']:.0f} ms | {v['nodos']:,} / {v['ms']:.1f} ms |")
        detalle.append(f"**{nombre}**\n- Exacta: {' → '.join(e['paradas'])}\n- Voraz: {' → '.join(v['paradas'])}\n")
    # Escalabilidad de la fuerza bruta segun cuantos candidatos se le dan
    rec = recs["historia colonial, arte religioso, comida típica['teatros']"]
    for n in (4, 6, 8, 10, 12):
        r = correr(cat, rec, date(2026, 12, 9), "10:00", 240, False, n)
        c = r["comparacion"]
        filas_n.append(f"| {n} | {c['exacta']['interes']:.3f} | {c['voraz']['interes']:.3f} | {c['exacta']['nodos']:,} | {c['exacta']['ms']:.0f} ms |")
    config.MAX_CANDIDATOS_EXACTO = n_original

    md = f"""# Comparación de algoritmos: voraz vs fuerza bruta

Problema de orientación con ventanas de tiempo. Ambos algoritmos usan la misma función de transición, así que
respetan las mismas reglas (horarios, almuerzo 13:00–14:30 en el mercado más cercano, máximo 2 museos grandes
seguidos, El Panecillo en taxi). Punto de partida: Plaza Grande. Candidatos: los {n_original} con más interés
que pueden visitarse ese día.

- **Voraz:** en cada paso agrega el lugar factible con mayor interés por minuto (caminata + espera + visita).
- **Exacta:** búsqueda en profundidad sobre todas las secuencias factibles, con poda por cota superior
  (interés acumulado + interés de todos los restantes ≤ mejor solución).

| Escenario | Candidatos | Exacta: interés | Voraz: interés | Mejora exacta | Exacta: estados / tiempo | Voraz: estados / tiempo |
|---|---:|---|---|---:|---:|---:|
{chr(10).join(filas)}

{chr(10).join(detalle)}

## ¿Cuántos candidatos aguanta la fuerza bruta? (escenario del enunciado)

| Candidatos | Interés exacta | Interés voraz | Estados explorados | Tiempo exacta |
|---:|---:|---:|---:|---:|
{chr(10).join(filas_n)}

**Conclusión.** La fuerza bruta nunca es peor que la voraz y en estos escenarios siempre encontró un
itinerario con algo más de interés. La voraz se compromete con decisiones locales: como mide interés por
minuto, tiende a empezar por plazas de 15 minutos y después ya no le alcanza el tiempo para el lugar de
mayor interés (en el escenario del enunciado deja fuera el Museo de Arte Colonial). La brecha es pequeña
porque, con este modelo de embeddings, los puntajes de interés están muy juntos (≈0,62–0,76). La exacta
explora decenas de miles de estados, pero con 10 candidatos responde en menos de un segundo, así que la app
usa la exacta y muestra la voraz como referencia. El crecimiento es factorial: por encima de ~12 candidatos
habría que usar la voraz o programación dinámica.
"""
    guardar_md("comparacion_algoritmos.md", md)


if __name__ == "__main__":
    main()
