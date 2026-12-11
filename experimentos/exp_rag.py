"""Clases 4 y 5 — experimentos de top_k y de fallos de la busqueda semantica.

Uso: python -m experimentos.exp_rag
"""
import time

import numpy as np

from agentes.lugares import buscar_lugar, get_vs_lugares, puntuar_interes
from agentes.normativa import recuperar
from core.catalogo import get_catalogo
from experimentos.util import guardar_md

G, R = "Guía Operativa de Visitas", "Recomendaciones al Visitante"
PREGUNTAS_NORMATIVA = [
    ("¿Puedo usar flash dentro de la iglesia?", [(R, 4)]),
    ("¿Cuánto cuesta la entrada a un museo grande?", [(G, 4)]),
    ("¿Cuánto dura la visita a una iglesia?", [(G, 3)]),
    ("¿Se puede subir caminando al Panecillo?", [(G, 7)]),
    ("¿Los museos abren los lunes?", [(G, 8)]),
    ("¿Qué datos necesito para reservar un itinerario?", [(G, 9)]),
    ("¿A qué velocidad se camina en las subidas?", [(G, 2)]),
    ("¿Puedo entrar con mi perro a la iglesia?", [(R, 7)]),
    ("¿Qué ropa debo usar para entrar a una iglesia?", [(R, 3)]),
    ("Voy en silla de ruedas, ¿qué lugares me recomiendan?", [(R, 6)]),
    ("¿Qué platos típicos puedo probar?", [(R, 8)]),
    ("¿Cuánto tiempo se reserva para almorzar?", [(G, 6)]),
    ("Me siento mareado por la altura, ¿qué hago?", [(R, 1)]),
    ("¿Cuánto cuesta y cuánto dura la visita a un museo grande?", [(G, 3), (G, 4)]),
    ("Voy en silla de ruedas y con mi perro, ¿a dónde puedo entrar?", [(R, 6), (R, 7)]),
]

CONSULTAS_LUGARES = [
    ("Iglesia de la Compañía de Jesús", "ATR-085"), ("museo de arte colonial", "ATR-011"),
    ("mercado central", "ATR-130"), ("Basílica del Voto Nacional", "ATR-051"),
    ("museo del agua", "ATR-031"), ("casa de Manuela Sáenz", "ATR-016"),
    ("Catedral de Quito", "ATR-091"), ("Plaza Grande", "ATR-148"),
    ("museo de la ciudad", "ATR-018"), ("centro cultural metropolitano", "ATR-004"),
    ("virgen del panecillo", "ATR-008"), ("convento de San Francisco", "ATR-094"),
]

FALLOS = [
    ("la Compañía", "ATR-085", "Nombre popular corto"),
    ("Compania de Jesus", "ATR-085", "Sin tildes"),
    ("Panesillo", "ATR-008", "Error de escritura"),
    ("El Voto Nacional", "ATR-051", "Nombre popular"),
    ("CCM", "ATR-004", "Sigla"),
    ("Santo Domingo", None, "Nombre compartido (iglesia, plaza y museo)"),
    ("museo de la defensa", None, "Nombre compartido (dos museos)"),
    ("mejor hotel del centro", None, "No existe en las fichas"),
]


def exp_top_k_normativa(ks=(1, 2, 3, 5)):
    filas = []
    for k in ks:
        aciertos, rr, sims, t = 0, 0.0, [], time.perf_counter()
        for pregunta, esperadas in PREGUNTAS_NORMATIVA:
            res = recuperar(pregunta, k=k)
            encontrados = [(c["documento"], c["seccion"]) for c in res]
            aciertos += all(e in encontrados for e in esperadas)
            pos = [encontrados.index(e) + 1 for e in esperadas if e in encontrados]
            rr += 1 / min(pos) if pos else 0
            sims.append(res[0]["similitud"])
        n = len(PREGUNTAS_NORMATIVA)
        filas.append(f"| {k} | {aciertos}/{n} ({aciertos / n:.0%}) | {rr / n:.2f} | {np.mean(sims):.3f} | "
                     f"{(time.perf_counter() - t) / n * 1000:.0f} ms |")
    return filas


def exp_top_k_lugares(ks=(1, 3, 5, 8)):
    vs = get_vs_lugares()
    resultados = {q: [d.metadata["id"] for d, _ in vs.similarity_search_with_score(q, k=max(ks))]
                  for q, _ in CONSULTAS_LUGARES}
    filas = []
    for k in ks:
        aciertos = sum(esperado in resultados[q][:k] for q, esperado in CONSULTAS_LUGARES)
        filas.append(f"| {k} | {aciertos}/{len(CONSULTAS_LUGARES)} ({aciertos / len(CONSULTAS_LUGARES):.0%}) |")
    return filas


