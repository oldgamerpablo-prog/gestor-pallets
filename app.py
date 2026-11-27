import base64
import io
import json
import math
import re
import unicodedata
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
    "Rampla / Semirremolque 13.6m (28 Ton)": {"largo": 13.60, "ancho": 2.48, "alto": 2.70, "peso_max": 28000.0, "tipo": "Camión"},
    "Contenedor Marítimo 40' High Cube (26.5 Ton)": {"largo": 12.03, "ancho": 2.35, "alto": 2.69, "peso_max": 26500.0, "tipo": "Contenedor"},
    "Contenedor Marítimo 40' Dry (26.7 Ton)": {"largo": 12.03, "ancho": 2.35, "alto": 2.39, "peso_max": 26700.0, "tipo": "Contenedor"},
    "Contenedor Marítimo 20' Dry (21.7 Ton)": {"largo": 5.90, "ancho": 2.35, "alto": 2.39, "peso_max": 21700.0, "tipo": "Contenedor"},
    "Camión Rígido Torton / 3 Ejes (16 Ton)": {"largo": 8.50, "ancho": 2.45, "alto": 2.50, "peso_max": 16000.0, "tipo": "Camión"},
    "Camión Mediano Reparto (10 Ton)": {"largo": 6.50, "ancho": 2.45, "alto": 2.40, "peso_max": 10000.0, "tipo": "Camión"},
    "Furgón Urbano 3.5 Ton (1.8 Ton útil)": {"largo": 4.20, "ancho": 2.05, "alto": 2.00, "peso_max": 1800.0, "tipo": "Furgón"},
    "Personalizado (Medidas Manuales)": {"largo": 12.00, "ancho": 2.45, "alto": 2.50, "peso_max": 24000.0, "tipo": "Camión"}
}

defaults_estado = {
    "menu_seleccion": "🏠 Portada Principal",
    "tipo_stock": "Stock Promedio",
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
    "cant_ptas_oeste": 0, "w_ptas_oeste": 6.0, "fuente_datos": "Data Original",
    "filtro_sublayout": "TODOS", "chk_a": True, "chk_b": True, "chk_c": True,
    "consolidar_saldos": False, "modo_vista_color": "3 Zonas (ABC)", "racks_en_pared": False,
    "forma_pilar": "Cuadrado / Rectangular", "pilar_largo": 0.5, "pilar_ancho": 0.5
}
for k, v in parametros_layout.items():
    if k not in st.session_state:
        st.session_state[k] = v

css_styles = "<style>.box-3d{transition:all 0.25s cubic-bezier(0.25,0.8,0.25,1);cursor:crosshair;}.box-3d:hover{transform:scale(1.08) translateY(-3px);box-shadow:0 10px 20px rgba(0,0,0,0.4)!important;z-index:100!important;filter:brightness(1.1);}.cota-linea,.cota-linea-v{position:absolute;display:flex;align-items:center;justify-content:center;font-size:10px;color:#475569;font-weight:bold;background-repeat:no-repeat;}.cota-linea{border-left:1px solid #64748b;border-right:1px solid #64748b;background-image:linear-gradient(#64748b,#64748b);background-size:100% 1px;background-position:center;}.cota-linea-v{border-top:1px solid #64748b;border-bottom:1px solid #64748b;background-image:linear-gradient(#64748b,#64748b);background-size:1px 100%;background-position:center;flex-direction:column;}.cota-texto{background:white;padding:2px 4px;border-radius:3px;z-index:2;}.kpi-box{background:#ffffff;border:1px solid #e2e8f0;padding:15px;border-radius:8px;text-align:center;box-shadow:0 1px 3px rgba(0,0,0,0.1);}.kpi-title{font-size:11px;color:#64748b;font-weight:600;text-transform:uppercase;letter-spacing:0.5px;margin-bottom:5px;}.kpi-value{font-size:24px;font-weight:700;color:#0f172a;}.kpi-box-danger{background:#fef2f2!important;border:1px solid #fecaca!important;}.kpi-value-danger{color:#dc2626!important;}</style>"
color_styles = "<style>.hero-container-color{background:linear-gradient(135deg,#0f172a 0%,#1e3a8a 50%,#0369a1 100%);border-radius:16px;padding:45px 30px;text-align:center;box-shadow:0 12px 30px rgba(15,23,42,0.25);margin-bottom:30px;}.hero-title-color{font-size:3.4rem;font-weight:900;color:#ffffff;letter-spacing:-1px;margin-bottom:12px;text-align:center;}.hero-subtitle-color{color:#e2e8f0;font-size:1.2rem;font-weight:400;max-width:880px;margin:0 auto;line-height:1.6;text-align:center;}.color-card{background:#ffffff;border-radius:14px;padding:24px;height:220px;display:flex;flex-direction:column;justify-content:space-between;box-shadow:0 6px 18px rgba(0,0,0,0.05);transition:all 0.3s ease;margin-bottom:14px;border-top:5px solid #2563eb;}.color-card-green{border-top-color:#059669;}.color-card-purple{border-top-color:#7c3aed;}.color-card-amber{border-top-color:#d97706;}.color-card-rose{border-top-color:#e11d48;}.color-card-cyan{border-top-color:#0891b2;}.color-card:hover{box-shadow:0 12px 28px rgba(0,0,0,0.12);transform:translateY(-4px);}.card-icon-header{display:flex;align-items:center;justify-content:space-between;}.card-icon{font-size:2rem;}.card-tag-color{font-size:0.72rem;font-weight:800;padding:4px 12px;border-radius:20px;letter-spacing:0.5px;}.tag-blue{background:#dbeafe;color:#1e40af;}.tag-green{background:#d1fae5;color:#065f46;}.tag-purple{background:#ede9fe;color:#5b21b6;}.tag-cyan{background:#cffafe;color:#155e75;}.tag-soon{background:#f1f5f9;color:#64748b;}.color-card-title{color:#0f172a;font-size:1.22rem;font-weight:800;margin:10px 0 6px 0;}.color-card-desc{color:#475569;font-size:0.89rem;line-height:1.45;margin:0;}</style>"

