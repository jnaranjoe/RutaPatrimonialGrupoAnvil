"""Web app monolitica: FastAPI sirve la interfaz, los agentes, el mapa y el registro en un solo proceso.

Ejecutar:  .venv\\Scripts\\python -m uvicorn app.main:app --port 8000
"""
from core import config  # noqa: E402  (carga .env antes que todo)

if config.PHOENIX_ACTIVO:  # Phoenix se registra ANTES de importar LangChain (practica 7)
    from phoenix.otel import register
    register(project_name="ruta-patrimonial-quito", auto_instrument=True, endpoint=config.PHOENIX_ENDPOINT)

import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from agentes import sesion
from agentes.accion import leer_registro
from agentes.orquestador import conversar, get_orquestador, nuevo_thread
from core.seguridad import validar_input

DIR_APP = Path(__file__).parent
COOKIE = "thread_id"
EXTENSIONES = {".png", ".jpg", ".jpeg", ".webp"}
MAX_IMAGEN = 5 * 1024 * 1024


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Precarga: grafo, catalogo, colecciones Chroma (las construye si no existen) y el agente
    from core.catalogo import get_catalogo
    from ingesta.construir_bases import construir_lugares, construir_normativa
    get_catalogo()
    construir_normativa()
    construir_lugares()
    get_orquestador()
    yield


app = FastAPI(title="Ruta Patrimonial Quito", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=DIR_APP / "static"), name="static")
app.mount("/mapas", StaticFiles(directory=config.DIR_MAPAS), name="mapas")
app.mount("/imagenes", StaticFiles(directory=config.BASE_DIR / "imagenes"), name="imagenes")
templates = Jinja2Templates(directory=DIR_APP / "templates")


def _thread(request: Request) -> str:
    return request.cookies.get(COOKIE) or nuevo_thread()


@app.get("/", response_class=HTMLResponse)
def inicio(request: Request):
    tid = _thread(request)
    resp = templates.TemplateResponse(request, "index.html", {"modelo": config.MODELO_LLM})
    resp.set_cookie(COOKIE, tid, httponly=True, samesite="lax")
    return resp


def _estado(tid: str) -> dict:
    s = sesion.get(tid)
    it = s.get("itinerario")
    if it:
        it = {k: v for k, v in it.items() if k != "paradas"} | {
            "paradas": [{k: v for k, v in p.items() if k != "segmentos"} for p in it["paradas"]]}
    return {"itinerario": it, "reserva": s.get("reserva")}


@app.post("/api/chat")
def chat(request: Request, mensaje: str = Form(""), imagen: UploadFile | None = File(None)):
    # FastAPI ejecuta los endpoints sync en un threadpool: el agente no bloquea al servidor
    tid = _thread(request)
    ok, motivo = validar_input(mensaje or ("(imagen)" if imagen else ""))
    if not ok:
        return JSONResponse({"respuesta": motivo, "trazas": [{"tool": "validar_input", "args": {},
                             "resultado": "Mensaje bloqueado antes de llamar al LLM (0 tokens)."}],
                             "tokens": {"entrada": 0, "salida": 0}, **_estado(tid)})
    ruta_imagen = None
    if imagen and imagen.filename:
        ext = Path(imagen.filename).suffix.lower()
        datos = imagen.file.read(MAX_IMAGEN + 1)
        if ext not in EXTENSIONES or len(datos) > MAX_IMAGEN:
            return JSONResponse({"respuesta": "La imagen debe ser PNG, JPG o WEBP de hasta 5 MB.", "trazas": [],
                                 "tokens": {"entrada": 0, "salida": 0}, **_estado(tid)})
        nombre = f"{uuid.uuid4().hex[:12]}{ext}"
        (config.DIR_UPLOADS / nombre).write_bytes(datos)
        ruta_imagen = f"uploads/{nombre}"
    texto = mensaje.strip() or "¿Qué lugar es este?"
    if ruta_imagen:
        texto += f"\n[Imagen adjunta: {ruta_imagen}]"
    try:
        r = conversar(texto, tid)
    except Exception as e:  # cuota de Gemini, red, etc.
        detalle = "Se agotó la cuota gratuita de Gemini; espera un minuto y vuelve a intentar." \
            if "RESOURCE_EXHAUSTED" in str(e) else f"Ocurrió un error: {type(e).__name__}."
        return JSONResponse({"respuesta": detalle, "trazas": [], "tokens": {"entrada": 0, "salida": 0},
                             **_estado(tid)}, status_code=200)
    resp = JSONResponse({**r, **_estado(tid)})
    resp.set_cookie(COOKIE, tid, httponly=True, samesite="lax")
    return resp


@app.post("/api/nueva")
def nueva(request: Request):
    sesion.borrar(_thread(request))
    resp = JSONResponse({"ok": True})
    resp.set_cookie(COOKIE, nuevo_thread(), httponly=True, samesite="lax")
    return resp


@app.get("/api/estado")
def estado(request: Request):
    return _estado(_thread(request))


@app.get("/api/registro")
def registro():
    return {"reservas": leer_registro()}
