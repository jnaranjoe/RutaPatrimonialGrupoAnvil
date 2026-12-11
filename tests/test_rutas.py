"""Pruebas del algoritmo de rutas (no usan el LLM ni internet)."""
from datetime import date

import pytest

from core import config
from core.catalogo import get_catalogo
from rutas.horarios import a_minutos, inicio_visita, resolver_fecha
from rutas.orienteering import Candidato, Planificador

MIERCOLES = date(2026, 12, 9)
LUNES = date(2026, 12, 7)
PLAZA_GRANDE = (-0.219922, -78.512084)

INTERESES = {"ATR-085": .62, "ATR-094": .60, "ATR-099": .58, "ATR-091": .57, "ATR-011": .61,
             "ATR-009": .55, "ATR-018": .53, "ATR-130": .50, "ATR-131": .48, "ATR-092": .52,
             "ATR-083": .50, "ATR-211": .49, "ATR-148": .45, "ATR-037": .30, "ATR-008": .44}


@pytest.fixture(scope="module")
def cat():
    return get_catalogo()


def plan(cat, intereses=INTERESES, fecha=MIERCOLES, hora="10:00", minutos=240, **kw):
    obligatorios = kw.pop("obligatorios", set())
    cands = [Candidato(cat[i], v, obligatorio=i in obligatorios) for i, v in intereses.items()]
    return Planificador(*PLAZA_GRANDE, cands, fecha, hora, minutos, inicio_nombre="Plaza Grande", **kw).resolver()


def test_resolver_fecha_por_dia():
    assert resolver_fecha("miércoles", hoy=date(2026, 12, 7)) == MIERCOLES
    assert resolver_fecha("lunes", hoy=date(2026, 12, 7)) == LUNES
    assert resolver_fecha("2026-12-09") == MIERCOLES


def test_inicio_visita_ultimo_ingreso():
    h = {"mie": [["09:00", "16:00", "15:30"]]}
    assert inicio_visita(h, "mie", a_minutos("15:40"), 30, 30)[0] is None
    assert inicio_visita(h, "mie", a_minutos("08:45"), 30, 30)[0] == a_minutos("09:00")
    assert "cerrado el lunes" in inicio_visita(h, "lun", 600, 30, 30)[1]


def test_escenario_miercoles_respeta_tiempo_y_almuerzo(cat):
    r = plan(cat)
    assert r["ok"]
    assert r["minutos_usados"] <= 240
    almuerzos = [p for p in r["paradas"] if p["almuerzo"]]
    assert len(almuerzos) == 1
    a = almuerzos[0]
    assert "13:00" <= a["inicio"] <= "13:45" and a["visita_min"] >= config.ALMUERZO_MIN
    assert cat[a["id"]].tipo == "mercado"


def test_lunes_excluye_museos_cerrados(cat):
    r = plan(cat, fecha=LUNES)
    ids = {p["id"] for p in r["paradas"]}
    assert "ATR-011" not in ids  # Museo de Arte Colonial cierra los lunes
    assert any("lunes" in e["motivo"] for e in r["excluidos"] if e["id"] == "ATR-011")


def test_umbral_interes(cat):
    r = plan(cat)
    assert "ATR-037" not in {p["id"] for p in r["paradas"]}


def test_exacta_nunca_peor_que_voraz(cat):
    for fecha in (MIERCOLES, LUNES):
        comp = plan(cat, fecha=fecha)["comparacion"]
        assert comp["exacta"]["interes"] >= comp["voraz"]["interes"] - 1e-9


def test_maximo_dos_museos_grandes_seguidos(cat):
    museos = {i: 0.9 for i in config.MUSEOS_GRANDES_IDS}
    r = plan(cat, intereses=museos, hora="09:00", minutos=480, fecha=date(2026, 12, 12))  # sabado
    racha = 0
    for p in r["paradas"]:
        racha = racha + 1 if p["tipo"] == "museo_grande" else 0
        assert racha <= 2


def test_panecillo_en_taxi(cat):
    r = plan(cat, intereses={"ATR-008": 0.9, "ATR-099": 0.5}, obligatorios={"ATR-008"}, hora="09:00", minutos=180)
    pan = next(p for p in r["paradas"] if p["id"] == "ATR-008")
    assert "taxi" in pan["modo"] and pan["taxi_usd"] == config.TAXI_COSTO


def test_obligatorio_desplaza_al_de_menor_interes(cat):
    base = plan(cat)
    ids_base = {p["id"] for p in base["paradas"]}
    nuevo_id = next(i for i in ("ATR-099", "ATR-083") if i not in ids_base)
    r = plan(cat, obligatorios={nuevo_id})
    assert nuevo_id in {p["id"] for p in r["paradas"]}
    assert r["minutos_usados"] <= 240


def test_movilidad_reducida_evita_panecillo(cat):
    r = plan(cat, movilidad_reducida=True)
    assert "ATR-008" not in {p["id"] for p in r["paradas"]}
    assert any("accesibilidad" in e["motivo"] for e in r["excluidos"])


def test_obligatorio_se_suma_a_los_mejores(cat):
    """Un lugar pedido no debe sacar del grupo de candidatos a los 10 mejores."""
    intereses = {**INTERESES, "ATR-051": 0.20}
    cands = [Candidato(cat[i], v, obligatorio=i == "ATR-051") for i, v in intereses.items()]
    p = Planificador(*PLAZA_GRANDE, cands, MIERCOLES, "10:00", 240, inicio_nombre="Plaza Grande")
    top, _ = p.filtrar()
    ids = [c.lugar.id for c in top]
    assert "ATR-051" in ids and len(ids) == config.MAX_CANDIDATOS_EXACTO + 1