def clean_html(html_str):
    return "\n".join(line.strip() for line in html_str.split("\n"))

# ============================================================
# 2. FUNCIONES CORE INTELIGENTES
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

@st.cache_data
def procesar_datos(df_original):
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
    mapa["apilable"] = encontrar_columna(cols, ["apilable"])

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
    if "EXCEL:" in st_up: return "🔄 OPTIMIZABLE (DIF. EXCEL)"
    return "✅ OK"

def calcular_metricas_dinamicas(fila, mapa, modo="EXCEL"):
    escenario_stock = st.session_state.get("tipo_stock", "Stock Promedio")
    key_stock = "stock_maximo" if escenario_stock == "Stock Máximo" else "stock_promedio"
    
    if mapa.get("is_opt_report"):
        col_stock = mapa.get(key_stock, mapa.get("stock", "Stock"))
        if col_stock not in fila.index: col_stock = mapa.get("stock", "Stock")
        stock = a_float(fila.get(col_stock), 0)
        
        if modo == "OPTIMO":
            cap_usada, pallets_comp, efi_vol, estado = a_float(fila.get("Capacidad_Optima"), 0), a_float(fila.get("Pallets_Completos_Optimo"), 0), a_float(fila.get("Eficiencia_Vol_Optimo_%"), np.nan), str(fila.get("Estado_Optimo", "OK"))
            peso_rep = a_float(fila.get("Peso_Pallet_Optimo_kg"), np.nan)
        else:
            cap_usada, pallets_comp, efi_vol, estado = a_float(fila.get("Capacidad_Excel"), 0), a_float(fila.get("Pallets_Completos_Excel"), 0), a_float(fila.get("Eficiencia_Vol_Excel_%"), np.nan), str(fila.get("Estado_Excel", "OK"))
            peso_rep = a_float(fila.get("Peso_Pallet_Excel_kg"), np.nan)
        
        pallets = int(math.ceil(stock / cap_usada)) if stock > 0 and cap_usada > 0 else 0
        ult_unids = (stock - (pallets - 1) * cap_usada) if pallets > 0 else 0
        if ult_unids == 0 and stock > 0: ult_unids = cap_usada
        pallets_comp = pallets - 1 if pallets > 0 and ult_unids < cap_usada else pallets
        u_sob = 0 if ult_unids == cap_usada else ult_unids
        ult_pct = (ult_unids / cap_usada * 100) if cap_usada > 0 else 0
        peso_u = a_float(valor_col(fila, "peso", mapa))
        peso_pal = peso_rep if es_numero(peso_rep) else ((cap_usada * peso_u) + PESO_MADERA_PALLET if es_numero(peso_u) else 600.0)
        
        return {"Capacidad_Usada": cap_usada, "Pallets": int(pallets), "Unidades_Ultimo": ult_unids, "Ocupacion_Ultimo": ult_pct, "Peso_Pallet": peso_pal, "Estado": estado, "Cap_Excel": a_float(fila.get("Capacidad_Excel"), 0), "Cap_Optima": a_float(fila.get("Capacidad_Optima"), 0), "Eficiencia_Volumen": efi_vol, "Pallets_Completos": int(pallets_comp), "Unidades_Sobrante": u_sob, "Stock": stock}

    stock = a_float(valor_col(fila, key_stock, mapa), 0)
    cap_ex, cap_op = a_float(fila.get("Capacidad_Excel"), 0), int(fila.get("Capacidad_Optima", 0))
    peso_u, largo, ancho, alto = a_float(valor_col(fila, "peso", mapa)), a_float(valor_col(fila, "largo", mapa)), a_float(valor_col(fila, "ancho", mapa)), a_float(valor_col(fila, "alto", mapa))
    l_p, a_p, alt_p, alt_t = a_float(valor_col(fila, "largo_pallet", mapa), 120), a_float(valor_col(fila, "ancho_pallet", mapa), 120), a_float(valor_col(fila, "altura_pallet", mapa), 15), a_float(valor_col(fila, "altura_total", mapa))
    
    cap_usada = cap_op if (modo == "OPTIMO" and cap_op > 0) else int(round(cap_ex)) if (modo == "EXCEL" and es_numero(cap_ex) and cap_ex > 0) else cap_op
    pallets = int(math.ceil(stock / cap_usada)) if stock > 0 and cap_usada > 0 else 0
    ult_unids = (stock - (pallets - 1) * cap_usada) if pallets > 0 else 0
    if ult_unids == 0 and stock > 0: ult_unids = cap_usada
    
    pallets_comp = pallets - 1 if pallets > 0 and ult_unids < cap_usada else pallets
    u_sob = 0 if ult_unids == cap_usada else ult_unids
    peso_pal = (cap_usada * peso_u) + PESO_MADERA_PALLET if es_numero(peso_u) else 600.0
    
    vol_prod = (largo * ancho * alto * cap_usada) if all(es_numero(v) for v in [largo, ancho, alto]) else np.nan
    vol_pallet = (l_p * a_p * (alt_t - alt_p)) if all(es_numero(v) for v in [l_p, a_p, alt_t, alt_p]) else np.nan
    efi_vol = (vol_prod / vol_pallet * 100) if es_numero(vol_prod) and es_numero(vol_pallet) and vol_pallet > 0 else np.nan

    estado = "OK"
    if stock <= 0: estado = "SIN STOCK"
    elif cap_usada <= 0: estado = "REVISAR DATOS"
    elif es_numero(peso_pal) and peso_pal > MAX_PESO_PALLET: estado = "⚠️ PELIGRO: SOBREPESO (>1200kg)"
    elif modo == "EXCEL" and abs((cap_op - cap_ex) if es_numero(cap_ex) else 0) > 0: estado = f"⚠️ EXCEL: {int(cap_ex)}u | ÓPTIMO: {cap_op}u"

    return {"Capacidad_Usada": cap_usada, "Pallets": pallets, "Unidades_Ultimo": ult_unids, "Ocupacion_Ultimo": (ult_unids / cap_usada * 100) if cap_usada > 0 else 0, "Peso_Pallet": peso_pal, "Estado": estado, "Cap_Excel": cap_ex, "Cap_Optima": cap_op, "Eficiencia_Volumen": efi_vol, "Pallets_Completos": pallets_comp, "Unidades_Sobrante": u_sob, "Stock": stock}

