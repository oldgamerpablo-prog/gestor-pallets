import io
import json
import math
import re
import unicodedata
from collections import Counter
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

# ============================================================
# 1. CONFIGURACIÓN INICIAL Y MEMORIA
# ============================================================
st.set_page_config(page_title="WMS & TMS Analytics Hub", layout="wide", page_icon="🏢")

MAX_PESO_PALLET = 1200
PESO_MADERA_PALLET = 25

FLOTA_ESTANDAR = {
    "Contenedor 40' High Cube (40H)": {"corto": "40H", "largo": 12.03, "ancho": 2.35, "alto": 2.69, "peso_max": 26500.0, "tipo": "Contenedor"},
    "Contenedor 40' Dry Standard (40ST)": {"corto": "40ST", "largo": 12.03, "ancho": 2.35, "alto": 2.39, "peso_max": 26700.0, "tipo": "Contenedor"},
    "Contenedor 20' High Cube (20H)": {"corto": "20H", "largo": 5.90, "ancho": 2.35, "alto": 2.69, "peso_max": 21600.0, "tipo": "Contenedor"},
    "Contenedor 20' Dry Standard (20ST)": {"corto": "20ST", "largo": 5.90, "ancho": 2.35, "alto": 2.39, "peso_max": 21700.0, "tipo": "Contenedor"},
    "Rampla / Semirremolque 13.6m (28 Ton)": {"corto": "Rampla", "largo": 13.60, "ancho": 2.48, "alto": 2.70, "peso_max": 28000.0, "tipo": "Camión"},
    "Camión Rígido Torton 8.5m (16 Ton)": {"corto": "Torton 8.5m", "largo": 8.50, "ancho": 2.45, "alto": 2.50, "peso_max": 16000.0, "tipo": "Camión"},
    "Camión Mediano Reparto 6.5m (10 Ton)": {"corto": "Camión 6.5m", "largo": 6.50, "ancho": 2.45, "alto": 2.40, "peso_max": 10000.0, "tipo": "Camión"},
    "Furgón Urbano 4.2m (1.8 Ton útil)": {"corto": "Furgón 4.2m", "largo": 4.20, "ancho": 2.05, "alto": 2.00, "peso_max": 1800.0, "tipo": "Furgón"},
    "Personalizado (Medidas Manuales)": {"corto": "Personalizado", "largo": 12.00, "ancho": 2.45, "alto": 2.50, "peso_max": 24000.0, "tipo": "Camión"}
}

ORDEN_PRIORIDAD_FLOTA = ["40H", "40ST", "20H", "20ST", "Rampla", "Torton 8.5m", "Camión 6.5m", "Furgón 4.2m", "Personalizado"]
CACHE_PINWHEEL = {}

defaults_estado = {
    "menu_seleccion": "🏠 Portada Principal",
    "tipo_stock": "Stock Promedio",
    "modo_paletizacion": "OPTIMO",
    "bodegas_sel": [],
    "skus_activos": [],
    "skus_invalidos": [],
    "df_original": None,
    "df_resultados": None,
    "mapa_columnas": None,
    "historial_inbound": pd.DataFrame(columns=["Fecha", "Proveedor", "SKU", "Unidades", "Pallets_Generados", "Ubicacion_Sugerida", "Estado"]),
    "ordenes_picking": [],
    "manifiesto_transporte": [],
    "res_transporte": None,
    "layout_generado": False,
    "res_layout_actual": None,
    "kpi_layout_capacidad": 0,
    "kpi_layout_ubicados": 0
}
for k, v in defaults_estado.items():
    if k not in st.session_state:
        st.session_state[k] = v

parametros_layout = {
    "l_bod": 50.0, "a_bod": 40.0, "alt_bod": 7.0, "cant_pilares_x": 4, "cant_pilares_y": 1,
    "dist_pilares_x": 20.0, "dist_pilares_y": 15.0, "ofi_pos_x": 0.0, "ofi_pos_y": 0.0,
    "ofi_largo": 10.0, "ofi_ancho": 5.0, "ofi_alto": 3.5, "pallets_viga": 2,
    "peso_max_pallet": 2000.0, "tipo_flujo": "Flujo en I (Línea Recta)", "ancho_porton": 6.0,
    "orientacion_rack": "Horizontal (X)", "pasillo": 3.0, "cant_pas_trans": 0, "ancho_pas_trans": 3.0,
    "alt_grua": 10.5, "peso_max_grua": 1500.0, "cant_ptas_norte": 0, "w_ptas_norte": 6.0,
    "cant_ptas_sur": 0, "w_ptas_sur": 6.0, "cant_ptas_este": 0, "w_ptas_este": 6.0,
    "cant_ptas_oeste": 0, "w_ptas_oeste": 6.0, "fuente_datos": "Data Optimizada",
    "filtro_sublayout": "TODOS", "chk_a": True, "chk_b": True, "chk_c": True,
    "consolidar_saldos": False, "modo_vista_color": "3 Zonas (ABC)", "racks_en_pared": False,
    "forma_pilar": "Cuadrado / Rectangular", "pilar_largo": 0.5, "pilar_ancho": 0.5
}
for k, v in parametros_layout.items():
    if k not in st.session_state:
        st.session_state[k] = v

css_styles = "<style>.box-3d{transition:all 0.25s cubic-bezier(0.25,0.8,0.25,1);cursor:crosshair;}.box-3d:hover{transform:scale(1.08) translateY(-3px);box-shadow:0 10px 20px rgba(0,0,0,0.4)!important;z-index:100!important;filter:brightness(1.1);}.cota-linea,.cota-linea-v{position:absolute;display:flex;align-items:center;justify-content:center;font-size:10px;color:#475569;font-weight:bold;background-repeat:no-repeat;}.cota-linea{border-left:1px solid #64748b;border-right:1px solid #64748b;background-image:linear-gradient(#64748b,#64748b);background-size:100% 1px;background-position:center;}.cota-linea-v{border-top:1px solid #64748b;border-bottom:1px solid #64748b;background-image:linear-gradient(#64748b,#64748b);background-size:1px 100%;background-position:center;flex-direction:column;}.cota-texto{background:white;padding:2px 4px;border-radius:3px;z-index:2;}.kpi-box{background:#ffffff;border:1px solid #e2e8f0;padding:15px;border-radius:8px;text-align:center;box-shadow:0 1px 3px rgba(0,0,0,0.1);}.kpi-title{font-size:11px;color:#64748b;font-weight:600;text-transform:uppercase;letter-spacing:0.5px;margin-bottom:5px;}.kpi-value{font-size:24px;font-weight:700;color:#0f172a;}.kpi-box-danger{background:#fef2f2!important;border:1px solid #fecaca!important;}.kpi-value-danger{color:#dc2626!important;}</style>"
color_styles = "<style>.hero-container-color{background:linear-gradient(135deg,#0f172a 0%,#1e3a8a 50%,#0369a1 100%);border-radius:16px;padding:42px 30px;text-align:center;box-shadow:0 12px 30px rgba(15,23,42,0.25);margin-bottom:28px;}.hero-title-color{font-size:3.2rem;font-weight:900;color:#ffffff;letter-spacing:-1px;margin-bottom:10px;text-align:center;}.hero-subtitle-color{color:#e2e8f0;font-size:1.15rem;font-weight:400;max-width:880px;margin:0 auto;line-height:1.5;text-align:center;}.color-card{background:#ffffff;border-radius:14px;padding:22px;height:215px;display:flex;flex-direction:column;justify-content:space-between;box-shadow:0 6px 18px rgba(0,0,0,0.05);transition:all 0.3s ease;margin-bottom:12px;border-top:5px solid #2563eb;}.color-card-green{border-top-color:#059669;}.color-card-purple{border-top-color:#7c3aed;}.color-card-amber{border-top-color:#d97706;}.color-card-rose{border-top-color:#e11d48;}.color-card-cyan{border-top-color:#0891b2;}.color-card:hover{box-shadow:0 12px 28px rgba(0,0,0,0.12);transform:translateY(-4px);}.card-icon-header{display:flex;align-items:center;justify-content:space-between;}.card-icon{font-size:1.9rem;}.card-tag-color{font-size:0.72rem;font-weight:800;padding:4px 12px;border-radius:20px;letter-spacing:0.5px;}.tag-blue{background:#dbeafe;color:#1e40af;}.tag-green{background:#d1fae5;color:#065f46;}.tag-purple{background:#ede9fe;color:#5b21b6;}.tag-cyan{background:#cffafe;color:#155e75;}.color-card-title{color:#0f172a;font-size:1.18rem;font-weight:800;margin:8px 0 5px 0;}.color-card-desc{color:#475569;font-size:0.87rem;line-height:1.42;margin:0;}</style>"

def clean_html(html_str):
    return "\n".join(line.strip() for line in html_str.split("\n"))

# ============================================================
# 2. FUNCIONES CORE INTELIGENTES Y SELECTOR UNIFICADO DE BOTONES
# ============================================================
def norm_txt(valor):
    t = "" if valor is None else str(valor)
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode("ascii").lower())).strip()

def es_numero(valor):
    try: return pd.notna(valor) and math.isfinite(float(valor))
    except: return False

def a_float(valor, default=np.nan):
    try: return float(valor) if pd.notna(valor) else default
    except: return default

def fmt(valor, dec=1): return f"{float(valor):,.{dec}f}" if es_numero(valor) else "N/D"

def encontrar_columna(columnas, incluir, excluir=()):
    for col in columnas:
        n = norm_txt(col)
        if all(p in n for p in incluir) and not any(p in n for p in excluir): return col
    return None

def es_formato_circular(formato):
    return any(k in norm_txt(formato) for k in ["tambor", "balde", "bidon", "cunete", "barril", "tarro", "lata", "cilindro"]) if not pd.isna(formato) else False

@st.cache_data
def procesar_datos(df_original, df_ref_original=None):
    cols = list(df_original.columns)
    normalizados = {c: norm_txt(c) for c in cols}
    mapa = {}
    mapa["sku"] = encontrar_columna(cols, ["codigo", "producto"]) or encontrar_columna(cols, ["sku"]) or encontrar_columna(cols, ["codigo"]) or cols[0]
    mapa["stock_promedio"] = encontrar_columna(cols, ["stock", "promedio"]) or encontrar_columna(cols, ["promedio"]) or encontrar_columna(cols, ["stock"])
    mapa["stock_maximo"] = encontrar_columna(cols, ["stock", "maximo"]) or encontrar_columna(cols, ["maximo"]) or mapa["stock_promedio"]
    mapa["stock"] = mapa["stock_promedio"]
    mapa["peso"] = encontrar_columna(cols, ["peso"], ["total", "pallet", "optimo", "excel"])
    mapa["formato"] = encontrar_columna(cols, ["formato", "principal"]) or encontrar_columna(cols, ["formato"])
    largos = [c for c in cols if "largo" in normalizados[c] and "pallet" not in normalizados[c]]
    anchos = [c for c in cols if "ancho" in normalizados[c] and "pallet" not in normalizados[c]]
    altos = [c for c in cols if "alto" in normalizados[c] and "pallet" not in normalizados[c] and "altura" not in normalizados[c]]
    mapa["largo"] = largos[0] if largos else None
    mapa["ancho"] = anchos[0] if anchos else None
    if mapa["ancho"] is None and len(largos) >= 2: mapa["ancho"] = largos[1]
    mapa["alto"] = altos[0] if altos else None
    mapa["largo_pallet"] = me_lp = encontrar_columna(cols, ["largo", "pallet"])
    mapa["ancho_pallet"] = me_ap = encontrar_columna(cols, ["ancho", "pallet"])
    mapa["altura_pallet"] = encontrar_columna(cols, ["altura", "pallet"], ["total", "paletizada", "palletizada"]) or me_lp or me_ap
    mapa["unidades_pallet"] = encontrar_columna(cols, ["unidades", "pallet"])
    mapa["altura_total"] = encontrar_columna(cols, ["altura", "total", "pallet"]) or encontrar_columna(cols, ["altura", "paletizada"]) or encontrar_columna(cols, ["altura", "palletizada"]) or me_lp
    mapa["abc"] = encontrar_columna(cols, ["abc"], ["xyz"])
    mapa["xyz"] = encontrar_columna(cols, ["xyz"], ["abc"])
    mapa["abc_xyz"] = encontrar_columna(cols, ["abc", "xyz"])
    mapa["familia"] = encontrar_columna(cols, ["familia"])
    mapa["bodega"] = encontrar_columna(cols, ["bodega"])
    mapa["ranking"] = encontrar_columna(cols, ["ranking"])
    mapa["apilable"] = encontrar_columna(cols, ["apilable"], ["piso", "maximo", "niveles"]) or encontrar_columna(cols, ["apilable"])
    mapa["max_niveles_apil"] = encontrar_columna(cols, ["maximo", "niveles", "apilamiento"])

    df_trabajo = df_original.copy()
    if ("Pallets_Totales_Optimo" in df_trabajo.columns or "PALLETS_TOTALES_OPTIMOS" in df_trabajo.columns) and mapa["largo"] is None:
        mapa["is_opt_report"] = True
        mapa["stock"] = "Stock" if "Stock" in df_trabajo.columns else mapa.get("stock")
        mapa["stock_promedio"] = "Stock_Promedio" if "Stock_Promedio" in df_trabajo.columns else mapa.get("stock")
        mapa["stock_maximo"] = "Stock_Maximo" if "Stock_Maximo" in df_trabajo.columns else mapa.get("stock")
        mapa["formato"] = "Formato" if "Formato" in df_trabajo.columns else mapa.get("formato")
        mapa["abc"] = "Clasificacion_ABC" if "Clasificacion_ABC" in df_trabajo.columns else mapa.get("abc")
        mapa["xyz"] = "Clasificacion_XYZ" if "Clasificacion_XYZ" in df_trabajo.columns else mapa.get("xyz")
        mapa["abc_xyz"] = "Matriz_ABC_XYZ" if "Matriz_ABC_XYZ" in df_trabajo.columns else mapa.get("abc_xyz")
        mapa["familia"] = "Familia" if "Familia" in df_trabajo.columns else mapa.get("familia")
        mapa["bodega"] = "Bodega" if "Bodega" in df_trabajo.columns else mapa.get("bodega")
        mapa["ranking"] = "Ranking" if "Ranking" in df_trabajo.columns else mapa.get("ranking")
        df_trabajo[mapa["sku"]] = df_trabajo[mapa["sku"]].astype(str).str.strip()
        if mapa.get("abc") and mapa["abc"] in df_trabajo.columns: df_trabajo[mapa["abc"]] = df_trabajo[mapa["abc"]].fillna("C").astype(str).str.strip().str.upper()
        if mapa.get("xyz") and mapa["xyz"] in df_trabajo.columns: df_trabajo[mapa["xyz"]] = df_trabajo[mapa["xyz"]].fillna("Z").astype(str).str.strip().str.upper()
        return df_trabajo, mapa
    else:
        mapa["is_opt_report"] = False
        df_trabajo[mapa["sku"]] = df_trabajo[mapa["sku"]].astype(str).str.strip()
        if mapa.get("abc") and mapa["abc"] in df_trabajo.columns: df_trabajo[mapa["abc"]] = df_trabajo[mapa["abc"]].fillna("C").astype(str).str.strip().str.upper()
        if mapa.get("xyz") and mapa["xyz"] in df_trabajo.columns: df_trabajo[mapa["xyz"]] = df_trabajo[mapa["xyz"]].fillna("Z").astype(str).str.strip().str.upper()
        precalc = df_trabajo.apply(lambda fila: precalcular_fila(fila, mapa), axis=1)
        for col_p in precalc.columns:
            df_trabajo[col_p] = precalc[col_p]
        # Si la hoja cargada fue la 3_Data_Optimizada_Filtrada pero tenemos hoja original de respaldo, rescatar Capacidad_Excel original
        if df_ref_original is not None and not df_ref_original.empty:
            cols_r = list(df_ref_original.columns)
            col_sku_r = encontrar_columna(cols_r, ["codigo", "producto"]) or encontrar_columna(cols_r, ["sku"]) or cols_r[0]
            col_cap_r = encontrar_columna(cols_r, ["unidades", "pallet"]) or ("Capacidad_Excel" if "Capacidad_Excel" in cols_r else None)
            if col_sku_r and col_cap_r:
                map_ex = dict(zip(df_ref_original[col_sku_r].astype(str).str.strip(), pd.to_numeric(df_ref_original[col_cap_r], errors="coerce")))
                df_trabajo["Capacidad_Excel"] = df_trabajo[mapa["sku"]].map(map_ex).fillna(df_trabajo["Capacidad_Excel"])
        return df_trabajo, mapa

def mejor_distribucion_filas(largo, ancho, largo_pallet, ancho_pallet):
    if not all(es_numero(v) and float(v) > 0 for v in [largo, ancho, largo_pallet, ancho_pallet]): return {"cantidad": 0, "cajas": [], "filas": []}
    largo, ancho, largo_pallet, ancho_pallet = map(float, [largo, ancho, largo_pallet, ancho_pallet])
    opciones, mejor = [{"tipo": "Normal", "largo": largo, "ancho": ancho}, {"tipo": "Cruzada", "largo": ancho, "ancho": largo}], {"cantidad": 0, "filas": []}
    max_n, max_c = int(math.floor(ancho_pallet / opciones[0]["ancho"])), int(math.floor(ancho_pallet / opciones[1]["ancho"]))
    p_f_n, p_f_c = int(math.floor(largo_pallet / opciones[0]["largo"])), int(math.floor(largo_pallet / opciones[1]["largo"]))
    for n_n in range(max_n + 1):
        for n_c in range(max_c + 1):
            if (n_n * opciones[0]["ancho"] + n_c * opciones[1]["ancho"]) <= ancho_pallet + 1e-9:
                tot = (n_n * p_f_n + n_c * p_f_c)
                if tot > mejor["cantidad"]: mejor = {"cantidad": tot, "filas": ([opciones[0]] * n_n) + ([opciones[1]] * n_c)}
    cajas, y = [], 0.0
    for fila in mejor["filas"]:
        for i in range(int(math.floor(largo_pallet / fila["largo"]))): cajas.append({"x": i * fila["largo"], "y": y, "largo": fila["largo"], "ancho": fila["ancho"]})
        y += fila["ancho"]
    return {"cantidad": mejor["cantidad"], "cajas": cajas}

def valor_col(fila, key, mapa):
    col = mapa.get(key)
    return fila[col] if col is not None and col in fila.index else np.nan

def precalcular_fila(fila, mapa):
    cap_base, largo, ancho, alto, peso_u = a_float(valor_col(fila, "unidades_pallet", mapa)), a_float(valor_col(fila, "largo", mapa)), a_float(valor_col(fila, "ancho", mapa)), a_float(valor_col(fila, "alto", mapa)), a_float(valor_col(fila, "peso", mapa))
    l_p, a_p, alt_p, alt_t = a_float(valor_col(fila, "largo_pallet", mapa), 120), a_float(valor_col(fila, "ancho_pallet", mapa), 120), a_float(valor_col(fila, "altura_pallet", mapa), 15), a_float(valor_col(fila, "altura_total", mapa))
    layout = mejor_distribucion_filas(largo, ancho, l_p, a_p)
    u_niv, n_alt, n_peso = layout["cantidad"], float('inf'), float('inf')
    if all(es_numero(v) and v > 0 for v in [alt_t, alt_p, alto]) and alt_t > alt_p: n_alt = math.floor((alt_t - alt_p) / alto)
    if es_numero(peso_u) and peso_u > 0 and u_niv > 0: n_peso = math.floor((MAX_PESO_PALLET - PESO_MADERA_PALLET) / (u_niv * peso_u))
    niv_opt = min(n_alt, n_peso)
    if math.isinf(niv_opt) or niv_opt <= 0: niv_opt = max(1, int(round(cap_base / u_niv))) if (es_numero(cap_base) and u_niv > 0) else 1
    return pd.Series({"Capacidad_Excel": cap_base, "Capacidad_Optima": int(u_niv * niv_opt), "Unidades_Por_Nivel": u_niv, "Niveles_Optimos": niv_opt})

def clasificar_estado_simple(estado_str):
    st_up = str(estado_str).upper()
    if "SOBREPESO" in st_up or "PELIGRO" in st_up: return "🚨 SOBREPESO (>1200kg)"
    if "SIN STOCK" in st_up: return "❌ SIN STOCK"
    if "REVISAR" in st_up: return "⚠️ REVISAR DATOS"
    if "EXCEL:" in st_up: return "🔄 OPTIMIZABLE"
    return "✅ OK"

def calcular_metricas_dinamicas(fila, mapa, modo="EXCEL"):
    escenario_stock = st.session_state.get("tipo_stock", "Stock Promedio")
    key_stock = "stock_maximo" if escenario_stock == "Stock Máximo" else "stock_promedio"
    if mapa.get("is_opt_report"):
        col_stock = mapa.get(key_stock, mapa.get("stock", "Stock"))
        if col_stock not in fila.index: col_stock = mapa.get("stock", "Stock")
        stock = a_float(fila.get(col_stock), 0)
        if modo == "OPTIMO":
            cap_usada, efi_vol, estado = a_float(fila.get("Capacidad_Optima"), 0), a_float(fila.get("Eficiencia_Vol_Optimo_%"), np.nan), str(fila.get("Estado_Optimo", "OK"))
            peso_rep = a_float(fila.get("Peso_Pallet_Optimo_kg"), np.nan)
        else:
            cap_usada, efi_vol, estado = a_float(fila.get("Capacidad_Excel"), 0), a_float(fila.get("Eficiencia_Vol_Excel_%"), np.nan), str(fila.get("Estado_Excel", "OK"))
            peso_rep = a_float(fila.get("Peso_Pallet_Excel_kg"), np.nan)
        pallets = int(math.ceil(stock / cap_usada)) if stock > 0 and cap_usada > 0 else 0
        ult_unids = (stock - (pallets - 1) * cap_usada) if pallets > 0 else 0
        if ult_unids == 0 and stock > 0: ult_unids = cap_usada
        pallets_comp = pallets - 1 if pallets > 0 and ult_unids < cap_usada else pallets
        u_sob = 0 if ult_unids == cap_usada else ult_unids
        ult_pct = (ult_unids / cap_usada * 100) if cap_usada > 0 else 0
        peso_u = a_float(valor_col(fila, "peso", mapa))
        peso_pal = peso_rep if es_numero(peso_rep) else ((cap_usada * peso_u) + PESO_MADERA_PALLET if es_numero(peso_u) else 600.0)
        peso_neto_u = (peso_pal - PESO_MADERA_PALLET) / cap_usada if (es_numero(peso_pal) and cap_usada > 0) else (peso_u if es_numero(peso_u) else 15.0)
        peso_sob = (u_sob * peso_neto_u) + PESO_MADERA_PALLET if u_sob > 0 else 0.0
        return {
            "Capacidad_Usada": cap_usada, "Pallets": int(pallets), "Unidades_Ultimo": ult_unids,
            "Ocupacion_Ultimo": ult_pct, "Peso_Pallet": peso_pal, "Peso_Saldo_kg": peso_sob,
            "Alto_Full_m": 1.65, "Alto_Saldo_m": max(0.32, 1.65 * (ult_pct / 100.0)) if u_sob > 0 else 0.0,
            "Largo_Pal_m": 1.20, "Ancho_Pal_m": 1.20, "Apilable": True, "Saldo_Cama_Plana": False,
            "Estado": estado, "Cap_Excel": a_float(fila.get("Capacidad_Excel"), 0),
            "Cap_Optima": a_float(fila.get("Capacidad_Optima"), 0), "Eficiencia_Volumen": efi_vol,
            "Pallets_Completos": int(pallets_comp), "Unidades_Sobrante": u_sob, "Stock": stock
        }

    stock = a_float(valor_col(fila, key_stock, mapa), 0)
    cap_ex, cap_op = a_float(fila.get("Capacidad_Excel"), 0), int(fila.get("Capacidad_Optima", 0))
    u_niv = a_float(fila.get("Unidades_Por_Nivel"), 0)
    peso_u, largo, ancho, alto = a_float(valor_col(fila, "peso", mapa)), a_float(valor_col(fila, "largo", mapa)), a_float(valor_col(fila, "ancho", mapa)), a_float(valor_col(fila, "alto", mapa))
    l_p, a_p, alt_p, alt_t = a_float(valor_col(fila, "largo_pallet", mapa), 120), a_float(valor_col(fila, "ancho_pallet", mapa), 120), a_float(valor_col(fila, "altura_pallet", mapa), 15), a_float(valor_col(fila, "altura_total", mapa), 175)
    cap_usada = cap_op if (modo == "OPTIMO" and cap_op > 0) else int(round(cap_ex)) if (modo == "EXCEL" and es_numero(cap_ex) and cap_ex > 0) else cap_op
    pallets = int(math.ceil(stock / cap_usada)) if stock > 0 and cap_usada > 0 else 0
    ult_unids = (stock - (pallets - 1) * cap_usada) if pallets > 0 else 0
    if ult_unids == 0 and stock > 0: ult_unids = cap_usada
    pallets_comp = pallets - 1 if pallets > 0 and ult_unids < cap_usada else pallets
    u_sob = 0 if ult_unids == cap_usada else ult_unids
    peso_pal = (cap_usada * peso_u) + PESO_MADERA_PALLET if es_numero(peso_u) else 600.0
    peso_sob = (u_sob * peso_u) + PESO_MADERA_PALLET if (u_sob > 0 and es_numero(peso_u)) else (peso_pal * (u_sob / max(1, cap_usada)) if u_sob > 0 else 0.0)

    # Cálculo físico exacto de alturas reales en metros (Pallet Completo y Pallet Saldo)
    if es_numero(u_niv) and u_niv > 0 and es_numero(alto) and alto > 0 and es_numero(alt_p):
        niv_full = int(math.ceil(cap_usada / u_niv))
        h_geom_cm = alt_p + (niv_full * alto)
        if modo == "EXCEL" and es_numero(alt_t) and alt_t > 0:
            alto_full_m = min(alt_t, h_geom_cm) / 100.0
        else:
            alto_full_m = h_geom_cm / 100.0
        if u_sob > 0:
            niv_sob = int(math.ceil(u_sob / u_niv))
            alto_sob_m = max(0.28, min(alto_full_m, (alt_p + niv_sob * alto) / 100.0))
            cama_plana = (abs(u_sob % u_niv) < 1e-6)
        else:
            alto_sob_m = 0.0
            cama_plana = False
    else:
        alto_full_m = (alt_t / 100.0) if (es_numero(alt_t) and alt_t > 0) else 1.65
        alto_sob_m = max(0.30, alto_full_m * (u_sob / max(1, cap_usada))) if u_sob > 0 else 0.0
        cama_plana = False

    apil_raw = valor_col(fila, "apilable", mapa)
    max_niv_apil = a_float(valor_col(fila, "max_niveles_apil", mapa), 2)
    es_apil_sku = True
    if pd.notna(apil_raw) and norm_txt(apil_raw) in ("no", "false", "0", "n"):
        es_apil_sku = False
    if es_numero(max_niv_apil) and max_niv_apil < 2:
        es_apil_sku = False

    vol_prod = (largo * ancho * alto * cap_usada) if all(es_numero(v) for v in [largo, ancho, alto]) else np.nan
    vol_pallet = (l_p * a_p * (alt_t - alt_p)) if all(es_numero(v) for v in [l_p, a_p, alt_t, alt_p]) and alt_t > alt_p else np.nan
    efi_vol = (vol_prod / vol_pallet * 100) if es_numero(vol_prod) and es_numero(vol_pallet) and vol_pallet > 0 else np.nan

    estado = "OK"
    if stock <= 0: estado = "SIN STOCK"
    elif cap_usada <= 0: estado = "REVISAR DATOS"
    elif es_numero(peso_pal) and peso_pal > MAX_PESO_PALLET: estado = "⚠️ PELIGRO: SOBREPESO (>1200kg)"
    elif modo == "EXCEL" and abs((cap_op - cap_ex) if es_numero(cap_ex) else 0) > 0: estado = f"⚠️ EXCEL: {int(cap_ex)}u | ÓPTIMO: {cap_op}u"

    return {
        "Capacidad_Usada": cap_usada, "Pallets": int(pallets), "Unidades_Ultimo": ult_unids,
        "Ocupacion_Ultimo": (ult_unids / cap_usada * 100) if cap_usada > 0 else 0,
        "Peso_Pallet": peso_pal, "Peso_Saldo_kg": peso_sob,
        "Alto_Full_m": round(alto_full_m, 3), "Alto_Saldo_m": round(alto_sob_m, 3),
        "Largo_Pal_m": round((l_p if es_numero(l_p) and l_p > 0 else 120.0) / 100.0, 3),
        "Ancho_Pal_m": round((a_p if es_numero(a_p) and a_p > 0 else 120.0) / 100.0, 3),
        "Apilable": es_apil_sku, "Saldo_Cama_Plana": cama_plana,
        "Estado": estado, "Cap_Excel": cap_ex, "Cap_Optima": cap_op,
        "Eficiencia_Volumen": efi_vol, "Pallets_Completos": int(pallets_comp),
        "Unidades_Sobrante": u_sob, "Stock": stock
    }

