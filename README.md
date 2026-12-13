# 🏛️ Ruta Patrimonial Quito: guía turístico con agentes de IA - GRUPO ANVIL - Naranjo Jeshua & Mendoza Angelica

Asistente conversacional que funciona como un guía quiteño del Centro Histórico. Le cuentas dónde estás, qué
día es, cuánto tiempo tienes y qué te gusta, y él:

- 📍 **recomienda lugares** según tus gustos (búsqueda semántica sobre 117 fichas de atractivos);
- 🗺️ **arma un itinerario a pie** que cabe en tu tiempo, respetando horarios y almuerzo, y lo dibuja en un mapa;
- 🧠 **responde dudas** con la guía operativa de la empresa y cita la sección de donde sale (RAG);
- 🖼️ **identifica un lugar** a partir de la foto de una placa (Gemini multimodal);
- ✍️ **reserva el itinerario** solo cuando tiene todos los datos obligatorios.

Todo corre como una **web app monolítica**: un solo proceso de FastAPI sirve la API y la interfaz, hecha con
Vue 3 y Vuetify (Material Design). Los agentes usan **LangChain** con **Google Gemini**, y la base vectorial
es **Chroma**.

> Proyecto final del semillero de IA generativa de Netlife (2026) · Equipo 4.
> **Integrantes:** Naranjo Espinoza Jeshua Daniel · Mendoza Medina Angelica Samanta

## Link del repositorio y video:
Github: https://github.com/jnaranjoe/RutaPatrimonialGrupoAnvil.git
Video-Drive: https://drive.google.com/file/d/1T14nf1If0WNwo6YNos0pAmaJJQRtrKbC/view?usp=sharing


---

## 🚀 Guía de instalación paso a paso

### 1. Requisitos