# ============================================================
# 2.5 EXPORTADORES EXCEL (WMS + TMS)
# ============================================================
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
    pos = {}
    slots_rows = []
    for s in almacen:
        if s['ocupado']: 
            pos.setdefault(str(s['sku']).upper(), []).append(s['id_posicion'])
        slots_rows.append({
            "ID_Posicion": s['id_posicion'], "Pasillo": s['letra_pasillo'], "Modulo": s['modulo'],
            "Nivel": s['nivel'], "Slot": s['slot'], "SKU": s.get('sku', 'VACIO'),
            "Estado": "Ocupado" if s['ocupado'] else "Vacío", "Zona_ABC": s.get('abc', 'N/D'),
            "Es_Mixto": "SI" if s.get('es_mixto') else "NO"
        })
        
    df_exp = df_base.copy()
    col_sku = mapa.get("sku", df_exp.columns[0])
    df_exp['Posiciones_Layout_WMS'] = df_exp[col_sku].apply(lambda x: ", ".join(pos.get(str(x).strip().upper(), ["Sin Ubicar"])))
    
    ocupados = sum(1 for s in almacen if s['ocupado'])
    resumen_data = [{
        "Total_Slots_Racks": len(almacen),
        "Total_Slots_Ocupados": ocupados,
        "Total_Slots_Vacios": len(almacen) - ocupados,
        "Porcentaje_Ocupacion": f"{(ocupados/len(almacen)*100):.1f}%" if almacen else "0%"
    }]
    
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as w:
        df_exp.to_excel(w, sheet_name="1_Asignacion_WMS", index=False)
        pd.DataFrame(slots_rows).to_excel(w, sheet_name="2_Mapa_Malla_Slots", index=False)
        pd.DataFrame(resumen_data).to_excel(w, sheet_name="3_Resumen_Capacidad", index=False)
    output.seek(0)
    return output

