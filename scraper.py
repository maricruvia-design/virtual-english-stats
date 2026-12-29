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
        page.goto("https://metabet.tv", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(12000)

        # Buscar en la página principal y en todos los iframes internos
        todos_los_marcos = [page] + page.frames
        print(f"Marcos detectados: {len(todos_los_marcos)}")

        for marco in todos_los_marcos:
            try:
                virtual_tab = marco.locator("text=/Deporte.*virtual/i").first
                if virtual_tab.is_visible(timeout=2000):
                    virtual_tab.click()
                    print("Clic en Deportes Virtuales")
                    page.wait_for_timeout(4000)
            except Exception:
                pass

            try:
                english_league = marco.locator("text=/Virtual English League/i").first
                if english_league.is_visible(timeout=2000):
                    english_league.click()
                    print("Clic en Virtual English League")
                    page.wait_for_timeout(5000)
            except Exception:
                pass

        # Leer texto de todos los marcos después de hacer clic
        texto_total = ""
        for idx, marco in enumerate(page.frames):
            try:
                t = marco.inner_text("body")
                print(f"Marco {idx} ({marco.url[:40]}): {len(t)} caracteres")
                texto_total += "\n" + t
            except Exception:
                pass

        lineas = [l.strip() for l in texto_total.split("\n") if l.strip()]
        print("Muestra de texto leído:", lineas[:25])

        patron_fecha = re.compile(r"^(\d{2}\.\d{2})\s+(\d{1,2}):(\d{2})$")
        patron_marcador = re.compile(r"^(\d+):(\d+)\((\d+):(\d+)\)$")
        patron_cuota = re.compile(r"^\d+(\.\d+)?$")

        for i in range(len(lineas) - 4):
            m_fecha = patron_fecha.match(lineas[i])
            m_marcador = patron_marcador.match(lineas[i + 1])
            if m_fecha and m_marcador:
                fecha, hora_h, minuto_str = m_fecha.groups()
                hora = f"{hora_h}:{minuto_str}"
                minuto = int(minuto_str)
                g_local, g_visita, g1_local, g1_visita = map(int, m_marcador.groups())
                eq_local = lineas[i + 2]
                eq_visita = lineas[i + 3]

                cuotas = []
                for j in range(i + 4, min(i + 8, len(lineas))):
                    if patron_cuota.match(lineas[j]):
                        cuotas.append(float(lineas[j]))
                
                c1 = cuotas[0] if len(cuotas) >= 1 else 0.0
                cx = cuotas[1] if len(cuotas) >= 2 else 0.0
                c2 = cuotas[2] if len(cuotas) >= 3 else 0.0

                res = "1" if g_local > g_visita else ("2" if g_visita > g_local else "X")
                cuota_ganadora = c1 if res == "1" else (c2 if res == "2" else cx)
                en_franja_40_16 = (minuto >= 40 or minuto <= 16)

                id_partido = f"{fecha}_{hora}_{eq_local}_{eq_visita}"
                partidos_nuevos.append({
                    "id": id_partido,
                    "fecha": fecha,
                    "hora": hora,
                    "minuto": minuto,
                    "local": eq_local,
                    "visita": eq_visita,
                    "goles_local": g_local,
                    "goles_visita": g_visita,
                    "ht_local": g1_local,
                    "ht_visita": g1_visita,
                    "total_goles": g_local + g_visita,
                    "ambos_anotan": (g_local > 0 and g_visita > 0),
                    "resultado": res,
                    "cuotas": [c1, cx, c2],
                    "cuota_ganadora": cuota_ganadora,
                    "es_cuota_20": (cuota_ganadora >= 20.0),
                    "en_franja_40_16": en_franja_40_16,
                    "es_minuto_56": (minuto == 56),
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
