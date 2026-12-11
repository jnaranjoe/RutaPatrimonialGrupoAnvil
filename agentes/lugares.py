"""Agente 2 — Lugares: ubicar un lugar mencionado y recomendar segun los gustos del turista.

Busqueda HIBRIDA (mitigacion de fallos semanticos, Clase 4):
  1. nombre o alias exacto (sin tildes)        -> "la Compañía", "Compania de Jesus"
  2. coincidencia difusa por tokens (rapidfuzz) -> detecta nombres compartidos ("Santo Domingo")
  3. similitud coseno con Chroma               -> descripciones y errores de escritura ("Panesillo")
"""
from functools import lru_cache

import numpy as np
from rapidfuzz import fuzz, process

from core import config
from core.catalogo import get_catalogo, normalizar
from core.llm import get_embeddings


@lru_cache(maxsize=1)
def get_vs_lugares():
    from langchain_chroma import Chroma
    return Chroma(collection_name=config.COLECCION_LUGARES, embedding_function=get_embeddings(),
                  persist_directory=str(config.DIR_CHROMA), collection_metadata={"hnsw:space": "cosine"})


@lru_cache(maxsize=1)
def _matriz_embeddings():
    """Embeddings de todas las fichas (ya calculados en Chroma) para puntuar el interes de todas."""
    data = get_vs_lugares()._collection.get(include=["embeddings"])
    E = np.array(data["embeddings"], dtype=float)
    return data["ids"], E / np.linalg.norm(E, axis=1, keepdims=True)


@lru_cache(maxsize=1)
def _nombres():
    nombres = {}
    for l in get_catalogo().values():
        for n in [l.nombre, *l.alias]:
            nombres[normalizar(n)] = l.id
    return nombres


def _ficha_corta(lugar, similitud=None) -> dict:
    d = {"id": lugar.id, "nombre": lugar.nombre, "tipo": lugar.tipo, "parroquia": lugar.parroquia,
         "direccion": lugar.direccion, "horario": lugar.horario_texto, "lat": lugar.lat, "lon": lugar.lon,
         "duracion_min": lugar.duracion_min, "precio_usd": lugar.precio,
         "admite_mascotas": lugar.admite_mascotas, "en_area_de_rutas": lugar.en_cobertura}
    if similitud is not None:
        d["similitud"] = round(float(similitud), 3)
    return d


def buscar_lugar(consulta: str, k: int = config.TOP_K_LUGARES, solo_semantica: bool = False) -> dict:
    """Devuelve {"estado": encontrado|ambiguo|no_encontrado, "metodo", "lugares": [...]}."""
    cat = get_catalogo()
    q = normalizar(consulta)
    if not solo_semantica:
        # 1. nombre o alias exacto
        if q in _nombres():
            return {"estado": "encontrado", "metodo": "nombre exacto o alias",
                    "lugares": [_ficha_corta(cat[_nombres()[q]])]}
        # 2. difusa por tokens: si varios lugares contienen el texto, es ambiguo
        coincidencias = process.extract(q, list(_nombres()), scorer=fuzz.token_set_ratio, limit=8)
        ids = []
        for nombre, puntaje, _ in coincidencias:
            if puntaje >= 90 and len(q) >= 4 and _nombres()[nombre] not in ids:
                ids.append(_nombres()[nombre])
        if len(ids) == 1:
            return {"estado": "encontrado", "metodo": "coincidencia difusa", "lugares": [_ficha_corta(cat[ids[0]])]}
        if len(ids) > 1:
            return {"estado": "ambiguo", "metodo": "coincidencia difusa",
                    "mensaje": "Varios lugares de las fichas tienen ese nombre; pregunta al turista cuál es.",
                    "lugares": [_ficha_corta(cat[i]) for i in ids]}
    # 3. semantica (Chroma, metrica coseno)
    resultados = get_vs_lugares().similarity_search_with_score(consulta, k=k)
    lugares = [_ficha_corta(cat[d.metadata["id"]], 1 - dist) for d, dist in resultados]
    if not lugares or lugares[0]["similitud"] < config.UMBRAL_LUGAR_EXISTE:
        return {"estado": "no_encontrado", "metodo": "semantica",
                "mensaje": "Ese lugar no está en las fichas de atractivos. No inventes uno.",
                "mas_parecidos": lugares[:2]}
    if len(lugares) > 1 and lugares[0]["similitud"] - lugares[1]["similitud"] < config.UMBRAL_DESAMBIGUACION:
        return {"estado": "ambiguo", "metodo": "semantica",
                "mensaje": "Dos lugares tienen similitud parecida; pregunta al turista cuál es.",
                "lugares": lugares[:3]}
    return {"estado": "encontrado", "metodo": "semantica", "lugares": lugares[:1], "alternativas": lugares[1:3]}


def _coincide_exclusion(lugar, exclusiones: list[str]) -> bool:
    texto = normalizar(f"{lugar.nombre} {lugar.tipo} {config.TIPOS_LUGAR[lugar.tipo]['etiqueta']}")
    for e in exclusiones:
        for palabra in normalizar(e).split():
            raiz = palabra[:-2] if palabra.endswith("es") and len(palabra) > 5 else palabra.rstrip("s")
            if len(raiz) >= 4 and raiz in texto:
                return True
    return False


def puntuar_interes(gustos: str) -> dict[str, float]:
    """Similitud coseno gustos <-> descripcion para TODAS las fichas (guia §5)."""
    ids, E = _matriz_embeddings()
    v = np.array(get_embeddings().embed_query(gustos), dtype=float)
    sims = E @ (v / np.linalg.norm(v))
    return {i: float(s) for i, s in zip(ids, sims)}


def recomendar(gustos: str, excluir: list[str] | None = None, cantidad: int = 12) -> dict:
    """Ranking de lugares del area de rutas segun los gustos. Las exclusiones se filtran aparte:
    meter "no me interesan los teatros" en el texto del embedding acercaria los teatros (Clase 4)."""
    cat = get_catalogo()
    excluir = excluir or []
    puntajes = puntuar_interes(gustos)
    ranking, excluidos = [], []
    for fid, s in sorted(puntajes.items(), key=lambda x: -x[1]):
        l = cat[fid]
        if not l.en_cobertura:
            continue
        if _coincide_exclusion(l, excluir):
            excluidos.append(l.nombre)
            continue
        ranking.append({"id": fid, "nombre": l.nombre, "tipo": l.tipo, "interes": round(s, 3),
                        "recomendable": s >= config.UMBRAL_INTERES})
    return {"gustos": gustos, "excluir": excluir, "puntajes": puntajes,
            "ranking": ranking, "excluidos_por_preferencia": excluidos, "top": ranking[:cantidad]}