def exp_fallos():
    cat = get_catalogo()
    filas = []
    for consulta, esperado, caso in FALLOS:
        sem = buscar_lugar(consulta, solo_semantica=True)
        hib = buscar_lugar(consulta)
        top = (sem.get("lugares") or sem.get("mas_parecidos") or [{}])
        s1 = top[0]
        gap = (top[0].get("similitud", 0) - top[1].get("similitud", 0)) if len(top) > 1 else None

        def describe(r):
            ls = r.get("lugares", [])
            if r["estado"] == "encontrado":
                ok = "✅" if esperado and ls[0]["id"] == esperado else ("❌" if esperado else "⚠️")
                return f"{ok} {ls[0]['nombre']}"
            if r["estado"] == "ambiguo":
                return f"{'✅' if esperado is None else '❓'} ambiguo: " + " / ".join(l["nombre"] for l in ls[:3])
            return f"{'✅' if esperado is None else '❌'} no encontrado"

        filas.append(f"| {consulta} | {caso} | {s1.get('nombre', '-')} ({s1.get('similitud', 0):.3f})"
                     f"{f', brecha {gap:.3f}' if gap is not None else ''} | {describe(sem)} | {describe(hib)} ({hib['metodo']}) |")
    return filas


def exp_negacion():
    """Meter la negacion dentro del texto embebido acerca los teatros en vez de alejarlos."""
    cat = get_catalogo()
    teatros = [i for i, l in cat.items() if l.tipo == "teatro" and l.en_cobertura]
    cobertura = [i for i, l in cat.items() if l.en_cobertura]
    filas = []
    for texto in ["historia colonial y arte religioso",
                  "historia colonial y arte religioso, no me interesan los teatros"]:
        p = puntuar_interes(texto)
        orden = sorted(cobertura, key=lambda i: -p[i])
        for t in teatros:
            filas.append(f"| {texto} | {cat[t].nombre} | {p[t]:.3f} | {orden.index(t) + 1} de {len(orden)} |")
    return filas


def main():
    md = f"""# Experimentos de RAG: top_k y fallos semánticos (Clases 4 y 5)

Embeddings: `gemini-embedding-2-preview` · Chroma con métrica coseno.

## top_k de la normativa ({len(PREGUNTAS_NORMATIVA)} preguntas con la sección esperada)

Acierto = todas las secciones necesarias están entre las k recuperadas (2 preguntas necesitan dos secciones).

| top_k | Acierto | MRR | Similitud top-1 media | Tiempo por consulta |
|---:|---:|---:|---:|---:|
{chr(10).join(exp_top_k_normativa())}

## top_k de lugares ({len(CONSULTAS_LUGARES)} consultas, sólo búsqueda semántica)

| top_k | El lugar correcto está entre los k |
|---:|---:|
{chr(10).join(exp_top_k_lugares())}

## Fallos de la búsqueda semántica y su mitigación

La columna "semántica" usa sólo Chroma (top-1 y desambiguación si la brecha top1-top2 es menor a 0,03).
La columna "híbrida" es la que usa el agente: nombre/alias exacto sin tildes → coincidencia difusa por
tokens (rapidfuzz) → semántica.

| Consulta | Caso | Top-1 semántico | Resultado semántico | Resultado híbrido |
|---|---|---|---|---|
{chr(10).join(exp_fallos())}

## Negación dentro del embedding

| Texto embebido | Teatro | Similitud | Puesto en el ranking |
|---|---|---:|---:|
{chr(10).join(exp_negacion())}

Agregar "no me interesan los teatros" al texto **sube** la similitud de los teatros, porque el embedding
captura el tema ("teatros") y no la negación. Por eso la tool `recomendar_lugares` recibe los gustos en
positivo y las exclusiones en una lista aparte, que se filtra por tipo y nombre.

## Escala de similitud de este modelo

Con `gemini-embedding-2-preview` todas las fichas del área quedan entre ~0,55 y ~0,76 para los gustos del
escenario, y una consulta sin relación ("mejor hotel del centro") llega a ~0,49. El umbral de la guía
(0,35, §5) se aplica tal como está escrito, pero con este modelo no descarta ningún lugar: lo que decide
la recomendación es el **orden** del ranking. Para afirmar que un lugar existe en las fichas se usa un
umbral calibrado de 0,55.
"""
    guardar_md("rag_top_k_y_fallos.md", md)


if __name__ == "__main__":
    main()
