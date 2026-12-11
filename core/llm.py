"""Modelos de Gemini compartidos por todos los agentes (se crean una sola vez)."""
import json
import re
from functools import lru_cache

from core import config


@lru_cache(maxsize=1)
def get_llm():
    from langchain_google_genai import ChatGoogleGenerativeAI
    return ChatGoogleGenerativeAI(model=config.MODELO_LLM, temperature=config.TEMPERATURA)


@lru_cache(maxsize=1)
def get_embeddings():
    from langchain_google_genai import GoogleGenerativeAIEmbeddings
    return GoogleGenerativeAIEmbeddings(model=config.MODELO_EMBEDDING)


def extraer_texto(content) -> str:
    """Gemini a veces devuelve el content como lista de bloques (texto + firmas). Devuelve texto plano."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        partes = []
        for b in content:
            if isinstance(b, dict):
                partes.append(b.get("text", ""))
            elif isinstance(b, str):
                partes.append(b)
        return "".join(partes).strip()
    return str(content)


def parsear_json(texto: str):
    """Parseo defensivo (patron de la practica 7): JSON directo, bloque ```json, o el primer {...}/[...]."""
    texto = texto.strip()
    try:
        return json.loads(texto)
    except json.JSONDecodeError:
        pass
    m = re.search(r"```(?:json)?\s*(.*?)```", texto, flags=re.DOTALL)
    if m:
        try:
            return json.loads(m.group(1))
        except json.JSONDecodeError:
            pass
    for abre, cierra in (("[", "]"), ("{", "}")):
        i, j = texto.find(abre), texto.rfind(cierra)
        if i != -1 and j > i:
            try:
                return json.loads(texto[i:j + 1])
            except json.JSONDecodeError:
                continue
    raise ValueError(f"No se pudo parsear JSON: {texto[:200]}")
