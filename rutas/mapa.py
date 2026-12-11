"""Mapa folium del itinerario (lineamientos, seccion 9): ruta + paradas numeradas con su hora."""
import html
import uuid

import folium

from core import config

COLOR_PIE = "#1d4ed8"
COLOR_TAXI = "#d97706"
COLOR_ALMUERZO = "#15803d"


def generar_mapa(itinerario: dict, prefijo: str = "mapa") -> str:
    """Guarda el HTML en mapas_generados/ y devuelve el nombre del archivo."""
    inicio = itinerario["inicio"]
    m = folium.Map(location=[inicio["lat"], inicio["lon"]], zoom_start=16, tiles="OpenStreetMap")

    folium.Marker([inicio["lat"], inicio["lon"]], tooltip=f"Inicio: {inicio['nombre']} ({itinerario['hora_inicio']})",
                  icon=folium.Icon(color="red", icon="flag")).add_to(m)

    puntos = [(inicio["lat"], inicio["lon"])]
    for p in itinerario["paradas"]:
        for seg in p["segmentos"]:
            if len(seg["coords"]) < 2:
                continue
            taxi = seg["modo"] == "taxi"
            folium.PolyLine(seg["coords"], weight=5, opacity=0.85,
                            color=COLOR_TAXI if taxi else COLOR_PIE,
                            dash_array="8 8" if taxi else None,
                            tooltip="Taxi (guía §7)" if taxi else "A pie").add_to(m)
        color = COLOR_ALMUERZO if p["almuerzo"] else COLOR_PIE
        etiqueta = "Almuerzo · " if p["almuerzo"] else ""
        popup = (f"<b>{p['orden']}. {html.escape(p['nombre'])}</b><br>"
                 f"{etiqueta}Llegada {p['llegada']} · visita {p['inicio']}–{p['salida']}<br>"
                 f"Entrada: USD {p['precio_usd']:.2f} · interés {p['interes']:.2f}<br>"
                 f"<small>{html.escape(p['direccion'])}<br>Horario: {html.escape(p['horario'])}</small><br>"
                 f"<a href='https://www.google.com/maps?q={p['lat']:.6f},{p['lon']:.6f}' target='_blank'>Abrir en Google Maps</a>")
        folium.Marker(
            [p["lat"], p["lon"]],
            tooltip=f"{p['orden']}. {p['nombre']} — {p['inicio']}",
            popup=folium.Popup(popup, max_width=280),
            icon=folium.DivIcon(icon_size=(28, 28), icon_anchor=(14, 14), html=(
                f"<div style='background:{color};color:white;border-radius:50%;width:28px;height:28px;"
                f"line-height:28px;text-align:center;font-weight:bold;border:2px solid white;"
                f"box-shadow:0 1px 4px rgba(0,0,0,.4)'>{p['orden']}</div>")),
        ).add_to(m)
        puntos.append((p["lat"], p["lon"]))

    if len(puntos) > 1:
        m.fit_bounds(puntos, padding=(30, 30))
    nombre = f"{prefijo}_{uuid.uuid4().hex[:8]}.html"
    m.save(str(config.DIR_MAPAS / nombre))
    return nombre
