"""Configuracion central del proyecto Ruta Patrimonial Quito.

Todos los valores que vienen de la base de conocimiento llevan la seccion de origen en el
comentario, para que se pueda verificar contra la guia operativa.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

# --- Modelos (lineamientos, seccion 2) ---
MODELO_LLM = os.getenv("MODELO_LLM", "gemini-3.1-flash-lite")
MODELO_EMBEDDING = os.getenv("MODELO_EMBEDDING", "gemini-embedding-2-preview")
TEMPERATURA = 0  # rutas, reglas y precios deben ser deterministas

# --- Rutas de archivos ---
DIR_BASE_CONOCIMIENTO = BASE_DIR / "base_conocimiento"
ARCHIVO_FICHAS = BASE_DIR / "datos_mapa" / "fichas_atractivos_turisticos.txt"
ARCHIVO_GRAFO = BASE_DIR / "datos_mapa" / "grafo_centro_historico_walk.graphml"
ARCHIVO_HORARIOS_LLM = BASE_DIR / "datos_mapa" / "horarios_llm.json"          # salida del Few Shot
ARCHIVO_HORARIOS_CORRECCIONES = BASE_DIR / "datos_mapa" / "horarios_correcciones.json"  # revision manual
DIR_CHROMA = BASE_DIR / "chroma_db"
DIR_MAPAS = BASE_DIR / "mapas_generados"
DIR_UPLOADS = BASE_DIR / "uploads"
ARCHIVO_REGISTRO = BASE_DIR / "registro_itinerarios.txt"
IMAGEN_PRUEBA = BASE_DIR / "imagenes" / "placa_compania_de_jesus.png"

COLECCION_NORMATIVA = "normativa_ruta_patrimonial"
COLECCION_LUGARES = "lugares_ruta_patrimonial"

# --- RAG (ver experimentos/resultados/top_k.md) ---
TOP_K_NORMATIVA = 3
TOP_K_LUGARES = 5
UMBRAL_DESAMBIGUACION = 0.03   # si top1 - top2 < esto, se pregunta cual es
UMBRAL_LUGAR_EXISTE = 0.55     # similitud minima para afirmar que un lugar esta en las fichas
UMBRAL_FUZZY = 85              # rapidfuzz (0-100) para nombres populares y errores de escritura

# --- Guia operativa ---
# Seccion 2: velocidades a pie
VELOCIDAD_LLANO_KMH = 3.5
VELOCIDAD_PENDIENTE_KMH = 2.5
# Zonas con pendiente (seccion 2). Centros y radios aproximados, trazados a mano sobre OSM.
ZONAS_PENDIENTE = {
    "El Panecillo": (-0.2290, -78.5187, 420),
    "San Juan": (-0.2120, -78.5115, 350),
    "La Loma Grande": (-0.2265, -78.5085, 250),
    "El Itchimbía": (-0.2205, -78.5010, 400),
}
# Recomendaciones seccion 6: para movilidad reducida se evita La Ronda y las subidas a San Juan
ZONAS_EVITAR_MOVILIDAD_REDUCIDA = {
    "La Ronda": (-0.2253, -78.5133, 130),
    **ZONAS_PENDIENTE,
}

# Seccion 3 (duracion) y seccion 4 (precio por persona, USD)
TIPOS_LUGAR = {
    "iglesia":       {"duracion": 30, "precio": 5.00, "etiqueta": "Iglesia o convento"},
    "museo_pequeno": {"duracion": 40, "precio": 3.00, "etiqueta": "Museo pequeño o casa museo"},
    "museo_grande":  {"duracion": 75, "precio": 4.00, "etiqueta": "Museo grande"},
    "plaza":         {"duracion": 15, "precio": 0.00, "etiqueta": "Plaza"},
    "mercado":       {"duracion": 45, "precio": 0.00, "etiqueta": "Mercado"},
    "basilica":      {"duracion": 60, "precio": 3.00, "etiqueta": "Basílica (torres)"},
    "panecillo":     {"duracion": 45, "precio": 0.00, "etiqueta": "Mirador El Panecillo"},
    # No aparecen en la guia: se asimilan a museo pequeno (supuesto documentado en el README)
    "centro_cultural": {"duracion": 40, "precio": 3.00, "etiqueta": "Centro cultural (asimilado a museo pequeño)"},
    "teatro":        {"duracion": 30, "precio": 0.00, "etiqueta": "Teatro (precio no definido en la guía)"},
    "otro":          {"duracion": 30, "precio": 0.00, "etiqueta": "Otro atractivo (no definido en la guía)"},
}
# Museos grandes que la guia nombra explicitamente (seccion 3)
MUSEOS_GRANDES_IDS = {"ATR-018", "ATR-004", "ATR-009", "ATR-211", "ATR-031"}

# Seccion 5
UMBRAL_INTERES = 0.35

# Seccion 6
ALMUERZO_DESDE = "13:00"
ALMUERZO_HASTA = "14:30"
ALMUERZO_MIN = 45
MAX_MUSEOS_GRANDES_SEGUIDOS = 2

# Seccion 7
PANECILLO_ID = "ATR-008"
TAXI_ORIGEN_ID = "ATR-150"  # Plaza de Santo Domingo
TAXI_MINUTOS = 10
TAXI_COSTO = 3.00

# Fuerza bruta: cuantos candidatos como maximo (enunciado: 8-10)
MAX_CANDIDATOS_EXACTO = 10

# Radio maximo para considerar que una ficha esta cubierta por el grafo peatonal
RADIO_COBERTURA_M = 150

# Observabilidad (bonus): PHOENIX=1 en .env para enviar trazas a Phoenix (puerto PHOENIX_PORT)
PHOENIX_ACTIVO = os.getenv("PHOENIX", "0") == "1"
PHOENIX_PORT = int(os.getenv("PHOENIX_PORT", "6300"))
PHOENIX_ENDPOINT = f"http://localhost:{PHOENIX_PORT}/v1/traces"

for _d in (DIR_MAPAS, DIR_UPLOADS):
    _d.mkdir(exist_ok=True)