def render_botones_modo_paletizacion(key_prefix, df_ref=None, mapa_ref=None):
    """Renderiza dos botones interactivos lado a lado para elegir entre Data Original (EXCEL) y Paletización Optimizada (OPTIMO), sincronizados globalmente."""
    modo_actual = st.session_state.get("modo_paletizacion", "OPTIMO")
    txt_ex = "📄 Data Original (EXCEL)"
    txt_op = "✨ Paletización Optimizada (ÓPTIMO)"

    if df_ref is not None and mapa_ref is not None and not df_ref.empty:
        df_tmp = df_ref
        if getattr(st.session_state, "bodegas_sel", []) and mapa_ref.get("bodega") in df_tmp.columns:
            df_tmp = df_tmp[df_tmp[mapa_ref["bodega"]].isin(st.session_state.bodegas_sel)]
        tot_ex = sum(calcular_metricas_dinamicas(r, mapa_ref, "EXCEL")["Pallets"] for _, r in df_tmp.iterrows())
        tot_op = sum(calcular_metricas_dinamicas(r, mapa_ref, "OPTIMO")["Pallets"] for _, r in df_tmp.iterrows())
        txt_ex = f"📄 Data Original (EXCEL) — {tot_ex:,} Pallets"
        txt_op = f"✨ Paletización Optimizada (ÓPTIMO) — {tot_op:,} Pallets"

    st.markdown("<div style='font-size:12px;font-weight:800;color:#334155;margin-bottom:6px;'>⚙️ MODO DE PALETIZACIÓN A EVALUAR (BOTONES A ELECCIÓN):</div>", unsafe_allow_html=True)
    b_col1, b_col2 = st.columns(2)
    with b_col1:
        if st.button(txt_ex, key=f"btn_modo_ex_{key_prefix}", type="primary" if modo_actual == "EXCEL" else "secondary", use_container_width=True):
            st.session_state.modo_paletizacion = "EXCEL"
            st.session_state.fuente_datos = "Data Original"
            st.rerun()
    with b_col2:
        if st.button(txt_op, key=f"btn_modo_op_{key_prefix}", type="primary" if modo_actual == "OPTIMO" else "secondary", use_container_width=True):
            st.session_state.modo_paletizacion = "OPTIMO"
            st.session_state.fuente_datos = "Data Optimizada"
            st.rerun()
    return st.session_state.modo_paletizacion

def formatear_resumen_flota(camiones):
    if not camiones:
        return "0 Unidades"
    conteo = Counter(c.get("corto", "Unidad") for c in camiones)
    claves_ord = sorted(conteo.keys(), key=lambda k: ORDEN_PRIORIDAD_FLOTA.index(k) if k in ORDEN_PRIORIDAD_FLOTA else 99)
    partes = []
    for corto in claves_ord:
        cant = conteo[corto]
        if corto in ("40H", "40ST", "20H", "20ST"):
            partes.append(f"{cant} de {corto}")
        elif corto == "Rampla":
            partes.append(f"{cant} Rampla" if cant == 1 else f"{cant} Ramplas")
        elif corto == "Torton 8.5m":
            partes.append(f"{cant} Torton 8.5m" if cant == 1 else f"{cant} Tortons 8.5m")
        elif corto == "Camión 6.5m":
            partes.append(f"{cant} Camión 6.5m" if cant == 1 else f"{cant} Camiones 6.5m")
        elif corto == "Furgón 4.2m":
            partes.append(f"{cant} Furgón 4.2m" if cant == 1 else f"{cant} Furgones 4.2m")
        else:
            partes.append(f"{cant} {corto}")
    if len(partes) == 1:
        return partes[0]
    return ", ".join(partes[:-1]) + " y " + partes[-1]

def generar_excel_descarga(df_original, df_resultados, mapa):
    output = io.BytesIO()
    comparativo_rows = []
    for _, row in df_resultados.iterrows():
        m_ex, m_op = calcular_metricas_dinamicas(row, mapa, "EXCEL"), calcular_metricas_dinamicas(row, mapa, "OPTIMO")
        dif = m_op["Cap_Optima"] - m_ex["Cap_Excel"] if es_numero(m_ex["Cap_Excel"]) else m_op["Cap_Optima"]
        comparativo_rows.append({
            "SKU": row[mapa["sku"]] if mapa.get("sku") else "N/D", "Familia": row.get(mapa.get("familia"), "N/D"), "Ranking": row.get(mapa.get("ranking"), "N/D"),
            "Clasificacion_ABC": row.get(mapa.get("abc"), "N/D"), "Clasificacion_XYZ": row.get(mapa.get("xyz"), "N/D"), "Matriz_ABC_XYZ": row.get(mapa.get("abc_xyz"), "N/D"),
            "Bodega": row.get(mapa.get("bodega"), "N/D"), "Formato": row.get(mapa.get("formato"), "N/D"), "Stock": m_ex["Stock"], "Capacidad_Excel": m_ex["Cap_Excel"],
            "Capacidad_Optima": m_op["Cap_Optima"], "Diferencia_Unidades": dif, "Pallets_Totales_Excel": m_ex["Pallets"], "Pallets_Completos_Excel": m_ex["Pallets_Completos"],
            "Unidades_Sobrante_Excel": m_ex["Unidades_Sobrante"], "Pallets_Totales_Optimo": m_op["Pallets"], "Pallets_Completos_Optimo": m_op["Pallets_Completos"],
            "Unidades_Sobrante_Optimo": m_op["Unidades_Sobrante"], "Peso_Pallet_Excel_kg": m_ex["Peso_Pallet"], "Peso_Pallet_Optimo_kg": m_op["Peso_Pallet"],
            "Eficiencia_Vol_Excel_%": m_ex["Eficiencia_Volumen"], "Eficiencia_Vol_Optimo_%": m_op["Eficiencia_Volumen"], "Estado_Excel": m_ex["Estado"], "Estado_Optimo": m_op["Estado"]
        })
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        pd.DataFrame(comparativo_rows).to_excel(writer, sheet_name="1_Analisis_Comparativo", index=False)
        df_original.loc[df_resultados.index].copy().to_excel(writer, sheet_name="2_Data_Original_Filtrada", index=False)
        df_resultados.to_excel(writer, sheet_name="3_Data_Optimizada_Filtrada", index=False)
    output.seek(0)
    return output

def generar_wms_excel(df_base, almacen, mapa):
    pos, slots_rows = {}, []
    for s in almacen:
        if s['ocupado']: pos.setdefault(str(s['sku']).upper(), []).append(s['id_posicion'])
        slots_rows.append({"ID_Posicion": s['id_posicion'], "Pasillo": s['letra_pasillo'], "Modulo": s['modulo'], "Nivel": s['nivel'], "Slot": s['slot'], "SKU": s.get('sku', 'VACIO'), "Estado": "Ocupado" if s['ocupado'] else "Vacío", "Zona_ABC": s.get('abc', 'N/D'), "Es_Mixto": "SI" if s.get('es_mixto') else "NO"})
    df_exp = df_base.copy()
    col_sku = mapa.get("sku", df_exp.columns[0])
    df_exp['Posiciones_Layout_WMS'] = df_exp[col_sku].apply(lambda x: ", ".join(pos.get(str(x).strip().upper(), ["Sin Ubicar"])))
    ocupados = sum(1 for s in almacen if s['ocupado'])
    resumen_data = [{"Total_Slots_Racks": len(almacen), "Total_Slots_Ocupados": ocupados, "Total_Slots_Vacios": len(almacen) - ocupados, "Porcentaje_Ocupacion": f"{(ocupados/len(almacen)*100):.1f}%" if almacen else "0%"}]
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as w:
        df_exp.to_excel(w, sheet_name="1_Asignacion_WMS", index=False)
        pd.DataFrame(slots_rows).to_excel(w, sheet_name="2_Mapa_Malla_Slots", index=False)
        pd.DataFrame(resumen_data).to_excel(w, sheet_name="3_Resumen_Capacidad", index=False)
    output.seek(0)
    return output

def generar_manifiesto_transporte_excel(camiones, modo_usado="OPTIMO", bodegas_txt="Todas"):
    output = io.BytesIO()
    frase_ejecutiva = formatear_resumen_flota(camiones)
    conteo_tipos = {}
    for c in camiones:
        clave = c.get("corto", "Unidad")
        if clave not in conteo_tipos:
            conteo_tipos[clave] = {"Tipo_Equipo": c.get("veh_nombre", clave), "Codigo_Corto": clave, "Cantidad_Unidades": 0, "Medidas_Utiles_m": f"{c['l']:.2f} x {c['a']:.2f} x {c['h']:.2f}", "Capacidad_Max_Unit_kg": c["p_max"], "Total_Pallets_Asignados": 0, "Peso_Total_Asignado_kg": 0.0, "Ocupacion_Piso_Prom_%": [], "Ocupacion_Peso_Prom_%": []}
        conteo_tipos[clave]["Cantidad_Unidades"] += 1
        conteo_tipos[clave]["Total_Pallets_Asignados"] += len(c["items"])
        conteo_tipos[clave]["Peso_Total_Asignado_kg"] += c["peso_actual"]
        conteo_tipos[clave]["Ocupacion_Piso_Prom_%"].append(c["pct_piso"])
        conteo_tipos[clave]["Ocupacion_Peso_Prom_%"].append(c["pct_peso"])

    filas_ejecutivo = [{
        "Modo_Paletizacion": "Original (EXCEL)" if modo_usado == "EXCEL" else "Optimizado (ÓPTIMO)",
        "Bodegas_Evaluadas": bodegas_txt,
        "Propuesta_Consolidada": frase_ejecutiva,
        "Codigo_Equipo": v["Codigo_Corto"],
        "Descripcion_Unidad": v["Tipo_Equipo"],
        "Unidades_Requeridas": v["Cantidad_Unidades"],
        "Dimensiones_Internas_m": v["Medidas_Utiles_m"],
        "Payload_Max_kg": v["Capacidad_Max_Unit_kg"],
        "Pallets_Totales": v["Total_Pallets_Asignados"],
        "Peso_Total_kg": round(v["Peso_Total_Asignado_kg"], 1),
        "Ocupacion_Piso_Promedio_%": round(float(np.mean(v["Ocupacion_Piso_Prom_%"])), 1),
        "Ocupacion_Peso_Promedio_%": round(float(np.mean(v["Ocupacion_Peso_Prom_%"])), 1)
    } for v in conteo_tipos.values()]

    resumen_flota, detalle_estiba = [], []
    for cam in camiones:
        cid = cam["id_camion"]
        v_nom = cam.get("veh_nombre", "Unidad")
        v_cor = cam.get("corto", "UND")
        resumen_flota.append({
            "Vehiculo_ID": f"Unidad #{cid:02d} ({v_cor})",
            "Tipo_Unidad": v_nom,
            "Dimensiones_m": f"{cam['l']:.2f}x{cam['a']:.2f}x{cam['h']:.2f}",
            "Pallets_Cargados": len(cam["items"]),
            "Peso_Total_kg": round(cam["peso_actual"], 1),
            "Peso_Max_Permitido_kg": cam["p_max"],
            "Capacidad_Peso_%": round(cam["pct_peso"], 1),
            "Ocupacion_Piso_%": round(cam["pct_piso"], 1),
            "Ocupacion_Volumen_%": round(cam["pct_vol"], 1),
            "Altura_Max_Alcanzada_m": cam.get("max_z_m", 0.0),
            "Peso_Eje_Delantero_kg": cam.get("peso_eje_del_kg", 0.0),
            "Peso_Eje_Trasero_kg": cam.get("peso_eje_tra_kg", 0.0),
            "Factor_Limitante": cam.get("factor_limitante", "Piso/Altura"),
            "Centro_Gravedad_X_m": round(cam["cog_x"], 2),
            "Centro_Gravedad_Y_m": round(cam["cog_y"], 2),
            "Balance_Ejes": cam["estado_cog"]
        })
        for idx_p, it in enumerate(cam["items"], 1):
            detalle_estiba.append({
                "Vehiculo_ID": f"Unidad #{cid:02d} ({v_cor})",
                "Tipo_Unidad": v_cor,
                "Orden_Carga": idx_p,
                "SKU": it["sku"],
                "Bodega_Origen": it.get("bodega", "N/D"),
                "Nivel_Estiba": f"Nivel {it['nivel_estiba']}",
                "Tipo_Pallet": "Saldo" if it.get("es_saldo") else "Completo",
                "Pos_X_Fondo_m": round(it["x"], 2),
                "Pos_Y_Ancho_m": round(it["y"], 2),
                "Pos_Z_Base_m": round(it["z"], 2),
                "Largo_m": round(it["dx"], 2),
                "Ancho_m": round(it["dy"], 2),
                "Alto_Real_m": round(it["dz"], 3),
                "Peso_Exacto_kg": round(it["peso"], 1)
            })
    with pd.ExcelWriter(output, engine="openpyxl") as w:
        pd.DataFrame(filas_ejecutivo).to_excel(w, sheet_name="1_Propuesta_Flota_IA", index=False)
        pd.DataFrame(resumen_flota).to_excel(w, sheet_name="2_Detalle_Por_Camion", index=False)
        pd.DataFrame(detalle_estiba).to_excel(w, sheet_name="3_Plano_Estiba_Pallets", index=False)
    output.seek(0)
    return output

def get_material_css(f):
    n = norm_txt(f)
    if any(k in n for k in ["tambor", "balde", "bidon", "lata", "cilindro"]): return {"bg_top": "radial-gradient(circle at 35% 35%, #93c5fd, #1d4ed8)", "bg_side": "linear-gradient(to right, #1e3a8a, #60a5fa 30%, #3b82f6 60%, #1e3a8a)", "border": "#1e3a8a", "radius": "50%", "shadow": "inset -3px -3px 6px rgba(0,0,0,0.4), 2px 3px 5px rgba(0,0,0,0.25)"}
    if "bin" in n or "cubeta" in n: return {"bg_top": "linear-gradient(135deg, #34d399, #059669)", "bg_side": "linear-gradient(to bottom, #34d399, #059669)", "border": "#064e3b", "radius": "6px", "shadow": "inset -2px -2px 5px rgba(0,0,0,0.3), inset 2px 2px 3px rgba(255,255,255,0.4), 2px 3px 4px rgba(0,0,0,0.2)"}
    return {"bg_top": "linear-gradient(135deg, #e5c07b, #c6893f)", "bg_side": "linear-gradient(to bottom, #d4a373, #a67232)", "border": "#8b5a2b", "radius": "2px", "shadow": "inset -2px -2px 4px rgba(0,0,0,0.2), inset 1px 1px 2px rgba(255,255,255,0.3), 2px 3px 5px rgba(0,0,0,0.2)"}

def html_vista_superior(fila, mapa, cantidad_unidades=None):
    if cantidad_unidades is not None and int(cantidad_unidades) <= 0: return "<div style='text-align:center; padding:30px; font-weight:bold; color:#cbd5e1;'>Pallet Vacío</div>"
    lp, ap = a_float(valor_col(fila, "largo_pallet", mapa), 120), a_float(valor_col(fila, "ancho_pallet", mapa), 120)
    layout = mejor_distribucion_filas(a_float(valor_col(fila, "largo", mapa)), a_float(valor_col(fila, "ancho", mapa)), lp, ap)
    if layout["cantidad"] <= 0: return "<div style='text-align:center; padding:30px;'>Faltan dimensiones.</div>"
    escala, mat = min(220 / lp, 220 / ap, 2.0), get_material_css(valor_col(fila, "formato", mapa))
    cajas = layout["cajas"][:int(cantidad_unidades) % layout["cantidad"] or layout["cantidad"]] if cantidad_unidades is not None and cantidad_unidades > 0 else layout["cajas"]
    objs = [f"<div class='box-3d' style='position:absolute; left:{c['x']*escala:.2f}px; top:{c['y']*escala:.2f}px; width:{c['largo']*escala:.2f}px; height:{c['ancho']*escala:.2f}px; box-sizing:border-box; background:{mat['bg_top']}; border:1px solid {mat['border']}; border-radius:{mat['radius']}; box-shadow:{mat['shadow']}; color:white; font-size:10px; font-weight:700; display:flex; align-items:center; justify-content:center; z-index: 10;'>{i+1}</div>" for i, c in enumerate(cajas)]
    return f"<div style='position:relative; width:{lp*escala + 30:.2f}px; height:{ap*escala + 30:.2f}px; margin: 10px auto;'><div class='cota-linea' style='top: 0; left: 0; width: {lp*escala}px; height: 10px;'><span class='cota-texto'>{fmt(lp,0)} cm</span></div><div class='cota-linea-v' style='top: 15px; right: 0; width: 10px; height: {ap*escala}px;'><span class='cota-texto' style='transform: rotate(90deg); white-space:nowrap;'>{fmt(ap,0)} cm</span></div><div style='position:absolute; top:15px; left:0; width:{lp*escala:.2f}px; height:{ap*escala:.2f}px; background-color:#d39e66; background-image:repeating-linear-gradient(90deg,transparent,transparent 15%,rgba(100,50,0,0.15) 15%,rgba(100,50,0,0.15) 17%); box-shadow:4px 6px 12px rgba(0,0,0,0.25); border:2px solid #8b5a2b; border-radius:4px;'>{''.join(objs)}</div></div>"

def html_vista_lateral(fila, mapa, cap_usada, total_unidades=None):
    if total_unidades is not None and int(total_unidades) <= 0: return "<div style='text-align:center; padding:30px; font-weight:bold; color:#cbd5e1;'>Pallet Vacío</div>"
    lp, hp, ap = a_float(valor_col(fila, "largo_pallet", mapa), 120), a_float(valor_col(fila, "altura_pallet", mapa), 15), a_float(valor_col(fila, "ancho_pallet", mapa), 120)
    alto, alt_t, largo, ancho = a_float(valor_col(fila, "alto", mapa)), a_float(valor_col(fila, "altura_total", mapa)), a_float(valor_col(fila, "largo", mapa)), a_float(valor_col(fila, "ancho", mapa))
    if not all([es_numero(x) and x > 0 for x in [lp, hp, alto]]): return "<div style='text-align:center; padding:30px;'>Faltan datos.</div>"
    lay = mejor_distribucion_filas(largo, ancho, lp, ap)
    if lay["cantidad"] <= 0: return ""
    t_units = int(cap_usada) if total_unidades is None else int(total_unidades)
    cols = len([c for c in lay["cajas"] if abs(c["y"]) < 1e-5]) or 1
    niv_c, u_sob = t_units // lay["cantidad"], t_units % lay["cantidad"]
    alto_v = alt_t if es_numero(alt_t) and alt_t > hp else (hp + max(niv_c + (1 if u_sob > 0 else 0), 1) * alto)
    ex, ey = min(220 / lp, 2.0), min(180 / alto_v, 2.0)
    cw, ch, mat = (lp * ex) / cols, alto * ey, get_material_css(valor_col(fila, "formato", mapa))
    bloques = [f"<div class='box-3d' style='position:absolute; left:{i*cw:.2f}px; bottom:{hp*ey + n*ch:.2f}px; width:{cw-1:.2f}px; height:{ch-1:.2f}px; box-sizing:border-box; background:{mat['bg_side']}; border:1px solid {mat['border']}; border-radius:{mat['radius']}; box-shadow:inset 1px 1px 2px rgba(255,255,255,0.2), 2px 2px 4px rgba(0,0,0,0.3);'></div>" for n in range(niv_c) for i in range(cols)]
    c_top = len([c for c in lay["cajas"][:u_sob] if abs(c["y"]) < 1e-5]) if u_sob > 0 else 0
    bloques += [f"<div class='box-3d' style='position:absolute; left:{i*cw:.2f}px; bottom:{hp*ey + niv_c*ch:.2f}px; width:{cw-1:.2f}px; height:{ch-1:.2f}px; box-sizing:border-box; background:{mat['bg_side']}; border:1px solid {mat['border']}; border-radius:{mat['radius']}; box-shadow:inset 1px 1px 2px rgba(255,255,255,0.2), 2px 2px 4px rgba(0,0,0,0.3);'></div>" for i in range(c_top if c_top > 0 else (1 if u_sob > 0 else 0))]
    return f"<div style='position:relative; width:{lp*ex + 40:.2f}px; height:{alto_v*ey + 30:.2f}px; margin: 10px auto;'><div class='cota-linea-v' style='bottom: 0; left: 0; width: 10px; height: {alto_v*ey}px;'><span class='cota-texto' style='transform: rotate(-90deg); white-space:nowrap;'>{fmt(alto_v,0)} cm</span></div><div style='position:absolute; left:25px; bottom:0; width:{lp*ex:.2f}px; height:{alto_v*ey:.2f}px;'><div style='position:absolute; left:0; bottom:0; width:{lp*ex:.2f}px; height:{hp*ey:.2f}px; background:#b88252; border:1px solid #754b28; border-radius:2px; box-shadow: 2px 2px 4px rgba(0,0,0,0.3);'><div style='position:absolute; left:18%; bottom:15%; width:22%; height:70%; background:#2c1b12; border-radius:2px;'></div><div style='position:absolute; right:18%; bottom:15%; width:22%; height:70%; background:#2c1b12; border-radius:2px;'></div></div>{''.join(bloques)}<div style='position:absolute; left:0; bottom:{alto_v*ey:.2f}px; width:110%; border-top:2px dashed #ef4444; z-index:20;'></div><div style='position:absolute; right:-25px; bottom:{alto_v*ey-10:.2f}px; font-size:10px; color:#ef4444; font-weight:700;'>MÁX</div></div></div>"

class MallaAgrupada:
    def __init__(self, color, nombre, opacidad=1.0):
        self.color, self.nombre, self.opacidad = color, nombre, opacidad
        self.x, self.y, self.z, self.i, self.j, self.k, self.text = [], [], [], [], [], [], []
        self.contador = 0
    def agregar_cubo(self, x0, y0, z0, dx, dy, dz, hover_txt=None):
        off = len(self.x)
        self.x.extend([x0, x0+dx, x0+dx, x0, x0, x0+dx, x0+dx, x0]); self.y.extend([y0, y0, y0+dy, y0+dy, y0, y0, y0+dy, y0+dy]); self.z.extend([z0, z0, z0, z0, z0+dz, z0+dz, z0+dz, z0+dz])
        self.i.extend([idx + off for idx in [7,0,0,0,4,4,6,6,4,0,3,2]]); self.j.extend([idx + off for idx in [3,4,1,2,5,6,5,2,0,1,6,3]]); self.k.extend([idx + off for idx in [0,7,2,3,6,7,1,1,5,5,7,6]])
        if hover_txt: self.text.extend([hover_txt] * 8)
        self.contador += 1
    def agregar_cilindro(self, xc, yc, zb, r, h, hover_txt=None):
        l = 8; off = len(self.x)
        for i in range(l):
            ang = 2 * math.pi * i / l
            self.x.extend([xc + r * math.cos(ang)]*2); self.y.extend([yc + r * math.sin(ang)]*2); self.z.extend([zb, zb + h])
            if hover_txt: self.text.extend([hover_txt]*2)
        self.x.extend([xc]*2); self.y.extend([yc]*2); self.z.extend([zb, zb + h])
        if hover_txt: self.text.extend([hover_txt]*2)
        cb, ct = off + l*2, off + l*2 + 1
        for i in range(l):
            nxt = (i+1)%l
            b1, t1, b2, t2 = off + i*2, off + i*2 + 1, off + nxt*2, off + nxt*2 + 1
            self.i.extend([b1, t1, cb, ct]); self.j.extend([b2, b2, b2, t1]); self.k.extend([t1, t2, b1, t2])
        self.contador += 1
    def obtener_trazo(self):
        if not self.x: return None
        return go.Mesh3d(x=self.x, y=self.y, z=self.z, i=self.i, j=self.j, k=self.k, color=self.color, opacity=self.opacidad, name=self.nombre, text=self.text if self.text else None, hoverinfo="text" if self.text else "name", showscale=False, flatshading=True)

def renderizar_3d_plotly(fila, mapa, cap_usada, total_unidades=None):
    lp, ap, hp = a_float(valor_col(fila, "largo_pallet", mapa), 120), a_float(valor_col(fila, "ancho_pallet", mapa), 120), a_float(valor_col(fila, "altura_pallet", mapa), 15)
    largo, ancho, alto = a_float(valor_col(fila, "largo", mapa)), a_float(valor_col(fila, "ancho", mapa)), a_float(valor_col(fila, "alto", mapa))
    target = int(cap_usada) if total_unidades is None else int(total_unidades)
    lay = mejor_distribucion_filas(largo, ancho, lp, ap)
    if lay["cantidad"] <= 0 or target <= 0: return go.Figure()
    m_base = MallaAgrupada('#c18c5d', 'Madera')
    m_base.agregar_cubo(0, 0, hp*0.8, lp, ap, hp*0.2)
    m_base.agregar_cubo(0, 0, 0, lp*0.1, ap, hp*0.8); m_base.agregar_cubo((lp-lp*0.1)/2, 0, 0, lp*0.1, ap, hp*0.8); m_base.agregar_cubo(lp-lp*0.1, 0, 0, lp*0.1, ap, hp*0.8)
    m_carga = MallaAgrupada('#2563eb' if es_formato_circular(valor_col(fila, "formato", mapa)) else '#d4a373', 'Carga')
    u_p, niv = 0, 0
    while u_p < target:
        for c in lay["cajas"]:
            if u_p >= target: break
            if es_formato_circular(valor_col(fila, "formato", mapa)): m_carga.agregar_cilindro(c['x']+c['largo']/2, c['y']+c['ancho']/2, hp + niv*alto, min(c['largo'], c['ancho'])/2 - 0.2, alto - 0.5)
            else: m_carga.agregar_cubo(c['x']+0.25, c['y']+0.25, hp + niv*alto, c['largo']-0.5, c['ancho']-0.5, alto-0.25)
            u_p += 1
        niv += 1
    fig = go.Figure(data=[m_base.obtener_trazo(), m_carga.obtener_trazo()])
    sku_name = valor_col(fila, "sku", mapa)
    fig.update_layout(title=dict(text=f"<b>📦 Pallet Unitario ({sku_name})</b>", x=0.5, font=dict(size=11, color="#475569")), scene=dict(xaxis=dict(visible=False), yaxis=dict(visible=False), zaxis=dict(visible=False), aspectmode='data'), margin=dict(r=0,l=0,b=0,t=25), height=300)
    return fig



# ============================================================
# 3. MOTOR UNIFICADO LAYOUT 3D & CUBICADOR EXACTO DE TRANSPORTE
# ============================================================
def preparar_df_layout(df_base, mapa, modo):
    df_l = pd.DataFrame({'SKU': df_base[mapa['sku']]})
    metrics = [calcular_metricas_dinamicas(row, mapa, modo) for _, row in df_base.iterrows()]
    df_l['Cantidad_Pallets'] = [m['Pallets'] for m in metrics]
    df_l['Peso_Pallet_kg'] = [m['Peso_Pallet'] for m in metrics]
    df_l['Peso_Saldo_kg'] = [m['Peso_Saldo_kg'] for m in metrics]
    df_l['Pallets_Completos_Optimo'] = [m['Pallets_Completos'] for m in metrics]
    df_l['Unidades_Sobrante_Optimo'] = [m['Unidades_Sobrante'] for m in metrics]
    df_l['Capacidad_Optima'] = [m['Capacidad_Usada'] for m in metrics]
    df_l['Alto_m'] = [m['Alto_Full_m'] for m in metrics]
    df_l['Alto_Saldo_m'] = [m['Alto_Saldo_m'] for m in metrics]
    df_l['Largo_Pal_m'] = [m['Largo_Pal_m'] for m in metrics]
    df_l['Ancho_Pal_m'] = [m['Ancho_Pal_m'] for m in metrics]
    df_l['Apilable'] = [m['Apilable'] for m in metrics]
    df_l['Saldo_Cama_Plana'] = [m['Saldo_Cama_Plana'] for m in metrics]
    df_l['Bodega'] = df_base[mapa['bodega']].astype(str).str.strip() if mapa.get('bodega') and mapa['bodega'] in df_base.columns else 'N/D'
    abc = df_base[mapa.get('abc')].fillna('C').astype(str).str.strip().str.upper() if mapa.get('abc') and mapa.get('abc') in df_base.columns else pd.Series('C', index=df_base.index)
    xyz = df_base[mapa.get('xyz')].fillna('Z').astype(str).str.strip().str.upper() if mapa.get('xyz') and mapa.get('xyz') in df_base.columns else pd.Series('Z', index=df_base.index)
    df_l['ABC_XYZ'] = df_base[mapa.get('abc_xyz')].fillna(abc + xyz).astype(str).str.strip().str.upper() if mapa.get('abc_xyz') and mapa.get('abc_xyz') in df_base.columns else abc + xyz
    df_l['ABC_XYZ'] = df_l['ABC_XYZ'].replace({'N/D': 'CZ', 'N/DN/D': 'CZ', 'NAN': 'CZ'}).astype(pd.CategoricalDtype(categories=['AX','AY','AZ','BX','BY','BZ','CX','CY','CZ'], ordered=True))
    df_l['Formato'], df_l['ABC'] = df_base[mapa.get('formato')] if mapa.get('formato') and mapa.get('formato') in df_base.columns else 'N/D', abc.replace({'N/D': 'C', 'NAN': 'C'})
    return df_l[df_l['Cantidad_Pallets'] > 0].sort_values(by='ABC_XYZ').reset_index(drop=True)

def generar_lista_pallets_transporte(df_prep):
    """Genera la lista exacta 1 a 1 de pallets físicos (completos + saldos) garantizando igualdad matemática absoluta con Cubicadora y Layout."""
    lista = []
    for _, r_p in df_prep.iterrows():
        cant_t = int(r_p["Cantidad_Pallets"])
        if cant_t <= 0:
            continue
        p_comp = int(r_p["Pallets_Completos_Optimo"])
        sku_s = str(r_p["SKU"]).strip()
        bod_s = str(r_p.get("Bodega", "N/D"))
        lp_m, ap_m = float(r_p["Largo_Pal_m"]), float(r_p["Ancho_Pal_m"])
        h_full = max(0.30, float(r_p["Alto_m"]))
        w_full = max(25.0, float(r_p["Peso_Pallet_kg"])) if es_numero(r_p["Peso_Pallet_kg"]) else 600.0
        es_apil = bool(r_p.get("Apilable", True))
        es_cil = es_formato_circular(r_p.get("Formato", ""))

        for _ in range(p_comp):
            lista.append({
                "sku": sku_s, "bodega": bod_s, "largo": lp_m, "ancho": ap_m,
                "alto": h_full, "peso": w_full, "apilable": es_apil,
                "soporta_remonte": es_apil, "es_cilindro": es_cil, "es_saldo": False
            })
        for _ in range(cant_t - p_comp):
            h_sob = float(r_p.get("Alto_Saldo_m", 0.0))
            if h_sob <= 0:
                pct_s = float(r_p.get("Unidades_Sobrante_Optimo", 1)) / max(1.0, float(r_p.get("Capacidad_Optima", 1)))
                h_sob = max(0.30, h_full * pct_s)
            w_sob = float(r_p.get("Peso_Saldo_kg", 0.0))
            if w_sob <= 0:
                pct_s = float(r_p.get("Unidades_Sobrante_Optimo", 1)) / max(1.0, float(r_p.get("Capacidad_Optima", 1)))
                w_sob = max(25.0, w_full * pct_s)
            cama_ok = bool(r_p.get("Saldo_Cama_Plana", False))
            lista.append({
                "sku": sku_s, "bodega": bod_s, "largo": lp_m, "ancho": ap_m,
                "alto": round(h_sob, 3), "peso": round(w_sob, 2), "apilable": True,
                "soporta_remonte": (es_apil and cama_ok), "es_cilindro": es_cil, "es_saldo": True
            })
    return lista

