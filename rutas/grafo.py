"""Grafo peatonal: carga, tiempos por arista (seccion 2 de la guia) y caminos minimos con Dijkstra."""
from functools import lru_cache

import networkx as nx
import osmnx as ox

from core import config
from core.catalogo import haversine_m, zona_de

PENALIZACION_MOVILIDAD = 20  # multiplica el peso de las aristas en zonas a evitar (no las prohibe)


@lru_cache(maxsize=1)
def get_grafo():
    G = ox.load_graphml(config.ARCHIVO_GRAFO)
    for u, v, k, d in G.edges(keys=True, data=True):
        lat = (G.nodes[u]["y"] + G.nodes[v]["y"]) / 2
        lon = (G.nodes[u]["x"] + G.nodes[v]["x"]) / 2
        pendiente = zona_de(lat, lon, config.ZONAS_PENDIENTE) is not None
        vel = config.VELOCIDAD_PENDIENTE_KMH if pendiente else config.VELOCIDAD_LLANO_KMH
        minutos = d["length"] / 1000 / vel * 60
        d["minutos"] = minutos
        evitar = zona_de(lat, lon, config.ZONAS_EVITAR_MOVILIDAD_REDUCIDA) is not None
        d["peso_movilidad"] = minutos * (PENALIZACION_MOVILIDAD if evitar else 1)
    return G


def nodo_cercano(lat: float, lon: float) -> tuple[int, float]:
    """Nodo mas cercano y distancia en metros (para validar que el punto este cubierto)."""
    G = get_grafo()
    n = ox.distance.nearest_nodes(G, lon, lat)
    return int(n), haversine_m(lat, lon, G.nodes[n]["y"], G.nodes[n]["x"])


def caminos_desde(origen: int, destinos: set[int], movilidad_reducida: bool = False):
    """Dijkstra desde un nodo. Devuelve {destino: (minutos_reales, metros, camino)}."""
    G = get_grafo()
    peso = "peso_movilidad" if movilidad_reducida else "minutos"
    _, caminos = nx.single_source_dijkstra(G, origen, weight=peso)
    salida = {}
    for d in destinos:
        if d not in caminos:
            continue
        camino = caminos[d]
        minutos = metros = 0.0
        for u, v in zip(camino[:-1], camino[1:]):
            arista = min(G[u][v].values(), key=lambda e: e[peso])
            minutos += arista["minutos"]
            metros += arista["length"]
        salida[d] = (minutos, metros, camino)
    return salida


def coordenadas_camino(camino: list[int]) -> list[tuple[float, float]]:
    G = get_grafo()
    return [(G.nodes[n]["y"], G.nodes[n]["x"]) for n in camino]
