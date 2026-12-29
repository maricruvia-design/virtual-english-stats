import json
import os
import re
from datetime import datetime
from playwright.sync_api import sync_playwright

ARCHIVO_DATOS = "datos.json"

def cargar_historial():
    if os.path.exists(ARCHIVO_DATOS):
        with open(ARCHIVO_DATOS, "r", encoding="utf-8") as f:
            return json.load(f)
    return []

def guardar_historial(datos):
    with open(ARCHIVO_DATOS, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=2)

def extraer_metabet():
    partidos_nuevos = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Linux; Android 13; SM-G991B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
            viewport={"width": 412, "height": 915}
        )
        page = context.new_page()
        print("Abriendo Metabet...")
        page.goto("https://metabet.tv/es/sport/results", wait_until="networkidle", timeout=60000))
        page.wait_for_timeout(5000)

        # Intentar hacer clic en Deportes Virtuales si está visible
        try:
            virtual_tab = page.locator("text=/Deporte.*virtual/i").first
            if virtual_tab.is_visible():
                virtual_tab.click()
                page.wait_for_timeout(3000)
        except Exception as e:
            print("Aviso pestaña virtual:", e)

        # Hacer clic en Virtual English League Matches
        try:
            english_league = page.locator("text=Virtual English League Matches").first
            english_league.scroll_into_view_if_needed()
            english_league.click()
            page.wait_for_timeout(4000)
        except Exception as e:
            print("Error abriendo Virtual English League:", e)

        # Extraer todo el texto visible de la página
        texto_completo = page.inner_text("body")
        lineas = [l.strip() for l in texto_completo.split("\n") if l.strip()]

        # Buscar patrón de fecha/hora + marcador ej: "28.12 4:00" y "0:4(0:2)"
        patron_fecha = re.compile(r"^(\d{2}\.\d{2})\s+(\d{1,2}:\d{2})$")
        patron_marcador = re.compile(r"^(\d+):(\d+)\((\d+):(\d+)\)$")

        for i in range(len(lineas) - 3):
            m_fecha = patron_fecha.match(lineas[i])
            m_marcador = patron_marcador.match(lineas[i + 1])
            if m_fecha and m_marcador:
                fecha, hora = m_fecha.groups()
                g_local, g_visita, g1_local, g1_visita = map(int, m_marcador.groups())
                eq_local = lineas[i + 2]
                eq_visita = lineas[i + 3]

                id_partido = f"{fecha}_{hora}_{eq_local}_{eq_visita}"
                partidos_nuevos.append({
                    "id": id_partido,
                    "fecha": fecha,
                    "hora": hora,
                    "local": eq_local,
                    "visita": eq_visita,
                    "goles_local": g_local,
                    "goles_visita": g_visita,
                    "ht_local": g1_local,
                    "ht_visita": g1_visita,
                    "total_goles": g_local + g_visita,
                    "ambos_anotan": (g_local > 0 and g_visita > 0),
                    "resultado": "1" if g_local > g_visita else ("2" if g_visita > g_local else "X"),
                    "capturado_en": datetime.now().strftime("%Y-%m-%d %H:%M")
                })

        browser.close()
    return partidos_nuevos

if __name__ == "__main__":
    historial = cargar_historial()
    ids_existentes = {p["id"] for p in historial}
    nuevos = extraer_metabet()

    agregados = 0
    for p in nuevos:
        if p["id"] not in ids_existentes:
            historial.insert(0, p)
            ids_existentes.add(p["id"])
            agregados += 1

    guardar_historial(historial)
    print(f"Proceso finalizado. Nuevos partidos guardados: {agregados}. Total histórico: {len(historial)}")