def motor_calculo_layout(df_activa, is_vertical, pal_v, conf):
    l_m, a_m, alt_m, w_p, flujo = conf['l_bod'], conf['a_bod'], conf['alt_bod'], conf['ancho_porton'], conf['tipo_flujo']
    sz = []
    if w_p > 0 and flujo != 'Ninguno':
        if 'Flujo en U' in flujo: sz.extend([{'x1': l_m*0.25 - w_p/2, 'y1': 0, 'x2': l_m*0.25 + w_p/2, 'y2': 6}, {'x1': l_m*0.75 - w_p/2, 'y1': 0, 'x2': l_m*0.75 + w_p/2, 'y2': 6}])
        elif 'Flujo en I' in flujo: sz.extend([{'x1': l_m/2 - w_p/2, 'y1': 0, 'x2': l_m/2 + w_p/2, 'y2': 6}, {'x1': l_m/2 - w_p/2, 'y1': a_m-6, 'x2': l_m/2 + w_p/2, 'y2': a_m}])
        elif 'Flujo en L' in flujo: sz.extend([{'x1': max(1, l_m*0.15 - w_p/2), 'y1': 0, 'x2': max(1, l_m*0.15 - w_p/2)+w_p, 'y2': 6}, {'x1': l_m-6, 'y1': max(1, a_m*0.85 - w_p/2), 'x2': l_m, 'y2': max(1, a_m*0.85 - w_p/2)+w_p}])
    ap_w, pp_d, ap_h = 1.2, 1.2, float(df_activa['Alto_m'].max()) if not df_activa.empty else 1.2
    v_l, v_a = (a_m, l_m) if is_vertical else (l_m, a_m)
    t_m, a_n_v = 0.10, ap_h + 0.27
    niv = max(1, sum(1 for n in range(50) if n*a_n_v+ap_h+0.15 <= alt_m and n*a_n_v <= conf['alt_grua']))
    l_mod = (ap_w * pal_v) + (0.10 * (pal_v + 1)) + t_m
    pegar_pared = conf.get('racks_en_pared', False)
    offset_y = 0.0 if pegar_pared else 2.0
    offset_x = 0.0 if pegar_pared else 2.0
    s_c = conf['cant_pas_trans'] + 1
    espacio_x_disp = v_l - offset_x - (2.0 if not pegar_pared else 0.5)
    m_x_s = math.floor(((espacio_x_disp - ((s_c-1) * (conf['ancho_pas_trans'] if conf['cant_pas_trans']>0 else 0))) / s_c) / l_mod) if s_c > 0 else 0
    dp_x, dp_y, cx, cy = conf['dist_pilares_x'], conf['dist_pilares_y'], conf['cant_pilares_x'], conf['cant_pilares_y']
    dxr, nx = (l_m / (cx + 1), cx) if cx > 0 else (dp_x, math.floor(l_m / dp_x) if dp_x > 0 else 0)
    dyr, ny = (a_m / (cy + 1), cy) if cy > 0 else (dp_y, math.floor(a_m / dp_y) if dp_y > 0 else 0)
    pil_r = [(px * dxr, py * dyr) for px in range(1, nx + 1) for py in range(1, ny + 1)]
    v_pil = [(py, px) for px, py in pil_r] if is_vertical else pil_r
    y_cursor, filas_y = offset_y, []
    if pegar_pared:
        filas_y.append([(y_cursor, 'A')])
        y_cursor += pp_d + conf['pasillo']
    while y_cursor + (pp_d * 2) <= v_a - (0.0 if pegar_pared else 2.0):
        filas_y.append([(y_cursor, 'A'), (y_cursor + pp_d, 'B')])
        y_cursor += (pp_d * 2) + conf['pasillo']
    if pegar_pared and (y_cursor + pp_d <= v_a):
        filas_y.append([(y_cursor, 'A')])
    p_l, p_a = conf.get('pilar_largo', 0.5), conf.get('pilar_ancho', 0.5)
    m_v, m_l, alm = 0, [], []
    for f, lados in enumerate(filas_y):
        l_pas = chr(64 + f + 1) if f+1 <= 26 else f"P{f+1}"
        for s in range(s_c):
            x_ini = offset_x + s * (m_x_s * l_mod + (conf['ancho_pas_trans'] if conf['cant_pas_trans']>0 else 0))
            for m in range(m_x_s):
                xp, n_m = x_ini + (m * l_mod), (s * m_x_s) + m + 1
                for yr, lado in lados:
                    rx1, ry1, rx2, ry2 = (yr, xp, yr+pp_d, xp+l_mod) if is_vertical else (xp, yr, xp+l_mod, yr+pp_d)
                    if any(not (rx2+1.5<o['x'] or rx1-1.5>o['x']+o['w'] or ry2+1.5<o['y'] or ry1-1.5>o['y']+o['d']) for o in conf.get('oficinas', [])) or any(not (rx2<z['x1'] or rx1>z['x2'] or ry2<z['y1'] or ry1>z['y2']) for z in sz): continue
                    b_p = any(xp - p_l/2 <= px <= xp + l_mod + p_l/2 and yr - p_a/2 <= py <= yr + pp_d + p_a/2 for px, py in v_pil)
                    m_l.append({'x': xp, 'y': yr, 'bloqueado': b_p})
                    if not b_p:
                        m_v += 1
                        for n in range(niv):
                            for p_i in range(pal_v):
                                alm.append({'id_posicion': f"{l_pas}-{n_m:02d}-{n+1}{lado}-{p_i+1}", 'letra_pasillo': l_pas, 'pasillo': f+1, 'lado': lado, 'modulo': n_m, 'nivel': n+1, 'slot': p_i+1, 'x': xp, 'y': yr, 'x_pal': xp + t_m + 0.10 + (p_i * 1.3), 'z': n * a_n_v, 'ocupado': False})
    alm.sort(key=lambda x: (x['letra_pasillo'], x['nivel'], x['x'], x['y']))
    pallets_a_ubicar, saldos_pendientes = [], []
    for _, row in df_activa.iterrows():
        c = int(row.get("Cantidad_Pallets", 0))
        if c <= 0: continue
        p_c = int(row.get("Pallets_Completos_Optimo", c)) if pd.notna(row.get("Pallets_Completos_Optimo")) else c
        sku, abc, abc_xyz = str(row["SKU"]).strip().upper(), str(row.get("ABC", "C")), str(row.get("ABC_XYZ", "CZ"))
        es_cilindro = es_formato_circular(row.get("Formato", ""))
        alt_full = float(row.get("Alto_m", ap_h))
        peso_kg = float(row.get("Peso_Pallet_kg", 500)) if pd.notna(row.get("Peso_Pallet_kg")) else 500.0
        for _ in range(p_c):
            pallets_a_ubicar.append({"sku": sku, "abc": abc, "abc_xyz": abc_xyz, "es_cilindro": es_cilindro, "alt_p": alt_full, "es_saldo": False, "es_mixto": False, "peso": peso_kg})
        if c > p_c:
            cap_opt = max(row.get("Capacidad_Optima", 1), 1)
            u_sob = row.get("Unidades_Sobrante_Optimo", cap_opt)
            pct = u_sob / cap_opt if cap_opt > 0 else 1.0
            saldos_pendientes.append({"sku": sku, "abc": abc, "abc_xyz": abc_xyz, "es_cilindro": es_cilindro, "alt_p_full": alt_full, "pct": pct, "peso": peso_kg * pct})

    if conf.get("consolidar_saldos", False):
        saldos_pendientes.sort(key=lambda x: (x["es_cilindro"], x["abc"]))
        bin_actual, vol_actual, peso_actual = [], 0.0, 0.0
        for s in saldos_pendientes:
            if (vol_actual + s["pct"] <= 1.05) and (peso_actual + s["peso"] <= conf.get("peso_max_grua", 1500.0)):
                bin_actual.append(s); vol_actual += s["pct"]; peso_actual += s["peso"]
            else:
                if bin_actual:
                    skus_mix = [b["sku"] for b in bin_actual]
                    txt_sku = "MIXTO: " + ", ".join(skus_mix[:3]) + ("..." if len(skus_mix)>3 else "")
                    pallets_a_ubicar.append({"sku": txt_sku, "abc": bin_actual[0]["abc"], "abc_xyz": bin_actual[0]["abc_xyz"], "es_cilindro": bin_actual[0]["es_cilindro"], "alt_p": max([b["alt_p_full"] for b in bin_actual]) * min(1.0, vol_actual), "es_saldo": False, "es_mixto": True, "peso": peso_actual})
                bin_actual, vol_actual, peso_actual = [s], s["pct"], s["peso"]
        if bin_actual:
            skus_mix = [b["sku"] for b in bin_actual]
            txt_sku = "MIXTO: " + ", ".join(skus_mix[:3]) + ("..." if len(skus_mix)>3 else "")
            pallets_a_ubicar.append({"sku": txt_sku, "abc": bin_actual[0]["abc"], "abc_xyz": bin_actual[0]["abc_xyz"], "es_cilindro": bin_actual[0]["es_cilindro"], "alt_p": max([b["alt_p_full"] for b in bin_actual]) * min(1.0, vol_actual), "es_saldo": False, "es_mixto": True, "peso": peso_actual})
    else:
        for s in saldos_pendientes:
            pallets_a_ubicar.append({"sku": s["sku"], "abc": s["abc"], "abc_xyz": s["abc_xyz"], "es_cilindro": s["es_cilindro"], "alt_p": max(0.3, s["alt_p_full"] * s["pct"]), "es_saldo": True, "es_mixto": False, "peso": s["peso"]})

    u = 0
    for p in pallets_a_ubicar:
        for s in alm:
            if not s["ocupado"] and not (p["peso"] > conf.get("peso_max_grua", 1500.0) and s["nivel"] > 1):
                s.update({"ocupado": True, "sku": p["sku"], "abc": p["abc"], "abc_xyz": p["abc_xyz"], "alt_p": p["alt_p"], "es_cilindro": p["es_cilindro"], "es_saldo": p["es_saldo"], "es_mixto": p["es_mixto"]})
                u += 1
                break
    demanda_total = int(df_activa["Cantidad_Pallets"].sum()) if not conf.get("consolidar_saldos", False) else len(pallets_a_ubicar)
    return {"modulos": m_v, "niveles": niv, "capacidad": len(alm), "demanda": demanda_total, "diferencia": len(alm) - demanda_total, "staging": sz, "oficinas": conf.get("oficinas", []), "modulos_list": m_l, "almacen": alm, "pilares_reales": pil_r, "pallets_ubicados_totales": u, "alt_nivel_viga": a_n_v, "l_modulo": l_mod, "t_marco": t_m, "pp_d": pp_d, "ap_w": ap_w, "viga_h": 0.12, "is_vertical": is_vertical, "forma_pilar": conf.get("forma_pilar", "Cuadrado / Rectangular"), "pilar_largo": p_l, "pilar_ancho": p_a}



def generar_patron_pinwheel_exacto(l_veh, a_veh, lp, ap, holgura=0.005):
    if abs(lp - ap) < 1e-4:
        return []
    d_long, d_short = max(lp, ap), min(lp, ap)
    if (d_long + d_short + holgura) > a_veh + 1e-6:
        return []
    mejor = []
    max_na = int(math.floor((l_veh + holgura + 1e-6) / (d_long + holgura)))
    max_nb2 = int(math.floor((l_veh + holgura + 1e-6) / (d_short + holgura)))
    for na1 in range(max_na + 1):
        x_a1 = na1 * (d_long + holgura)
        rem_a = l_veh - x_a1 + holgura
        nb1 = int(math.floor((rem_a + 1e-6) / (d_short + holgura))) if rem_a >= d_short - 1e-6 else 0
        for nb2 in range(max_nb2 + 1):
            x_b2 = nb2 * (d_short + holgura)
            rem_b = l_veh - x_b2 + holgura
            na2 = int(math.floor((rem_b + 1e-6) / (d_long + holgura))) if rem_b >= d_long - 1e-6 else 0
            cand = []
            y_off = (a_veh - (d_long + d_short + holgura)) / 2.0
            for i in range(na1): cand.append((i * (d_long + holgura), y_off, d_long, d_short))
            for i in range(nb1): cand.append((x_a1 + i * (d_short + holgura), y_off, d_short, d_long))
            for i in range(nb2): cand.append((i * (d_short + holgura), y_off + d_short + holgura, d_short, d_long))
            for i in range(na2): cand.append((x_b2 + i * (d_long + holgura), y_off + d_long + holgura, d_long, d_short))
            valido = True
            for idx1, (x1, y1, w1, h1) in enumerate(cand):
                if x1 + w1 > l_veh + 1e-5 or y1 + h1 > a_veh + 1e-5:
                    valido = False; break
                for idx2 in range(idx1 + 1, len(cand)):
                    x2, y2, w2, h2 = cand[idx2]
                    if not (x1 + w1 <= x2 + 1e-5 or x2 + w2 <= x1 + 1e-5 or y1 + h1 <= y2 + 1e-5 or y2 + h2 <= y1 + 1e-5):
                        valido = False; break
                if not valido: break
            if valido and len(cand) > len(mejor):
                mejor = cand
    mejor.sort(key=lambda r: (round(r[0], 3), round(r[1], 3)))
    return mejor

def obtener_pinwheel_cached(l_veh, a_veh, lp, ap, holgura=0.005):
    key = (round(l_veh, 3), round(a_veh, 3), round(lp, 3), round(ap, 3), round(holgura, 4))
    if key not in CACHE_PINWHEEL:
        CACHE_PINWHEEL[key] = generar_patron_pinwheel_exacto(l_veh, a_veh, lp, ap, holgura)
    return CACHE_PINWHEEL[key]

def estibar_un_vehiculo(pallets_disp, spec_veh, nombre_veh, id_unidad, permitir_remonte=True, permitir_giro=True, holgura_piso=0.005, holgura_techo=0.02):
    l_veh, a_veh, h_veh, peso_max_veh = float(spec_veh["largo"]), float(spec_veh["ancho"]), float(spec_veh["alto"]), float(spec_veh["peso_max"])
    h_efectiva = max(0.20, h_veh - holgura_techo)
    cam = {
        "id_camion": id_unidad, "veh_nombre": nombre_veh, "corto": spec_veh.get("corto", nombre_veh),
        "tipo": spec_veh.get("tipo", "Camión"), "l": l_veh, "a": a_veh, "h": h_veh, "p_max": peso_max_veh,
        "peso_actual": 0.0, "vol_carga": 0.0, "items": []
    }
    cand_idxs = []
    for idx, p in enumerate(pallets_disp):
        lp, ap, hp, wp = float(p["largo"]), float(p["ancho"]), float(p["alto"]), float(p["peso"])
        if hp <= h_efectiva + 1e-5 and wp <= peso_max_veh + 1e-5:
            if (lp <= l_veh + 1e-5 and ap <= a_veh + 1e-5) or (permitir_giro and ap <= l_veh + 1e-5 and lp <= a_veh + 1e-5):
                cand_idxs.append(idx)
    if not cand_idxs:
        return cam, list(pallets_disp)

    cand_ord_full = sorted(cand_idxs, key=lambda i: (0 if pallets_disp[i].get("soporta_remonte", False) else 1, -pallets_disp[i]["peso"], -pallets_disp[i]["alto"]))
    if len(cand_ord_full) > 180:
        bajos = sorted([i for i in cand_ord_full[110:] if pallets_disp[i].get("apilable", True)], key=lambda i: (pallets_disp[i]["alto"], pallets_disp[i]["peso"]))[:70]
        cand_ord = cand_ord_full[:110] + bajos
    else:
        cand_ord = cand_ord_full

    usado, columnas = set(), []
    if permitir_remonte:
        for idx_pos, i in enumerate(cand_ord):
            if i in usado: continue
            base = pallets_disp[i]
            if not base.get("soporta_remonte", False) or base["alto"] >= h_efectiva - 0.15: continue
            h_disp_top = h_efectiva - base["alto"]
            mejor_j, mejor_fit = None, -1.0
            for j in cand_ord[idx_pos + 1:]:
                if j in usado or j == i: continue
                top = pallets_disp[j]
                if not top.get("apilable", True) or top["alto"] > h_disp_top + 1e-5: continue
                if top["peso"] > base["peso"] * 1.05 + 1e-4 or (base["peso"] + top["peso"]) > min(peso_max_veh, 2400.0) + 1e-4: continue
                cabe_h = (top["largo"] <= base["largo"] + 0.02 and top["ancho"] <= base["ancho"] + 0.02)
                if not cabe_h and permitir_giro:
                    cabe_h = (top["ancho"] <= base["largo"] + 0.02 and top["largo"] <= base["ancho"] + 0.02)
                if not cabe_h: continue
                fit = top["alto"] * 100.0 + top["peso"] * 0.01
                if fit > mejor_fit:
                    mejor_fit, mejor_j = fit, j
            if mejor_j is not None:
                usado.add(i); usado.add(mejor_j)
                top = pallets_disp[mejor_j]
                columnas.append({"largo": base["largo"], "ancho": base["ancho"], "peso_col": base["peso"] + top["peso"], "pallets_col": [(i, base), (mejor_j, top)]})

    for i in cand_ord:
        if i not in usado:
            p = pallets_disp[i]
            columnas.append({"largo": p["largo"], "ancho": p["ancho"], "peso_col": p["peso"], "pallets_col": [(i, p)]})

    columnas.sort(key=lambda c: (-len(c["pallets_col"]), -c["peso_col"]))
    min_lado = min(min(c["largo"], c["ancho"]) for c in columnas) + holgura_piso
    min_peso_unit = min(pp["peso"] for c in columnas for (_, pp) in c["pallets_col"])

    huellas_unicas = set((round(c["largo"], 2), round(c["ancho"], 2)) for c in columnas[:50])
    slots_pinwheel = []
    if permitir_giro and len(huellas_unicas) == 1:
        lp0, ap0 = next(iter(huellas_unicas))
        if abs(lp0 - ap0) > 1e-4:
            slots_pinwheel = obtener_pinwheel_cached(l_veh, a_veh, lp0, ap0, holgura=holgura_piso)

    W, H = l_veh + holgura_piso, a_veh + holgura_piso
    free_rects = [(0.0, 0.0, W, H)]
    peso_acum, asig_mr, idxs_mr = 0.0, [], set()

    for col in columnas:
        if not free_rects or (peso_max_veh - peso_acum) < min_peso_unit - 1e-5:
            break
        pals_usar, peso_usar = col["pallets_col"], col["peso_col"]
        if peso_acum + peso_usar > peso_max_veh + 1e-5:
            sub_v = [(idx_p, pp) for (idx_p, pp) in pals_usar if peso_acum + pp["peso"] <= peso_max_veh + 1e-5]
            if not sub_v: continue
            m1 = max(sub_v, key=lambda x: x[1]["peso"])
            pals_usar, peso_usar = [m1], m1[1]["peso"]

        dx0, dy0 = pals_usar[0][1]["largo"], pals_usar[0][1]["ancho"]
        oris = [(dx0 + holgura_piso, dy0 + holgura_piso, dx0, dy0)]
        if permitir_giro and abs(dx0 - dy0) > 1e-4:
            oris.append((dy0 + holgura_piso, dx0 + holgura_piso, dy0, dx0))

        best_sc, best_ch = None, None
        for (fx, fy, fw, fh) in free_rects:
            for (wr, hr, dxr, dyr) in oris:
                if wr <= fw + 1e-6 and hr <= fh + 1e-6:
                    sc = (round(fx, 2), round(min(abs(fw - wr), abs(fh - hr)), 3), round(fy, 2))
                    if best_sc is None or sc < best_sc:
                        best_sc, best_ch = sc, (fx, fy, wr, hr, dxr, dyr)
        if best_ch is None: continue

        px, py, pw, ph, dxr, dyr = best_ch
        asig_mr.append({"x": px, "y": py, "dx": dxr, "dy": dyr, "pallets_col": pals_usar, "peso_col": peso_usar})
        peso_acum += peso_usar
        for (idx_p, _) in pals_usar: idxs_mr.add(idx_p)

        nuevos_f = []
        for (fx, fy, fw, fh) in free_rects:
            if px + pw <= fx + 1e-7 or fx + fw <= px + 1e-7 or py + ph <= fy + 1e-7 or fy + fh <= py + 1e-7:
                nuevos_f.append((fx, fy, fw, fh))
            else:
                if px - fx >= min_lado - 1e-5: nuevos_f.append((fx, fy, px - fx, fh))
                if (fx + fw) - (px + pw) >= min_lado - 1e-5: nuevos_f.append((px + pw, fy, (fx + fw) - (px + pw), fh))
                if py - fy >= min_lado - 1e-5: nuevos_f.append((fx, fy, fw, py - fy))
                if (fy + fh) - (py + ph) >= min_lado - 1e-5: nuevos_f.append((fx, py + ph, fw, (fy + fh) - (py + ph)))
        podados = []
        for a_i, r1 in enumerate(nuevos_f):
            if r1[2] >= min_lado - 1e-5 and r1[3] >= min_lado - 1e-5:
                if not any(a_i != b_i and r1[0] >= r2[0]-1e-6 and r1[1] >= r2[1]-1e-6 and r1[0]+r1[2] <= r2[0]+r2[2]+1e-6 and r1[1]+r1[3] <= r2[1]+r2[3]+1e-6 for b_i, r2 in enumerate(nuevos_f)):
                    podados.append(r1)
        free_rects = podados

    if slots_pinwheel and len(slots_pinwheel) > len(asig_mr):
        asig_pw, idxs_pw, peso_pw, ptr_slot = [], set(), 0.0, 0
        for col in columnas:
            if ptr_slot >= len(slots_pinwheel) or (peso_max_veh - peso_pw) < min_peso_unit - 1e-5: break
            pals_usar, peso_usar = col["pallets_col"], col["peso_col"]
            if peso_pw + peso_usar > peso_max_veh + 1e-5:
                sub_v = [(idx_p, pp) for (idx_p, pp) in pals_usar if peso_pw + pp["peso"] <= peso_max_veh + 1e-5]
                if not sub_v: continue
                m1 = max(sub_v, key=lambda x: x[1]["peso"])
                pals_usar, peso_usar = [m1], m1[1]["peso"]
            sx, sy, sdx, sdy = slots_pinwheel[ptr_slot]
            ptr_slot += 1
            asig_pw.append({"x": sx, "y": sy, "dx": sdx, "dy": sdy, "pallets_col": pals_usar, "peso_col": peso_usar})
            peso_pw += peso_usar
            for (idx_p, _) in pals_usar: idxs_pw.add(idx_p)
        if len(idxs_pw) > len(idxs_mr):
            asig_mr, idxs_mr = asig_pw, idxs_pw

    if asig_mr:
        min_y = min(a["y"] for a in asig_mr)
        max_y = max(a["y"] + a["dy"] for a in asig_mr)
        shift_y = max(0.0, (a_veh - (max_y - min_y)) / 2.0 - min_y)
        for a in asig_mr:
            a["y"] = round(a["y"] + shift_y, 4)

        dims_colocadas = set((round(a["dx"], 2), round(a["dy"], 2)) for a in asig_mr)
        if len(dims_colocadas) == 1 and len(asig_mr) > 2:
            x_target = min(l_veh * 0.45, max(a["x"] + a["dx"]/2.0 for a in asig_mr) * 0.50)
            coords_disp = sorted([(a["x"], a["y"], a["dx"], a["dy"]) for a in asig_mr], key=lambda c: abs((c[0] + c[2]/2.0) - x_target))
            cols_por_peso = sorted(asig_mr, key=lambda a: -a["peso_col"])
            asig_mr = sorted(
                [{"x": cd[0], "y": cd[1], "dx": cd[2], "dy": cd[3], "pallets_col": cl["pallets_col"], "peso_col": cl["peso_col"]} for cd, cl in zip(coords_disp, cols_por_peso)],
                key=lambda a: (round(a["x"], 3), round(a["y"], 3))
            )

    for a in asig_mr:
        bx, by, bdx, bdy = a["x"], a["y"], a["dx"], a["dy"]
        pals = a["pallets_col"]
        tiene_rem = len(pals) > 1
        p_base = pals[0][1]
        cam["items"].append({**p_base, "x": bx, "y": by, "z": 0.0, "dx": bdx, "dy": bdy, "dz": p_base["alto"], "nivel_estiba": 1, "tiene_remonte": tiene_rem})
        cam["peso_actual"] += p_base["peso"]
        cam["vol_carga"] += bdx * bdy * p_base["alto"]
        if tiene_rem:
            p_top = pals[1][1]
            tdx, tdy = p_top["largo"], p_top["ancho"]
            if not (tdx <= bdx + 0.02 and tdy <= bdy + 0.02) and permitir_giro:
                tdx, tdy = tdy, tdx
            cam["items"].append({**p_top, "x": bx + (bdx - tdx)/2.0, "y": by + (bdy - tdy)/2.0, "z": p_base["alto"], "dx": tdx, "dy": tdy, "dz": p_top["alto"], "nivel_estiba": 2, "tiene_remonte": True})
            cam["peso_actual"] += p_top["peso"]
            cam["vol_carga"] += tdx * tdy * p_top["alto"]

    vol_veh, area_veh, peso_tot = l_veh * a_veh * h_veh, l_veh * a_veh, cam["peso_actual"]
    area_ocupada = sum(it["dx"] * it["dy"] for it in cam["items"] if it["nivel_estiba"] == 1)
    max_alt_usada = max((it["z"] + it["dz"] for it in cam["items"]), default=0.0)
    cog_x = sum((it["x"] + it["dx"]/2.0) * it["peso"] for it in cam["items"]) / peso_tot if peso_tot > 0 else l_veh / 2.0
    cog_y = sum((it["y"] + it["dy"]/2.0) * it["peso"] for it in cam["items"]) / peso_tot if peso_tot > 0 else a_veh / 2.0
    span = max(0.5, l_veh * 0.74)
    frac_trasero = min(0.95, max(0.05, (cog_x - l_veh * 0.08) / span))

    cam["cog_x"], cam["cog_y"] = cog_x, cog_y
    cam["max_z_m"] = round(max_alt_usada, 2)
    cam["peso_eje_del_kg"] = round(peso_tot * (1.0 - frac_trasero), 0)
    cam["peso_eje_tra_kg"] = round(peso_tot * frac_trasero, 0)
    cam["pct_vol"] = min(100.0, (cam["vol_carga"] / vol_veh * 100.0)) if vol_veh > 0 else 0.0
    cam["pct_piso"] = min(100.0, (area_ocupada / area_veh * 100.0)) if area_veh > 0 else 0.0
    cam["pct_peso"] = min(100.0, (peso_tot / peso_max_veh * 100.0)) if peso_max_veh > 0 else 0.0
    cam["factor_limitante"] = "Peso Máx (Payload)" if cam["pct_peso"] >= 94.0 else ("Piso + Altura" if cam["pct_piso"] >= 82.0 else "Lote Remanente")
    cam["estado_cog"] = "✅ Ejes y CoG en Norma" if (0.15 * l_veh <= cog_x <= 0.72 * l_veh and abs(cog_y - a_veh/2.0) <= 0.22) else "⚠️ Revisar Balance Longitudinal"

    restantes = [p for idx_p, p in enumerate(pallets_disp) if idx_p not in idxs_mr]
    return cam, restantes

def optimizar_flota_ia_mixta(lista_pallets, nombres_veh_permitidos, catalogo_flota, permitir_remonte=True, permitir_giro=True, holgura_piso=0.005, holgura_techo=0.02):
    flota_resultado, no_ubicables = [], []
    validos = []
    for p in lista_pallets:
        cabe = False
        for vn in nombres_veh_permitidos:
            sp = catalogo_flota[vn]
            h_ef = max(0.20, sp["alto"] - holgura_techo)
            oris = [(p["largo"], p["ancho"]), (p["ancho"], p["largo"])] if permitir_giro else [(p["largo"], p["ancho"])]
            if p["peso"] <= sp["peso_max"] + 1e-5 and p["alto"] <= h_ef + 1e-5 and any(ox <= sp["largo"]+1e-5 and oy <= sp["ancho"]+1e-5 for ox, oy in oris):
                cabe = True
                break
        if cabe: validos.append(p)
        else: no_ubicables.append(p)

    pend = list(validos)
    seg = 0
    while pend and seg < 1000:
        seg += 1
        candidatos = []
        for vn in nombres_veh_permitidos:
            sp = catalogo_flota[vn]
            cam_sim, rest_sim = estibar_un_vehiculo(pend, sp, vn, len(flota_resultado) + 1, permitir_remonte, permitir_giro, holgura_piso, holgura_techo)
            n_carg = len(cam_sim["items"])
            if n_carg > 0:
                vol_nom = sp["largo"] * sp["ancho"] * sp["alto"]
                efi_uso = max(cam_sim["pct_piso"], cam_sim["pct_peso"], cam_sim["pct_vol"]) / 100.0
                score_troncal = n_carg * (0.45 + 0.55 * efi_uso)
                candidatos.append((vn, sp, cam_sim, rest_sim, vol_nom, score_troncal))

        if not candidatos:
            no_ubicables.extend(pend)
            break

        absorben_todo = [c for c in candidatos if len(c[3]) == 0]
        if absorben_todo:
            mejor = min(absorben_todo, key=lambda c: (round(c[4], 2), c[1]["peso_max"]))
            flota_resultado.append(mejor[2])
            pend = []
            break

        mejor = max(candidatos, key=lambda c: (round(c[5], 3), c[2]["peso_actual"]))
        if len(pend) <= 45 and len(nombres_veh_permitidos) > 1:
            mejor_combo_vol = float("inf")
            mejor_primero = None
            for c1 in candidatos:
                rest1 = c1[3]
                for vn2 in nombres_veh_permitidos:
                    sp2 = catalogo_flota[vn2]
                    cam2, rest2 = estibar_un_vehiculo(rest1, sp2, vn2, 999, permitir_remonte, permitir_giro, holgura_piso, holgura_techo)
                    if len(rest2) == 0 and len(cam2["items"]) > 0:
                        vol_par = c1[4] + (sp2["largo"] * sp2["ancho"] * sp2["alto"])
                        if vol_par < mejor_combo_vol:
                            mejor_combo_vol = vol_par
                            mejor_primero = c1
            if mejor_primero is not None:
                mejor = mejor_primero

        flota_resultado.append(mejor[2])
        pend = mejor[3]

    flota_resultado.sort(key=lambda c: (ORDEN_PRIORIDAD_FLOTA.index(c["corto"]) if c["corto"] in ORDEN_PRIORIDAD_FLOTA else 99, -len(c["items"])))
    for idx_n, cam in enumerate(flota_resultado, 1):
        cam["id_camion"] = idx_n
    return flota_resultado, no_ubicables

