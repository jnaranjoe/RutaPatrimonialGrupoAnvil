"""Construye las DOS colecciones de Chroma (persistentes en chroma_db/):

1. normativa: un chunk por seccion numerada de cada documento de base_conocimiento/ (Clase 5)
2. lugares:   un chunk por ficha; lat/lon y demas datos en la METADATA, no en el texto (lineamientos §1)

Uso:  python -m ingesta.construir_bases            (solo construye lo que falte)
      python -m ingesta.construir_bases --forzar   (borra y reconstruye)
"""
import re
import sys

from core import config
from core.catalogo import get_catalogo
from core.llm import get_embeddings

METRICA = {"hnsw:space": "cosine"}


def chunkear_por_seccion(texto: str) -> list[tuple[int, str, str]]:
    """[(numero, titulo, texto)] — mismo patron de la practica 6 (regex ^N. al inicio de linea)."""
    cabeceras = list(re.finditer(r"^(\d+)\.\s+(.+)$", texto, flags=re.MULTILINE))
    chunks = []
    for i, m in enumerate(cabeceras):
        fin = cabeceras[i + 1].start() if i + 1 < len(cabeceras) else len(texto)
        chunks.append((int(m.group(1)), m.group(2).strip(), texto[m.start():fin].strip()))
    return chunks


def nombre_documento(ruta) -> str:
    return {"01": "Guía Operativa de Visitas", "02": "Recomendaciones al Visitante"}.get(
        ruta.stem[:2], ruta.stem.replace("_", " "))


def _coleccion(nombre: str, forzar: bool):
    from langchain_chroma import Chroma
    vs = Chroma(collection_name=nombre, embedding_function=get_embeddings(),
                persist_directory=str(config.DIR_CHROMA), collection_metadata=METRICA)
    if forzar:
        vs.delete_collection()
        vs = Chroma(collection_name=nombre, embedding_function=get_embeddings(),
                    persist_directory=str(config.DIR_CHROMA), collection_metadata=METRICA)
    return vs


def construir_normativa(forzar: bool = False):
    vs = _coleccion(config.COLECCION_NORMATIVA, forzar)
    if vs._collection.count() > 0:
        print(f"normativa: ya existe ({vs._collection.count()} chunks)")
        return vs
    textos, metas, ids = [], [], []
    for ruta in sorted(config.DIR_BASE_CONOCIMIENTO.glob("*.txt")):
        doc = nombre_documento(ruta)
        for num, titulo, texto in chunkear_por_seccion(ruta.read_text(encoding="utf-8")):
            textos.append(texto)
            metas.append({"documento": doc, "archivo": ruta.name, "seccion": num, "titulo": titulo})
            ids.append(f"{ruta.stem[:2]}-sec{num:02d}")
    vs.add_texts(textos, metadatas=metas, ids=ids)
    print(f"normativa: {len(textos)} chunks indexados")
    return vs


def construir_lugares(forzar: bool = False):
    vs = _coleccion(config.COLECCION_LUGARES, forzar)
    if vs._collection.count() > 0:
        print(f"lugares: ya existe ({vs._collection.count()} fichas)")
        return vs
    catalogo = get_catalogo()
    textos, metas, ids = [], [], []
    for l in catalogo.values():
        textos.append(l.texto_embedding())
        metas.append({"id": l.id, "nombre": l.nombre, "lat": l.lat, "lon": l.lon, "tipo": l.tipo,
                      "parroquia": l.parroquia, "categoria": l.categoria, "horario": l.horario_texto,
                      "admite_mascotas": l.admite_mascotas, "en_cobertura": l.en_cobertura,
                      "duracion_min": l.duracion_min, "precio": l.precio})
        ids.append(l.id)
    agregar_por_lotes(vs, textos, metas, ids)
    print(f"lugares: {len(textos)} fichas indexadas")
    return vs


def agregar_por_lotes(vs, textos, metas, ids, tam: int = 40):
    """El plan gratuito permite 100 embeddings por minuto: se indexa en lotes con pausa."""
    import time
    for i in range(0, len(textos), tam):
        for intento in range(4):
            try:
                vs.add_texts(textos[i:i + tam], metadatas=metas[i:i + tam], ids=ids[i:i + tam])
                break
            except Exception as e:
                if "RESOURCE_EXHAUSTED" not in str(e) or intento == 3:
                    raise
                print("  cuota de embeddings agotada, esperando 60 s...")
                time.sleep(60)
        print(f"  {min(i + tam, len(textos))}/{len(textos)}")
        if i + tam < len(textos):
            time.sleep(30)


def main():
    forzar = "--forzar" in sys.argv
    construir_normativa(forzar)
    construir_lugares(forzar)


if __name__ == "__main__":
    main()
