"""Clase 1 y 2 — Por que no se envian todas las fichas y el grafo al LLM, y costo por conversacion.

Uso: python -m experimentos.exp_tokens
"""
from core import config
from core.llm import get_llm
from experimentos.util import guardar_md

PRECIO_ENTRADA = 0.10   # USD por millon de tokens (referencia usada en la practica 7)
PRECIO_SALIDA = 0.40


def main():
    llm = get_llm()
    fichas = config.ARCHIVO_FICHAS.read_text(encoding="utf-8")
    t_fichas = llm.get_num_tokens(fichas)

    grafo = config.ARCHIVO_GRAFO.read_text(encoding="utf-8")
    muestra = grafo[:200_000]
    t_muestra = llm.get_num_tokens(muestra)
    t_grafo = int(t_muestra * len(grafo) / len(muestra))

    normativa = "\n".join(p.read_text(encoding="utf-8") for p in config.DIR_BASE_CONOCIMIENTO.glob("*.txt"))
    t_normativa = llm.get_num_tokens(normativa)

    from agentes.orquestador import construir_prompt
    t_prompt = llm.get_num_tokens(construir_prompt())

    # Medicion real: la conversacion del escenario de prueba
    from agentes.orquestador import conversar, nuevo_thread
    tid = nuevo_thread()
    turnos = ["Hola, estoy en la Plaza Grande. Es miércoles y son las 10:00. Tengo 4 horas, me encanta la historia "
              "colonial y el arte religioso, quiero probar comida típica y no me interesan los teatros.",
              "¿Y esto? ¿Lo puedo agregar? [Imagen adjunta: imagenes/placa_compania_de_jesus.png]"]
    filas_turnos, total_in, total_out = [], 0, 0
    for t in turnos:
        r = conversar(t, tid)
        total_in += r["tokens"]["entrada"]
        total_out += r["tokens"]["salida"]
        filas_turnos.append(f"| {t[:60]}… | {r['tokens']['entrada']:,} | {r['tokens']['salida']:,} | "
                            f"{', '.join(x['tool'] for x in r['trazas'])} |")
    costo = total_in / 1e6 * PRECIO_ENTRADA + total_out / 1e6 * PRECIO_SALIDA

    md = f"""# Experimento de tokens y costo (Clases 1 y 2)

Modelo: `{config.MODELO_LLM}` · temperatura {config.TEMPERATURA}

## ¿Cuánto costaría mandar todo al LLM?

| Contenido | Tokens |
|---|---:|
| 117 fichas de atractivos (`fichas_atractivos_turisticos.txt`) | {t_fichas:,} |
| Grafo peatonal `.graphml` (estimado a partir de 200 000 caracteres) | {t_grafo:,} |
| Base de conocimiento completa (2 documentos) | {t_normativa:,} |
| System prompt del orquestador | {t_prompt:,} |

El grafo sólo ({t_grafo:,} tokens) no entra en la ventana de contexto de ningún modelo de Gemini y, aunque entrara,
un LLM no calcula caminos mínimos de forma fiable. Por eso:

- las fichas se **recuperan** con Chroma (top-k = {config.TOP_K_LUGARES}) en vez de enviarse completas;
- la normativa se recupera por sección (top-k = {config.TOP_K_NORMATIVA});
- el grafo nunca va al LLM: lo usa la tool de rutas con Dijkstra y al modelo sólo le llega el resumen del itinerario.

## Costo real del escenario de prueba

| Turno | Tokens de entrada | Tokens de salida | Tools usadas |
|---|---:|---:|---|
{chr(10).join(filas_turnos)}
| **Total** | **{total_in:,}** | **{total_out:,}** | |

Con la referencia de la práctica 7 (USD {PRECIO_ENTRADA} por millón de tokens de entrada y USD {PRECIO_SALIDA} por millón de salida),
la conversación cuesta **USD {costo:.5f}** (≈ USD {costo * 1000:.2f} por cada 1 000 conversaciones).
En el plan gratuito de Google AI Studio no tiene costo, pero está limitado en peticiones por minuto.

> Estos tokens son los del orquestador. Las llamadas internas de los agentes de normativa y multimodal (un prompt corto más los chunks o la imagen) se suman aparte y se ven desglosadas en las trazas de Phoenix.

La mayor parte de la entrada es fija en cada llamada: system prompt + descripción de las 6 tools + historial.
Por eso cada turno ronda los miles de tokens aunque el mensaje del turista sea corto.

## Temperatura

Se usa `temperature=0`: el asistente debe elegir siempre la misma tool, citar la misma sección y repetir
los mismos números que calculó la tool de rutas. La creatividad no aporta en este dominio y sí aumenta el
riesgo de inventar precios u horarios (práctica 2: con temperatura alta el modelo alucina).
`gemini-3.1-flash-lite` se eligió por ser el modelo de las prácticas: rápido, barato, con visión y
con llamada a herramientas, suficiente porque el razonamiento pesado (la ruta) lo hace el algoritmo.
"""
    guardar_md("tokens.md", md)


if __name__ == "__main__":
    main()