def renderizar_camion_2d(cam):
    l_veh, a_veh = cam["l"], cam["a"]
    fig = go.Figure()
    fig.add_shape(type="rect", x0=0, y0=0, x1=l_veh, y1=a_veh, fillcolor="#f8fafc", line=dict(color="#0f172a", width=3))
    fig.add_shape(type="rect", x0=-0.6, y0=0.15, x1=0, y1=a_veh-0.15, fillcolor="#0284c7", line=dict(color="#0369a1", width=2))
    fig.add_annotation(x=-0.3, y=a_veh/2, text="<b>FRENTE</b>", textangle=-90, showarrow=False, font=dict(color="white", size=9))
    paleta = ["#ef4444", "#f59e0b", "#10b981", "#3b82f6", "#8b5cf6", "#ec4899", "#06b6d4", "#eab308"]
    skus_unicos = sorted(list(set(it["sku"] for it in cam["items"])))
    mapa_col = {s: paleta[i % len(paleta)] for i, s in enumerate(skus_unicos)}
    hx, hy, htxt = [], [], []
    for idx_it, it in enumerate(cam["items"], 1):
        if it["nivel_estiba"] == 1:
            tiene_r = it.get("tiene_remonte", False)
            borde = "#7c3aed" if tiene_r else "#1e293b"
            fig.add_shape(type="rect", x0=it["x"], y0=it["y"], x1=it["x"]+it["dx"], y1=it["y"]+it["dy"], fillcolor=mapa_col[it["sku"]], opacity=0.88, line=dict(color=borde, width=2.5 if tiene_r else 1))
            lbl = f"<b>{it['sku']}</b>" + ("<br>⏫x2" if tiene_r else "")
            fig.add_annotation(x=it["x"]+it["dx"]/2, y=it["y"]+it["dy"]/2, text=lbl, showarrow=False, font=dict(color="white", size=9))
        hx.append(it["x"]+it["dx"]/2); hy.append(it["y"]+it["dy"]/2)
        htxt.append(f"Orden #{idx_it} | SKU: {it['sku']} (Niv {it['nivel_estiba']})<br>Peso: {it['peso']:,.0f} kg | Alto: {it['dz']:.2f}m")
    fig.add_trace(go.Scatter(x=hx, y=hy, mode="markers", marker=dict(size=14, opacity=0), text=htxt, hoverinfo="text", showlegend=False))
    fig.add_trace(go.Scatter(x=[cam["cog_x"]], y=[cam["cog_y"]], mode="markers+text", marker=dict(size=13, color="#dc2626", symbol="x"), text=["<b>CoG</b>"], textposition="top center", name="Centro Gravedad"))
    fig.update_layout(title=f"Plano de Estiba en Piso (2D) — Unidad #{cam['id_camion']:02d} [{cam['corto']}] ({l_veh}m x {a_veh}m)", xaxis=dict(title="Largo Útil (m)", range=[-0.9, l_veh + 0.5], zeroline=False), yaxis=dict(title="Ancho (m)", range=[-0.3, a_veh + 0.4], scaleanchor="x", scaleratio=1, zeroline=False), height=320, margin=dict(l=20, r=20, t=40, b=20), plot_bgcolor="#ffffff", showlegend=False)
    return fig

def renderizar_camion_3d(cam):
    l_veh, a_veh, h_veh, tipo_veh = cam["l"], cam["a"], cam["h"], cam.get("tipo", "Camión")
    fig = go.Figure()
    m_chasis = MallaAgrupada("#334155", "Chasis / Piso", 0.95)
    m_chasis.agregar_cubo(0, 0, -0.14, l_veh, a_veh, 0.14, f"Plataforma: {l_veh}m x {a_veh}m")
    fig.add_trace(m_chasis.obtener_trazo())
    if tipo_veh != "Contenedor":
        m_cab = MallaAgrupada("#0284c7", "Cabina Tracto", 0.85)
        l_cab = min(2.0, l_veh * 0.25)
        m_cab.agregar_cubo(-l_cab - 0.12, 0.05, -0.14, l_cab, a_veh - 0.10, min(2.3, h_veh * 0.88), "Frente / Cabina")
        fig.add_trace(m_cab.obtener_trazo())
    bx = [0, l_veh, l_veh, 0, 0, None, 0, l_veh, l_veh, 0, 0, None, 0, 0, None, l_veh, l_veh, None, l_veh, l_veh, None, 0, 0]
    by = [0, 0, a_veh, a_veh, 0, None, 0, 0, a_veh, a_veh, 0, None, 0, 0, None, 0, 0, None, a_veh, a_veh, None, a_veh, a_veh]
    bz = [0, 0, 0, 0, 0, None, h_veh, h_veh, h_veh, h_veh, h_veh, None, 0, h_veh, None, 0, h_veh, None, 0, h_veh, None, 0, h_veh]
    fig.add_trace(go.Scatter3d(x=bx, y=by, z=bz, mode="lines", line=dict(color="#0f172a", width=4), name="Límite Caja Útil", hoverinfo="skip"))
    m_madera = MallaAgrupada("#b88252", "Pallet Madera", 1.0)
    paleta = ["#ef4444", "#f59e0b", "#10b981", "#3b82f6", "#8b5cf6", "#ec4899", "#06b6d4", "#eab308"]
    skus_unicos = sorted(list(set(it["sku"] for it in cam["items"])))
    capas_sku = {sku: MallaAgrupada(paleta[i % len(paleta)], f"SKU {sku}", 0.95) for i, sku in enumerate(skus_unicos)}
    for idx_it, it in enumerate(cam["items"], 1):
        x0, y0, z0, dx, dy, dz = it["x"], it["y"], it["z"], it["dx"], it["dy"], it["dz"]
        h_mad = min(0.12, dz * 0.2)
        h_car = max(0.10, dz - h_mad)
        txt = f"<b>Orden #{idx_it} | SKU: {it['sku']}</b><br>Nivel: {it['nivel_estiba']}<br>Dim: {dx:.2f}x{dy:.2f}x{dz:.2f}m<br>Peso: {it['peso']:,.1f} kg"
        m_madera.agregar_cubo(x0 + 0.01, y0 + 0.01, z0, dx - 0.02, dy - 0.02, h_mad)
        if it.get("es_cilindro", False): capas_sku[it["sku"]].agregar_cilindro(x0 + dx/2.0, y0 + dy/2.0, z0 + h_mad, max(0.1, min(dx, dy)/2.0 - 0.03), h_car, txt)
        else: capas_sku[it["sku"]].agregar_cubo(x0 + 0.02, y0 + 0.02, z0 + h_mad, dx - 0.04, dy - 0.04, h_car, txt)
    if m_madera.obtener_trazo(): fig.add_trace(m_madera.obtener_trazo())
    for c_s in capas_sku.values():
        if c_s.obtener_trazo(): fig.add_trace(c_s.obtener_trazo())
    fig.add_trace(go.Scatter3d(x=[cam["cog_x"]], y=[cam["cog_y"]], z=[h_veh + 0.25], mode="markers+text", marker=dict(size=7, color="#dc2626", symbol="diamond"), text=["⚖️ CoG"], textposition="top center", name="Centro Gravedad"))
    fig.update_layout(title=dict(text=f"<b>🧊 Gemelo 3D — Unidad #{cam['id_camion']:02d} [{cam['corto']}] ({len(cam['items'])} Pallets | {cam['peso_actual']:,.0f} kg)</b>", x=0.5, font=dict(size=14)), scene=dict(xaxis=dict(title="Largo X (m)", backgroundcolor="#f8fafc"), yaxis=dict(title="Ancho Y (m)", backgroundcolor="#f8fafc"), zaxis=dict(title="Alto Z (m)", range=[-0.3, h_veh + 0.6], backgroundcolor="#f8fafc"), aspectmode="data", camera=dict(eye=dict(x=-1.45, y=-1.55, z=1.05))), height=520, margin=dict(l=0, r=0, t=42, b=0), showlegend=True)
    return fig


# ============================================================
# 4. PÁGINAS Y NAVEGACIÓN
# ============================================================
def cambiar_menu(pagina):
    st.session_state.menu_seleccion = pagina

