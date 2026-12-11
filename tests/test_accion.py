"""Pruebas del sistema de control de la reserva (sin LLM)."""
import pytest

from agentes import accion
from agentes.herramientas import _dicho_por_usuario, personas_dichas
from core import config
from core.catalogo import normalizar

DATOS = {"nombre_turista": "Ana Torres", "numero_personas": 2, "fecha": "2026-12-09", "hora_inicio": "10:00",
         "punto_inicio": "Plaza Grande", "lugares": [{"nombre": "Catedral", "llegada": "10:01"}],
         "duracion_total_min": 120, "costo_total_entradas": 5.0}


@pytest.fixture(autouse=True)
def registro_temporal(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ARCHIVO_REGISTRO", tmp_path / "registro.txt")


def test_falta_numero_de_personas_no_reserva():
    r = accion.reservar({**DATOS, "numero_personas": 0})
    assert not r["reservado"] and "número de personas" in r["faltantes"]
    assert not config.ARCHIVO_REGISTRO.exists()


def test_sin_itinerario_no_reserva():
    r = accion.reservar({**DATOS, "lugares": [], "duracion_total_min": None})
    assert not r["reservado"] and len(r["faltantes"]) == 2


def test_reserva_completa_y_reemplazo():
    r1 = accion.reservar(DATOS)
    r2 = accion.reservar({**DATOS, "numero_personas": 3}, reemplaza=r1["id_reserva"])
    assert (r1["id_reserva"], r2["id_reserva"]) == ("RES-0001", "RES-0002")
    assert r2["costo_total_entradas"] == 15.0
    lineas = accion.leer_registro()
    assert "REEMPLAZADA por RES-0002" in lineas[0] and lineas[1].endswith("ACTIVA")


@pytest.mark.parametrize("texto,personas,esperado", [
    ("quiero reservar, me llamo ana torres", 1, (True, False)),
    ("me llamo ana torres. somos 2 personas", 2, (True, True)),
    ("me llamo ana torres, somos dos", 2, (True, True)),
    ("soy ana torres y viajo sola", 1, (True, True)),
    ("soy ana torres y voy solo yo", 1, (True, True)),
    ("reserva por favor", 2, (False, False)),
])
def test_datos_dichos_por_el_turista(texto, personas, esperado):
    assert _dicho_por_usuario("Ana Torres", personas, normalizar(texto)) == esperado


@pytest.mark.parametrize("texto,esperado", [
    # una persona
    ("ah perdon me olvide especificar que solo voy yo", {1}),
    ("voy yo sola", {1}),
    ("solo yo", {1}),
    ("solamente seria yo", {1}),
    ("es para mi solo", {1}),
    ("seremos 1 persona", {1}),
    ("una persona", {1}),
    # varias personas
    ("vamos 3", {3}),
    ("para 4 personas", {4}),
    ("somos cinco amigos", {5}),
    ("mi esposa y yo", {2}),
    ("quiero reservar\n2", {2}),
    ("quiero reservar\ndos.", {2}),
    # no son personas
    ("tengo 4 horas y empiezo a las 10:00", set()),
    ("quiero un recorrido para 4 horas", set()),
    ("arma una ruta para un dia de museos", set()),
    ("empiezo a las 10h00, para 10:00", set()),
    ("quiero reservar el itinerario, me llamo ana torres.", set()),
])
def test_personas_dichas(texto, esperado):
    assert personas_dichas(normalizar(texto)) == esperado


def test_guia_no_puede_afirmar_una_reserva_fallida():
    import json

    from langchain_core.messages import ToolMessage

    from agentes.orquestador import verificar_reserva
    fallo = ToolMessage(json.dumps({"reservado": False, "faltantes": ["número de personas"]}),
                        name="reservar_itinerario", tool_call_id="1")
    exito = ToolMessage(json.dumps({"reservado": True, "id_reserva": "RES-0001"}),
                        name="reservar_itinerario", tool_call_id="2")
    mentira = "¡Listo, Ana! He reservado el itinerario para ti (1 persona)."
    corregida = verificar_reserva(mentira, [fallo])
    assert "Todavía no pude registrar la reserva" in corregida and "número de personas" in corregida
    assert verificar_reserva("¿Cuántas personas son?", [fallo]) == "¿Cuántas personas son?"
    assert verificar_reserva("He reservado: RES-0001", [fallo, exito]) == "He reservado: RES-0001"