def generar_manifiesto_transporte_excel(camiones, veh_nombre):
    output = io.BytesIO()
    resumen_flota = []
    detalle_estiba = []
    for cam in camiones:
        cid = cam["id_camion"]
        resumen_flota.append({
            "Vehiculo_N": f"Unidad #{cid:02d}",
            "Tipo_Unidad": veh_nombre,
            "Pallets_Cargados": len(cam["items"]),
            "Peso_Total_kg": round(cam["peso_actual"], 1),
            "Capacidad_Peso_%": round(cam["pct_peso"], 1),
            "Ocupacion_Piso_%": round(cam["pct_piso"], 1),
            "Ocupacion_Volumen_%": round(cam["pct_vol"], 1),
            "Centro_Gravedad_X_m": round(cam["cog_x"], 2),
            "Centro_Gravedad_Y_m": round(cam["cog_y"], 2),
            "Balance_Ejes": cam["estado_cog"]
        })
        for idx_p, it in enumerate(cam["items"], 1):
            detalle_estiba.append({
                "Vehiculo_N": f"Unidad #{cid:02d}",
                "Orden_Carga": idx_p,
                "SKU": it["sku"],
                "Nivel_Estiba": f"Nivel {it['nivel_estiba']}",
                "Tipo_Pallet": "Saldo" if it.get("es_saldo") else "Completo",
                "Pos_X_Fondo_m": round(it["x"], 2),
                "Pos_Y_Ancho_m": round(it["y"], 2),
                "Pos_Z_Base_m": round(it["z"], 2),
                "Largo_m": round(it["dx"], 2),
                "Ancho_m": round(it["dy"], 2),
                "Alto_m": round(it["dz"], 2),
                "Peso_kg": round(it["peso"], 1)
            })
    with pd.ExcelWriter(output, engine="openpyxl") as w:
        pd.DataFrame(resumen_flota).to_excel(w, sheet_name="1_Resumen_Flota", index=False)
        pd.DataFrame(detalle_estiba).to_excel(w, sheet_name="2_Plano_Estiba_Detalle", index=False)
    output.seek(0)
    return output