def mostrar_portada():
    st.markdown(color_styles, unsafe_allow_html=True)
    st.markdown("""<div class="hero-container-color"><div class="hero-title-color">WMS & TMS Analytics Hub</div><div class="hero-subtitle-color">Plataforma integral de ingeniería logística para cubicación unitaria, diseño 3D de bodegas, gestión transaccional (Inbound/Outbound), transporte mixto y control gerencial 360°.</div></div>""", unsafe_allow_html=True)
    st.markdown("<h3 style='color:#0f172a; font-weight:800; margin-bottom: 16px;'>FLUJO DE MÓDULOS OPERATIVOS Y GERENCIALES</h3>", unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("""<div class="color-card"><div><div class="card-icon-header"><span class="card-icon">📦</span><span class="card-tag-color tag-blue">1 • WMS CORE</span></div><div class="color-card-title">Cubicadora de Pallets</div><p class="color-card-desc">Cálculo algorítmico de estiba en pallet, validación de sobrepeso y planos 2D/3D por SKU.</p></div></div>""", unsafe_allow_html=True)
        st.button("⚙️ Abrir Cubicadora", key="btn_cub", type="primary", use_container_width=True, on_click=cambiar_menu, args=("📦 Cubicadora WMS",))
    with c2:
        st.markdown("""<div class="color-card color-card-green"><div><div class="card-icon-header"><span class="card-icon">🏗️</span><span class="card-tag-color tag-green">2 • DIGITAL TWIN</span></div><div class="color-card-title">Layout de Bodega</div><p class="color-card-desc">Diseñador espacial de CD, propuesta IA, consolidación de saldos y Gemelo Digital 3D WebGL.</p></div></div>""", unsafe_allow_html=True)
        st.button("⚙️ Abrir Diseñador Layout", key="btn_lay", type="primary", use_container_width=True, on_click=cambiar_menu, args=("🏗️ Layout de Bodega",))
    with c3:
        st.markdown("""<div class="color-card color-card-amber"><div><div class="card-icon-header"><span class="card-icon">📥</span><span class="card-tag-color" style="background:#fef3c7; color:#b45309;">3 • RECEPCIÓN</span></div><div class="color-card-title">Entrada de Mercadería</div><p class="color-card-desc">Registro de ASN en andén, detección de Cross-Docking, peso recepcionado y Put-Away inteligente.</p></div></div>""", unsafe_allow_html=True)
        st.button("📥 Abrir Inbound", key="btn_in", type="primary", use_container_width=True, on_click=cambiar_menu, args=("📥 Entrada Mercadería",))

    c4, c5, c6 = st.columns(3)
    with c4:
        st.markdown("""<div class="color-card color-card-rose"><div><div class="card-icon-header"><span class="card-icon">📤</span><span class="card-tag-color" style="background:#ffe4e6; color:#e11d48;">4 • DESPACHO</span></div><div class="color-card-title">Salida de Mercadería</div><p class="color-card-desc">Olas de picking por cliente/ruta conectadas directamente con el cubicador de camiones.</p></div></div>""", unsafe_allow_html=True)
        st.button("📤 Abrir Outbound", key="btn_out", type="primary", use_container_width=True, on_click=cambiar_menu, args=("📤 Salida Mercadería",))
    with c5:
        st.markdown("""<div class="color-card color-card-cyan"><div><div class="card-icon-header"><span class="card-icon">🚛</span><span class="card-tag-color tag-cyan">5 • TMS IA MIXTO</span></div><div class="color-card-title">Cubicador de Transporte</div><p class="color-card-desc">Propuesta inteligente de flota mixta exacta (40H, 20H, Ramplas, Camiones), remonte 3D y Packing List.</p></div></div>""", unsafe_allow_html=True)
        st.button("🚛 Abrir Cubicador Transporte", key="btn_tms", type="primary", use_container_width=True, on_click=cambiar_menu, args=("🚛 Cubicador Transporte",))
    with c6:
        st.markdown("""<div class="color-card color-card-purple"><div><div class="card-icon-header"><span class="card-icon">📊</span><span class="card-tag-color tag-purple">6 • TORRE DE CONTROL</span></div><div class="color-card-title">Analytics & Reportería</div><p class="color-card-desc">Consolidado final de todas las transacciones: Cubicadora, Slotting, Inbound, Outbound y Flota TMS.</p></div></div>""", unsafe_allow_html=True)
        st.button("📊 Abrir Analytics Global", key="btn_an", type="primary", use_container_width=True, on_click=cambiar_menu, args=("📊 Analytics & Reportería",))


def mostrar_cubicadora():
    st.markdown(css_styles, unsafe_allow_html=True)
    st.title("📦 Cubicadora de Palletización Masiva")
    archivo_subido = st.file_uploader("📂 Sube tu archivo Excel con la base de datos", type=["xlsx"])
    if archivo_subido is not None:
        xls = pd.ExcelFile(archivo_subido)
        if "Data Equipo 7" in xls.sheet_names:
            hoja_def = "Data Equipo 7"
        elif "2_Data_Original_Filtrada" in xls.sheet_names:
            hoja_def = "2_Data_Original_Filtrada"
        else:
            hoja_def = xls.sheet_names[0]
        hoja_sel = st.selectbox("📑 Pestaña del Excel a procesar:", xls.sheet_names, index=xls.sheet_names.index(hoja_def)) if len(xls.sheet_names) > 1 else hoja_def
        with st.spinner("Procesando base de datos..."):
            df_original = pd.read_excel(xls, sheet_name=hoja_sel).dropna(how="all").reset_index(drop=True)
            df_ref_orig = None
            if "3_" in hoja_sel or "optim" in hoja_sel.lower():
                for cand_s in ["2_Data_Original_Filtrada", "1_Analisis_Comparativo"]:
                    if cand_s in xls.sheet_names:
                        df_ref_orig = pd.read_excel(xls, sheet_name=cand_s).dropna(how="all")
                        break
            df_res, MAPA = procesar_datos(df_original, df_ref_orig)
            st.session_state.df_original, st.session_state.df_resultados, st.session_state.mapa_columnas = df_original, df_res, MAPA

    if st.session_state.df_resultados is not None:
        df_f = st.session_state.df_resultados.copy()
        MAPA = st.session_state.mapa_columnas
        if getattr(st.session_state, 'bodegas_sel', []) and MAPA.get('bodega') in df_f.columns:
            df_f = df_f[df_f[MAPA['bodega']].isin(st.session_state.bodegas_sel)]

        modo = render_botones_modo_paletizacion("cub", st.session_state.df_resultados, MAPA)
        st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)

        col_m2, col_m3, col_m4 = st.columns(3)
        with col_m2:
            if MAPA.get('abc') and MAPA['abc'] in df_f.columns:
                opc_abc = sorted([str(x) for x in df_f[MAPA['abc']].unique() if str(x) != 'nan'])
                if opc_abc: df_f = df_f[df_f[MAPA['abc']].isin(st.multiselect("🔍 Filtro ABC:", opc_abc, default=opc_abc))]
        with col_m3:
            if MAPA.get('xyz') and MAPA['xyz'] in df_f.columns:
                opc_xyz = sorted([str(x) for x in df_f[MAPA['xyz']].unique() if str(x) != 'nan'])
                if opc_xyz: df_f = df_f[df_f[MAPA['xyz']].isin(st.multiselect("🔍 Filtro XYZ:", opc_xyz, default=opc_xyz))]
        with col_m4:
            if MAPA.get('bodega') and MAPA['bodega'] in df_f.columns:
                opc_bod_cub = sorted([str(x) for x in st.session_state.df_resultados[MAPA['bodega']].unique() if pd.notna(x) and str(x) not in ('nan', 'N/D')])
                if opc_bod_cub:
                    bod_def = [b for b in st.session_state.get("bodegas_sel", opc_bod_cub) if b in opc_bod_cub] or opc_bod_cub
                    bod_cub_sel = st.multiselect("🏭 Bodegas Activas (Sincronizado con panel izquierdo):", opc_bod_cub, default=bod_def, key="ms_bodega_cub_page")
                    df_f = st.session_state.df_resultados[st.session_state.df_resultados[MAPA['bodega']].isin(bod_cub_sel)].copy()
                    st.session_state.bodegas_sel = bod_cub_sel

        st.markdown("<h3 style='color:#0f172a; font-weight:800; font-size:18px; margin-top:16px;'>🔍 Buscador Masivo y Panel de Cálculo</h3>", unsafe_allow_html=True)
        lista_skus_all = df_f[MAPA["sku"]].astype(str).str.upper().unique().tolist()
        opcion_vis = st.radio("Método de Visualización:", ["Ver TODOS", "Ver primeros 10", "Elegir de la lista", "Pegar lista (Excel)"], horizontal=True)
        skus_a_procesar = []
        if opcion_vis == "Elegir de la lista":
            def_sel = [lista_skus_all[0]] if (lista_skus_all and not st.session_state.skus_activos) else [s for s in st.session_state.skus_activos if s in lista_skus_all]
            if not def_sel and lista_skus_all: def_sel = [lista_skus_all[0]]
            skus_a_procesar = st.multiselect("Seleccionar SKUs individualmente:", options=lista_skus_all, default=def_sel[:15])
        elif opcion_vis == "Pegar lista (Excel)":
            txt_list = st.text_area("Pega aquí la columna copiada de Excel:", height=80)
            if txt_list:
                ext = [s.strip().upper() for s in re.split(r'[,\s;\n]+', txt_list) if s.strip()]
                skus_a_procesar = [s for s in ext if s in lista_skus_all]
                inv = [s for s in ext if s not in lista_skus_all]
                if inv: st.warning(f"⚠️ SKUs no encontrados: {', '.join(inv)}")
        elif opcion_vis == "Ver primeros 10": skus_a_procesar = lista_skus_all[:10]
        elif opcion_vis == "Ver TODOS": skus_a_procesar = lista_skus_all

        st.session_state.skus_activos = skus_a_procesar
        mostrar_graf = st.toggle("🖼️ Mostrar Planos 2D / 3D", value=(opcion_vis != "Ver TODOS"))

        df_kpi = df_f[df_f[MAPA['sku']].astype(str).str.upper().isin(st.session_state.skus_activos)] if st.session_state.skus_activos else df_f
        escenario_stock = st.session_state.get("tipo_stock", "Stock Promedio")
        key_stock_eval = "stock_maximo" if escenario_stock == "Stock Máximo" else "stock_promedio"
        col_stock_val = MAPA.get(key_stock_eval, MAPA.get("stock", df_kpi.columns[0]))
        if col_stock_val not in df_kpi.columns: col_stock_val = MAPA.get("stock", df_kpi.columns[0])

        metricas_kpi = [calcular_metricas_dinamicas(row, MAPA, modo) for _, row in df_kpi.iterrows()]
        tot_sku_kpi = len(df_kpi)
        con_stock_kpi = int((pd.to_numeric(df_kpi[col_stock_val], errors="coerce").fillna(0) > 0).sum())
        tot_pallets_kpi = sum(m["Pallets"] for m in metricas_kpi)
        alertas_activas_kpi = sum(1 for m in metricas_kpi if any(k in m["Estado"] for k in ("EXCEL", "PELIGRO", "REVISAR")))

        modo_txt = "MODO EXCEL (VALORES MANUALES ORIGINALES)" if modo == "EXCEL" else "MODO OPTIMIZADO (MÁXIMA FÍSICA SEGURA)"
        color_modo = "#3b82f6" if modo == "EXCEL" else "#10b981"
        st.markdown(f"""<div style="font-family:'Segoe UI',system-ui,sans-serif;background:#0f172a;border-radius:12px 12px 0 0;padding:18px 25px;display:flex;justify-content:space-between;align-items:center;margin-top:15px;"><div><h3 style="color:#ffffff;margin:0;font-size:20px;font-weight:800;">WMS Analytics: Dashboard Paletizado</h3><p style="color:#94a3b8;margin:3px 0 0 0;font-size:12px;">Estado: <b style="color:{color_modo};">{modo_txt}</b></p></div><div><span style="background:{color_modo};color:white;padding:6px 14px;border-radius:20px;font-size:11px;font-weight:800;">{modo}</span></div></div>""", unsafe_allow_html=True)

        k1, k2, k3, k4, k5 = st.columns(5)
        k1.markdown(f"<div style='background:#fff;border:1px solid #e2e8f0;border-left:4px solid #3b82f6;border-radius:0 0 0 8px;padding:14px 16px;margin-bottom:20px;'><div style='font-size:10px;font-weight:800;color:#64748b;'>TOTAL SKU</div><div style='font-size:22px;font-weight:800;color:#0f172a;'>{tot_sku_kpi:,}</div></div>", unsafe_allow_html=True)
        k2.markdown(f"<div style='background:#fff;border:1px solid #e2e8f0;border-left:4px solid #10b981;padding:14px 16px;margin-bottom:20px;'><div style='font-size:10px;font-weight:800;color:#64748b;'>SKUs CON {escenario_stock.upper()}</div><div style='font-size:22px;font-weight:800;color:#0f172a;'>{con_stock_kpi:,}</div></div>", unsafe_allow_html=True)
        k3.markdown(f"<div style='background:#f5f3ff;border:1px solid #ddd6fe;border-left:4px solid #6366f1;padding:14px 16px;margin-bottom:20px;'><div style='font-size:10px;font-weight:800;color:#4338ca;'>PALLETS EXACTOS</div><div style='font-size:22px;font-weight:800;color:#4f46e5;'>{tot_pallets_kpi:,}</div></div>", unsafe_allow_html=True)
        k4.markdown(f"<div style='background:#f5f3ff;border:1px solid #ddd6fe;border-left:4px solid #8b5cf6;padding:14px 16px;margin-bottom:20px;'><div style='font-size:10px;font-weight:800;color:#5b21b6;'>POSICIONES</div><div style='font-size:22px;font-weight:800;color:#7c3aed;'>{tot_pallets_kpi:,}</div></div>", unsafe_allow_html=True)
        k5.markdown(f"<div style='background:#fef2f2;border:1px solid #fecaca;border-left:4px solid #ef4444;border-radius:0 0 8px 0;padding:14px 16px;margin-bottom:20px;'><div style='font-size:10px;font-weight:800;color:#991b1b;'>ALERTAS ACTIVAS</div><div style='font-size:22px;font-weight:800;color:{'#dc2626' if alertas_activas_kpi > 0 else '#10b981'};'>{alertas_activas_kpi:,}</div></div>", unsafe_allow_html=True)

        tab_buscar, tab_descargar, tab_alertas, tab_datos = st.tabs(["🔍 Resultados Detallados", "📥 Descargar Reporte", "🚨 Ver Alertas", "📊 Base de Datos"])
        with tab_buscar:
            if not st.session_state.skus_activos:
                st.markdown("<div style='text-align:center; padding: 30px; color:#64748b;'><h4>No hay SKUs seleccionados.</h4></div>", unsafe_allow_html=True)
            else:
                if len(st.session_state.skus_activos) > 35:
                    st.caption(f"Mostrando fichas gráficas de los primeros 35 de {len(st.session_state.skus_activos)} SKUs filtrados para fluidez visual (los KPIs superiores consideran el 100% de los {len(st.session_state.skus_activos)} SKUs).")
                for sku in st.session_state.skus_activos[:35]:
                    filtro = df_kpi[df_kpi[MAPA["sku"]].astype(str).str.upper() == sku]
                    if not filtro.empty:
                        fila = filtro.iloc[0]
                        m = calcular_metricas_dinamicas(fila, MAPA, modo)
                        formato = fila.get(MAPA.get('formato', 'Formato'), 'N/D') or 'N/D'
                        fam = fila.get(MAPA.get('familia', 'Familia'), 'N/D') or 'N/D'
                        bodega = fila.get(MAPA.get('bodega', 'Bodega'), 'N/D') or 'N/D'
                        rank = fila.get(MAPA.get('ranking', 'Ranking'), 'N/D')
                        abc_xyz = fila.get(MAPA.get('abc_xyz', 'Matriz_ABC_XYZ'), 'N/D') or 'N/D'
                        cap, cap_excel, cap_optima, pallets, peso_est, efi_vol, ult_unids, ult_pct, estado = m['Capacidad_Usada'], m['Cap_Excel'], m['Cap_Optima'], m['Pallets'], m['Peso_Pallet'], m['Eficiencia_Volumen'], m['Unidades_Ultimo'], m['Ocupacion_Ultimo'], m['Estado']
                        color_estado = "#ef4444" if "PELIGRO" in estado or "EXCEL" in estado else "#f59e0b" if "REVISAR" in estado else "#10b981"
                        bg_estado = "#fef2f2" if "PELIGRO" in estado or "EXCEL" in estado else "#fffbeb" if "REVISAR" in estado else "#ecfdf5"
                        border_estado = "#fecaca" if "PELIGRO" in estado or "EXCEL" in estado else "#fde68a" if "REVISAR" in estado else "#a7f3d0"

                        html_header = clean_html(f"""<div style="font-family:'Segoe UI',system-ui,sans-serif;width:100%;background:#fff;border:1px solid #e2e8f0;border-bottom:none;border-radius:12px 12px 0 0;box-shadow:0 10px 25px rgba(0,0,0,0.05);overflow:hidden;"><div style="background:#0f172a;padding:20px 25px;display:flex;justify-content:space-between;align-items:center;border-bottom:4px solid {color_estado};"><div><div style="color:#94a3b8;font-size:11px;font-weight:800;">ANÁLISIS DE ESTIBA</div><div style="color:#fff;font-size:26px;font-weight:900;margin:4px 0;">{sku}</div><div style="color:#cbd5e1;font-size:13px;">Formato: <b style="color:#fff;">{formato}</b> | Familia: <b style="color:#fff;">{fam}</b> | Bodega: <b style="color:#38bdf8;">{bodega}</b></div></div><div style="background:{bg_estado};border:1px solid {border_estado};padding:10px 18px;border-radius:6px;text-align:right;"><div style="color:{color_estado};font-size:10px;font-weight:900;">DIAGNÓSTICO</div><div style="color:{color_estado};font-size:15px;font-weight:900;">{estado}</div></div></div><div style="padding:20px 25px 5px 25px;"><div style="display:grid;grid-template-columns:repeat(5,1fr);gap:15px;margin-bottom:15px;"><div class="kpi-box"><div class="kpi-title">{escenario_stock}</div><div class="kpi-value">{fmt(m['Stock'],1)}</div></div><div class="kpi-box" style="background:#f0f9ff;border:1px solid #bae6fd;"><div class="kpi-title">Unid. Pallet</div><div class="kpi-value" style="color:#0284c7;">{fmt(cap,0)}</div></div><div class="kpi-box" style="background:#f0f9ff;border:1px solid #bae6fd;"><div class="kpi-title">Pallets Req.</div><div class="kpi-value" style="color:#0284c7;">{pallets}</div></div><div class="kpi-box {'kpi-box-danger' if es_numero(peso_est) and peso_est > MAX_PESO_PALLET else ''}"><div class="kpi-title">Peso (Kg)</div><div class="kpi-value {'kpi-value-danger' if es_numero(peso_est) and peso_est > MAX_PESO_PALLET else ''}">{fmt(peso_est,1)}</div></div><div class="kpi-box"><div class="kpi-title">Alto Real</div><div class="kpi-value">{fmt(m['Alto_Full_m']*100,0)} cm</div></div></div></div></div>""")
                        html_datos_base = clean_html(f"""<div style="background:#f8fafc;border:1px solid #e2e8f0;border-top:none;border-radius:0 0 0 12px;padding:20px;font-family:system-ui;height:100%;"><h4 style="margin:0 0 10px 0;font-size:13px;color:#334155;border-bottom:2px solid #e2e8f0;padding-bottom:5px;">📋 Datos Base</h4><div style="display:grid;grid-template-columns:auto 1fr;gap:8px 12px;font-size:12px;color:#475569;"><b>Largo:</b><span>{fmt(a_float(valor_col(fila,'largo',MAPA)),1)} cm</span><b>Ancho:</b><span>{fmt(a_float(valor_col(fila,'ancho',MAPA)),1)} cm</span><b>Alto:</b><span>{fmt(a_float(valor_col(fila,'alto',MAPA)),1)} cm</span><b>Peso:</b><span>{fmt(a_float(valor_col(fila,'peso',MAPA)),2)} kg</span></div><h4 style="margin:16px 0 8px 0;font-size:13px;color:#334155;border-bottom:2px solid #e2e8f0;padding-bottom:5px;">🏷️ Perfil Logístico</h4><div style="display:grid;grid-template-columns:auto 1fr;gap:8px 12px;font-size:12px;color:#475569;"><b>Ranking:</b><span>#{fmt(rank,0) if es_numero(rank) else rank}</span><b>Matriz ABC-XYZ:</b><span style="font-weight:bold;color:#0284c7;">{abc_xyz}</span><b>Zonificación:</b><span style="font-weight:bold;color:#0f766e;">{bodega}</span></div><h4 style="margin:16px 0 8px 0;font-size:13px;color:#334155;border-bottom:2px solid #e2e8f0;padding-bottom:5px;">⚙️ Resultados</h4><div style="display:grid;grid-template-columns:auto 1fr;gap:8px 12px;font-size:12px;color:#475569;"><b style="color:#ef4444;">Excel:</b><b style="color:#ef4444;">{fmt(cap_excel,0)} u</b><b style="color:#10b981;">Óptimo:</b><b style="color:#10b981;">{fmt(cap_optima,0)} u</b><b>Últ. Pallet:</b><span>{fmt(ult_pct,1)}% ({fmt(ult_unids,1)}u)</span></div></div>""")
                        st.markdown(html_header, unsafe_allow_html=True)
                        col_izq, col_der = st.columns([1, 3])
                        with col_izq: st.markdown(html_datos_base, unsafe_allow_html=True)
                        with col_der:
                            if mostrar_graf and not MAPA.get('is_opt_report'):
                                mostrar_3d_sku = st.toggle("🧊 Levantar Maqueta 3D", key=f"t_{sku}")
                                c_pb1, c_pb2, c_pb3 = st.columns(3)
                                with c_pb1:
                                    st.markdown("<div style='font-size:10px;text-align:center;font-weight:800;color:#334155;'>PLANO PLANTA (N1)</div>", unsafe_allow_html=True)
                                    st.markdown(html_vista_superior(fila, MAPA), unsafe_allow_html=True)
                                with c_pb2:
                                    st.markdown("<div style='font-size:10px;text-align:center;font-weight:800;color:#334155;'>PLANO ALZADO</div>", unsafe_allow_html=True)
                                    st.markdown(html_vista_lateral(fila, MAPA, m['Capacidad_Usada']), unsafe_allow_html=True)
                                with c_pb3:
                                    if mostrar_3d_sku: st.plotly_chart(renderizar_3d_plotly(fila, MAPA, m['Capacidad_Usada']), use_container_width=True, key=f"pb_{sku}")
                                    else: st.markdown("<div style='height:200px;display:flex;align-items:center;justify-content:center;background:#f8fafc;border:1px dashed #cbd5e1;border-radius:8px;color:#94a3b8;font-size:11px;font-weight:bold;'>Activa 'Levantar Maqueta 3D'</div>", unsafe_allow_html=True)
                                if m['Unidades_Sobrante'] > 0:
                                    st.markdown("<hr style='margin:10px 0;'>", unsafe_allow_html=True)
                                    c_ps1, c_ps2, c_ps3 = st.columns(3)
                                    with c_ps1:
                                        st.markdown("<div style='font-size:10px;text-align:center;font-weight:800;color:#0284c7;'>PLANTA SOBRANTE</div>", unsafe_allow_html=True)
                                        st.markdown(html_vista_superior(fila, MAPA, m['Unidades_Sobrante']), unsafe_allow_html=True)
                                    with c_ps2:
                                        st.markdown("<div style='font-size:10px;text-align:center;font-weight:800;color:#0284c7;'>ALZADO SOBRANTE</div>", unsafe_allow_html=True)
                                        st.markdown(html_vista_lateral(fila, MAPA, m['Capacidad_Usada'], m['Unidades_Sobrante']), unsafe_allow_html=True)
                                    with c_ps3:
                                        if mostrar_3d_sku: st.plotly_chart(renderizar_3d_plotly(fila, MAPA, m['Capacidad_Usada'], m['Unidades_Sobrante']), use_container_width=True, key=f"ps_{sku}")
                            else:
                                st.info("Activa 'Mostrar Planos 2D / 3D' arriba para inspeccionar el desglose gráfico unitario.")
                        st.markdown("<br>", unsafe_allow_html=True)

        with tab_descargar:
            st.download_button("📊 Descargar Reporte WMS Completo (Excel 3 Hojas)", data=generar_excel_descarga(st.session_state.df_original, df_f, MAPA), file_name="Reporte_Paletizacion_Optimizado.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        with tab_alertas:
            alertas = []
            for _, row in df_f.iterrows():
                m_al = calcular_metricas_dinamicas(row, MAPA, modo)
                if any(k in m_al["Estado"] for k in ("EXCEL", "PELIGRO", "REVISAR")):
                    alertas.append({"SKU": row[MAPA["sku"]], "Estado": m_al["Estado"], "Pallets": m_al["Pallets"], "Peso_Pallet_kg": round(m_al["Peso_Pallet"], 1) if es_numero(m_al["Peso_Pallet"]) else 0})
            if alertas: st.warning(f"Se encontraron {len(alertas)} SKUs con alertas."); st.dataframe(pd.DataFrame(alertas), use_container_width=True)
            else: st.success("🎉 ¡Excelente! No hay alertas.")
        with tab_datos: st.dataframe(df_f, use_container_width=True)
    else:
        st.info("👆 Sube tu archivo Excel para comenzar.")

def mostrar_layout():
    st.title("🏗️ Diseñador de Layout de Bodega")
    if st.session_state.df_resultados is None:
        st.error("⚠️ Para usar el Layout, primero debes cargar el Excel en el módulo 'Cubicadora WMS'.")
        return

    MAPA = st.session_state.mapa_columnas
    modo_lay = render_botones_modo_paletizacion("lay", st.session_state.df_resultados, MAPA)
    st.session_state.fuente_datos = 'Data Original' if modo_lay == 'EXCEL' else 'Data Optimizada'

    dict_demanda = {
        'Data Original': preparar_df_layout(st.session_state.df_resultados.copy(), MAPA, "EXCEL"),
        'Data Optimizada': preparar_df_layout(st.session_state.df_resultados.copy(), MAPA, "OPTIMO")
    }

    with st.expander("📦 1. Filtros de Demanda, Slotting y Racks", expanded=True):
        col_f1, col_f2, col_f3 = st.columns(3)
        with col_f1:
            df_fuente_curr = dict_demanda[st.session_state.fuente_datos]
            if 'Bodega' in df_fuente_curr.columns:
                opc_bod_lay = sorted([str(x) for x in df_fuente_curr['Bodega'].unique() if pd.notna(x) and str(x) not in ('nan', 'N/D')])
                if opc_bod_lay:
                    bod_default_lay = [b for b in st.session_state.get('bodegas_sel', opc_bod_lay) if b in opc_bod_lay] or opc_bod_lay
                    st.session_state.bodegas_sel = st.multiselect("🏭 Filtrar por Bodega:", opc_bod_lay, default=bod_default_lay, key="ms_bodega_layout_page")
        with col_f2:
            st.markdown("<b style='font-size:12px; color:#34495e;'>🔠 Zonas ABC a procesar:</b>", unsafe_allow_html=True)
            cb_a, cb_b, cb_c = st.columns(3)
            with cb_a: st.session_state.chk_a = st.checkbox('Zona A', value=st.session_state.chk_a)
            with cb_b: st.session_state.chk_b = st.checkbox('Zona B', value=st.session_state.chk_b)
            with cb_c: st.session_state.chk_c = st.checkbox('Zona C', value=st.session_state.chk_c)
            st.session_state.filtro_sublayout = st.text_input("🔍 Buscador Masivo de SKUs (comas o 'TODOS'):", value=st.session_state.filtro_sublayout)
        with col_f3:
            st.session_state.pallets_viga = st.selectbox('Config. Viga (Pallets por nivel):', [1, 2, 3], index=[1,2,3].index(st.session_state.pallets_viga))
            st.session_state.peso_max_pallet = st.number_input('Peso Máx. Viga (kg):', value=st.session_state.peso_max_pallet)

    with st.expander("🏢 2. Infraestructura (Bodega, Pilares y Oficinas)", expanded=False):
        c_inf1, c_inf2, c_inf3 = st.columns(3)
        with c_inf1:
            st.session_state.l_bod = st.number_input('Largo Bodega (m):', value=st.session_state.l_bod)
            st.session_state.a_bod = st.number_input('Ancho Bodega (m):', value=st.session_state.a_bod)
            st.session_state.alt_bod = st.number_input('Alto Útil (m):', value=st.session_state.alt_bod)
        with c_inf2:
            st.session_state.cant_pilares_x = st.number_input('Cant. Pilares X (0=Auto):', value=st.session_state.cant_pilares_x)
            st.session_state.cant_pilares_y = st.number_input('Cant. Pilares Y (0=Auto):', value=st.session_state.cant_pilares_y)
            st.session_state.dist_pilares_x = st.number_input('Dist. Pilares X (m):', value=st.session_state.dist_pilares_x)
            st.session_state.dist_pilares_y = st.number_input('Dist. Pilares Y (m):', value=st.session_state.dist_pilares_y)
            st.session_state.forma_pilar = st.selectbox('Formato Pilar:', ['Cuadrado / Rectangular', 'Circular'], index=['Cuadrado / Rectangular', 'Circular'].index(st.session_state.forma_pilar))
            if st.session_state.forma_pilar == 'Circular':
                st.session_state.pilar_largo = st.number_input('Diámetro Pilar (m):', value=st.session_state.pilar_largo)
                st.session_state.pilar_ancho = st.session_state.pilar_largo
            else:
                cp1, cp2 = st.columns(2)
                with cp1: st.session_state.pilar_largo = st.number_input('Largo X (m):', value=st.session_state.pilar_largo)
                with cp2: st.session_state.pilar_ancho = st.number_input('Ancho Y (m):', value=st.session_state.pilar_ancho)
        with c_inf3:
            st.session_state.ofi_pos_x = st.number_input('Pos. Inicio X (m):', value=st.session_state.ofi_pos_x)
            st.session_state.ofi_pos_y = st.number_input('Pos. Inicio Y (m):', value=st.session_state.ofi_pos_y)
            st.session_state.ofi_largo = st.number_input('Largo Oficina X (m):', value=st.session_state.ofi_largo)
            st.session_state.ofi_ancho = st.number_input('Ancho Oficina Y (m):', value=st.session_state.ofi_ancho)
            st.session_state.ofi_alto = st.number_input('Alto Oficina Z (m):', value=st.session_state.ofi_alto)

    with st.expander("🚜 3. Diseño de Tránsito y Operación", expanded=False):
        c_op1, c_op2, c_op3 = st.columns(3)
        with c_op1:
            st.session_state.tipo_flujo = st.selectbox('Flujo:', ['Ninguno', 'Flujo en U', 'Flujo en I (Línea Recta)', 'Flujo en L'], index=['Ninguno', 'Flujo en U', 'Flujo en I (Línea Recta)', 'Flujo en L'].index(st.session_state.tipo_flujo))
            st.session_state.ancho_porton = st.number_input('Ancho P. Auto (m):', value=st.session_state.ancho_porton)
            st.session_state.orientacion_rack = st.selectbox('Orientación:', ['Automática', 'Horizontal (X)', 'Vertical (Y)'], index=['Automática', 'Horizontal (X)', 'Vertical (Y)'].index(st.session_state.orientacion_rack))
            st.session_state.alt_grua = st.number_input('Alt. Máx. Grúa (m):', value=st.session_state.alt_grua)
        with c_op2:
            st.session_state.pasillo = st.number_input('Ancho Pasillo (m):', value=st.session_state.pasillo)
            st.session_state.cant_pas_trans = st.number_input('Pasillos Trans.:', value=st.session_state.cant_pas_trans)
            st.session_state.ancho_pas_trans = st.number_input('Ancho P. Trans. (m):', value=st.session_state.ancho_pas_trans)
            st.session_state.peso_max_grua = st.number_input('Cap. Grúa (kg):', value=st.session_state.peso_max_grua)
        with c_op3:
            p1, p2 = st.columns(2)
            with p1:
                st.session_state.cant_ptas_norte = st.number_input('Ptas Norte:', value=st.session_state.cant_ptas_norte)
                st.session_state.cant_ptas_sur = st.number_input('Ptas Sur:', value=st.session_state.cant_ptas_sur)
                st.session_state.cant_ptas_este = st.number_input('Ptas Este:', value=st.session_state.cant_ptas_este)
                st.session_state.cant_ptas_oeste = st.number_input('Ptas Oeste:', value=st.session_state.cant_ptas_oeste)
            with p2:
                st.session_state.w_ptas_norte = st.number_input('Ancho N:', value=st.session_state.w_ptas_norte)
                st.session_state.w_ptas_sur = st.number_input('Ancho S:', value=st.session_state.w_ptas_sur)
                st.session_state.w_ptas_este = st.number_input('Ancho E:', value=st.session_state.w_ptas_este)
                st.session_state.w_ptas_oeste = st.number_input('Ancho O:', value=st.session_state.w_ptas_oeste)

    c_btn1, c_btn2, c_btn3 = st.columns(3)
    with c_btn1:
        st.session_state.racks_en_pared = st.toggle("🧱 ¿Primer rack pegado a la pared?", value=st.session_state.get('racks_en_pared', False))
        st.session_state.consolidar_saldos = st.toggle("🧩 Consolidar Saldos (Pallets Mixtos)", value=st.session_state.get('consolidar_saldos', False))
    with c_btn2:
        btn_crear_sel = st.button("🎯 Buscar / Crear Layout", type="primary", use_container_width=True)
        btn_crear_gen = st.button("🏢 Mostrar Toda la Bodega", use_container_width=True)
    with c_btn3:
        btn_propuesta = st.button("🧠 Propuesta Espacial IA", use_container_width=True)
        st.session_state.oficinas = [{'x': st.session_state.ofi_pos_x, 'y': st.session_state.ofi_pos_y, 'w': st.session_state.ofi_largo, 'd': st.session_state.ofi_ancho, 'h': st.session_state.ofi_alto}] if st.session_state.ofi_largo > 0 else []

    if btn_crear_sel:
        raw = st.session_state.filtro_sublayout.strip()
        skus_f = set(s.strip().upper() for s in re.split(r'[,\s;]+', raw) if s.strip())
        st.session_state.modo_layout_eval = 'todos' if (not skus_f or raw.upper() == 'TODOS') else 'filtro'
        st.session_state.layout_generado = True
    if btn_crear_gen:
        st.session_state.filtro_sublayout = "TODOS"
        st.session_state.layout_generado = True
        st.session_state.modo_layout_eval = 'todos'

    if btn_propuesta:
        with st.spinner("⏳ Calculando propuesta óptima con IA..."):
            clases_sel = [z for z, flg in [('A', st.session_state.chk_a), ('B', st.session_state.chk_b), ('C', st.session_state.chk_c)] if flg]
            df_test_base = dict_demanda[st.session_state.fuente_datos]
            df_test_base = df_test_base[df_test_base['ABC'].isin(clases_sel)]
            if getattr(st.session_state, 'bodegas_sel', []): df_test_base = df_test_base[df_test_base['Bodega'].isin(st.session_state.bodegas_sel)]
            if not df_test_base.empty:
                escenarios = []
                for o in [True, False]:
                    for v in [2, 3]:
                        res_ia = motor_calculo_layout(df_test_base, o, v, st.session_state)
                        res_ia.update({'is_vertical': o, 'pal_v': v})
                        escenarios.append(res_ia)
                mejor = max(escenarios, key=lambda x: x['diferencia'])
                st.session_state.orientacion_rack = 'Vertical (Y)' if mejor['is_vertical'] else 'Horizontal (X)'
                st.session_state.pallets_viga = mejor['pal_v']
                st.session_state.layout_generado = True
                st.session_state.modo_layout_eval = 'todos'
                st.rerun()

    if st.session_state.layout_generado:
        clases_sel = [z for z, flg in [('A', st.session_state.chk_a), ('B', st.session_state.chk_b), ('C', st.session_state.chk_c)] if flg]
        df_activa = dict_demanda[st.session_state.fuente_datos]
        df_activa = df_activa[df_activa['ABC'].isin(clases_sel)]
        if getattr(st.session_state, 'bodegas_sel', []): df_activa = df_activa[df_activa['Bodega'].isin(st.session_state.bodegas_sel)]
        raw = st.session_state.filtro_sublayout.strip()
        if getattr(st.session_state, 'modo_layout_eval', 'todos') == 'filtro':
            skus_buscados = set(s.strip().upper() for s in re.split(r'[,\s;]+', raw) if s.strip())
            if skus_buscados and raw.upper() != 'TODOS': df_activa = df_activa[df_activa['SKU'].astype(str).str.upper().isin(skus_buscados)]

        is_vert = ('Vertical' in st.session_state.orientacion_rack) if 'Automática' not in st.session_state.orientacion_rack else (st.session_state.tipo_flujo in ['Flujo en U', 'Flujo en I (Línea Recta)'])
        res_box = motor_calculo_layout(df_activa, is_vert, st.session_state.pallets_viga, st.session_state)
        st.session_state.res_layout_actual = res_box
        st.session_state.kpi_layout_capacidad = res_box['capacidad']
        st.session_state.kpi_layout_ubicados = res_box['pallets_ubicados_totales']

        dif = res_box['diferencia']
        msg_txt = f"✔️ ¡ÉXITO! Caben todos y sobran {dif:,}." if dif >= 0 else f"⚠️ ¡ALERTA! Te faltan {abs(dif):,} posiciones."
        st.markdown(clean_html(f"""<div style="font-family:'Segoe UI',system-ui,sans-serif;background:#0f172a;border-radius:12px 12px 0 0;padding:18px 25px;display:flex;justify-content:space-between;align-items:center;margin-top:15px;"><div><h3 style="color:#fff;margin:0;font-size:20px;font-weight:800;">🏗️ Evaluación de Capacidad del Layout</h3><p style="color:#94a3b8;margin:3px 0 0 0;font-size:12px;">Zonas: <b style="color:#38bdf8;">{','.join(clases_sel)}</b></p></div><div><span style="background:{'#ecfdf5' if dif >= 0 else '#fef2f2'};color:{'#065f46' if dif >= 0 else '#991b1b'};padding:6px 14px;border-radius:20px;font-size:11px;font-weight:800;">{msg_txt}</span></div></div><div style="background:#f8fafc;border:1px solid #e2e8f0;border-top:none;border-radius:0 0 12px 12px;padding:20px 25px;margin-bottom:20px;"><div style="display:grid;grid-template-columns:repeat(5,1fr);gap:15px;"><div class="kpi-box"><div class="kpi-title">RACKS PLANTA</div><div class="kpi-value">{res_box['modulos']:,}</div></div><div class="kpi-box"><div class="kpi-title">NIVELES ALTURA</div><div class="kpi-value">{res_box['niveles']}</div></div><div class="kpi-box"><div class="kpi-title">CAPACIDAD TOTAL</div><div class="kpi-value" style="color:#4f46e5;">{res_box['capacidad']:,}</div></div><div class="kpi-box"><div class="kpi-title">ALMACENADOS 3D</div><div class="kpi-value" style="color:#7c3aed;">{res_box['pallets_ubicados_totales']:,}</div></div><div class="kpi-box"><div class="kpi-title">DEMANDA EVAL.</div><div class="kpi-value" style="color:{'#dc2626' if dif < 0 else '#d97706'};">{res_box['demanda']:,}</div></div></div></div>"""), unsafe_allow_html=True)

        res = st.session_state.res_layout_actual
        col_exp1, col_exp2 = st.columns(2)
        with col_exp1: st.session_state.modo_vista_color = st.selectbox("🎨 Zonificación de Colores Racks:", ['3 Zonas (ABC)', '9 Zonas (ABC-XYZ)'], index=['3 Zonas (ABC)', '9 Zonas (ABC-XYZ)'].index(st.session_state.modo_vista_color))
        with col_exp2:
            st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
            st.download_button("💾 Exportar Ubicaciones WMS (Excel 3 Hojas)", data=generar_wms_excel(st.session_state.df_resultados, res['almacen'], st.session_state.mapa_columnas), file_name="WMS_Ubicaciones_Bodega.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", use_container_width=True)

        l_m, a_m, w_puerta, flujo = st.session_state.l_bod, st.session_state.a_bod, st.session_state.ancho_porton, st.session_state.tipo_flujo
        fig_2d = go.Figure()
        fig_2d.add_shape(type="rect", x0=0, y0=0, x1=l_m, y1=a_m, line=dict(color="#2c3e50", width=4), fillcolor="#fafafa")
        pp_d, l_modulo = 1.2, res["l_modulo"]
        dict_color_abc = {'A': '#e74c3c', 'B': '#f39c12', 'C': '#3498db'}
        dict_color_abcxyz = {'AX': '#900C3F', 'AY': '#C70039', 'AZ': '#FF5733', 'BX': '#E67E22', 'BY': '#F39C12', 'BZ': '#F1C40F', 'CX': '#2E86C1', 'CY': '#3498DB', 'CZ': '#85C1E9'}
        skus_b = set(s.strip().upper() for s in re.split(r'[,\s;]+', st.session_state.filtro_sublayout.strip()) if s.strip()) if getattr(st.session_state, 'modo_layout_eval', 'todos') == 'filtro' else set()
        if 'TODOS' in skus_b: skus_b = set()

        path_free, path_block, path_pil, path_destacado, path_apagado, path_mixto = [], [], [], [], [], []
        p_racks = {k: [] for k in list(dict_color_abc.keys()) + list(dict_color_abcxyz.keys())}
        modulos_ocupados = set((s['x'], s['y']) for s in res['almacen'] if s['ocupado'])
        modulos_destacados = set((s['x'], s['y']) for s in res['almacen'] if s['ocupado'] and s['sku'] in skus_b)
        modulos_mixtos = set((s['x'], s['y']) for s in res['almacen'] if s['ocupado'] and s.get('es_mixto', False))

        for mod in res['modulos_list']:
            x_pos, y_rack = mod['x'], mod['y']
            rx0, ry0, rx1, ry1 = (y_rack, x_pos, y_rack+pp_d, x_pos+l_modulo) if res['is_vertical'] else (x_pos, y_rack, x_pos+l_modulo, y_rack+pp_d)
            path = f"M {rx0} {ry0} L {rx1} {ry0} L {rx1} {ry1} L {rx0} {ry1} Z"
            if mod['bloqueado']: path_block.append(path)
            elif (x_pos, y_rack) in modulos_ocupados:
                if skus_b: (path_destacado if (x_pos, y_rack) in modulos_destacados else path_apagado).append(path)
                elif (x_pos, y_rack) in modulos_mixtos: path_mixto.append(path)
                else:
                    abcs_aqui = [s['abc_xyz'] if '9 Zonas' in st.session_state.modo_vista_color else s['abc'] for s in res['almacen'] if s['x']==x_pos and s['y']==y_rack and s['ocupado']]
                    clase = min(abcs_aqui) if abcs_aqui else None
                    (p_racks[clase] if clase in p_racks else path_free).append(path)
            else: path_free.append(path)

        for px_c, py_c in res['pilares_reales']:
            if res.get('forma_pilar') == 'Circular':
                r_p = res['pilar_largo'] / 2.0
                fig_2d.add_shape(type="circle", x0=px_c-r_p, y0=py_c-r_p, x1=px_c+r_p, y1=py_c+r_p, fillcolor="#e74c3c", line=dict(color="#c0392b", width=1.5))
            else:
                lx, ly = res.get('pilar_largo', 0.5) / 2.0, res.get('pilar_ancho', 0.5) / 2.0
                path_pil.append(f"M {px_c-lx} {py_c-ly} L {px_c+lx} {py_c-ly} L {px_c+lx} {py_c+ly} L {px_c-lx} {py_c+ly} Z")

        if path_free: fig_2d.add_shape(type="path", path=" ".join(path_free), fillcolor="#ecf0f1", line=dict(color="#bdc3c7", width=1))
        if path_block: fig_2d.add_shape(type="path", path=" ".join(path_block), fillcolor="#95a5a6", line=dict(color="#7f8c8d", width=1))
        if path_apagado: fig_2d.add_shape(type="path", path=" ".join(path_apagado), fillcolor="#ecf0f1", line=dict(color="#bdc3c7", width=1))
        if path_destacado: fig_2d.add_shape(type="path", path=" ".join(path_destacado), fillcolor="#2ecc71", line=dict(color="#27ae60", width=2))
        if path_mixto: fig_2d.add_shape(type="path", path=" ".join(path_mixto), fillcolor="#8b5cf6", line=dict(color="#6d28d9", width=1))
        if not skus_b:
            for c_k, color in (dict_color_abcxyz.items() if '9 Zonas' in st.session_state.modo_vista_color else dict_color_abc.items()):
                if p_racks[c_k]: fig_2d.add_shape(type="path", path=" ".join(p_racks[c_k]), fillcolor=color, line=dict(color="#2c3e50", width=1))
        if path_pil: fig_2d.add_shape(type="path", path=" ".join(path_pil), fillcolor="#e74c3c", line=dict(color="#c0392b", width=1.5))
        for st_z in res['staging']: fig_2d.add_shape(type="rect", x0=st_z['x1'], y0=st_z['y1'], x1=st_z['x2'], y1=st_z['y2'], fillcolor="rgba(241, 196, 15, 0.4)", line=dict(color="#f39c12", width=2))
        for ofi in res['oficinas']: fig_2d.add_shape(type="rect", x0=ofi['x'], y0=ofi['y'], x1=ofi['x']+ofi['w'], y1=ofi['y']+ofi['d'], fillcolor="#bdc3c7", line=dict(color="#7f8c8d", width=2))

        puertas = []
        if w_puerta > 0 and flujo != 'Ninguno':
            if 'Flujo en U' in flujo: puertas.extend([{'pared': 'S', 'pos': (l_m*0.25)-(w_puerta/2), 'w': w_puerta, 'label': 'IN'}, {'pared': 'S', 'pos': (l_m*0.75)-(w_puerta/2), 'w': w_puerta, 'label': 'OUT'}])
            elif 'Flujo en I' in flujo: puertas.extend([{'pared': 'S', 'pos': (l_m/2)-(w_puerta/2), 'w': w_puerta, 'label': 'IN'}, {'pared': 'N', 'pos': (l_m/2)-(w_puerta/2), 'w': w_puerta, 'label': 'OUT'}])
            elif 'Flujo en L' in flujo: puertas.extend([{'pared': 'S', 'pos': max(1, (l_m*0.15)-(w_puerta/2)), 'w': w_puerta, 'label': 'IN'}, {'pared': 'E', 'pos': max(1, (a_m*0.85)-(w_puerta/2)), 'w': w_puerta, 'label': 'OUT'}])
        for pared_k, cant_p, w_p_ex, dim_ref in [('N', st.session_state.cant_ptas_norte, st.session_state.w_ptas_norte, l_m), ('S', st.session_state.cant_ptas_sur, st.session_state.w_ptas_sur, l_m), ('E', st.session_state.cant_ptas_este, st.session_state.w_ptas_este, a_m), ('O', st.session_state.cant_ptas_oeste, st.session_state.w_ptas_oeste, a_m)]:
            if cant_p > 0 and w_p_ex > 0:
                for i_p in range(1, int(cant_p) + 1):
                    puertas.append({'pared': pared_k, 'pos': (i_p * (dim_ref / (cant_p + 1))) - (w_p_ex / 2), 'w': w_p_ex, 'label': f'P-{pared_k}{i_p}'})

        for p in puertas:
            pared, pos, w, label = p['pared'], p['pos'], p['w'], p['label']
            if pared == 'S': x0, y0, x1, y1, ax, ay = pos, 0, pos+w, 1.5, pos+w/2, 0.75
            elif pared == 'N': x0, y0, x1, y1, ax, ay = pos, a_m-1.5, pos+w, a_m, pos+w/2, a_m-0.75
            elif pared == 'E': x0, y0, x1, y1, ax, ay = l_m-1.5, pos, l_m, pos+w, l_m-0.75, pos+w/2
            else: x0, y0, x1, y1, ax, ay = 0, pos, 1.5, pos+w, 0.75, pos+w/2
            fig_2d.add_shape(type="rect", x0=x0, y0=y0, x1=x1, y1=y1, fillcolor="#f1c40f", line=dict(color="#f39c12", width=2))
            fig_2d.add_annotation(x=ax, y=ay, text=f"<b>{label}</b>", showarrow=False, font=dict(size=10, color="black"))

        fig_2d.update_layout(title="Plano CAD 2D del Centro de Distribución", xaxis=dict(title="Largo (m)", range=[-3, l_m + 3], zeroline=False), yaxis=dict(title="Ancho (m)", range=[-3, a_m + 3], zeroline=False, scaleanchor="x", scaleratio=1), height=620, margin=dict(l=20, r=20, t=50, b=20), plot_bgcolor="#ffffff")
        st.plotly_chart(fig_2d, use_container_width=True)

        if st.toggle("🧊 Cargar Gemelo Digital 3D HD (Three.js WebGL)", value=True):
            datos_bodega = {
                "largo": l_m, "ancho": a_m, "alto": st.session_state.alt_bod, "is_vertical": res['is_vertical'],
                "l_modulo": res["l_modulo"], "pp_d": res["pp_d"], "t_marco": res["t_marco"],
                "niveles": res["niveles"], "alt_nivel_viga": res["alt_nivel_viga"], "viga_h": res["viga_h"], "ap_w": res["ap_w"],
                "slots": [{"id": s["id_posicion"], "x": s["x_pal"], "y": s["y"], "z": s["z"], "sku": s.get("sku", ""), "abc": s.get("abc", "C"), "abc_xyz": s.get("abc_xyz", "CZ"), "ocupado": s["ocupado"], "es_cilindro": s.get("es_cilindro", False), "alt_p": s.get("alt_p", 1.2), "es_mixto": s.get("es_mixto", False), "destacado": True if not skus_b else (s.get("sku", "").upper() in skus_b), "letra": s["letra_pasillo"], "modulo": s["modulo"], "nivel": s["nivel"]} for s in res["almacen"] if s["ocupado"]],
                "racks": [{"x": m["x"], "y": m["y"], "bloqueado": m.get("bloqueado", False)} for m in res["modulos_list"]],
                "pilares": res["pilares_reales"], "oficinas": res["oficinas"], "staging": res["staging"], "puertas": puertas,
                "hay_filtro": len(skus_b) > 0, "forma_pilar": res.get("forma_pilar", "Cuadrado / Rectangular"),
                "pilar_largo": res.get("pilar_largo", 0.5), "pilar_ancho": res.get("pilar_ancho", 0.5)
            }
            html_3d = """<!DOCTYPE html>
<html>
<head>
<style>
  body { margin: 0; overflow: hidden; background: #0b1120; font-family: 'Segoe UI', system-ui, sans-serif; }
  #c { width: 100%; height: 800px; position: relative; }
  #info { position: absolute; top: 12px; left: 12px; color: #f8fafc; background: rgba(15,23,42,0.90); padding: 12px 16px; border-radius: 10px; border: 1px solid #334155; font-size: 12px; z-index: 10; line-height: 1.5; box-shadow: 0 6px 16px rgba(0,0,0,0.45); }
  #legend { position: absolute; top: 12px; right: 12px; color: #f8fafc; background: rgba(15,23,42,0.90); padding: 12px 16px; border-radius: 10px; border: 1px solid #334155; font-size: 11px; z-index: 10; line-height: 1.6; box-shadow: 0 6px 16px rgba(0,0,0,0.45); }
  .dot { display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 6px; vertical-align: middle; }
  .btn-hud { margin-top: 6px; background: #1e293b; color: #38bdf8; border: 1px solid #38bdf8; border-radius: 6px; padding: 4px 10px; font-size: 11px; font-weight: 700; cursor: pointer; }
  .btn-hud:hover { background: #0284c7; color: #fff; }
  #tt { position: absolute; background: rgba(15,23,42,0.96); color: #fff; padding: 10px 14px; border-radius: 8px; pointer-events: none; display: none; z-index: 20; font-size: 12px; border: 1px solid #38bdf8; box-shadow: 0 8px 20px rgba(0,0,0,0.5); line-height: 1.45; }
</style>
<script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/controls/OrbitControls.js"></script>
</head>
<body>
<div id="c">
  <div id="info">
    ✨ <b>Gemelo Digital 3D HD (Arquitectura Completa)</b><br>
    🖱️ <i>Izq: Rotar | Der: Desplazar | Rueda: Zoom | Hover: Ver SKU</i><br>
    <button id="toggleWalls" class="btn-hud">🧱 Ocultar / Mostrar Muros Perimetrales</button>
  </div>
  <div id="legend">
    <b>🎨 ZONIFICACIÓN Y ELEMENTOS</b><br>
    <span class="dot" style="background:#ef4444;"></span>Zona A (Alta Rotación)<br>
    <span class="dot" style="background:#f59e0b;"></span>Zona B (Media Rotación)<br>
    <span class="dot" style="background:#3b82f6;"></span>Zona C (Baja Rotación)<br>
    <span class="dot" style="background:#8b5cf6;"></span>Pallet Mixto (Saldo Consolidado)<br>
    <span class="dot" style="background:#eab308; border:1px solid #fff;"></span>Portones IN / OUT y Zona Staging<br>
    <span class="dot" style="background:#94a3b8;"></span>Losa Exacta y Muros Perimetrales
  </div>
  <div id="tt"></div>
</div>
<script>
const data = __DATOS__;
const modoVista = "__MODO__";
const cont = document.getElementById('c');
const tt = document.getElementById('tt');

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x0b1120);

const camera = new THREE.PerspectiveCamera(45, cont.clientWidth / 800, 0.5, 1500);
const maxDim = Math.max(data.largo, data.ancho);
camera.position.set(data.largo * 0.5, maxDim * 0.92, data.ancho * 0.78);

const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setSize(cont.clientWidth, 800);
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
cont.appendChild(renderer.domElement);

const controls = new THREE.OrbitControls(camera, renderer.domElement);
controls.target.set(data.largo / 2, data.alto * 0.2, -data.ancho / 2);
controls.update();

window.addEventListener('resize', () => {
  if (!cont.clientWidth) return;
  camera.aspect = cont.clientWidth / 800;
  camera.updateProjectionMatrix();
  renderer.setSize(cont.clientWidth, 800);
});

scene.add(new THREE.AmbientLight(0xffffff, 0.72));
const dl = new THREE.DirectionalLight(0xffffff, 0.85);
dl.position.set(data.largo * 0.65, 55, -data.ancho * 0.35);
scene.add(dl);

// 1. PATIO EXTERIOR (ASFALTO OSCURO) VS LOSA EXACTA DE LA BODEGA (CONCRETO INDUSTRIAL CLARO)
const patio = new THREE.Mesh(
  new THREE.PlaneGeometry(data.largo + 60, data.ancho + 60),
  new THREE.MeshStandardMaterial({ color: 0x0f172a, roughness: 0.9 })
);
patio.rotation.x = -Math.PI / 2;
patio.position.set(data.largo / 2, -0.06, -data.ancho / 2);
scene.add(patio);

// Losa interna exacta (0..data.largo en X, 0..-data.ancho en Z): permite ver al milímetro el rack pegado al muro!
const losa = new THREE.Mesh(
  new THREE.BoxGeometry(data.largo, 0.08, data.ancho),
  new THREE.MeshStandardMaterial({ color: 0x334155, roughness: 0.65, metalness: 0.1 })
);
losa.position.set(data.largo / 2, -0.04, -data.ancho / 2);
scene.add(losa);

// Grilla métrica interna sobre la losa
const helperGrid = new THREE.GridHelper(Math.max(data.largo, data.ancho), Math.round(Math.max(data.largo, data.ancho) / 2), 0x64748b, 0x475569);
helperGrid.position.set(data.largo / 2, 0.005, -data.ancho / 2);
helperGrid.scale.set(data.largo / Math.max(data.largo, data.ancho), 1, data.ancho / Math.max(data.largo, data.ancho));
scene.add(helperGrid);

// Franja amarilla perimetral de seguridad en el borde exacto de la bodega
const perimPts = [
  new THREE.Vector3(0, 0.02, 0),
  new THREE.Vector3(data.largo, 0.02, 0),
  new THREE.Vector3(data.largo, 0.02, -data.ancho),
  new THREE.Vector3(0, 0.02, -data.ancho),
  new THREE.Vector3(0, 0.02, 0)
];
scene.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(perimPts), new THREE.LineBasicMaterial({ color: 0xfacc15, linewidth: 3 })));

// 2. MUROS PERIMETRALES TRANSLÚCIDOS + ZÓCALO DE HORMIGÓN + VIGA CORONA
const wallGroup = new THREE.Group();
const zocaloH = 0.45;
const zocaloMat = new THREE.MeshStandardMaterial({ color: 0x94a3b8, roughness: 0.5 });
const wallGlassMat = new THREE.MeshStandardMaterial({ color: 0xcbd5e1, transparent: true, opacity: 0.16, roughness: 0.2, side: THREE.DoubleSide, depthWrite: false });
const crownMat = new THREE.MeshStandardMaterial({ color: 0x475569, metalness: 0.5, roughness: 0.4 });

function addWallSegment(cx, cz, lenX, lenZ) {
  const zoc = new THREE.Mesh(new THREE.BoxGeometry(lenX, zocaloH, lenZ), zocaloMat);
  zoc.position.set(cx, zocaloH / 2, cz);
  wallGroup.add(zoc);

  const panelH = Math.max(0.5, data.alto - zocaloH);
  const glass = new THREE.Mesh(new THREE.BoxGeometry(lenX, panelH, lenZ), wallGlassMat);
  glass.position.set(cx, zocaloH + panelH / 2, cz);
  wallGroup.add(glass);

  const crown = new THREE.Mesh(new THREE.BoxGeometry(lenX, 0.14, lenZ), crownMat);
  crown.position.set(cx, data.alto, cz);
  wallGroup.add(crown);
}

const wt = 0.16;
addWallSegment(data.largo / 2, wt / 2, data.largo + wt * 2, wt);               // Pared Sur (y = 0)
addWallSegment(data.largo / 2, -data.ancho - wt / 2, data.largo + wt * 2, wt); // Pared Norte (y = ancho)
addWallSegment(-wt / 2, -data.ancho / 2, wt, data.ancho);                      // Pared Oeste (x = 0)
addWallSegment(data.largo + wt / 2, -data.ancho / 2, wt, data.ancho);          // Pared Este (x = largo)
scene.add(wallGroup);

document.getElementById('toggleWalls').addEventListener('click', () => {
  wallGroup.visible = !wallGroup.visible;
});

// Función auxiliar para crear letreros nítidos en 3D (Piso, Oficinas y Portones)
function makeLabelMesh(texto, bgHex, txtHex, wMeters, hMeters, flatOnFloor) {
  const cvs = document.createElement('canvas');
  cvs.width = 512; cvs.height = 160;
  const ctx = cvs.getContext('2d');
  if (bgHex) {
    ctx.fillStyle = bgHex;
    ctx.fillRect(0, 0, cvs.width, cvs.height);
    ctx.strokeStyle = '#ffffff';
    ctx.lineWidth = 8;
    ctx.strokeRect(4, 4, cvs.width - 8, cvs.height - 8);
  }
  ctx.font = '900 68px "Segoe UI", system-ui, sans-serif';
  ctx.fillStyle = txtHex;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(texto, cvs.width / 2, cvs.height / 2);
  const tex = new THREE.CanvasTexture(cvs);
  const mat = new THREE.MeshBasicMaterial({ map: tex, transparent: true, side: THREE.DoubleSide, depthWrite: !flatOnFloor });
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(wMeters, hMeters), mat);
  if (flatOnFloor) mesh.rotation.x = -Math.PI / 2;
  return mesh;
}

// 3. ZONAS DE STAGING (AMARILLO DEMARCADO + BORDE + TEXTO EN PISO)
const stMat = new THREE.MeshBasicMaterial({ color: 0xf59e0b, transparent: true, opacity: 0.42, side: THREE.DoubleSide, depthWrite: false });
data.staging.forEach(s => {
  const sw = s.x2 - s.x1;
  const sd = s.y2 - s.y1;
  const cx = s.x1 + sw / 2;
  const cz = -(s.y1 + sd / 2);

  const stPlane = new THREE.Mesh(new THREE.PlaneGeometry(sw, sd), stMat);
  stPlane.rotation.x = -Math.PI / 2;
  stPlane.position.set(cx, 0.025, cz);
  scene.add(stPlane);

  const bPts = [
    new THREE.Vector3(s.x1, 0.035, -s.y1), new THREE.Vector3(s.x2, 0.035, -s.y1),
    new THREE.Vector3(s.x2, 0.035, -s.y2), new THREE.Vector3(s.x1, 0.035, -s.y2),
    new THREE.Vector3(s.x1, 0.035, -s.y1)
  ];
  scene.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(bPts), new THREE.LineBasicMaterial({ color: 0xfde047, linewidth: 2 })));

  const lblW = Math.min(sw * 0.85, 5.0);
  const lbl = makeLabelMesh("STAGING", null, "#fef08a", lblW, lblW * 0.31, true);
  lbl.position.set(cx, 0.04, cz);
  scene.add(lbl);
});

// 4. PORTONES Y ACCESOS (IN / OUT / PUERTAS EXTRA CON MARCO INDUSTRIAL, CORTINA Y CARTEL)
const jambMat = new THREE.MeshStandardMaterial({ color: 0xf59e0b, roughness: 0.3, metalness: 0.3 });
const curtainMat = new THREE.MeshStandardMaterial({ color: 0xfef08a, transparent: true, opacity: 0.55, roughness: 0.4 });
const rampMat = new THREE.MeshStandardMaterial({ color: 0x475569, roughness: 0.7 });

data.puertas.forEach(p => {
  const pw = p.w || 5.0;
  const ph = Math.min(4.5, data.alto - 0.3);
  const lblTxt = p.label || "PORTÓN";
  const badgeBg = lblTxt === "IN" ? "#15803d" : (lblTxt === "OUT" ? "#b91c1c" : "#0369a1");

  const portal = new THREE.Group();
  // Postes laterales amarillos + dintel superior + cortina metálica semiabierta
  const postL = new THREE.Mesh(new THREE.BoxGeometry(0.28, ph, 0.36), jambMat);
  postL.position.set(-pw / 2 + 0.14, ph / 2, 0);
  const postR = new THREE.Mesh(new THREE.BoxGeometry(0.28, ph, 0.36), jambMat);
  postR.position.set(pw / 2 - 0.14, ph / 2, 0);
  const lintel = new THREE.Mesh(new THREE.BoxGeometry(pw + 0.2, 0.35, 0.40), jambMat);
  lintel.position.set(0, ph + 0.17, 0);
  const roll = new THREE.Mesh(new THREE.BoxGeometry(pw - 0.4, ph * 0.32, 0.14), curtainMat);
  roll.position.set(0, ph * 0.84, 0);
  const threshold = new THREE.Mesh(new THREE.BoxGeometry(pw, 0.05, 1.4), rampMat);
  threshold.position.set(0, 0.025, 0);

  const sign = makeLabelMesh("🚪 " + lblTxt, badgeBg, "#ffffff", Math.min(pw * 0.75, 3.6), 1.05, false);
  sign.position.set(0, ph + 0.95, 0);

  portal.add(postL, postR, lintel, roll, threshold, sign);

  if (p.pared === 'S') {
    portal.position.set(p.pos + pw / 2, 0, 0);
  } else if (p.pared === 'N') {
    portal.position.set(p.pos + pw / 2, 0, -data.ancho);
  } else if (p.pared === 'E') {
    portal.rotation.y = Math.PI / 2;
    portal.position.set(data.largo, 0, -(p.pos + pw / 2));
  } else if (p.pared === 'O') {
    portal.rotation.y = Math.PI / 2;
    portal.position.set(0, 0, -(p.pos + pw / 2));
  }
  scene.add(portal);
});

// 5. PILARES Y OFICINAS CON RÓTULO 3D
const pilMat = new THREE.MeshStandardMaterial({ color: 0xdc2626, roughness: 0.35 });
data.pilares.forEach(p => {
  if (p[0] <= data.largo && p[1] <= data.ancho) {
    const m = data.forma_pilar === 'Circular'
      ? new THREE.Mesh(new THREE.CylinderGeometry(data.pilar_largo / 2, data.pilar_largo / 2, data.alto, 16), pilMat)
      : new THREE.Mesh(new THREE.BoxGeometry(data.pilar_largo, data.alto, data.pilar_ancho), pilMat);
    m.position.set(p[0], data.alto / 2, -p[1]);
    scene.add(m);
  }
});

const offMat = new THREE.MeshStandardMaterial({ color: 0x64748b, transparent: true, opacity: 0.85, roughness: 0.25, metalness: 0.3 });
data.oficinas.forEach(o => {
  const h = o.h || 3.5;
  const m = new THREE.Mesh(new THREE.BoxGeometry(o.w, h, o.d), offMat);
  m.position.set(o.x + o.w / 2, h / 2, -(o.y + o.d / 2));
  scene.add(m);
  const lblOff = makeLabelMesh("🏢 OFICINA", "#1e293b", "#f8fafc", Math.min(o.w * 0.8, 5.5), Math.min(o.d * 0.55, 1.7), true);
  lblOff.position.set(o.x + o.w / 2, h + 0.04, -(o.y + o.d / 2));
  scene.add(lblOff);
});

// 6. ESTRUCTURA DE RACKS (POSTES + VIGAS REUTILIZADAS DE ALTA VELOCIDAD)
const postMat = new THREE.MeshStandardMaterial({ color: 0x0f172a, metalness: 0.6, roughness: 0.4 });
const postBlockMat = new THREE.MeshStandardMaterial({ color: 0x64748b, transparent: true, opacity: 0.4 });
const beamMat = new THREE.MeshStandardMaterial({ color: 0xe67e22, metalness: 0.4, roughness: 0.4 });
const lm = data.l_modulo, pd = data.pp_d, hr = Math.max(data.niveles * data.alt_nivel_viga, data.alt_nivel_viga);
const postGeo = new THREE.BoxGeometry(0.08, hr, 0.08);
const beamGeoH = new THREE.BoxGeometry(lm - 0.16, data.viga_h, 0.05);
const beamGeoV = new THREE.BoxGeometry(0.05, data.viga_h, lm - 0.16);

data.racks.forEach(r => {
  const rx = r.x, ry = r.y, isV = data.is_vertical;
  const pMatUse = r.bloqueado ? postBlockMat : postMat;
  const bMatUse = r.bloqueado ? postBlockMat : beamMat;
  const pts = isV
    ? [[ry, rx], [ry + pd - 0.08, rx], [ry, rx + lm - 0.08], [ry + pd - 0.08, rx + lm - 0.08]]
    : [[rx, ry], [rx + lm - 0.08, ry], [rx, ry + pd - 0.08], [rx + lm - 0.08, ry + pd - 0.08]];
  pts.forEach(pt => {
    const p = new THREE.Mesh(postGeo, pMatUse);
    p.position.set(pt[0] + 0.04, hr / 2, -(pt[1] + 0.04));
    scene.add(p);
  });
  for (let n = 1; n <= data.niveles; n++) {
    const zv = n * data.alt_nivel_viga - data.viga_h;
    if (!isV) {
      const b1 = new THREE.Mesh(beamGeoH, bMatUse); b1.position.set(rx + lm / 2, zv, -(ry + 0.025)); scene.add(b1);
      const b2 = new THREE.Mesh(beamGeoH, bMatUse); b2.position.set(rx + lm / 2, zv, -(ry + pd - 0.025)); scene.add(b2);
    } else {
      const b1 = new THREE.Mesh(beamGeoV, bMatUse); b1.position.set(ry + 0.025, zv, -(rx + lm / 2)); scene.add(b1);
      const b2 = new THREE.Mesh(beamGeoV, bMatUse); b2.position.set(ry + pd - 0.025, zv, -(rx + lm / 2)); scene.add(b2);
    }
  }
});

// 7. PALLETS Y CARGA ZONIFICADA (CAJAS Y CILINDROS/TAMBORES)
const colABC = { 'A': 0xef4444, 'B': 0xf59e0b, 'C': 0x3b82f6 };
const colXYZ = { 'AX': 0x900C3F, 'AY': 0xC70039, 'AZ': 0xFF5733, 'BX': 0xE67E22, 'BY': 0xF39C12, 'BZ': 0xF1C40F, 'CX': 0x2E86C1, 'CY': 0x3498DB, 'CZ': 0x85C1E9 };
const interactivos = [];
const matCache = {};
function getMat(c, op) {
  const k = c + '_' + op;
  if (!matCache[k]) matCache[k] = new THREE.MeshStandardMaterial({ color: c, roughness: 0.45, transparent: op < 1, opacity: op });
  return matCache[k];
}

const isV = data.is_vertical;
const pW = isV ? pd - 0.1 : data.ap_w;
const pD = isV ? data.ap_w : pd - 0.1;
const palGeo = new THREE.BoxGeometry(pW, 0.12, pD);

data.slots.forEach(s => {
  let c = modoVista === '9 Zonas (ABC-XYZ)' ? (colXYZ[s.abc_xyz] || 0x3b82f6) : (colABC[s.abc] || 0x3b82f6);
  if (s.es_mixto) c = 0x8b5cf6;
  let op = 1.0;
  if (data.hay_filtro && !s.destacado) { op = 0.12; c = 0x94a3b8; }
  else if (data.hay_filtro && s.destacado) { c = 0x22c55e; }

  const px = isV ? s.y + 0.05 : s.x;
  const py = isV ? s.x + 0.05 : s.y + 0.05;
  const pb = new THREE.Mesh(palGeo, getMat(0xb88252, op));
  pb.position.set(px + pW / 2, s.z + 0.06, -(py + pD / 2));
  scene.add(pb);

  const h = Math.max(0.25, s.alt_p - 0.12);
  const cm = s.es_cilindro
    ? new THREE.Mesh(new THREE.CylinderGeometry(Math.min(pW, pD) / 2.2, Math.min(pW, pD) / 2.2, h, 14), getMat(c, op))
    : new THREE.Mesh(new THREE.BoxGeometry(pW - 0.05, h, pD - 0.05), getMat(c, op));
  cm.position.set(px + pW / 2, s.z + 0.12 + h / 2, -(py + pD / 2));
  cm.userData = s;
  interactivos.push(cm);
  scene.add(cm);
});

const rc = new THREE.Raycaster();
const mouse = new THREE.Vector2();
cont.addEventListener('mousemove', e => {
  const rect = cont.getBoundingClientRect();
  mouse.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
  mouse.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
  rc.setFromCamera(mouse, camera);
  const hits = rc.intersectObjects(interactivos);
  if (hits.length > 0) {
    const d = hits[0].object.userData;
    const zLbl = modoVista === '9 Zonas (ABC-XYZ)' ? d.abc_xyz : d.abc;
    const mixTag = d.es_mixto ? "<br><span style='color:#c084fc;font-weight:bold;'>🟣 PALLET MIXTO</span>" : "";
    tt.style.display = 'block';
    tt.style.left = (e.clientX - rect.left + 14) + 'px';
    tt.style.top = (e.clientY - rect.top + 14) + 'px';
    tt.innerHTML = `<b style="color:#38bdf8;">📍 ${d.id}</b>${mixTag}<br>📦 <b>SKU:</b> ${d.sku}<br>🎨 <b>Zona:</b> ${zLbl} | <b>Nivel:</b> ${d.nivel}<br>📏 <b>Alto Real:</b> ${d.alt_p.toFixed(2)} m`;
  } else {
    tt.style.display = 'none';
  }
});

function anim() {
  requestAnimationFrame(anim);
  controls.update();
  renderer.render(scene, camera);
}
anim();
</script>
</body>
</html>""".replace("__DATOS__", json.dumps(datos_bodega)).replace("__MODO__", st.session_state.modo_vista_color)
            components.html(html_3d, height=815)

# ============================================================
# 5. MÓDULO: CUBICADOR INTELIGENTE DE TRANSPORTE (TMS EXACTO)
# ============================================================
def mostrar_transporte():
    st.markdown(css_styles, unsafe_allow_html=True)
    st.title("🚛 Cubicador Inteligente de Transporte (TMS IA Exacto)")
    st.caption("Cálculo exacto sujeto a restricciones físicas de peso máximo útil, altura bajo techo, apilabilidad por SKU, reparto de ejes y sincronización en vivo con Bodegas y Modo de Paletización.")

    # BOTONES DE ELECCIÓN DE PALETIZACIÓN (EXCEL ORIGINAL VS ÓPTIMO) IGUAL QUE EN LAS DEMÁS TRANSACCIONES
    modo_tms = render_botones_modo_paletizacion("tms", st.session_state.df_resultados, st.session_state.mapa_columnas)
    st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)

    with st.expander("🧠 1. Modo de Planificación de Flota y Equipos Disponibles", expanded=True):
        modo_flota = st.radio(
            "Estrategia de Asignación de Vehículos:",
            ["🧠 Propuesta Inteligente IA (Flota Mixta Exacta)", "🚚 Tipo de Vehículo Único (Flota Homogénea)"],
            horizontal=True
        )
        catalogo_uso = {k: dict(v) for k, v in FLOTA_ESTANDAR.items()}

        if "Inteligente IA" in modo_flota:
            c_ia1, c_ia2 = st.columns([2.2, 1])
            with c_ia1:
                opc_pool = [k for k in FLOTA_ESTANDAR.keys() if "Personalizado" not in k]
                default_pool = [
                    "Contenedor 40' High Cube (40H)",
                    "Contenedor 20' High Cube (20H)",
                    "Rampla / Semirremolque 13.6m (28 Ton)",
                    "Camión Rígido Torton 8.5m (16 Ton)",
                    "Camión Mediano Reparto 6.5m (10 Ton)"
                ]
                vehiculos_candidatos = st.multiselect(
                    "Flota habilitada para que la IA combine medidas exactas (ej. 40H + 20H + Ramplas + Camiones):",
                    options=opc_pool,
                    default=default_pool
                )
            with c_ia2:
                permitir_remonte = st.toggle("⏫ Permitir Remonte Exacto (Nivel 2)", value=True)
                permitir_giro = st.toggle("🔄 Permitir Giro 90° (Pinwheel)", value=True)
        else:
            c_v1, c_v2, c_v3 = st.columns([1.4, 1.6, 1.0])
            with c_v1:
                veh_sel = st.selectbox("Seleccionar Unidad de Transporte:", list(FLOTA_ESTANDAR.keys()))
                spec = FLOTA_ESTANDAR[veh_sel]
                es_custom = "Personalizado" in veh_sel
            with c_v2:
                cv_a, cv_b, cv_c, cv_d = st.columns(4)
                l_veh = cv_a.number_input("Largo (m):", value=spec["largo"], min_value=1.5, step=0.1, disabled=not es_custom)
                a_veh = cv_b.number_input("Ancho (m):", value=spec["ancho"], min_value=1.2, step=0.05, disabled=not es_custom)
                h_veh = cv_c.number_input("Alto (m):", value=spec["alto"], min_value=1.2, step=0.05, disabled=not es_custom)
                p_veh = cv_d.number_input("Peso Máx (kg):", value=spec["peso_max"], min_value=500.0, step=500.0, disabled=not es_custom)
                catalogo_uso[veh_sel].update({"largo": l_veh, "ancho": a_veh, "alto": h_veh, "peso_max": p_veh})
            with c_v3:
                permitir_remonte = st.toggle("⏫ Permitir Remonte (Nivel 2)", value=True)
                permitir_giro = st.toggle("🔄 Permitir Giro 90°", value=True)
            vehiculos_candidatos = [veh_sel]

    st.markdown("### 📋 2. Origen de Carga a Despachar")
    fuente_carga = st.radio(
        "Selecciona el origen de los pallets a cubicar:",
        ["🏭 Cubicar Stock Filtrado de Bodega (100% Exacto)", "📝 Armar Manifiesto de Despacho (Multi-Medida / Por SKU)", "⚡ Simulador Rápido de Lotes (Sin Excel)"],
        horizontal=True
    )

    pallets_para_cubicar = []
    bodegas_activas_str = "Manual / Lotes"

    if fuente_carga == "🏭 Cubicar Stock Filtrado de Bodega (100% Exacto)":
        if st.session_state.df_resultados is None:
            st.warning("⚠️ Carga primero el archivo Excel en 'Cubicadora WMS'.")
        else:
            df_prep = preparar_df_layout(st.session_state.df_resultados.copy(), st.session_state.mapa_columnas, modo_tms)
            bodegas_izq = st.session_state.get('bodegas_sel', [])
            if bodegas_izq and 'Bodega' in df_prep.columns:
                df_prep = df_prep[df_prep['Bodega'].isin(bodegas_izq)].copy()
                bodegas_activas_str = ", ".join(bodegas_izq)
            else:
                bodegas_activas_str = "Todas las Bodegas"

            pallets_completos_lista = generar_lista_pallets_transporte(df_prep)
            tot_exacto_pallets = len(pallets_completos_lista)
            tot_comp = sum(1 for p in pallets_completos_lista if not p["es_saldo"])
            tot_saldos = sum(1 for p in pallets_completos_lista if p["es_saldo"])
            peso_exacto_lote = sum(p["peso"] for p in pallets_completos_lista)

            c_info_b, c_lim_b = st.columns([2.6, 1])
            with c_lim_b:
                usar_parcial = st.toggle("✂️ Limitar lote parcial", value=False)
            if usar_parcial and tot_exacto_pallets > 1:
                lim_u = st.slider("Pallets parciales a despachar:", min_value=1, max_value=tot_exacto_pallets, value=min(100, tot_exacto_pallets))
                pallets_para_cubicar = pallets_completos_lista[:lim_u]
            else:
                pallets_para_cubicar = pallets_completos_lista

            with c_info_b:
                etiqueta_modo = "Data Original (EXCEL)" if modo_tms == "EXCEL" else "Paletización Optimizada (ÓPTIMO)"
                st.markdown(f"""
                <div style="background:#f0f9ff;border:1px solid #bae6fd;border-left:5px solid #0284c7;border-radius:8px;padding:12px 16px;margin-bottom:10px;">
                    <div style="font-size:11px;font-weight:800;color:#0369a1;">🔗 SINCRONIZADO CON FILTRO IZQUIERDO Y MODO DE PALETIZACIÓN</div>
                    <div style="font-size:14px;color:#0f172a;margin-top:3px;">
                        <b>Bodegas:</b> {bodegas_activas_str} &nbsp;|&nbsp; <b>Modo:</b> {etiqueta_modo} &nbsp;|&nbsp; <b>SKUs con Stock:</b> {len(df_prep):,} <br>
                        <b>Total Exacto a Despachar:</b> <span style="color:#0284c7;font-weight:900;font-size:16px;">{len(pallets_para_cubicar):,} pallets</span>
                        <i>({tot_comp:,} completos + {tot_saldos:,} saldos = {peso_exacto_lote:,.1f} kg reales)</i>
                    </div>
                </div>
                """, unsafe_allow_html=True)

    elif fuente_carga == "📝 Armar Manifiesto de Despacho (Multi-Medida / Por SKU)":
        col_add1, col_add2 = st.columns([1.25, 1.75])
        with col_add1:
            st.markdown("<div style='background:#fff;padding:16px;border-radius:10px;border:1px solid #e2e8f0;'>", unsafe_allow_html=True)
            modo_ingreso = st.radio("Agregar ítem desde:", ["Base de Datos Excel", "Ingreso Libre (Medidas Especiales)"], horizontal=True)
            if modo_ingreso == "Base de Datos Excel" and st.session_state.df_resultados is not None:
                df_db = st.session_state.df_resultados
                mapa = st.session_state.mapa_columnas
                if getattr(st.session_state, 'bodegas_sel', []) and mapa.get('bodega') in df_db.columns:
                    df_db = df_db[df_db[mapa['bodega']].isin(st.session_state.bodegas_sel)]
                skus_disp = df_db[mapa["sku"]].astype(str).unique().tolist()
                sku_add = st.selectbox("Seleccionar SKU (filtrado por Bodega activa):", skus_disp)
                cant_pal_add = st.number_input("Cantidad de Pallets:", min_value=1, max_value=2000, value=15)
                if st.button("➕ Agregar SKU al Manifiesto", type="primary", use_container_width=True) and skus_disp:
                    fila_s = df_db[df_db[mapa["sku"]].astype(str) == sku_add].iloc[0]
                    m_s = calcular_metricas_dinamicas(fila_s, mapa, modo_tms)
                    st.session_state.manifiesto_transporte.append({
                        "SKU": sku_add, "Bodega": str(fila_s.get(mapa.get("bodega", ""), "N/D")),
                        "Modo": modo_tms, "Pallets": int(cant_pal_add),
                        "Largo_m": m_s["Largo_Pal_m"], "Ancho_m": m_s["Ancho_Pal_m"],
                        "Alto_m": m_s["Alto_Full_m"], "Peso_Unit_kg": round(m_s["Peso_Pallet"], 1),
                        "Apilable": bool(m_s["Apilable"]), "Cilindrico": es_formato_circular(valor_col(fila_s, "formato", mapa))
                    })
            else:
                c_m1, c_m2 = st.columns(2)
                sku_l = c_m1.text_input("Etiqueta / SKU:", value="LOTE-A")
                cant_l = c_m2.number_input("Cant. Pallets:", min_value=1, max_value=2000, value=25)
                c_m3, c_m4, c_m5 = st.columns(3)
                lp_l = c_m3.number_input("Largo (m):", min_value=0.5, max_value=3.0, value=1.20, step=0.05)
                ap_l = c_m4.number_input("Ancho (m):", min_value=0.5, max_value=3.0, value=1.00, step=0.05)
                hp_l = c_m5.number_input("Alto (m):", min_value=0.3, max_value=2.65, value=1.25, step=0.05)
                peso_l = st.number_input("Peso por Pallet (kg):", min_value=20.0, max_value=3000.0, value=600.0, step=25.0)
                apil_l = st.checkbox("Admite apilamiento (remonte)", value=True, key="chk_apil_libre")
                if st.button("➕ Agregar Lote al Manifiesto", type="primary", use_container_width=True):
                    st.session_state.manifiesto_transporte.append({
                        "SKU": sku_l, "Bodega": "Manual", "Modo": modo_tms, "Pallets": int(cant_l),
                        "Largo_m": round(lp_l, 2), "Ancho_m": round(ap_l, 2), "Alto_m": round(hp_l, 2),
                        "Peso_Unit_kg": round(peso_l, 1), "Apilable": apil_l, "Cilindrico": False
                    })

            if st.session_state.ordenes_picking:
                if st.button("📤 Importar Olas de Picking (Outbound)", use_container_width=True):
                    for ord_p in st.session_state.ordenes_picking:
                        st.session_state.manifiesto_transporte.append({
                            "SKU": ord_p["SKU"], "Bodega": "Outbound", "Modo": modo_tms, "Pallets": int(ord_p["Pallets"]),
                            "Largo_m": float(ord_p.get("Largo_m", 1.20)), "Ancho_m": float(ord_p.get("Ancho_m", 1.20)),
                            "Alto_m": float(ord_p.get("Alto_m", 1.45)), "Peso_Unit_kg": float(ord_p.get("Peso_Unit_kg", 650.0)),
                            "Apilable": True, "Cilindrico": bool(ord_p.get("Cilindrico", False))
                        })
                    st.success("Órdenes agregadas.")
            st.markdown("</div>", unsafe_allow_html=True)

        with col_add2:
            if st.session_state.manifiesto_transporte:
                df_man = pd.DataFrame(st.session_state.manifiesto_transporte)
                st.dataframe(df_man, use_container_width=True, height=230)
                if st.button("🗑️ Vaciar Manifiesto", use_container_width=True):
                    st.session_state.manifiesto_transporte = []
                    st.session_state.res_transporte = None
                    st.rerun()
                for row_m in st.session_state.manifiesto_transporte:
                    for _ in range(int(row_m["Pallets"])):
                        es_ap = bool(row_m["Apilable"])
                        pallets_para_cubicar.append({
                            "sku": str(row_m["SKU"]), "bodega": str(row_m.get("Bodega", "Manual")),
                            "largo": float(row_m["Largo_m"]), "ancho": float(row_m["Ancho_m"]),
                            "alto": float(row_m["Alto_m"]), "peso": float(row_m["Peso_Unit_kg"]),
                            "apilable": es_ap, "soporta_remonte": es_ap,
                            "es_cilindro": bool(row_m.get("Cilindrico", False)), "es_saldo": False
                        })
            else:
                st.info("Agrega uno o varios lotes al manifiesto para cubicar la flota exacta.")

    else:
        cs1, cs2 = st.columns(2)
        with cs1:
            st.markdown("**Lote 1 (Ej. Pallet 1.20 x 1.00 m — Ideal Contenedor)**")
            q1, q2, q3, q4 = st.columns(4)
            c_l1 = q1.number_input("Cant. Lote 1:", min_value=0, max_value=2000, value=480)
            al_l1 = q2.number_input("Alto L1 (m):", min_value=0.4, max_value=2.6, value=1.25, step=0.05)
            pe_l1 = q3.number_input("Peso L1 (kg):", min_value=50.0, max_value=2500.0, value=600.0, step=25.0)
            an_l1 = q4.selectbox("Base L1 (m):", ["1.20 x 1.00", "1.20 x 0.80"], index=0)
            w_l1 = 1.00 if "1.00" in an_l1 else 0.80
        with cs2:
            st.markdown("**Lote 2 (Ej. Pallet 1.20 x 1.20 m — Ideal Rampla Ancha)**")
            r1, r2, r3, r4 = st.columns(4)
            c_l2 = r1.number_input("Cant. Lote 2:", min_value=0, max_value=2000, value=160)
            al_l2 = r2.number_input("Alto L2 (m):", min_value=0.4, max_value=2.6, value=1.30, step=0.05)
            pe_l2 = r3.number_input("Peso L2 (kg):", min_value=50.0, max_value=2500.0, value=620.0, step=25.0)
            an_l2 = r4.selectbox("Base L2 (m):", ["1.20 x 1.20", "1.20 x 1.00"], index=0)
            w_l2 = 1.20 if "1.20 x 1.20" in an_l2 else 1.00

        for _ in range(int(c_l1)):
            pallets_para_cubicar.append({"sku": "LOT-EXP", "bodega": "Simulador", "largo": 1.20, "ancho": w_l1, "alto": al_l1, "peso": pe_l1, "apilable": True, "soporta_remonte": True, "es_cilindro": False, "es_saldo": False})
        for _ in range(int(c_l2)):
            pallets_para_cubicar.append({"sku": "LOT-NAC", "bodega": "Simulador", "largo": 1.20, "ancho": w_l2, "alto": al_l2, "peso": pe_l2, "apilable": True, "soporta_remonte": True, "es_cilindro": False, "es_saldo": False})

    # Firma de contexto: si ya se calculó antes y el usuario cambia Bodega en el panel izquierdo, Stock Promedio/Máximo o los botones EXCEL/ÓPTIMO, recalcula en vivo!
    firma_actual = (
        fuente_carga,
        modo_tms,
        st.session_state.get("tipo_stock", "Stock Promedio"),
        tuple(sorted(st.session_state.get("bodegas_sel", []))),
        len(pallets_para_cubicar),
        round(sum(p["peso"] for p in pallets_para_cubicar), 1),
        tuple(vehiculos_candidatos),
        permitir_remonte,
        permitir_giro
    )

    if pallets_para_cubicar:
        if not vehiculos_candidatos:
            st.warning("⚠️ Selecciona al menos un tipo de vehículo o contenedor en la sección 1.")
        else:
            clic_manual = st.button("🚀 Calcular Flota Exacta y Cubicar en 3D", type="primary", use_container_width=True)
            necesita_autorecalculo = (
                st.session_state.res_transporte is not None and
                st.session_state.res_transporte.get("firma") != firma_actual
            )
            if clic_manual or necesita_autorecalculo:
                with st.spinner("🧠 Ejecutando estiba matemática exacta (peso por camión, altura real, remonte y reparto de ejes)..."):
                    camiones_res, rechazados = optimizar_flota_ia_mixta(
                        pallets_para_cubicar, vehiculos_candidatos, catalogo_uso,
                        permitir_remonte=permitir_remonte, permitir_giro=permitir_giro
                    )
                    st.session_state.res_transporte = {
                        "camiones": camiones_res,
                        "rechazados": rechazados,
                        "resumen_frase": formatear_resumen_flota(camiones_res),
                        "modo_usado": modo_tms,
                        "bodegas_txt": bodegas_activas_str,
                        "firma": firma_actual
                    }

    if st.session_state.res_transporte is not None:
        rt = st.session_state.res_transporte
        cams = rt["camiones"]
        if rt["rechazados"]:
            st.error(f"⚠️ {len(rt['rechazados'])} pallets superan las dimensiones internas o el tonelaje máximo de los equipos habilitados.")

        if cams:
            tot_cam = len(cams)
            tot_pal_ub = sum(len(c["items"]) for c in cams)
            peso_flota = sum(c["peso_actual"] for c in cams)
            prom_piso = float(np.mean([c["pct_piso"] for c in cams]))
            prom_peso = float(np.mean([c["pct_peso"] for c in cams]))
            max_peso_unit = max(c["peso_actual"] for c in cams)
            max_alt_unit = max(c.get("max_z_m", 0.0) for c in cams)
            frase_flota = rt["resumen_frase"]
            lbl_modo_res = "Data Original (EXCEL)" if rt.get("modo_usado") == "EXCEL" else "Paletización Optimizada (ÓPTIMO)"

            st.markdown(f"""
            <div style="background:linear-gradient(135deg,#0f172a 0%,#1e3a8a 60%,#0891b2 100%);border-radius:12px;padding:22px 28px;margin:18px 0;color:white;box-shadow:0 8px 20px rgba(15,23,42,0.2);">
                <div style="font-size:11px;font-weight:800;letter-spacing:1px;color:#7dd3fc;text-transform:uppercase;">🧠 PROPUESTA EXACTA DE FLOTA | {lbl_modo_res.upper()} | BODEGAS: {rt.get('bodegas_txt', 'TODAS').upper()}</div>
                <div style="font-size:28px;font-weight:900;margin:6px 0 4px 0;letter-spacing:-0.5px;">🚛 Se requieren: <span style="color:#fde047;">{frase_flota}</span></div>
                <div style="font-size:13px;color:#e2e8f0;">Equipos totales: <b>{tot_cam} unidades</b> &nbsp;|&nbsp; Pallets estibados: <b>{tot_pal_ub:,} pallets exactos</b> &nbsp;|&nbsp; Masa total: <b>{peso_flota:,.1f} kg</b> &nbsp;|&nbsp; Tope máx registrado: <b>{max_peso_unit:,.0f} kg / {max_alt_unit:.2f} m alto</b></div>
            </div>
            """, unsafe_allow_html=True)

            k_t1, k_t2, k_t3, k_t4, k_t5 = st.columns(5)
            k_t1.metric("🚛 Total Equipos", f"{tot_cam} Unidades")
            k_t2.metric("📦 Pallets Cargados", f"{tot_pal_ub:,} pal")
            k_t3.metric("⚖️ Uso Peso Prom.", f"{prom_peso:.1f}%")
            k_t4.metric("📐 Uso Piso Prom.", f"{prom_piso:.1f}%")
            k_t5.metric("⏫ Pallets en Nivel 2", f"{sum(1 for c in cams for it in c['items'] if it['nivel_estiba']==2):,} pal")

            conteo_df = []
            for cod in ORDEN_PRIORIDAD_FLOTA:
                sub = [c for c in cams if c["corto"] == cod]
                if sub:
                    c0 = sub[0]
                    conteo_df.append({
                        "Código": cod,
                        "Tipo de Equipo / Contenedor": c0["veh_nombre"],
                        "Cantidad Exacta": len(sub),
                        "Medidas Útiles (LxAxH)": f"{c0['l']:.2f}m x {c0['a']:.2f}m x {c0['h']:.2f}m",
                        "Payload Máx.": f"{c0['p_max']:,.0f} kg",
                        "Pallets Asignados": sum(len(x["items"]) for x in sub),
                        "Peso Total (kg)": f"{sum(x['peso_actual'] for x in sub):,.1f} kg",
                        "% Uso Piso Prom.": f"{np.mean([x['pct_piso'] for x in sub]):.1f}%",
                        "% Uso Peso Prom.": f"{np.mean([x['pct_peso'] for x in sub]):.1f}%"
                    })
            st.markdown("#### 📊 Desglose Consolidado por Tipo de Unidad")
            st.dataframe(pd.DataFrame(conteo_df), use_container_width=True, hide_index=True)

            col_sel_cam, col_dl_cam = st.columns([2, 1])
            with col_sel_cam:
                opciones_cam = [
                    f"Unidad #{c['id_camion']:02d} [{c['corto']}] — {len(c['items'])} Pallets | {c['peso_actual']:,.0f}/{c['p_max']:,.0f} kg ({c['pct_peso']:.1f}% Peso | {c['pct_piso']:.1f}% Piso | Alto máx {c.get('max_z_m',0):.2f}m)"
                    for c in cams
                ]
                idx_cam_ver = st.selectbox("🔍 Inspeccionar Plano 2D/3D y Ejes de cada Unidad:", range(len(cams)), format_func=lambda i: opciones_cam[i])
            with col_dl_cam:
                st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
                st.download_button(
                    "📥 Descargar Reporte Flota Exacta (Excel 3 Hojas)",
                    data=generar_manifiesto_transporte_excel(cams, rt.get("modo_usado", modo_tms), rt.get("bodegas_txt", "Todas")),
                    file_name="Reporte_Flota_Exacta_TMS.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True
                )

            cam_activo = cams[idx_cam_ver]
            st.info(
                f"**Diagnóstico Físico Unidad #{cam_activo['id_camion']:02d} ({cam_activo['veh_nombre']}):** {cam_activo['estado_cog']}  \n"
                f"⚖️ **Eje Delantero / Kingpin:** `{cam_activo.get('peso_eje_del_kg', 0):,.0f} kg` &nbsp;|&nbsp; "
                f"**Tándem Trasero:** `{cam_activo.get('peso_eje_tra_kg', 0):,.0f} kg` &nbsp;|&nbsp; "
                f"**Altura Máx. Carga:** `{cam_activo.get('max_z_m', 0):.2f} / {cam_activo['h']:.2f} m` &nbsp;|&nbsp; "
                f"**Restricción Dominante:** `{cam_activo.get('factor_limitante', 'Piso/Altura')}`"
            )

            st.plotly_chart(renderizar_camion_2d(cam_activo), use_container_width=True)
            st.plotly_chart(renderizar_camion_3d(cam_activo), use_container_width=True)

            with st.expander("📋 Ver Secuencia Paso a Paso de Estiba de esta Unidad"):
                df_sec = pd.DataFrame([{
                    "Orden Carga": idx_o, "Equipo": cam_activo["corto"], "SKU": it["sku"],
                    "Bodega": it.get("bodega", "N/D"), "Nivel": f"Nivel {it['nivel_estiba']}",
                    "Tipo": "Saldo" if it.get("es_saldo") else "Completo",
                    "Pos X (m)": round(it["x"], 2), "Pos Y (m)": round(it["y"], 2), "Base Z (m)": round(it["z"], 2),
                    "Dimensiones Reales (LxAxH)": f"{it['dx']:.2f} x {it['dy']:.2f} x {it['dz']:.2f} m", "Peso Exacto (kg)": round(it["peso"], 1)
                } for idx_o, it in enumerate(cam_activo["items"], 1)])
                st.dataframe(df_sec, use_container_width=True)

