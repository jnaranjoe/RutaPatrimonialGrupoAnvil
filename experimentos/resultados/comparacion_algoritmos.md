# Comparación de algoritmos: voraz vs fuerza bruta

Problema de orientación con ventanas de tiempo. Ambos algoritmos usan la misma función de transición, así que
respetan las mismas reglas (horarios, almuerzo 13:00–14:30 en el mercado más cercano, máximo 2 museos grandes
seguidos, El Panecillo en taxi). Punto de partida: Plaza Grande. Candidatos: los 10 con más interés
que pueden visitarse ese día.

- **Voraz:** en cada paso agrega el lugar factible con mayor interés por minuto (caminata + espera + visita).
- **Exacta:** búsqueda en profundidad sobre todas las secuencias factibles, con poda por cota superior
  (interés acumulado + interés de todos los restantes ≤ mejor solución).

| Escenario | Candidatos | Exacta: interés | Voraz: interés | Mejora exacta | Exacta: estados / tiempo | Voraz: estados / tiempo |
|---|---:|---|---|---:|---:|---:|
| Enunciado (miércoles) | 10 | 4.017 (6 paradas, 240 min) | 3.940 (6 paradas, 225 min) | +2.0 % | 22,981 / 298 ms | 70 / 0.3 ms |
| Mismo pedido un lunes | 10 | 3.977 (6 paradas, 234 min) | 3.915 (6 paradas, 225 min) | +1.6 % | 42,499 / 523 ms | 70 / 0.3 ms |
| Silla de ruedas (miércoles) | 10 | 3.790 (6 paradas, 240 min) | 3.747 (6 paradas, 237 min) | +1.1 % | 16,694 / 222 ms | 70 / 0.3 ms |
| Arte y museos, sábado 6 h | 10 | 4.510 (7 paradas, 342 min) | 4.496 (7 paradas, 357 min) | +0.3 % | 19,013 / 219 ms | 80 / 0.3 ms |
| Miradores y plazas, domingo 3 h | 10 | 3.330 (5 paradas, 162 min) | 3.279 (5 paradas, 157 min) | +1.6 % | 1,542 / 16 ms | 60 / 0.1 ms |
| Historia republicana, jueves 5 h | 10 | 3.694 (6 paradas, 288 min) | 3.677 (6 paradas, 285 min) | +0.5 % | 5,554 / 66 ms | 70 / 0.2 ms |

**Enunciado (miércoles)**
- Exacta: Museo de Arte Colonial → Museo Fray Pedro Gocial San Francisco → Iglesia Compañía de Jesús → Iglesia de Santo Domingo → Plaza de Santo Domingo → Mercado de San Francisco
- Voraz: Plaza de Santo Domingo → Iglesia de Santo Domingo → Iglesia Compañía de Jesús → Convento de San Francisco → Museo Fray Pedro Gocial San Francisco → Mercado de San Francisco

**Mismo pedido un lunes**
- Exacta: Museo Miguel de Santiago Convento de San Agustín → Iglesia de Santo Domingo → Plaza de Santo Domingo → Iglesia Compañía de Jesús → Museo Fray Pedro Gocial San Francisco → Mercado de San Francisco
- Voraz: Plaza de Santo Domingo → Iglesia de Santo Domingo → Iglesia Compañía de Jesús → Convento de San Francisco → Iglesia de la Merced → Mercado de San Francisco

**Silla de ruedas (miércoles)**
- Exacta: Museo Miguel de Santiago Convento de San Agustín → Iglesia El Sagrario → Iglesia Compañía de Jesús → Museo Fray Pedro Gocial San Francisco → Convento de San Francisco → Mercado de San Francisco
- Voraz: Iglesia El Sagrario → Iglesia Compañía de Jesús → Convento de San Francisco → Iglesia de Santo Domingo → Museo de Santo Domingo Fray Pedro Bedón → Mercado Central de Quito

**Arte y museos, sábado 6 h**
- Exacta: Museo de Arte Colonial → Museo Miguel de Santiago Convento de San Agustín → Museo de Santo Domingo Fray Pedro Bedón → Museo Archivo de Arquitectura → Muñoz Mariño Museo y Galerías → Mercado Central de Quito → Museo Camilo Egas
- Voraz: Museo Miguel de Santiago Convento de San Agustín → Museo de Arte Colonial → Museo Camilo Egas → Museo Fray Pedro Gocial San Francisco → Museo de Santo Domingo Fray Pedro Bedón → Mercado Central de Quito → Muñoz Mariño Museo y Galerías

**Miradores y plazas, domingo 3 h**
- Exacta: Plaza Grande → Museo Fray Pedro Gocial San Francisco → Plaza de Santa Clara → Plaza de Santo Domingo → Monumento Virgen de El Panecillo
- Voraz: Plaza Grande → Plaza de Santo Domingo → Plaza de Santa Clara → Museo Fray Pedro Gocial San Francisco → Centro Cultural del Antiguo Círculo Militar

**Historia republicana, jueves 5 h**
- Exacta: Museo de La Defensa Casa de Sucre → Museo del Banco Central del Ecuador → Museo del Pasillo → Mercado de San Francisco → Museo de Arte Colonial → Museo Camilo Egas
- Voraz: Museo de La Defensa Casa de Sucre → Museo del Banco Central del Ecuador → Casa Museo María Augusta Urrutia → Mercado de San Francisco → Museo del Pasillo → Museo de Arte Colonial


## ¿Cuántos candidatos aguanta la fuerza bruta? (escenario del enunciado)

| Candidatos | Interés exacta | Interés voraz | Estados explorados | Tiempo exacta |
|---:|---:|---:|---:|---:|
| 4 | 2.733 | 2.731 | 81 | 1 ms |
| 6 | 3.394 | 3.392 | 488 | 5 ms |
| 8 | 3.401 | 3.300 | 3,004 | 34 ms |
| 10 | 4.017 | 3.940 | 22,981 | 297 ms |
| 12 | 4.017 | 3.904 | 60,078 | 916 ms |

**Conclusión.** La fuerza bruta nunca es peor que la voraz y en estos escenarios siempre encontró un
itinerario con algo más de interés. La voraz se compromete con decisiones locales: como mide interés por
minuto, tiende a empezar por plazas de 15 minutos y después ya no le alcanza el tiempo para el lugar de
mayor interés (en el escenario del enunciado deja fuera el Museo de Arte Colonial). La brecha es pequeña
porque, con este modelo de embeddings, los puntajes de interés están muy juntos (≈0,62–0,76). La exacta
explora decenas de miles de estados, pero con 10 candidatos responde en menos de un segundo, así que la app
usa la exacta y muestra la voraz como referencia. El crecimiento es factorial: por encima de ~12 candidatos
habría que usar la voraz o programación dinámica.