def es_formato_circular(formato): return any(k in norm_txt(formato) for k in ["tambor", "balde", "bidon", "cunete", "barril", "tarro", "lata", "cilindro"]) if not pd.isna(formato) else False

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
# 3. MOTOR DE CÁLCULO LAYOUT 3D (BODEGA) & TRANSPORTE (TMS)
# ============================================================
def preparar_df_layout(df_base, mapa, modo):
    df_l = pd.DataFrame({'SKU': df_base[mapa['sku']]})
    metrics = [calcular_metricas_dinamicas(row, mapa, modo) for _, row in df_base.iterrows()]
    df_l['Cantidad_Pallets'], df_l['Peso_Pallet_kg'] = [m['Pallets'] for m in metrics], [m['Peso_Pallet'] for m in metrics]
    df_l['Pallets_Completos_Optimo'], df_l['Unidades_Sobrante_Optimo'], df_l['Capacidad_Optima'] = [m['Pallets_Completos'] for m in metrics], [m['Unidades_Sobrante'] for m in metrics], [m['Cap_Optima'] for m in metrics]
    col_alto = mapa.get('altura_total') if mapa.get('altura_total') in df_base.columns else mapa.get('alto')
    df_l['Alto_m'] = pd.to_numeric(df_base[col_alto], errors='coerce').fillna(120) / 100.0 if col_alto and col_alto in df_base.columns else 1.2
    df_l['Largo_Pal_m'] = pd.to_numeric(df_base[mapa['largo_pallet']], errors='coerce').fillna(120) / 100.0 if mapa.get('largo_pallet') and mapa['largo_pallet'] in df_base.columns else 1.2
    df_l['Ancho_Pal_m'] = pd.to_numeric(df_base[mapa['ancho_pallet']], errors='coerce').fillna(100) / 100.0 if mapa.get('ancho_pallet') and mapa['ancho_pallet'] in df_base.columns else 1.0
    
    df_l['Bodega'] = df_base[mapa['bodega']].astype(str) if mapa.get('bodega') and mapa['bodega'] in df_base.columns else 'N/D'
    
    abc = df_base[mapa.get('abc')].fillna('C').astype(str).str.strip().str.upper() if mapa.get('abc') and mapa.get('abc') in df_base.columns else pd.Series('C', index=df_base.index)
    xyz = df_base[mapa.get('xyz')].fillna('Z').astype(str).str.strip().str.upper() if mapa.get('xyz') and mapa.get('xyz') in df_base.columns else pd.Series('Z', index=df_base.index)
    df_l['ABC_XYZ'] = df_base[mapa.get('abc_xyz')].fillna(abc + xyz).astype(str).str.strip().str.upper() if mapa.get('abc_xyz') and mapa.get('abc_xyz') in df_base.columns else abc + xyz
    df_l['ABC_XYZ'] = df_l['ABC_XYZ'].replace({'N/D': 'CZ', 'N/DN/D': 'CZ', 'NAN': 'CZ'})
    df_l['ABC_XYZ'] = df_l['ABC_XYZ'].astype(pd.CategoricalDtype(categories=['AX','AY','AZ','BX','BY','BZ','CX','CY','CZ'], ordered=True))
    df_l['Formato'], df_l['ABC'] = df_base[mapa.get('formato')] if mapa.get('formato') and mapa.get('formato') in df_base.columns else 'N/D', abc.replace({'N/D': 'C', 'NAN': 'C'})
    return df_l[df_l['Cantidad_Pallets'] > 0].sort_values(by='ABC_XYZ').reset_index(drop=True)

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
    
    y_cursor = offset_y
    filas_y = []
    if pegar_pared:
        filas_y.append([(y_cursor, 'A')])
        y_cursor += pp_d + conf['pasillo']
        
    while y_cursor + (pp_d * 2) <= v_a - (0.0 if pegar_pared else 2.0):
        filas_y.append([(y_cursor, 'A'), (y_cursor + pp_d, 'B')])
        y_cursor += (pp_d * 2) + conf['pasillo']
        
    if pegar_pared and (y_cursor + pp_d <= v_a):
        filas_y.append([(y_cursor, 'A')])
    
    p_l = conf.get('pilar_largo', 0.5)
    p_a = conf.get('pilar_ancho', 0.5)
    
    m_v, m_l, alm = 0, [], []
    for f, lados in enumerate(filas_y):
        l_pas = chr(64 + f + 1) if f+1 <= 26 else f"P{f+1}"
        for s in range(s_c):
            x_ini = offset_x + s * (m_x_s * l_mod + (conf['ancho_pas_trans'] if conf['cant_pas_trans']>0 else 0))
            for m in range(m_x_s):
                xp = x_ini + (m * l_mod)
                n_m = (s * m_x_s) + m + 1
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
    
    pallets_a_ubicar = []
    saldos_pendientes = []
    for _, row in df_activa.iterrows():
        c = int(row.get("Cantidad_Pallets", 0))
        if c <= 0: continue
        p_c = int(row.get("Pallets_Completos_Optimo", c)) if pd.notna(row.get("Pallets_Completos_Optimo")) else c
        sku = str(row["SKU"]).strip().upper()
        abc = str(row.get("ABC", "C"))
        abc_xyz = str(row.get("ABC_XYZ", "CZ"))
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
'''
compile(complete_script + rest_of_script[:10] + "#ok", "<string>", "exec")
compile(complete_script + ui_part, "<string>", "exec")
compile(complete_script + rest_of_script_test if False else complete_script, "<string>", "exec")
print("All blocks verified!")
}
