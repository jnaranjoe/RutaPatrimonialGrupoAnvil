"""Catalogo de atractivos: une la ficha del geoportal con el tipo (seccion 3-4 de la guia),
el horario normalizado y la cobertura del grafo peatonal.

Es la fuente de verdad para coordenadas, duraciones, precios y horarios: las tools nunca
confian en valores numericos que venga escribiendo el LLM.
"""
import json
import math
import unicodedata
from dataclasses import asdict, dataclass, field
from functools import lru_cache

from core import config


def normalizar(texto: str) -> str:
    """minusculas y sin tildes (para comparar nombres)."""
    t = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn").strip()


def haversine_m(lat1, lon1, lat2, lon2) -> float:
    r = 6371000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def zona_de(lat: float, lon: float, zonas: dict) -> str | None:
    for nombre, (zlat, zlon, radio) in zonas.items():
        if haversine_m(lat, lon, zlat, zlon) <= radio:
            return nombre
    return None


def leer_fichas_crudas() -> list[dict]:
    """Patron de la seccion 9.1 de los lineamientos: un dict por ficha separada por ---."""
    texto = config.ARCHIVO_FICHAS.read_text(encoding="utf-8")
    fichas = []
    for bloque in texto.split("---\n")[1:]:
        campos = dict(l.split(": ", 1) for l in bloque.strip().splitlines() if ": " in l)
        if "LATITUD" in campos:
            fichas.append(campos)
    return fichas


def clasificar_tipo(ficha: dict) -> str:
    """Tipo de lugar segun la seccion 3 de la guia operativa."""
    fid, n = ficha["ID"], normalizar(ficha["Nombre"])
    if fid == config.PANECILLO_ID:
        return "panecillo"
    if "basilica" in n:
        return "basilica"
    if fid in config.MUSEOS_GRANDES_IDS:
        return "museo_grande"
    if n.startswith("plaza"):
        return "plaza"
    if n.startswith("mercado"):
        return "mercado"
    if n.startswith(("iglesia", "convento", "catedral", "capilla", "santuario")):
        return "iglesia"
    if "museo" in n:
        return "museo_pequeno"
    if n.startswith("teatro"):
        return "teatro"
    if n.startswith(("centro cultural", "centro de arte")):
        return "centro_cultural"
    return "otro"


# Nombres populares que la busqueda semantica no resuelve bien (Clase 4, ver experimentos)
ALIAS = {
    "ATR-085": ["la compañía", "compañía de jesús", "iglesia de la compañía de jesús", "la compania"],
    "ATR-008": ["el panecillo", "virgen del panecillo", "la virgen de quito"],
    "ATR-051": ["la basílica", "voto nacional", "basílica del voto"],
    "ATR-091": ["la catedral", "catedral de quito"],
    "ATR-094": ["iglesia de san francisco", "iglesia san francisco"],
    "ATR-148": ["plaza de la independencia", "palacio de carondelet"],
    "ATR-130": ["mercado central"],
    "ATR-131": ["mercado san francisco"],
    "ATR-031": ["yaku", "museo del agua"],
    "ATR-211": ["casa del alabado", "museo del alabado"],
    "ATR-004": ["ccm", "centro cultural metropolitano"],
}


@dataclass
class Lugar:
    id: str
    nombre: str
    categoria: str
    parroquia: str
    descripcion: str
    direccion: str
    horario_texto: str
    admite_mascotas: bool
    lat: float
    lon: float
    tipo: str
    duracion_min: int
    precio: float
    horario: dict | None = None     # {"lun": [[abre, cierra, ultimo_ingreso]], ...}
    programable: bool = True
    nota_horario: str = ""
    nodo: int | None = None
    en_cobertura: bool = False
    zona_pendiente: str | None = None
    alias: list[str] = field(default_factory=list)

    def texto_embedding(self) -> str:
        """Lo que se embebe en Chroma. SIN coordenadas (van en la metadata)."""
        return (f"{self.nombre}. Tipo: {config.TIPOS_LUGAR[self.tipo]['etiqueta']}. "
                f"Categoria: {self.categoria}. Parroquia: {self.parroquia}. {self.descripcion}")

    def a_dict(self) -> dict:
        return asdict(self)

    def enlace_maps(self) -> str:
        return f"https://www.google.com/maps?q={self.lat:.6f},{self.lon:.6f}"


def _cargar_horarios() -> dict:
    horarios = {}
    if config.ARCHIVO_HORARIOS_LLM.exists():
        horarios = json.loads(config.ARCHIVO_HORARIOS_LLM.read_text(encoding="utf-8"))
    if config.ARCHIVO_HORARIOS_CORRECCIONES.exists():
        correcciones = json.loads(config.ARCHIVO_HORARIOS_CORRECCIONES.read_text(encoding="utf-8"))
        for fid, corr in correcciones.items():
            if fid.startswith("_"):
                continue
            horarios.setdefault(fid, {}).update(corr)
    return horarios


@lru_cache(maxsize=1)
def get_catalogo() -> dict[str, Lugar]:
    """Catalogo completo indexado por ID. Carga el grafo para calcular la cobertura."""
    import osmnx as ox

    from rutas.grafo import get_grafo

    G = get_grafo()
    horarios = _cargar_horarios()
    fichas = leer_fichas_crudas()
    nodos = ox.distance.nearest_nodes(G, [float(f["LONGITUD"]) for f in fichas],
                                      [float(f["LATITUD"]) for f in fichas])
    catalogo = {}
    for f, nodo in zip(fichas, nodos):
        tipo = clasificar_tipo(f)
        lat, lon = float(f["LATITUD"]), float(f["LONGITUD"])
        h = horarios.get(f["ID"], {})
        dist_nodo = haversine_m(lat, lon, G.nodes[nodo]["y"], G.nodes[nodo]["x"])
        catalogo[f["ID"]] = Lugar(
            id=f["ID"], nombre=f["Nombre"].strip(), categoria=f.get("Categoría", ""),
            parroquia=f.get("Parroquia", ""), descripcion=f.get("Descripción", ""),
            direccion=f.get("Dirección", ""), horario_texto=f.get("Horario", ""),
            admite_mascotas=normalizar(f.get("Admite mascotas", "")).startswith("si"),
            lat=lat, lon=lon, tipo=tipo,
            duracion_min=config.TIPOS_LUGAR[tipo]["duracion"],
            precio=config.TIPOS_LUGAR[tipo]["precio"],
            horario=h.get("semana"), programable=h.get("programable", False) if h else False,
            nota_horario=h.get("nota", "Horario aun no normalizado") if h else "Horario aun no normalizado",
            nodo=int(nodo), en_cobertura=dist_nodo <= config.RADIO_COBERTURA_M,
            zona_pendiente=zona_de(lat, lon, config.ZONAS_PENDIENTE),
            alias=ALIAS.get(f["ID"], []),
        )
    return catalogo


def buscar_por_nombre_exacto(nombre: str) -> Lugar | None:
    """Coincidencia por nombre o alias normalizado (sin tildes)."""
    n = normalizar(nombre)
    for lugar in get_catalogo().values():
        if normalizar(lugar.nombre) == n or n in (normalizar(a) for a in lugar.alias):
            return lugar
    return None


def mercados_en_cobertura() -> list[Lugar]:
    return [l for l in get_catalogo().values() if l.tipo == "mercado" and l.en_cobertura]
