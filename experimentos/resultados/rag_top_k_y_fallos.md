# Experimentos de RAG: top_k y fallos semánticos (Clases 4 y 5)

Embeddings: `gemini-embedding-2-preview` · Chroma con métrica coseno.

## top_k de la normativa (15 preguntas con la sección esperada)

Acierto = todas las secciones necesarias están entre las k recuperadas (2 preguntas necesitan dos secciones).

| top_k | Acierto | MRR | Similitud top-1 media | Tiempo por consulta |
|---:|---:|---:|---:|---:|
| 1 | 13/15 (87%) | 1.00 | 0.701 | 472 ms |
| 2 | 15/15 (100%) | 1.00 | 0.701 | 328 ms |
| 3 | 15/15 (100%) | 1.00 | 0.701 | 323 ms |
| 5 | 15/15 (100%) | 1.00 | 0.701 | 324 ms |

## top_k de lugares (12 consultas, sólo búsqueda semántica)

| top_k | El lugar correcto está entre los k |
|---:|---:|
| 1 | 11/12 (92%) |
| 3 | 12/12 (100%) |
| 5 | 12/12 (100%) |
| 8 | 12/12 (100%) |

## Fallos de la búsqueda semántica y su mitigación

La columna "semántica" usa sólo Chroma (top-1 y desambiguación si la brecha top1-top2 es menor a 0,03).
La columna "híbrida" es la que usa el agente: nombre/alias exacto sin tildes → coincidencia difusa por
tokens (rapidfuzz) → semántica.

| Consulta | Caso | Top-1 semántico | Resultado semántico | Resultado híbrido |
|---|---|---|---|---|
| la Compañía | Nombre popular corto | Iglesia Compañía de Jesús (0.666) | ✅ Iglesia Compañía de Jesús | ✅ Iglesia Compañía de Jesús (nombre exacto o alias) |
| Compania de Jesus | Sin tildes | Iglesia Compañía de Jesús (0.734) | ✅ Iglesia Compañía de Jesús | ✅ Iglesia Compañía de Jesús (nombre exacto o alias) |
| Panesillo | Error de escritura | Monumento Virgen de El Panecillo (0.663) | ✅ Monumento Virgen de El Panecillo | ✅ Monumento Virgen de El Panecillo (semantica) |
| El Voto Nacional | Nombre popular | Basílica del Voto Nacional (0.578) | ✅ Basílica del Voto Nacional | ✅ Basílica del Voto Nacional (coincidencia difusa) |
| CCM | Sigla | Centro Cultural Metropolitano (0.387), brecha 0.007 | ❌ no encontrado | ✅ Centro Cultural Metropolitano (nombre exacto o alias) |
| Santo Domingo | Nombre compartido (iglesia, plaza y museo) | Plaza de Santo Domingo (0.693), brecha 0.018 | ✅ ambiguo: Plaza de Santo Domingo / Iglesia de Santo Domingo / Museo de Santo Domingo Fray Pedro Bedón | ✅ ambiguo: Museo de Santo Domingo Fray Pedro Bedón / Iglesia de Santo Domingo / Plaza de Santo Domingo (coincidencia difusa) |
| museo de la defensa | Nombre compartido (dos museos) | Museo de La Defensa Casa de Sucre (0.678), brecha 0.017 | ✅ ambiguo: Museo de La Defensa Casa de Sucre / Museo de la Defensa Templo de La Patria / Museo Aeronáutico y del Espacio de La FAE | ✅ ambiguo: Museo de La Defensa Casa de Sucre / Museo de la Defensa Templo de La Patria (coincidencia difusa) |
| mejor hotel del centro | No existe en las fichas | Centro Cultural Metropolitano (0.493), brecha 0.017 | ✅ no encontrado | ✅ no encontrado (semantica) |

## Negación dentro del embedding

| Texto embebido | Teatro | Similitud | Puesto en el ranking |
|---|---|---:|---:|
| historia colonial y arte religioso | Teatro Bolívar | 0.594 | 43 de 49 |
| historia colonial y arte religioso | Teatro Sucre | 0.608 | 37 de 49 |
| historia colonial y arte religioso | Teatro Variedades | 0.570 | 49 de 49 |
| historia colonial y arte religioso, no me interesan los teatros | Teatro Bolívar | 0.644 | 20 de 49 |
| historia colonial y arte religioso, no me interesan los teatros | Teatro Sucre | 0.667 | 8 de 49 |
| historia colonial y arte religioso, no me interesan los teatros | Teatro Variedades | 0.634 | 28 de 49 |

Agregar "no me interesan los teatros" al texto **sube** la similitud de los teatros, porque el embedding
captura el tema ("teatros") y no la negación. Por eso la tool `recomendar_lugares` recibe los gustos en
positivo y las exclusiones en una lista aparte, que se filtra por tipo y nombre.

## Escala de similitud de este modelo

Con `gemini-embedding-2-preview` todas las fichas del área quedan entre ~0,55 y ~0,76 para los gustos del
escenario, y una consulta sin relación ("mejor hotel del centro") llega a ~0,49. El umbral de la guía
(0,35, §5) se aplica tal como está escrito, pero con este modelo no descarta ningún lugar: lo que decide
la recomendación es el **orden** del ranking. Para afirmar que un lugar existe en las fichas se usa un
umbral calibrado de 0,55.
