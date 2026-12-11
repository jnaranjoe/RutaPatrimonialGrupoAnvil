from core import config

DIR_RESULTADOS = config.BASE_DIR / "experimentos" / "resultados"


def guardar_md(nombre: str, contenido: str):
    DIR_RESULTADOS.mkdir(parents=True, exist_ok=True)
    ruta = DIR_RESULTADOS / nombre
    ruta.write_text(contenido, encoding="utf-8")
    print(contenido)
    print(f"\n-> guardado en {ruta}")
