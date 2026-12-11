# Experimento de tokens y costo (Clases 1 y 2)

Modelo: `gemini-3.1-flash-lite` · temperatura 0

## ¿Cuánto costaría mandar todo al LLM?

| Contenido | Tokens |
|---|---:|
| 117 fichas de atractivos (`fichas_atractivos_turisticos.txt`) | 18,745 |
| Grafo peatonal `.graphml` (estimado a partir de 200 000 caracteres) | 5,309,046 |
| Base de conocimiento completa (2 documentos) | 1,355 |
| System prompt del orquestador | 994 |

El grafo sólo (5,309,046 tokens) no entra en la ventana de contexto de ningún modelo de Gemini y, aunque entrara,
un LLM no calcula caminos mínimos de forma fiable. Por eso:

- las fichas se **recuperan** con Chroma (top-k = 5) en vez de enviarse completas;
- la normativa se recupera por sección (top-k = 3);
- el grafo nunca va al LLM: lo usa la tool de rutas con Dijkstra y al modelo sólo le llega el resumen del itinerario.

## Costo real del escenario de prueba

| Turno | Tokens de entrada | Tokens de salida | Tools usadas |
|---|---:|---:|---|
| Hola, estoy en la Plaza Grande. Es miércoles y son las 10:00… | 8,233 | 427 | recomendar_lugares, planificar_itinerario |
| ¿Y esto? ¿Lo puedo agregar? [Imagen adjunta: imagenes/placa_… | 13,429 | 177 | identificar_placa, planificar_itinerario |
| **Total** | **21,662** | **604** | |

Con la referencia de la práctica 7 (USD 0.1 por millón de tokens de entrada y USD 0.4 por millón de salida),
la conversación cuesta **USD 0.00241** (≈ USD 2.41 por cada 1 000 conversaciones).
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