def generar_reporte_ejecutivo_global_excel(kpis_macro, df_res_wms, df_inb, df_out, cams_tms):
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as w:
        pd.DataFrame([kpis_macro]).T.reset_index().rename(columns={"index": "Indicador_Global", 0: "Valor"}).to_excel(w, sheet_name="1_Torre_Control_KPIs", index=False)
        df_res_wms.to_excel(w, sheet_name="2_Inventario_Cubicacion", index=False)
        if not df_inb.empty:
            df_inb.to_excel(w, sheet_name="3_Transacciones_Inbound", index=False)
        else:
            pd.DataFrame(columns=["Fecha", "Proveedor", "SKU", "Unidades", "Pallets_Generados", "Peso_Total_kg", "Modalidad", "Ubicacion_Sugerida", "Estado"]).to_excel(w, sheet_name="3_Transacciones_Inbound", index=False)
        if not df_out.empty:
            df_out.to_excel(w, sheet_name="4_Transacciones_Outbound", index=False)
        else:
            pd.DataFrame(columns=["Orden", "Fecha", "Cliente", "SKU", "Pallets", "Unidades_Est", "Peso_Total_kg", "Pasillos_Visitados", "Ruta_Picking", "Estado"]).to_excel(w, sheet_name="4_Transacciones_Outbound", index=False)
        if cams_tms:
            rows_tms = [{
                "Unidad": f"#{c['id_camion']:02d}", "Equipo": c["corto"], "Descripcion": c["veh_nombre"],
                "Pallets": len(c["items"]), "Peso_kg": round(c["peso_actual"], 1),
                "Uso_Piso_%": round(c["pct_piso"], 1), "Uso_Peso_%": round(c["pct_peso"], 1),
                "Uso_Volumen_%": round(c["pct_vol"], 1), "Balance_CoG": c["estado_cog"]
            } for c in cams_tms]
            pd.DataFrame(rows_tms).to_excel(w, sheet_name="5_Flota_Transporte_TMS", index=False)
    output.seek(0)
    return output