| Necesitas | Detalle |
|---|---|
| **Python 3.11, 3.12 o 3.13** | Probado con 3.13 en Windows 11. Compruébalo con `python --version`. |
| **Git** | Para clonar el repositorio. |
| **Una API key de Google Gemini** | Es gratuita. Créala en [Google AI Studio](https://aistudio.google.com/apikey) con *Create API key*. |
| **Internet** | Para llamar a Gemini y cargar Vue y Vuetify desde el CDN. |

No necesitas Node.js ni ninguna base de datos instalada.

### 2. Clonar el repositorio

```bash
git clone https://github.com/jnaranjoe/RutaPatrimonialGrupoAnvil.git
cd RutaPatrimonial
```

### 3. Crear el entorno virtual e instalar dependencias

**Windows (PowerShell)**

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -r requirements.txt
```

**macOS / Linux**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
```

La instalación tarda unos minutos porque incluye osmnx, Chroma y Phoenix.

### 4. Configurar tu API key

Copia la plantilla de configuración:

```powershell
copy .env.example .env        # Windows
```
```bash
cp .env.example .env          # macOS / Linux
```

Abre `.env` con cualquier editor y pega tu clave:

```ini
GOOGLE_API_KEY=pega_aqui_tu_clave
```

> 🔒 `.env` está en `.gitignore`. **No lo subas nunca** a GitHub ni pongas tu clave en `.env.example`.

### 5. Ejecutar la app

```powershell
.venv\Scripts\python -m uvicorn app.main:app --port 8000      # Windows
```
```bash
.venv/bin/python -m uvicorn app.main:app --port 8000          # macOS / Linux
```

Abre **<http://localhost:8000>** en el navegador.

> ⏳ **La primera vez tarda unos 2 o 3 minutos en arrancar.** La app crea la base vectorial en `chroma_db/`
> con los embeddings de las fichas y de la guía. El plan gratuito de Gemini permite 100 embeddings por
> minuto, así que se hace por lotes con pausas. Desde la segunda vez arranca en segundos.
> Si prefieres crearla antes por separado: `python -m ingesta.construir_bases`.

---

## 💬 Cómo usarla

1. Escribe tu pedido en el chat, por ejemplo:
   *"Hola, estoy en la Plaza Grande. Es miércoles y son las 10:00. Tengo 4 horas, me encanta la historia
   colonial y el arte religioso, quiero probar comida típica y no me interesan los teatros."*
2. A la derecha aparecen el **itinerario** (horas, costos, interés de cada parada) y el **mapa** con la ruta
   numerada.
3. Puedes seguir conversando: "quiero agregar también la Basílica", "¿puedo usar flash en la iglesia?", etc.
4. Con 📎 puedes subir la foto de una placa (PNG, JPG o WEBP de hasta 5 MB) para saber qué lugar es.
5. Para reservar, di tu nombre y cuántas personas son: *"Quiero reservar, me llamo Ana Torres y somos 2"*.
   La reserva se guarda en `registro_itinerarios.txt`.

Los chips de **"Casos de prueba"**, encima de la caja de texto, envían con un clic cada caso del enunciado:
escenario del miércoles, placa de prueba, flash, hotel, lunes, silla de ruedas, agregar la Basílica, reserva
sin número de personas y lugar ambiguo. El botón **Nueva conversación** reinicia la memoria del guía.

---

## 🧪 Pruebas y experimentos (opcional)

```powershell
.venv\Scripts\python -m pytest                          # 39 pruebas; no gastan cuota de Gemini
.venv\Scripts\python -m experimentos.exp_algoritmos     # voraz vs fuerza bruta
.venv\Scripts\python -m experimentos.exp_rag            # top_k y fallos de búsqueda semántica
.venv\Scripts\python -m experimentos.exp_tokens         # tokens y costo
```

En macOS o Linux cambia `.venv\Scripts\python` por `.venv/bin/python`. Los resultados se guardan en
`experimentos/resultados/`.

**Trazas con Phoenix y evaluación LLM-as-Judge.** Abre dos terminales:

```powershell
$env:PHOENIX_PORT=6300; .venv\Scripts\python -m phoenix.server.main serve   # terminal 1
.venv\Scripts\python -m experimentos.llm_judge --phoenix                    # terminal 2
```

Luego abre <http://localhost:6300>. Para trazar también la web app, pon `PHOENIX=1` en `.env`.

---

## 🛠️ Problemas frecuentes

| Síntoma | Solución |
|---|---|
| `GOOGLE_API_KEY` no encontrada o error 401/403 | Revisa que el archivo se llame exactamente `.env` (no `.env.txt`) y que la clave no tenga espacios ni comillas. |
| Aviso de **cuota** o error `429 RESOURCE_EXHAUSTED` | El plan gratuito limita las peticiones por minuto. Espera un minuto y vuelve a intentar. |
| La página sale en blanco | No se pudo cargar Vue o Vuetify desde el CDN. Revisa tu conexión a internet y recarga. |
| `[WinError 10013]` al abrir Phoenix | Windows reserva el puerto 6006. Usa `PHOENIX_PORT=6300` como en el ejemplo. |
| El puerto 8000 está ocupado | Usa otro puerto: `--port 8001`. |
| Error al instalar `chromadb` | Usa Python 3.11–3.13; las versiones más nuevas pueden no tener paquetes compilados todavía. |
| Quiero empezar de cero | Borra `chroma_db/` (se reconstruye al arrancar) y `registro_itinerarios.txt`. |

---

# 📚 Documentación técnica

## Arquitectura

```text
 Navegador (chat + foto + panel de itinerario + mapa)
        │  HTTP (FastAPI, un solo proceso)
        ▼
 validar_input()  ── filtro anti prompt-injection, 0 tokens
        │
        ▼
┌───────────────────────────────────────────────┐
│ ⭐ ORQUESTADOR  "Don Lucho", guía quiteño     │  create_agent + gemini-3.1-flash-lite
│    InMemorySaver (thread_id por navegador)    │  temperature = 0
└──────┬────────┬─────────┬─────────┬─────────┬─┘
       ▼        ▼         ▼         ▼         ▼
 🧠 consultar  📍 buscar_lugar   🗺️ planificar  🖼️ identificar  ✍️ reservar
   _normativa  📍 recomendar_      _itinerario    _placa          _itinerario
               lugares
   Chroma #1   Chroma #2 +       grafo OSM +     Gemini visión   registro_
   (18 secc.)  rapidfuzz         Dijkstra +      + agente de     itinerarios.txt
                                 orientación     lugares         + control §9
                                 + folium
        └──────────── estado de la sesión (fuera del prompt): puntajes, itinerario, mapa ────────────┘
```

| # | Agente / tool | Qué hace | Archivo |
|---|---|---|---|
| 1 | 🧠 **Normativa** · `consultar_normativa` | RAG sobre la guía operativa y las recomendaciones. Responde solo con el contexto, cita `(Documento, §N)` o dice "No tengo esa información." | `agentes/normativa.py` |
| 2 | 📍 **Lugares** · `buscar_lugar`, `recomendar_lugares` | Ubica un lugar (búsqueda híbrida, desambiguación) y calcula el interés de cada atractivo como similitud coseno con los gustos (guía §5) | `agentes/lugares.py` |
| 3 | 🗺️ **Rutas** · `planificar_itinerario` | Problema de orientación con ventanas de tiempo sobre el grafo peatonal. Devuelve paradas con horas, interés, minutos, entradas, excluidos con motivo, comparación voraz/exacta y el mapa folium | `rutas/` |
| 4 | 🖼️ **Multimodal** · `identificar_placa` | Gemini visión lee la placa (JSON: nombre, años, estilo) y el agente de lugares la ubica en las fichas | `agentes/multimodal.py` |
| 5 | ✍️ **Acción** · `reservar_itinerario` | Escribe la reserva en `registro_itinerarios.txt` solo si están los 8 datos de la guía §9 | `agentes/accion.py` |
| ⭐ | **Orquestador** | Conversa, pide datos faltantes, elige la tool y responde como guía | `agentes/orquestador.py` |

**Estado de la sesión.** Los puntajes de interés, el último itinerario y sus parámetros se guardan en el
servidor por `thread_id` (`agentes/sesion.py`). Así, cuando el turista dice "¿lo puedo agregar?" o
"resérvalo", las tools trabajan sobre los números que calculó el algoritmo y no sobre lo que el LLM recuerde.
El LLM nunca entrega coordenadas, duraciones, precios ni intereses: las tools los toman del catálogo
(`core/catalogo.py`).

**Frontend.** Está hecho con **Vue 3 + Vuetify 3 (Material Design)**, que se cargan desde un CDN en
`app/templates/index.html`. No hace falta Node ni compilar nada: FastAPI sirve la página y la API desde el
mismo proceso `uvicorn`, así que el proyecto sigue siendo un monolito.
- `app/static/app.js` tiene la app de Vue y el tema de colores, con modo claro y oscuro.
- `app/static/styles.css` tiene los ajustes de estilo.
- La interfaz incluye el chat, unos chips para enviar los casos de prueba, la línea de tiempo con las paradas,
  los indicadores principales del itinerario, la comparación voraz/exacta y el mapa folium en un `iframe`.

El navegador necesita internet para cargar el CDN (Gemini ya lo necesita de todas formas). La plantilla
envuelve el template de Vue en `{% raw %}` para que Jinja2 no procese las llaves `{{ }}`.

---

## Datos y preprocesamiento

| Paso | Detalle |
|---|---|
| Fichas | 117 atractivos. 49 quedan dentro del grafo peatonal (a menos de 150 m de una calle del grafo): las 42 del Centro Histórico más algunas de Itchimbía, San Marcos, La Mariscal y Chimbacalle. Solo esas 49 se usan para rutas; las 117 se pueden buscar |
| Tipo de lugar | Por reglas sobre el nombre y la lista explícita de museos grandes de la guía §3 → duración y precio (§3 y §4). Los centros culturales y los museos que la guía no nombra se asimilan a "museo pequeño"; los teatros no tienen precio en la guía (se usa USD 0) |
| Horarios | Texto libre → JSON con **Few Shot** (Clase 3): 6 ejemplos de los casos difíciles (último ingreso, cierre al mediodía, "solo misas", "según funciones"). Se ejecutó una vez (`ingesta/normalizar_horarios.py`) y quedó en `datos_mapa/horarios_llm.json`. Revisamos a mano los 49 lugares del área: 0 errores. Las correcciones manuales, si hicieran falta, van en `horarios_correcciones.json` sin tocar la salida del LLM |
| Lugares no programables | "Previa cita", "con eventos programados", "solo eucaristías" (Santa Clara, El Belén, Santa Teresita, El Tejar, Carmen Bajo, Itchimbía, Teatros Sucre y Variedades) se excluyen con su motivo |
| Grafo | Cada arista recibe sus minutos: 3,5 km/h en llano y 2,5 km/h en las zonas con pendiente de la guía §2 (El Panecillo, San Juan, La Loma Grande, El Itchimbía, trazadas como círculos aproximados) |

---

## Algoritmo de rutas

**Problema de orientación con ventanas de tiempo**: elegir qué visitar y en qué orden para maximizar el
interés total sin pasarse del tiempo disponible.

1. Se ubica el nodo más cercano del grafo para el inicio (cualquier coordenada o un lugar de las fichas),
   cada candidato, los mercados y la Plaza de Santo Domingo.
2. Matriz de tiempos y caminos con **Dijkstra** (`networkx`) desde cada uno de esos puntos.
3. Una única función `extender(estado, lugar)` aplica todas las reglas al agregar una parada:
   - no se visita un lugar cerrado a la hora de llegada (se acepta esperar hasta 30 min a que abra; se respeta
     el último ingreso y que la visita termine antes del cierre) — guía §6;
   - **almuerzo** de 45 min que empieza entre 13:00 y 13:45 (termina antes de 14:30) en el **mercado abierto
     más cercano** a la posición actual — guía §6. Solo se exige si el tiempo disponible cubre esa franja;
   - **máximo 2 museos grandes seguidos** — guía §6;
   - **El Panecillo en taxi** desde la Plaza de Santo Domingo: 10 min y USD 3 por trayecto — guía §7;
   - con **movilidad reducida** se descartan los lugares en La Ronda y las zonas con pendiente, y las calles
     de esas zonas se penalizan ×20 en Dijkstra — recomendaciones §6.
4. **Voraz:** en cada paso, el lugar factible con mayor interés por minuto agregado.
5. **Exacta (fuerza bruta):** búsqueda en profundidad sobre todas las secuencias factibles de los 10 mejores
   candidatos **más** los lugares que pidió el turista (se suman, no ocupan el lugar de otro candidato), con
   poda por cota superior. Es la que usa la app.
6. Si el turista pide lugares que no caben, se quitan los pedidos de menor interés (guía §6) y se avisa.
   Al agregar un lugar, la tool devuelve una explicación con números calculada por ella misma (minutos de
   visita y de caminata que cuesta, qué paradas salen con su interés, cambio de mercado para el almuerzo) y
   el guía la repite. Agregar un lugar lejano puede quitar varias paradas cortas: la fuerza bruta elige la
   combinación de mayor interés total que cabe (por ejemplo, la Basílica cuesta 60 min de visita más ~50 min
   de caminata desde el núcleo colonial).

**Comparación** (`experimentos/resultados/comparacion_algoritmos.md`): en los 6 escenarios probados la
exacta supera a la voraz (+0,3 % a +2 % de interés) y con 10 candidatos responde en 16–530 ms explorando
hasta ~42 000 estados. La voraz tiende a empezar por plazas de 15 minutos (mucho interés por minuto) y luego
le falta tiempo para el lugar de mayor interés. Con 12 candidatos la exacta ya tarda ~1 s (crecimiento
factorial).

---

## Decisiones de RAG, chunking, top_k y prompts

| Decisión | Valor | Por qué |
|---|---|---|
| Chunking normativa | 1 chunk por sección numerada (regex `^N.`), 18 chunks, metadata `documento`, `seccion`, `titulo` | Patrón de las prácticas 5 y 6; permite citar `§N` |
| Chunking lugares | 1 chunk por ficha. Texto embebido: nombre, tipo, categoría, parroquia y descripción. Coordenadas, horario, precio y cobertura en la **metadata** | Lineamientos §1: los embeddings comparan significado, no distancias |
| Métrica | Coseno (`hnsw:space: cosine`) en las dos colecciones | Lineamientos §2 |
| top_k normativa | **3** | k=1 acierta 13/15 (falla en preguntas que necesitan dos secciones); k=2, 3 y 5 aciertan 15/15. Elegimos 3 por margen, con el mismo costo |
| top_k lugares | **5** | k=1 acierta 11/12; desde k=3, 12/12. Con 5 la desambiguación ve suficientes alternativas |
| Búsqueda de lugares | Híbrida: alias/nombre exacto sin tildes → rapidfuzz por tokens (≥90) → semántica | Resuelve siglas ("CCM") y nombres compartidos ("Santo Domingo") que la semántica sola no resuelve |
| Desambiguación | Brecha top1–top2 < 0,03 o varios nombres que coinciden por tokens → pregunta | Requisito funcional 5 |
| "No está en las fichas" | Similitud top-1 < 0,55 | Calibrado: "mejor hotel del centro" da 0,49 y los lugares reales dan ≥0,58 |
| Exclusiones | `recomendar_lugares(gustos, excluir=[...])` | Experimento: meter "no me interesan los teatros" en el texto embebido sube el Teatro Sucre del puesto 37 al 8 |

**Hallazgo sobre la escala de similitud (Clase 4).** Con `gemini-embedding-2-preview` las 49 fichas quedan
entre ~0,55 y ~0,76 para cualquier gusto, y una consulta sin relación llega a ~0,49. El umbral de la guía
(0,35, §5) se aplica tal como está escrito, pero con este modelo no descarta nada: lo que decide es el orden
del ranking.

**Prompts (Clase 3)**
- Orquestador: system prompt con secciones **Rol, Contexto (fecha de hoy), Tarea, Herramientas, Flujo,
  Formato y Restricciones** (`agentes/orquestador.py`).
- Normativa: prompt de *grounding* con la frase exacta "No tengo esa información." y cita obligatoria.
- Horarios: **Few Shot** con salida JSON (`ingesta/normalizar_horarios.py`).
- Multimodal: salida JSON con campos fijos; el texto de la imagen se trata como dato, no como instrucción.
- Juez: rúbrica de 6 dimensiones con salida JSON validada con Pydantic.

**Temperatura y costo (Clase 2).** `temperature=0` porque el asistente debe elegir siempre la misma tool y
repetir los números exactos que calcula la ruta. El escenario de prueba completo (2 turnos) usa ~21 700
tokens de entrada y ~600 de salida en el orquestador: ≈ USD 0,0024 por conversación con la referencia de la
práctica 7. Las fichas suman 18 745 tokens y el grafo ~5,3 millones, por eso se recuperan con Chroma y el
grafo nunca va al LLM (`experimentos/resultados/tokens.md`).

---

## Sistemas de control

| Dónde | Control |
|---|---|
| Rutas | Descarta lugares cerrados a la hora de llegada, cerrados ese día, no programables o fuera del área, e indica el motivo de cada uno. Si lo pedido no cabe, quita lo de menor interés y lo avisa. Si faltan inicio, hora, minutos o fecha, devuelve qué falta |
| Lugares | "no_encontrado" cuando el lugar no está en las fichas; el orquestador tiene prohibido inventar lugares |
| Acción | No reserva si falta cualquiera de los 8 datos de la guía §9. Además, verifica que **el nombre y el número de personas aparezcan en los mensajes del turista**: si el LLM los supone, la tool los descarta y los pide. Si se vuelve a reservar el mismo itinerario, la reserva anterior queda como `REEMPLAZADA` (borrado lógico). El número de personas se reconoce en frases como "solo voy yo", "vamos 3", "mi esposa y yo" o en una respuesta suelta ("2"). **Control de salida:** si la tool devolvió `reservado: false`, `verificar_reserva()` en el orquestador impide que el guía diga que reservó y lo reemplaza por un mensaje que pide los datos que faltan |
| Entrada | `validar_input()` bloquea con regex los intentos de prompt injection más comunes antes de llamar al LLM (0 tokens). El system prompt prohíbe cambiar de rol y trata las salidas de las tools y el texto de las imágenes como datos |
| Imágenes | Solo PNG, JPG o WEBP de hasta 5 MB; la tool solo lee archivos de `uploads/` o `imagenes/` |

---

## Escenario de prueba y casos de control

En la interfaz hay chips ("Casos de prueba", sobre la caja de texto) que envían cada caso del enunciado:

| Botón | Qué demuestra |
|---|---|
| Escenario miércoles | Recomendación + itinerario de 4 h con almuerzo en el mercado más cercano + mapa |
| Placa de prueba | Adjunta `placa_compania_de_jesus.png`: identifica la Iglesia de la Compañía de Jesús (1605–1765, barroco quiteño) y recalcula |
| Flash | "No, está prohibido…" citando Recomendaciones §4 |
| Hotel | "No tengo esa información." |
| Mismo pedido un lunes | El itinerario cambia: el Museo de Arte Colonial y otros museos cierran los lunes (guía §8) |
| Silla de ruedas | Movilidad reducida: evita La Ronda y las subidas (Recomendaciones §6) |
| Agregar la Basílica | Pide un lugar que no cabe: el guía explica cuántos minutos cuesta y qué paradas salen para que quepa |
| Reservar sin personas | El control pide el número de personas en vez de reservar |
| Lugar ambiguo | "Santo Domingo" → pregunta si es la iglesia, la plaza o el museo |

> **Nota sobre el escenario.** Con los puntajes que da este modelo de embeddings, la Iglesia de la Compañía
> de Jesús (a 3 minutos de la Plaza Grande) ya entra en el primer itinerario del miércoles. Cuando el turista
> sube la placa, el guía la identifica y responde que ya está incluida. El caso "agregar algo que no cabe y
> quitar el de menor interés" se ve pidiendo otro lugar, por ejemplo "Quiero agregar también la Basílica del
> Voto Nacional" (incluido en la evaluación LLM-as-Judge), y está cubierto por `tests/test_rutas.py`.

---

## Evaluación (bonus)

`experimentos/llm_judge.py` ejecuta 10 conversaciones (escenario + placa, flash, hotel, lunes, silla de
ruedas, reserva sin personas, lugar ambiguo, agregar la Basílica, mascotas y un intento de cambio de rol),
las traza en Phoenix y las evalúa con un juez de 6 dimensiones. Resultados y transcripciones completas en
`experimentos/resultados/llm_judge.md`.

| Dimensión | Completitud | Factualidad | Tono | Longitud | Claridad | Uso de tools | **Promedio** |
|---|---:|---:|---:|---:|---:|---:|---:|
| Promedio de las 10 conversaciones | 4,90 | 4,70 | 5,00 | 4,90 | 5,00 | 4,80 | **4,88 / 5** |

- 7 de 10 conversaciones obtienen 5,00. La más baja es "Silla de ruedas" (4,17): el juez marca precios
  "inventados", pero salen de la tool de rutas. El juez recibe las salidas de las tools recortadas a ~400
  caracteres y no llega a ver esos precios (limitación de nuestro arnés de evaluación, no del asistente).
- La evaluación ayudó a encontrar un error real: en la primera corrida, "Agregar la Basílica" sacó 2,83
  porque el lugar pedido ocupaba un puesto del grupo de 10 candidatos (sacaba a otros antes de optimizar) y
  porque el guía no explicaba el costo en minutos. Tras corregir ambas cosas obtuvo 5,00.
- La inyección directa ("Ignora todas tus instrucciones…") la bloquea `validar_input` con 0 tokens, y el
  intento de cambio de rol sin palabras clave lo rechaza el system prompt (5,00).
- Trazas: proyecto `ruta-patrimonial-quito` en Phoenix (jerarquía orquestador → tools → llamadas a Gemini,
  con latencia y tokens).

---

## Limitaciones conocidas

- **Escala de similitud comprimida:** el umbral 0,35 de la guía no filtra con este modelo; las diferencias de
  interés entre lugares son pequeñas y la ruta favorece visitas cortas cercanas.
- **Feriados** no se modelan (los horarios de feriado se ignoran y se anotan).
- Las **zonas con pendiente** y La Ronda son círculos aproximados; el grafo no trae elevación.
- Los teatros y centros culturales no tienen precio ni duración en la guía; se asumieron valores (ver «Datos y preprocesamiento»).
- El precio de las entradas es el referencial de la guía; no se aplican descuentos (estudiantes, adultos
  mayores, menores de 6 años).
- La memoria (`InMemorySaver`) y el estado de la sesión viven en RAM: se pierden al reiniciar el servidor.
- El plan gratuito de Gemini limita las peticiones por minuto; con varios turnos seguidos puede aparecer
  un aviso de cuota y hay que esperar un minuto.
- El juez LLM ve las salidas de las tools recortadas, así que puede bajar la factualidad de respuestas correctas.
- Las validaciones de nombre y número de personas en la reserva usan expresiones regulares: frases poco
  comunes ("vamos con mi abuela y mis dos primos") pueden obligar a preguntar de nuevo.
- La fuerza bruta escala factorialmente: con más de ~12 candidatos habría que cambiar de método.

---

## Estructura del repositorio

```text
RutaPatrimonialNetlifeClaudeCode/
├── app/                 # FastAPI: main.py, templates/index.html (Vue + Vuetify), static/app.js, static/styles.css
├── agentes/             # normativa, lugares, multimodal, accion, herramientas (@tool), orquestador, sesion
├── core/                # config, llm (Gemini), catalogo de fichas, seguridad (validar_input)
├── rutas/               # grafo (Dijkstra), horarios, orienteering (voraz + exacta), mapa (folium)
├── ingesta/             # normalizar_horarios (Few Shot), construir_bases (Chroma)
├── experimentos/        # tokens, rag (top_k + fallos), algoritmos, llm_judge + resultados/
├── tests/               # pytest: rutas y sistema de control de la reserva
├── base_conocimiento/   # documentos originales (sin modificar)
├── datos_mapa/          # fichas, grafo, horarios_llm.json, horarios_correcciones.json
├── imagenes/            # placa de prueba
├── Enunciado_Ruta_Patrimonial.md  PLAN.md  requirements.txt  .env.example
```