def mostrar_inbound():
    st.title("📥 Entrada de Mercadería (Inbound & Recepción)")
    if st.session_state.df_resultados is None:
        st.warning("⚠️ Carga primero la base de datos en la Cubicadora.")
        return
    df_res, mapa = st.session_state.df_resultados, st.session_state.mapa_columnas
    modo_inb = render_botones_modo_paletizacion("inb", df_res, mapa)
    if getattr(st.session_state, 'bodegas_sel', []) and mapa.get('bodega') in df_res.columns:
        df_res = df_res[df_res[mapa['bodega']].isin(st.session_state.bodegas_sel)]
    skus_disponibles = df_res[mapa['sku']].astype(str).unique().tolist()

    col1, col2 = st.columns([1.05, 1.95])
    with col1:
        st.markdown("<div style='background:#fff;padding:18px;border-radius:10px;border:1px solid #e2e8f0;'>", unsafe_allow_html=True)
        st.markdown("#### 🚛 Registro de ASN (Recepción en Andén)")
        sku_in = st.selectbox("1. Seleccionar SKU recibido:", skus_disponibles)
        prov_in = st.text_input("2. Proveedor / Planta Origen:", value="Proveedor Nacional")
        anden_in = st.selectbox("3. Andén de Descarga:", ["Andén IN-01", "Andén IN-02", "Andén Cross-Dock"])
        cant_in = st.number_input("4. Unidades Totales Recibidas:", min_value=1, value=120)
        fila_sku = df_res[df_res[mapa['sku']].astype(str) == sku_in].iloc[0]
        m_sku = calcular_metricas_dinamicas(fila_sku, mapa, modo_inb)
        cap_optima = max(int(m_sku.get("Capacidad_Usada") or 1), 1)
        peso_unit = a_float(valor_col(fila_sku, "peso", mapa), 10.0)
        pallets_gen = int(math.ceil(cant_in / cap_optima))
        peso_lote_kg = round((cant_in * peso_unit) + (pallets_gen * PESO_MADERA_PALLET), 1)
        abc_sku = str(fila_sku.get(mapa.get("abc", ""), "C") or "C").upper()
        escenario = st.session_state.get("tipo_stock", "Stock Promedio")
        col_stock = mapa.get("stock_maximo" if escenario == "Stock Máximo" else "stock_promedio", mapa.get("stock", "Stock"))
        es_crossdock = a_float(fila_sku.get(col_stock, 0), 0) <= 0
        st.markdown(f"**📦 Pallets generados:** `{pallets_gen}` pal &nbsp;|&nbsp; **⚖️ Peso lote:** `{peso_lote_kg:,.1f} kg`")
        if es_crossdock: st.error("🚨 ALERTA CROSS-DOCKING: Sin stock actual en bodega. Enviar directo a Staging Out.")
        if st.button("📥 Confirmar Ingreso ASN", type="primary", use_container_width=True):
            ub_sug = "STAGING OUT" if es_crossdock else "RACK PENDIENTE"
            if not es_crossdock and st.session_state.res_layout_actual is not None:
                vacios = [s for s in st.session_state.res_layout_actual['almacen'] if not s['ocupado']]
                if vacios: ub_sug = vacios[0]['id_posicion']
            nueva_entrada = pd.DataFrame([{
                "ASN_ID": f"ASN-{len(st.session_state.historial_inbound)+1:04d}",
                "Fecha": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M"),
                "Anden": anden_in,
                "Proveedor": prov_in,
                "SKU": sku_in,
                "Clase_ABC": abc_sku,
                "Unidades": int(cant_in),
                "Pallets_Generados": int(pallets_gen),
                "Peso_Total_kg": peso_lote_kg,
                "Modalidad": "Cross-Docking" if es_crossdock else "Almacenaje Rack",
                "Ubicacion_Sugerida": ub_sug,
                "Estado": "Recibido"
            }])
            st.session_state.historial_inbound = pd.concat([st.session_state.historial_inbound, nueva_entrada], ignore_index=True)
            st.success("✅ Recepción ASN registrada correctamente.")
        st.markdown("</div>", unsafe_allow_html=True)

    with col2:
        st.markdown("#### 📋 Control de Transacciones Inbound")
        if not st.session_state.historial_inbound.empty:
            df_hi = st.session_state.historial_inbound
            ki1, ki2, ki3, ki4 = st.columns(4)
            ki1.metric("📑 Recepciones ASN", f"{len(df_hi)}")
            ki2.metric("📦 Pallets Ingresados", f"{int(pd.to_numeric(df_hi['Pallets_Generados'], errors='coerce').sum()):,}")
            ki3.metric("⚖️ Tonelaje Recibido", f"{pd.to_numeric(df_hi.get('Peso_Total_kg', 0), errors='coerce').fillna(0).sum()/1000:.2f} Ton")
            cd_cnt = int((df_hi.get("Modalidad", pd.Series(dtype=str)) == "Cross-Docking").sum()) if "Modalidad" in df_hi.columns else int((df_hi["Ubicacion_Sugerida"] == "STAGING OUT").sum())
            ki4.metric("⚡ % Cross-Docking", f"{(cd_cnt/len(df_hi)*100):.1f}%")
            st.dataframe(df_hi, use_container_width=True)
            ci_a, ci_b = st.columns(2)
            if st.session_state.res_layout_actual is not None and ci_a.button("🔍 Sugerir Put-Away en Racks Vacíos", use_container_width=True):
                vacios = [s for s in st.session_state.res_layout_actual['almacen'] if not s['ocupado']]
                if vacios: st.success(f"Próximas ubicaciones libres sugeridas: **{', '.join(v['id_posicion'] for v in vacios[:4])}** ({len(vacios)} disponibles)")
                else: st.error("Bodega al 100% de ocupación.")
            if ci_b.button("🗑️ Limpiar Historial Inbound", use_container_width=True):
                st.session_state.historial_inbound = st.session_state.historial_inbound.iloc[0:0]
                st.rerun()
        else:
            st.info("No hay recepciones ASN registradas en esta sesión.")

def mostrar_outbound():
    st.title("📤 Salida de Mercadería (Outbound & Picking)")
    if st.session_state.df_resultados is None or st.session_state.res_layout_actual is None:
        st.warning("⚠️ Carga la base de datos y genera el Layout 3D primero para habilitar el Picking desde racks.")
        return
    modo_out = render_botones_modo_paletizacion("out", st.session_state.df_resultados, st.session_state.mapa_columnas)
    alm = st.session_state.res_layout_actual['almacen']
    df_res, mapa = st.session_state.df_resultados, st.session_state.mapa_columnas
    skus_en_bodega = sorted(list(set([s['sku'] for s in alm if s['ocupado']])))

    col1, col2 = st.columns([1.05, 1.95])
    with col1:
        st.markdown("<div style='background:#fff;padding:18px;border-radius:10px;border:1px solid #e2e8f0;'>", unsafe_allow_html=True)
        st.markdown("#### 🛒 Crear Orden de Salida / Picking")
        if not skus_en_bodega:
            st.error("No hay SKUs ubicados en el layout.")
        else:
            sku_out = st.selectbox("1. Seleccionar SKU a despachar:", skus_en_bodega)
            posiciones_sku = [s for s in alm if s['ocupado'] and s['sku'] == sku_out]
            max_pallets = len(posiciones_sku)
            cant_pallets_out = st.number_input(f"2. Pallets a extraer (Disp: {max_pallets}):", min_value=1, max_value=max(1, max_pallets), value=1)
            cliente_out = st.text_input("3. Cliente / Destino:", value="Cliente Mayorista Norte")
            prioridad_out = st.selectbox("4. Prioridad de Despacho:", ["Normal (24h)", "Express (Mismo Día)", "Exportación"])

            if st.button("📝 Generar Ola de Picking", type="primary", use_container_width=True):
                sel_slots = posiciones_sku[:cant_pallets_out]
                rutas = [p['id_posicion'] for p in sel_slots]
                pasillos_unicos = sorted(list(set(p['letra_pasillo'] for p in sel_slots)))
                # Estimar peso y unidades según maestro SKU
                filtro_s = df_res[df_res[mapa['sku']].astype(str).str.upper() == str(sku_out).upper()]
                if not filtro_s.empty:
                    m_o = calcular_metricas_dinamicas(filtro_s.iloc[0], mapa, modo_out)
                    peso_p = m_o["Peso_Pallet"] if es_numero(m_o["Peso_Pallet"]) else 650.0
                    unid_p = int(m_o["Capacidad_Usada"]) if es_numero(m_o["Capacidad_Usada"]) else 36
                    lp_m = a_float(valor_col(filtro_s.iloc[0], "largo_pallet", mapa), 120) / 100.0
                    ap_m = a_float(valor_col(filtro_s.iloc[0], "ancho_pallet", mapa), 100) / 100.0
                    ht_m = a_float(valor_col(filtro_s.iloc[0], "altura_total", mapa), 140) / 100.0
                    es_cil = es_formato_circular(valor_col(filtro_s.iloc[0], "formato", mapa))
                else:
                    peso_p, unid_p, lp_m, ap_m, ht_m, es_cil = 650.0, 36, 1.20, 1.00, 1.40, False

                st.session_state.ordenes_picking.append({
                    "Orden": f"ORD-{len(st.session_state.ordenes_picking)+1:04d}",
                    "Fecha": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M"),
                    "Cliente": cliente_out,
                    "Prioridad": prioridad_out,
                    "SKU": sku_out,
                    "Pallets": int(cant_pallets_out),
                    "Unidades_Est": int(cant_pallets_out * unid_p),
                    "Peso_Total_kg": round(cant_pallets_out * peso_p, 1),
                    "Peso_Unit_kg": round(peso_p, 1),
                    "Largo_m": round(lp_m, 2), "Ancho_m": round(ap_m, 2), "Alto_m": round(ht_m, 2), "Cilindrico": es_cil,
                    "Pasillos_Visitados": len(pasillos_unicos),
                    "Ruta_Picking": " -> ".join(rutas),
                    "Estado": "Listo para Carga"
                })
                st.success("✅ Ola de picking generada.")
        st.markdown("</div>", unsafe_allow_html=True)

    with col2:
        st.markdown("#### 🗺️ Secuencia de Picking y Enlace Directo a Transporte")
        if st.session_state.ordenes_picking:
            df_op = pd.DataFrame(st.session_state.ordenes_picking)
            ko1, ko2, ko3, ko4 = st.columns(4)
            ko1.metric("📋 Órdenes Activas", f"{len(df_op)}")
            ko2.metric("📦 Pallets Pickeados", f"{int(df_op['Pallets'].sum()):,}")
            ko3.metric("⚖️ Peso Despacho", f"{df_op['Peso_Total_kg'].sum()/1000:.2f} Ton")
            ko4.metric("🚶 Pasillos Recorridos", f"{int(df_op['Pasillos_Visitados'].sum())}")
            cols_vis = [c for c in ["Orden", "Fecha", "Cliente", "Prioridad", "SKU", "Pallets", "Unidades_Est", "Peso_Total_kg", "Pasillos_Visitados", "Ruta_Picking", "Estado"] if c in df_op.columns]
            st.dataframe(df_op[cols_vis], use_container_width=True)
            co1, co2 = st.columns(2)
            if co1.button("🚛 Enviar Olas al Cubicador de Transporte", type="primary", use_container_width=True):
                st.session_state.manifiesto_transporte = [{
                    "SKU": o["SKU"], "Pallets": int(o["Pallets"]),
                    "Largo_m": float(o.get("Largo_m", 1.20)), "Ancho_m": float(o.get("Ancho_m", 1.00)),
                    "Alto_m": float(o.get("Alto_m", 1.40)), "Peso_Unit_kg": float(o.get("Peso_Unit_kg", 650.0)),
                    "Apilable": True, "Cilindrico": bool(o.get("Cilindrico", False))
                } for o in st.session_state.ordenes_picking]
                st.session_state.menu_seleccion = "🚛 Cubicador Transporte"
                st.rerun()
            if co2.button("🗑️ Limpiar Órdenes", use_container_width=True):
                st.session_state.ordenes_picking = []
                st.rerun()
        else:
            st.info("No hay órdenes de salida pendientes.")

# ============================================================
# 6. TORRE DE CONTROL FINAL: ANALYTICS & REPORTERÍA 360°
# ============================================================
def mostrar_analytics():
    st.markdown(css_styles, unsafe_allow_html=True)
    st.title("📊 Analytics & Reportería 360° — Torre de Control End-to-End")
    st.caption("Consolidado integral de todas las transacciones del ecosistema: Cubicadora WMS, Layout 3D, Recepciones (Inbound), Despachos (Outbound) y Flota (TMS).")

    if st.session_state.df_resultados is None:
        st.error("⚠️ Carga primero tu base de datos en 'Cubicadora WMS' para activar la Torre de Control.")
        return

    modo_an = render_botones_modo_paletizacion("ana", st.session_state.df_resultados, st.session_state.mapa_columnas)
    df_res, MAPA = st.session_state.df_resultados.copy(), st.session_state.mapa_columnas
    if getattr(st.session_state, 'bodegas_sel', []) and MAPA.get('bodega') in df_res.columns:
        df_res = df_res[df_res[MAPA['bodega']].isin(st.session_state.bodegas_sel)]

    escenario_stock = st.session_state.get("tipo_stock", "Stock Promedio")
    key_stock_eval = "stock_maximo" if escenario_stock == "Stock Máximo" else "stock_promedio"
    col_stock_val = MAPA.get(key_stock_eval, MAPA.get("stock", df_res.columns[0]))
    if col_stock_val not in df_res.columns: col_stock_val = MAPA.get("stock", df_res.columns[0])
    df_res['Stock_Num'] = pd.to_numeric(df_res[col_stock_val], errors='coerce').fillna(0)

    metrics_excel = [calcular_metricas_dinamicas(row, MAPA, "EXCEL") for _, row in df_res.iterrows()]
    metrics_opt = [calcular_metricas_dinamicas(row, MAPA, "OPTIMO") for _, row in df_res.iterrows()]
    metrics_activas = metrics_excel if modo_an == "EXCEL" else metrics_opt
    tot_pal_activo = sum(m['Pallets'] for m in metrics_activas)
    df_res['Pallets_Req_Excel'] = [m['Pallets'] for m in metrics_excel]
    df_res['Pallets_Req_Optimo'] = [m['Pallets'] for m in metrics_opt]
    df_res['Pallets_Completos_Opt'] = [m['Pallets_Completos'] for m in metrics_opt]
    df_res['Pallets_Saldo_Opt'] = [1 if m['Unidades_Sobrante'] > 0 else 0 for m in metrics_opt]
    df_res['Peso_Pallet_Kg'] = [m['Peso_Pallet'] if es_numero(m['Peso_Pallet']) else 0.0 for m in metrics_opt]
    df_res['Peso_Total_SKU_Ton'] = (df_res['Pallets_Req_Optimo'] * df_res['Peso_Pallet_Kg']) / 1000.0
    df_res['Efi_Vol_Opt'] = [m['Eficiencia_Volumen'] if es_numero(m['Eficiencia_Volumen']) else np.nan for m in metrics_opt]
    df_res['Ocupacion_Ult_Pct'] = [m['Ocupacion_Ultimo'] for m in metrics_excel]
    df_res['Estado_Simple'] = [clasificar_estado_simple(m['Estado']) for m in metrics_excel]
    df_res['ABC_Col'] = df_res[MAPA['abc']].astype(str) if MAPA.get('abc') and MAPA['abc'] in df_res.columns else 'C'
    df_res['ABC_XYZ_Col'] = df_res[MAPA['abc_xyz']].astype(str) if MAPA.get('abc_xyz') and MAPA['abc_xyz'] in df_res.columns else df_res['ABC_Col'] + 'Z'

    if MAPA.get('is_opt_report') or not MAPA.get('largo'):
        df_res['Volumen_Total_M3'] = df_res['Pallets_Req_Optimo'] * 1.65
    else:
        df_res['Volumen_Total_M3'] = (pd.to_numeric(df_res[MAPA['largo']], errors='coerce').fillna(0)/100) * (pd.to_numeric(df_res[MAPA['ancho']], errors='coerce').fillna(0)/100) * (pd.to_numeric(df_res[MAPA['alto']], errors='coerce').fillna(0)/100) * df_res['Stock_Num']

    # --- CÁLCULO DE MEDICIONES TRANSVERSALES DE TODAS LAS TRANSACCIONES ---
    tot_skus = len(df_res)
    skus_con_stock = int((df_res['Stock_Num'] > 0).sum())
    tot_pal_ex, tot_pal_op = int(df_res['Pallets_Req_Excel'].sum()), int(df_res['Pallets_Req_Optimo'].sum())
    ahorro_pal = tot_pal_ex - tot_pal_op
    pct_ahorro = (ahorro_pal / tot_pal_ex * 100) if tot_pal_ex > 0 else 0.0
    vol_tot_m3 = float(df_res['Volumen_Total_M3'].sum())
    ton_inventario = float(df_res['Peso_Total_SKU_Ton'].sum())
    efi_vol_prom = float(df_res['Efi_Vol_Opt'].dropna().mean()) if not df_res['Efi_Vol_Opt'].dropna().empty else 0.0
    tot_saldos_pal = int(df_res['Pallets_Saldo_Opt'].sum())
    pct_saldos = (tot_saldos_pal / tot_pal_op * 100) if tot_pal_op > 0 else 0.0
    num_alertas = sum(1 for m in metrics_activas if any(k in m["Estado"] for k in ("PELIGRO", "SOBREPESO", "REVISAR")))
    sobrepeso_cnt = sum(1 for m in metrics_excel if "PELIGRO" in m["Estado"] or "SOBREPESO" in m["Estado"])

    # Layout 3D metrics
    res_lay = st.session_state.res_layout_actual
    cap_bod = int(res_lay['capacidad']) if res_lay else int(st.session_state.kpi_layout_capacidad)
    pal_ub = int(res_lay['pallets_ubicados_totales']) if res_lay else int(st.session_state.kpi_layout_ubicados)
    slots_vacios = max(0, cap_bod - pal_ub)
    pct_oc_bod = (pal_ub / cap_bod * 100) if cap_bod > 0 else 0.0
    area_bodega_m2 = float(st.session_state.l_bod * st.session_state.a_bod)
    vol_bodega_m3 = float(area_bodega_m2 * st.session_state.alt_bod)
    densidad_pal_m2 = (pal_ub / area_bodega_m2) if area_bodega_m2 > 0 and pal_ub > 0 else 0.0
    racks_bloqueados = sum(1 for m in res_lay['modulos_list'] if m['bloqueado']) if res_lay else 0
    pallets_mixtos_cnt = sum(1 for s in res_lay['almacen'] if s.get('ocupado') and s.get('es_mixto')) if res_lay else 0
    deficit_slots = max(0, int(res_lay['demanda']) - cap_bod) if res_lay else 0

    # Inbound metrics
    df_inb = st.session_state.historial_inbound.copy()
    inb_eventos = len(df_inb)
    inb_unids = int(pd.to_numeric(df_inb['Unidades'], errors='coerce').fillna(0).sum()) if not df_inb.empty else 0
    inb_pallets = int(pd.to_numeric(df_inb['Pallets_Generados'], errors='coerce').fillna(0).sum()) if not df_inb.empty else 0
    inb_ton = float(pd.to_numeric(df_inb.get('Peso_Total_kg', pd.Series(dtype=float)), errors='coerce').fillna(0).sum()) / 1000.0 if not df_inb.empty else 0.0
    inb_crossdock = int((df_inb['Ubicacion_Sugerida'] == 'STAGING OUT').sum()) if not df_inb.empty else 0
    pct_crossdock = (inb_crossdock / inb_eventos * 100) if inb_eventos > 0 else 0.0

    # Outbound metrics
    df_out = pd.DataFrame(st.session_state.ordenes_picking)
    out_ordenes = len(df_out)
    out_pallets = int(pd.to_numeric(df_out['Pallets'], errors='coerce').fillna(0).sum()) if not df_out.empty else 0
    out_unids = int(pd.to_numeric(df_out.get('Unidades_Est', pd.Series(dtype=float)), errors='coerce').fillna(0).sum()) if not df_out.empty else 0
    out_ton = float(pd.to_numeric(df_out.get('Peso_Total_kg', pd.Series(dtype=float)), errors='coerce').fillna(0).sum()) / 1000.0 if not df_out.empty else 0.0
    out_pasillos = int(pd.to_numeric(df_out.get('Pasillos_Visitados', pd.Series(dtype=float)), errors='coerce').fillna(0).sum()) if not df_out.empty else 0
    clientes_unicos = int(df_out['Cliente'].nunique()) if not df_out.empty and 'Cliente' in df_out.columns else 0

    # Transporte TMS metrics
    rt_tms = st.session_state.res_transporte
    cams_tms = rt_tms['camiones'] if rt_tms and rt_tms.get('camiones') else []
    tms_equipos = len(cams_tms)
    tms_frase = rt_tms['resumen_frase'] if rt_tms and rt_tms.get('resumen_frase') else "Sin simular aún"
    tms_pallets = sum(len(c['items']) for c in cams_tms)
    tms_ton = sum(c['peso_actual'] for c in cams_tms) / 1000.0
    tms_piso_prom = float(np.mean([c['pct_piso'] for c in cams_tms])) if cams_tms else 0.0
    tms_peso_prom = float(np.mean([c['pct_peso'] for c in cams_tms])) if cams_tms else 0.0
    tms_vol_prom = float(np.mean([c['pct_vol'] for c in cams_tms])) if cams_tms else 0.0
    tms_remontados = sum(1 for c in cams_tms for it in c['items'] if it.get('nivel_estiba') == 2)
    tms_cog_ok = sum(1 for c in cams_tms if ("Norma" in c.get('estado_cog', '') or "Balanceado" in c.get('estado_cog', '')))
    pct_cog_ok = (tms_cog_ok / tms_equipos * 100) if tms_equipos > 0 else 0.0

    # Balance Neto Transaccional
    balance_neto_pal = inb_pallets - out_pallets
    stock_proyectado_pal = (pal_ub if pal_ub > 0 else tot_pal_op) + balance_neto_pal
    rotacion_sesion_pct = ((inb_pallets + out_pallets) / max(1, tot_pal_op)) * 100.0

    # --- CABECERA EJECUTIVA GLOBAL + EXPORTADOR MAESTRO ---
    col_hdr1, col_hdr2 = st.columns([2.3, 1])
    with col_hdr1:
        st.markdown(f"""
        <div style="background:linear-gradient(135deg,#0f172a 0%,#1e3a8a 60%,#4f46e5 100%);border-radius:12px;padding:18px 24px;color:white;">
            <div style="font-size:11px;font-weight:800;letter-spacing:1px;color:#93c5fd;">CONSOLIDADO EJECUTIVO DE OPERACIONES ({escenario_stock.upper()})</div>
            <div style="font-size:21px;font-weight:900;margin-top:4px;">Inventario: {tot_pal_op:,} pal ({ton_inventario:,.1f} t) &nbsp;|&nbsp; Movimientos: +{inb_pallets} IN / -{out_pallets} OUT &nbsp;|&nbsp; Flota: <span style="color:#fde047;">{tms_frase}</span></div>
        </div>
        """, unsafe_allow_html=True)
    with col_hdr2:
        kpis_export = {
            "Escenario_Stock": escenario_stock, "Total_SKUs": tot_skus, "SKUs_Con_Stock": skus_con_stock,
            "Pallets_Excel": tot_pal_ex, "Pallets_Optimos": tot_pal_op, "Ahorro_Pallets_Cubicacion": ahorro_pal,
            "Tonelaje_Inventario_Ton": round(ton_inventario, 2), "Volumen_Carga_m3": round(vol_tot_m3, 1),
            "Capacidad_Slots_Layout": cap_bod, "Pallets_Ubicados_3D": pal_ub, "Ocupacion_Bodega_%": round(pct_oc_bod, 1),
            "Densidad_Pallets_m2": round(densidad_pal_m2, 2), "ASN_Inbound_Registrados": inb_eventos,
            "Pallets_Recibidos_Inbound": inb_pallets, "Toneladas_Inbound": round(inb_ton, 2),
            "Ordenes_Picking_Outbound": out_ordenes, "Pallets_Despachados_Outbound": out_pallets,
            "Toneladas_Outbound": round(out_ton, 2), "Balance_Neto_Pallets": balance_neto_pal,
            "Propuesta_Flota_TMS": tms_frase, "Unidades_Transporte_Totales": tms_equipos,
            "Pallets_Cargados_Transporte": tms_pallets, "Ocupacion_Piso_Flota_%": round(tms_piso_prom, 1),
            "Ocupacion_Peso_Flota_%": round(tms_peso_prom, 1), "Vehiculos_CoG_Balanceado_%": round(pct_cog_ok, 1)
        }
        st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)
        st.download_button(
            "📥 Descargar Reporte Maestro 360° (Excel 5 Hojas)",
            data=generar_reporte_ejecutivo_global_excel(kpis_export, df_res, df_inb, df_out, cams_tms),
            file_name="Torre_Control_WMS_TMS_360.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            type="primary",
            use_container_width=True
        )

    st.markdown("<br>", unsafe_allow_html=True)

    # --- FILA 1 DE KPIs MACRO (6 INDICADORES END-TO-END) ---
    k1, k2, k3, k4, k5, k6 = st.columns(6)
    k1.metric("🎯 Pallets Óptimos", f"{tot_pal_op:,} pal", delta=f"{-ahorro_pal:,} vs Excel ({pct_ahorro:.1f}%)", delta_color="inverse")
    k2.metric("🏛️ Ocupación Layout", f"{pct_oc_bod:.1f}%" if cap_bod > 0 else "Sin Layout", delta=f"{pal_ub:,}/{cap_bod:,} slots" if cap_bod > 0 else "Generar en Mód. 2")
    k3.metric("📥 Entradas (Inbound)", f"+{inb_pallets:,} pal", delta=f"{inb_eventos} ASN | {inb_ton:.1f} t")
    k4.metric("📤 Salidas (Outbound)", f"-{out_pallets:,} pal", delta=f"{out_ordenes} Olas | {out_ton:.1f} t")
    k5.metric("⚖️ Balance Stock Neto", f"{stock_proyectado_pal:,} pal", delta=f"{balance_neto_pal:+d} pal neto sesión")
    k6.metric("🚛 Equipos Transporte", f"{tms_equipos} Unid.", delta=f"{tms_piso_prom:.1f}% Piso | {tms_peso_prom:.1f}% Peso" if tms_equipos > 0 else "Cubicar en Mód. 5")

    st.markdown("---")

    # --- PESTAÑAS ESPECIALIZADAS POR CADA TRANSACCIÓN DEL FLUJO ---
    tab_e2e, tab_cub_lay, tab_in_out, tab_tms = st.tabs([
        "🌐 1. Flujo End-to-End & Balance",
        "📦🏗️ 2. Cubicación & Slotting Bodega",
        "📥📤 3. Transacciones Inbound & Outbound",
        "🚛 4. Rendimiento de Flota & Estiba TMS"
    ])

    with tab_e2e:
        st.markdown("#### 🔄 Trazabilidad Volumétrica y Flujo Transaccional Integrado")
        ce1, ce2, ce3, ce4 = st.columns(4)
        ce1.metric("📦 Masa Total Inventario", f"{ton_inventario:,.1f} Ton", delta=f"Vol: {vol_tot_m3:,.1f} m³")
        ce2.metric("📐 Densidad Almacenaje", f"{densidad_pal_m2:.2f} pal/m²" if cap_bod > 0 else "N/D", delta=f"Área: {area_bodega_m2:,.0f} m²")
        ce3.metric("🔄 Índice Movilidad Sesión", f"{rotacion_sesion_pct:.1f}%", delta=f"{inb_pallets + out_pallets} pal movidos")
        ce4.metric("🚨 Salud Maestro SKUs", f"{tot_skus - num_alertas}/{tot_skus} OK", delta=f"{sobrepeso_cnt} con sobrepeso >1.2t", delta_color="inverse" if sobrepeso_cnt > 0 else "normal")

        g_e1, g_e2 = st.columns(2)
        with g_e1:
            st.markdown("##### 📊 Puente de Stock: Inventario Base + Inbound − Outbound → Despacho TMS")
            bods_act = set(st.session_state.get("bodegas_sel", []))
            tms_pal_filtrado = sum(
                1 for c in cams_tms for it in c["items"]
                if not bods_act or it.get("bodega") in bods_act or it.get("bodega") in ("Manual", "Simulador", "Outbound")
            )
            fig_wf = go.Figure(go.Waterfall(
                name="Flujo Pallets", orientation="v",
                measure=["absolute", "relative", "relative", "total", "absolute"],
                x=[f"Stock Base ({modo_an})", "Recepciones Inbound (+)", "Picking Outbound (-)", "Stock Disponible CD", "Estibado en Flota TMS"],
                y=[tot_pal_activo, inb_pallets, -out_pallets, 0, tms_pal_filtrado],
                text=[f"{tot_pal_activo:,}", f"+{inb_pallets:,}", f"-{out_pallets:,}", f"{tot_pal_activo + balance_neto_pal:,}", f"{tms_pal_filtrado:,} en ruta"],
                textposition="outside",
                connector={"line": {"color": "rgba(100,116,139,0.35)", "dash": "dot"}},
                increasing={"marker": {"color": "#10b981"}},
                decreasing={"marker": {"color": "#ef4444"}},
                totals={"marker": {"color": "#2563eb"}}
            ))
            fig_wf.update_layout(height=370, yaxis=dict(range=[0, max(tot_pal_activo + inb_pallets, tms_pal_filtrado, 10) * 1.18]), margin=dict(l=20, r=20, t=35, b=20))
            st.plotly_chart(fig_wf, use_container_width=True)

        with g_e2:
            st.markdown("##### 🎯 Radar de Eficiencia Operativa Multidimensional (%)")
            kpi_cub_score = min(100.0, efi_vol_prom if efi_vol_prom > 0 else 78.0)
            kpi_lay_score = min(100.0, pct_oc_bod) if cap_bod > 0 else 0.0
            kpi_calidad_sku = ((tot_skus - num_alertas) / max(1, tot_skus)) * 100.0
            kpi_tms_score = max(tms_piso_prom, tms_peso_prom) if tms_equipos > 0 else 0.0
            kpi_cog_score = pct_cog_ok if tms_equipos > 0 else 0.0

            categorias_r = ["Eficiencia Vol. Pallet", "Ocupación Racks 3D", "Calidad Maestro SKUs", "Aprovechamiento Flota", "Seguridad Ejes (CoG)"]
            valores_r = [kpi_cub_score, kpi_lay_score, kpi_calidad_sku, kpi_tms_score, kpi_cog_score]
            fig_rad = go.Figure(go.Scatterpolar(
                r=valores_r + [valores_r[0]],
                theta=categorias_r + [categorias_r[0]],
                fill='toself', fillcolor='rgba(37, 99, 235, 0.25)',
                line=dict(color='#2563eb', width=2.5), name="Desempeño Actual"
            ))
            fig_rad.update_layout(polar=dict(radialaxis=dict(visible=True, range=[0, 100])), height=370, margin=dict(l=40, r=40, t=30, b=20), showlegend=False)
            st.plotly_chart(fig_rad, use_container_width=True)

    with tab_cub_lay:
        st.markdown("#### 📦 Métricas Profundas de Cubicación y Geometría de Bodega")
        cl1, cl2, cl3, cl4, cl5 = st.columns(5)
        cl1.metric("📐 Eficiencia Vol. Pallet", f"{efi_vol_prom:.1f}%")
        cl2.metric("🧩 Pallets con Saldo", f"{tot_saldos_pal:,} pal ({pct_saldos:.1f}%)")
        cl3.metric("🟣 Pallets Mixtos (Layout)", f"{pallets_mixtos_cnt:,} slots")
        cl4.metric("🧱 Módulos Bloqueados Pilar", f"{racks_bloqueados} mód.")
        cl5.metric("⚠️ Déficit / Holgura Racks", f"{slots_vacios:,} libres" if deficit_slots == 0 else f"-{deficit_slots:,} faltantes")

        g1, g2 = st.columns(2)
        with g1:
            st.markdown("##### 🗺️ Mapa de Calor ABC-XYZ por Pallets Óptimos")
            piv_xyz = df_res.groupby('ABC_XYZ_Col', observed=False)['Pallets_Req_Optimo'].sum().reset_index()
            st.plotly_chart(px.bar(piv_xyz, x='ABC_XYZ_Col', y='Pallets_Req_Optimo', color='ABC_XYZ_Col', text='Pallets_Req_Optimo', color_discrete_sequence=px.colors.qualitative.Prism).update_layout(height=340, showlegend=False, xaxis_title="Matriz ABC-XYZ", yaxis_title="Pallets"), use_container_width=True)
        with g2:
            st.markdown("##### 📉 Top 15 SKUs: Pallets Excel vs. Óptimo")
            df_comp = df_res.sort_values(by='Pallets_Req_Excel', ascending=False).head(15)
            fig_comp = go.Figure()
            fig_comp.add_trace(go.Bar(x=df_comp[MAPA['sku']], y=df_comp['Pallets_Req_Excel'], name='Excel (Manual)', marker_color='#3b82f6'))
            fig_comp.add_trace(go.Bar(x=df_comp[MAPA['sku']], y=df_comp['Pallets_Req_Optimo'], name='Óptimo Algorítmico', marker_color='#10b981'))
            fig_comp.update_layout(barmode='group', height=340, margin=dict(l=20, r=20, t=25, b=20))
            st.plotly_chart(fig_comp, use_container_width=True)

        g3, g4 = st.columns(2)
        with g3:
            st.markdown("##### 🍩 Distribución de SKUs por Formato de Envase")
            formato_col = MAPA['formato'] if not MAPA.get('is_opt_report') else 'Formato'
            if formato_col and formato_col in df_res.columns:
                df_fmt = df_res[formato_col].value_counts().reset_index()
                df_fmt.columns = ['Formato', 'Cantidad']
                st.plotly_chart(px.pie(df_fmt, values='Cantidad', names='Formato', hole=0.42, color_discrete_sequence=px.colors.qualitative.Bold).update_layout(height=340), use_container_width=True)
        with g4:
            st.markdown("##### ⚖️ Matriz Peso por Pallet vs. % Ocupación Último Pallet")
            fig_scatter = px.scatter(df_res, x='Ocupacion_Ult_Pct', y='Peso_Pallet_Kg', size='Stock_Num', color='Estado_Simple', hover_name=MAPA['sku'], color_discrete_map={"✅ OK": "#10b981", "❌ SIN STOCK": "#64748b", "⚠️ REVISAR DATOS": "#f59e0b", "🔄 OPTIMIZABLE": "#3b82f6", "🚨 SOBREPESO (>1200kg)": "#ef4444"})
            fig_scatter.add_hline(y=MAX_PESO_PALLET, line_dash="dash", line_color="red", annotation_text="Límite 1,200 kg")
            fig_scatter.update_layout(height=340)
            st.plotly_chart(fig_scatter, use_container_width=True)

    with tab_in_out:
        st.markdown("#### 📥📤 Rendimiento Transaccional de Andenes (Inbound & Outbound)")
        io1, io2, io3, io4, io5, io6 = st.columns(6)
        io1.metric("📥 Total ASN Recibidos", f"{inb_eventos}")
        io2.metric("📦 Unids. Recibidas", f"{inb_unids:,} u")
        io3.metric("⚡ Tasa Cross-Docking", f"{pct_crossdock:.1f}%")
        io4.metric("📤 Olas de Picking", f"{out_ordenes}")
        io5.metric("👥 Clientes Atendidos", f"{clientes_unicos}")
        io6.metric("🚶 Pasillos Recorridos", f"{out_pasillos} pasillos")

        gi1, gi2 = st.columns(2)
        with gi1:
            st.markdown("##### 📥 Recepciones Inbound por Proveedor (Pallets)")
            if not df_inb.empty and "Proveedor" in df_inb.columns:
                ag_prov = df_inb.groupby("Proveedor", as_index=False)["Pallets_Generados"].sum().sort_values("Pallets_Generados", ascending=False)
                st.plotly_chart(px.bar(ag_prov, x="Proveedor", y="Pallets_Generados", text="Pallets_Generados", color="Proveedor", color_discrete_sequence=px.colors.qualitative.Safe).update_layout(height=320, showlegend=False), use_container_width=True)
            else:
                st.info("Registra recepciones en '📥 Entrada Mercadería' para ver estadísticas por proveedor y andén.")
        with gi2:
            st.markdown("##### 📤 Despachos Outbound por Cliente / Prioridad (Pallets)")
            if not df_out.empty and "Cliente" in df_out.columns:
                col_color_out = "Prioridad" if "Prioridad" in df_out.columns else "Cliente"
                ag_cli = df_out.groupby(["Cliente", col_color_out], as_index=False)["Pallets"].sum()
                st.plotly_chart(px.bar(ag_cli, x="Cliente", y="Pallets", color=col_color_out, text="Pallets", barmode="stack").update_layout(height=320), use_container_width=True)
            else:
                st.info("Genera olas de picking en '📤 Salida Mercadería' para analizar despachos por cliente y ruta.")

    with tab_tms:
        st.markdown("#### 🚛 Indicadores de Eficiencia de Transporte y Flota Mixta (TMS)")
        if not cams_tms:
            st.info("Ejecuta una simulación en '🚛 Cubicador Transporte' para visualizar el análisis detallado de camiones, contenedores, remonte y Centro de Gravedad.")
        else:
            st.success(f"🚛 **Combinación Exacta Activa:** {tms_frase}")
            tm1, tm2, tm3, tm4, tm5, tm6 = st.columns(6)
            tm1.metric("🚛 Unidades Flota", f"{tms_equipos}")
            tm2.metric("📦 Pallets Cargados", f"{tms_pallets:,} pal")
            tm3.metric("⏫ Pallets en Remonte (N2)", f"{tms_remontados:,} pal")
            tm4.metric("📐 Uso Piso Prom.", f"{tms_piso_prom:.1f}%")
            tm5.metric("⚖️ Uso Peso Prom.", f"{tms_peso_prom:.1f}%")
            tm6.metric("✅ Equipos CoG Seguro", f"{tms_cog_ok}/{tms_equipos} ({pct_cog_ok:.0f}%)")

            gt1, gt2 = st.columns(2)
            df_cams_plot = pd.DataFrame([{
                "Unidad": f"U#{c['id_camion']:02d} ({c['corto']})",
                "Tipo": c["corto"],
                "Pallets": len(c["items"]),
                "Uso_Piso_%": round(c["pct_piso"], 1),
                "Uso_Peso_%": round(c["pct_peso"], 1),
                "Uso_Vol_%": round(c["pct_vol"], 1),
                "Peso_Ton": round(c["peso_actual"]/1000.0, 2)
            } for c in cams_tms])
            with gt1:
                st.markdown("##### 📊 Saturación de Piso vs. Peso vs. Volumen por Vehículo (%)")
                fig_u = go.Figure()
                fig_u.add_trace(go.Bar(x=df_cams_plot["Unidad"], y=df_cams_plot["Uso_Piso_%"], name="% Piso", marker_color="#0891b2"))
                fig_u.add_trace(go.Bar(x=df_cams_plot["Unidad"], y=df_cams_plot["Uso_Peso_%"], name="% Peso Payload", marker_color="#f59e0b"))
                fig_u.add_trace(go.Bar(x=df_cams_plot["Unidad"], y=df_cams_plot["Uso_Vol_%"], name="% Volumen Cúbico", marker_color="#6366f1"))
                fig_u.update_layout(barmode="group", height=340, yaxis=dict(range=[0, 108]))
                st.plotly_chart(fig_u, use_container_width=True)
            with gt2:
                st.markdown("##### 🍩 Participación de Pallets por Tipo de Contenedor / Camión")
                ag_tipo = df_cams_plot.groupby("Tipo", as_index=False)["Pallets"].sum()
                st.plotly_chart(px.pie(ag_tipo, values="Pallets", names="Tipo", hole=0.42, color_discrete_sequence=px.colors.qualitative.Vivid).update_layout(height=340), use_container_width=True)

# ============================================================
# 7. SIDEBAR GLOBAL Y ENRUTAMIENTO (ANALYTICS AL FINAL)
# ============================================================
menu_opciones = [
    "🏠 Portada Principal",
    "📦 Cubicadora WMS",
    "🏗️ Layout de Bodega",
    "📥 Entrada Mercadería",
    "📤 Salida Mercadería",
    "🚛 Cubicador Transporte",
    "📊 Analytics & Reportería",
]

if st.session_state.menu_seleccion not in menu_opciones:
    st.session_state.menu_seleccion = menu_opciones[0]

st.session_state.menu_seleccion = st.sidebar.radio("Navegación", menu_opciones, index=menu_opciones.index(st.session_state.menu_seleccion))
st.sidebar.markdown("---")
st.session_state.tipo_stock = st.sidebar.radio("📊 Escenario de Stock a evaluar:", ["Stock Promedio", "Stock Máximo"], index=["Stock Promedio", "Stock Máximo"].index(st.session_state.get("tipo_stock", "Stock Promedio")))

if st.session_state.df_resultados is not None:
    mapa = st.session_state.mapa_columnas
    df_all = st.session_state.df_resultados
    col_bod = mapa.get('bodega') if mapa and mapa.get('bodega') else 'Bodega'
    if col_bod in df_all.columns:
        opciones_bodega = sorted([str(x) for x in df_all[col_bod].unique() if pd.notna(x) and str(x) not in ('nan', 'N/D')])
        if opciones_bodega:
            st.sidebar.markdown("---")
            valid_sel = [b for b in st.session_state.get('bodegas_sel', []) if b in opciones_bodega] or opciones_bodega
            st.session_state.bodegas_sel = st.sidebar.multiselect("🏭 Filtrar por Bodega:", options=opciones_bodega, default=valid_sel)

st.sidebar.markdown("---")
# Mini resumen vivo de transacciones en el Sidebar
st.sidebar.markdown("**⚡ Pulso Transaccional Vivo**")
st.sidebar.caption(
    f"📥 ASN Inbound: **{len(st.session_state.historial_inbound)}**  \n"
    f"📤 Olas Outbound: **{len(st.session_state.ordenes_picking)}**  \n"
    f"🚛 Flota TMS: **{len(st.session_state.res_transporte['camiones']) if st.session_state.res_transporte and st.session_state.res_transporte.get('camiones') else 0} unid.**"
)
st.sidebar.markdown("---")
st.sidebar.caption("WMS & TMS Analytics Hub v10.8 • HD Digital Twin Suite")

if st.session_state.menu_seleccion == "🏠 Portada Principal": mostrar_portada()
elif st.session_state.menu_seleccion == "📦 Cubicadora WMS": mostrar_cubicadora()
elif st.session_state.menu_seleccion == "🏗️ Layout de Bodega": mostrar_layout()
elif st.session_state.menu_seleccion == "📥 Entrada Mercadería": mostrar_inbound()
elif st.session_state.menu_seleccion == "📤 Salida Mercadería": mostrar_outbound()
elif st.session_state.menu_seleccion == "🚛 Cubicador Transporte": mostrar_transporte()
elif st.session_state.menu_seleccion == "📊 Analytics & Reportería": mostrar_analytics()
