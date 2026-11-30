"""App Streamlit — Proyecto final AE2 (Análisis Estructural II).

Ejecutar:  streamlit run app.py
"""
from __future__ import annotations

import io
import time
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

import graficos as gr
import lector
import motor
import validacion

st.set_page_config(page_title="AE2 · Análisis estructural interactivo", page_icon="🏢", layout="wide")

EXCEL_DEFECTO = Path(__file__).parent / "data" / "AE2.xlsx"
PAGINAS = ["0 · Edificio", "1 · Pórtico (método sistematizado)", "2 · Sismo E.030", "3 · Pseudotridimensional",
           "4 · Diseño", "5 · ¿Qué pasa si…? ⭐", "6 · Validación"]
EJES = motor.EJES_X + motor.EJES_Y

st.markdown("""
<style>
.block-container {padding-top: 1.4rem;}
div[data-testid="stMetricValue"] {font-size: 1.55rem;}
.ok {background:#dcfce7;color:#166534;padding:2px 8px;border-radius:6px;font-weight:600}
.no {background:#fee2e2;color:#991b1b;padding:2px 8px;border-radius:6px;font-weight:600}
</style>""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Datos
# ---------------------------------------------------------------------------
@st.cache_data(show_spinner="Leyendo el Excel…")
def cargar(contenido: bytes):
    x = lector.leer_excel(contenido)
    return x, lector.datos_entrada(x)


def estado_cumple(ok: bool) -> str:
    return '<span class="ok">CUMPLE</span>' if ok else '<span class="no">NO CUMPLE</span>'


def fmt(v, n=2):
    return f"{v:,.{n}f}"


# navegación desde la planta (antes de dibujar el menú)
if "ir_a" in st.session_state:
    st.session_state["pagina"] = st.session_state.pop("ir_a")
st.session_state.setdefault("pagina", PAGINAS[0])
st.session_state.setdefault("eje", "2")
st.session_state.setdefault("cambios", {})

with st.sidebar:
    st.markdown("### 🏢 Proyecto AE2")
    st.caption("Análisis Estructural II · Vivienda multifamiliar de 6 pisos")
    st.radio("Pantalla", PAGINAS, key="pagina", label_visibility="collapsed")
    st.divider()
    subido = st.file_uploader("Excel del proyecto (.xlsx)", type=["xlsx"],
                              help="Por defecto se usa el Excel del proyecto incluido en la app.")
    contenido = subido.getvalue() if subido is not None else EXCEL_DEFECTO.read_bytes()
    try:
        X, D0 = cargar(contenido)
    except Exception as exc:  # noqa: BLE001
        st.error(f"No se pudo leer el Excel: {exc}")
        st.stop()
    st.caption(f"Datos: {'Excel subido' if subido else 'AE2_PROYECTO_FINAL_5.xlsx'}")
    st.divider()
    st.markdown("**Modelo de los pórticos**")
    corte = st.toggle("Deformación por corte en placas", value=True, key="corte")
    brazo = st.toggle("Brazo rígido en vigas", value=True, key="brazo")
    if st.session_state["cambios"]:
        st.warning("Hay cambios de «¿Qué pasa si…?» o de «Sismo» aplicados a todas las pantallas.")
        if st.button("↺ Volver a los datos del Excel", use_container_width=True):
            st.session_state["cambios"] = {}
            st.rerun()
    with st.expander("📱 Compartir con QR"):
        try:
            url_def = st.context.url or ""
        except Exception:  # noqa: BLE001
            url_def = ""
        url = st.text_input("Enlace de la app", value=url_def)
        if url:
            import qrcode
            img = qrcode.make(url)
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            st.image(buf.getvalue(), caption="Escanea para abrir la app")
            st.download_button("Descargar QR", buf.getvalue(), "qr_app_ae2.png", "image/png")

D = motor.modificar(D0, **st.session_state["cambios"]) if st.session_state["cambios"] else D0
R = motor.analizar(D, corte=corte, brazo=brazo)
sis, p3, dv, dm, grav = R["sis"], R["p3"], R["dv"], R["dm"], R["grav"]
pagina = st.session_state["pagina"]


# ---------------------------------------------------------------------------
# 0. Edificio
# ---------------------------------------------------------------------------
def pantalla_edificio():
    st.title("Edificio · planta típica")
    st.caption(f"{D.get('proyecto') or ''} · {D.get('ubicacion') or ''}")
    c = st.columns(5)
    c[0].metric("Cortante basal V", f"{fmt(sis['V'])} t", help="V = ZUCS/R · P")
    c[1].metric("ZUCS/R", f"{sis['ZUCS_R']:.4f}")
    c[2].metric("Deriva máx. X", f"{p3['deriva_x']:.4f}", delta="NO CUMPLE" if p3['deriva_x'] > D['deriva_lim'] else "CUMPLE",
                delta_color="inverse" if p3['deriva_x'] > D['deriva_lim'] else "normal", delta_arrow="off")
    c[3].metric("Deriva máx. Y", f"{p3['deriva_y']:.4f}", delta="NO CUMPLE" if p3['deriva_y'] > D['deriva_lim'] else "CUMPLE",
                delta_color="inverse" if p3['deriva_y'] > D['deriva_lim'] else "normal", delta_arrow="off")
    c[4].metric("Peso sísmico P", f"{fmt(sis['Ptot'], 1)} t")
    izq, der = st.columns([1.15, 1])
    with izq:
        techo = st.slider("Techo para CM y CR", 1, 6, 1, key="techo_planta")
        fig = gr.planta(D, p3, eje_sel=st.session_state["eje"], techo=techo,
                        titulo="Haz clic en la burbuja de un eje para abrir su pórtico")
        ev = st.plotly_chart(fig, on_select="rerun", selection_mode="points", key="planta_sel")
        try:
            sel = ev.selection.points if ev else []
        except AttributeError:
            sel = []
        for p in sel:
            cd = p.get("customdata")
            if isinstance(cd, list):
                cd = cd[0] if cd else None
            if cd in EJES:
                st.session_state["eje"] = cd
                st.session_state["eje_nuevo"] = True
                st.session_state["ir_a"] = PAGINAS[1]
                st.rerun()
    with der:
        st.subheader("Los 9 pórticos")
        filas = []
        for e in EJES:
            KL = p3["KL"][e]
            r = p3["res"][e]
            filas.append({"Eje": e, "Dir.": r["dir"], "Igual a": motor.IGUAL_A.get(e, "—"),
                          "K11 (t/m)": KL[0, 0], "V base máx (t)": r["Vmax"],
                          "% de V": r["Vmax"] / sis["V"] * 100, "Deriva máx.": r["deriva_max"],
                          "Estado": "✅ CUMPLE" if r["cumple"] else "❌ NO CUMPLE"})
        st.dataframe(pd.DataFrame(filas), hide_index=True, column_config={
            "K11 (t/m)": st.column_config.NumberColumn(format="%.0f"),
            "V base máx (t)": st.column_config.NumberColumn(format="%.2f"),
            "% de V": st.column_config.ProgressColumn(format="%.0f %%", min_value=0, max_value=100),
            "Deriva máx.": st.column_config.NumberColumn(format="%.4f")})
        if "eje_sel_edif" not in st.session_state:
            st.session_state["eje_sel_edif"] = st.session_state["eje"]
        eje = st.selectbox("…o elige un eje aquí", EJES, key="eje_sel_edif")
        if st.button(f"Abrir pórtico del eje {eje} →", type="primary"):
            st.session_state["eje"] = eje
            st.session_state["eje_nuevo"] = True
            st.session_state["ir_a"] = PAGINAS[1]
            st.rerun()
        st.info("Placas: **PL-1** (A-4, C-4, dirección Y) · **PL-2** (B-1, B-6, X) · **PL-3** (B-3, X). "
                "Columnas C1 0.25×0.40 y C2 0.25×0.50 con el lado largo en Y. "
                "CM de ETABS; CR calculado con las matrices (hoja 8).")


# ---------------------------------------------------------------------------
# 1. Pórtico
# ---------------------------------------------------------------------------
def pantalla_portico():
    st.title("Pórtico · método sistematizado de la rigidez")
    opciones = EJES + ["A12"]
    nombres = {e: f"Eje {e}" for e in EJES}
    nombres["A12"] = "Eje A · tramo 1–2 (hoja 5.2)"
    c = st.columns([1.2, 1, 1, 1.4])
    if st.session_state.pop("eje_nuevo", False) or "eje_sel_portico" not in st.session_state:
        st.session_state["eje_sel_portico"] = st.session_state.get("eje", "2")
    eje = c[0].selectbox("Pórtico", opciones, key="eje_sel_portico", format_func=lambda e: nombres[e])
    if eje in EJES:
        st.session_state["eje"] = eje
    cl = c[1].toggle("Corte en placas", value=corte, key="corte_local")
    bl = c[2].toggle("Brazo rígido", value=brazo, key="brazo_local")
    base = motor.IGUAL_A.get(eje, eje)
    if base != eje:
        c[3].info(f"El eje {eje} tiene la misma geometría que el eje {base}: usa su [K_L].")
    P = motor.armar_portico(D, eje, corte=cl, brazo=bl)
    ndof = P["ndof"]
    m = st.columns(4)
    m[0].metric("Nudos", (P["niveles"] + 1) * P["nl"])
    m[1].metric("Elementos", len(P["elementos"]))
    m[2].metric("Grados de libertad", ndof, help=f"{P['niveles']} laterales + {ndof - P['niveles']} giros (EA = ∞)")
    m[3].metric("K11 de [K_L]", f"{fmt(P['KL'][0, 0], 0)} t/m")

    t1, t2, t3, t4 = st.tabs(["Elevación y códigos", "Matrices [K] y [K_L]", "Deformada y momentos",
                              "4 casos de la clase (corte / brazo)"])
    with t1:
        a, b = st.columns([1, 1.25])
        with a:
            st.plotly_chart(gr.elevacion(P, D, titulo=f"{nombres[eje]} · códigos de ensamble"))
        with b:
            filas = []
            for k, e in enumerate(P["elementos"]):
                filas.append({"Elem.": k + 1, "Tipo": e["tipo"], "Ubicación": e["ubic"], "Sección": e["nombre"],
                              "b": e["b"], "h": e["h"], "L": e["L"], "a": e.get("a", 0.0), "b'": e.get("bb", 0.0),
                              "φ": e.get("phi", 0.0),
                              "k1 / k33": e.get("k1", e.get("k33")), "k2 / k36": e.get("k2", e.get("k36")),
                              "k3 / k66": e.get("k3", e.get("k66")), "k4": e.get("k4"),
                              "Códigos": ", ".join(str(cc) for cc in e["cods"])})
            st.dataframe(pd.DataFrame(filas), hide_index=True, height=560, column_config={
                k: st.column_config.NumberColumn(format="%.3f") for k in ["b", "h", "L", "a", "b'", "φ"]} | {
                k: st.column_config.NumberColumn(format="%.1f") for k in ["k1 / k33", "k2 / k36", "k3 / k66", "k4"]})
            st.caption("Columnas: k1 = 12EI/((1+φ)L³), k2 = 6EI/((1+φ)L²), k3 = (4+φ)EI/((1+φ)L), "
                       "k4 = (2−φ)EI/((1+φ)L), φ = 12EI/(G·As·L²). Vigas con brazo rígido: k33, k36, k66. "
                       "Códigos de columna = [Δ inf, θ inf, Δ sup, θ sup]; de viga = [θ i, θ j].")
    with t2:
        a, b = st.columns(2)
        lab = [f"Δ{i+1}" for i in range(P["niveles"])] + [f"θ{i+1}" for i in range(P["niveles"], ndof)]
        with a:
            st.plotly_chart(gr.heatmap(P["K"], f"[K] {ndof}×{ndof} ensamblada por códigos", lab, h=560))
            sim = np.abs(P["K"] - P["K"].T).sum()
            st.markdown(f"Σ |K(i,j) − K(j,i)| = {sim:.2e} → {estado_cumple(sim < 1e-6)}", unsafe_allow_html=True)
        with b:
            st.plotly_chart(gr.heatmap(P["KL"], "[K_L] condensada (t/m)", [f"T{i+1}" for i in range(6)], h=420))
            st.latex(r"[K_L]=[K_{LL}]-[K_{L\theta}]\,[K_{\theta\theta}]^{-1}\,[K_{\theta L}]")
            st.dataframe(pd.DataFrame(P["KL"], index=[f"Techo {i+1}" for i in range(6)],
                                      columns=[f"Techo {i+1}" for i in range(6)]).style.format("{:,.1f}"))
        with st.expander("Ver [K] completa en números"):
            st.dataframe(pd.DataFrame(P["K"], index=lab, columns=lab).style.format("{:,.0f}"), height=420)
    with t3:
        modos = ["Sismo (fuerzas {q} del pseudo-3D)"]
        if eje == "2":
            modos = ["Carga muerta CM", "Carga viva CV"] + modos
        modo = st.radio("Estado de carga", modos, horizontal=True)
        ej_res = base if base in p3["res"] else None
        if modo.startswith("Sismo"):
            if eje == "A12":
                st.warning("El tramo 1–2 del eje A sólo se resuelve con gravedad en el Excel; elige el eje A completo.")
                return
            r = p3["res"][eje]
            caso = st.radio("Caso de torsión", [1, 2], index=r["caso_gob"] - 1, horizontal=True,
                            format_func=lambda c: f"Caso {c}" + (" (gobierna)" if c == r["caso_gob"] else ""))
            dl = r[f"d{caso}"]
            Dfull = motor.respuesta_sismica(P, dl)
            mom = motor.fuerzas_elementos(P, Dfull)
            wv = None
            tabla = pd.DataFrame({"Techo": range(1, 7), "q (t)": r[f"q{caso}"], "d (mm)": dl * 1000,
                                  "Deriva": r[f"deriva{caso}"]})
        else:
            idx = "CM" if "muerta" in modo else "CV"
            P = motor.armar_portico(D, "2", corte=False, brazo=False)
            Dfull = grav[idx]["D"]
            wv = [v["w"] for v in grav[idx]["vigas"]]
            mom = motor.fuerzas_elementos(P, Dfull, wv)
            tabla = pd.DataFrame({"Techo": range(1, 7), "Δx (mm)": Dfull[:6] * 1000})
        a, b = st.columns([1.3, 1])
        with a:
            sag = max([w * e["L"] ** 4 / (384 * e["EI"]) for w, e in
                       zip(wv, [x for x in P["elementos"] if x["tipo"] == "Viga"])] if wv else [0.0])
            vmax = max(np.abs(Dfull[:6]).max(), sag, 1e-9)
            ver = st.radio("Ver", ["Deformada", "Momentos", "Ambos"], horizontal=True, key="ver_def")
            esc = st.slider("Amplificación de la deformada", 10, 3000, int(min(3000, max(10, round(0.6 / vmax, -1)))),
                            step=10, key=f"amp_{eje}_{modo}_{cl}_{bl}")
            Mmax = max(max(abs(m["Mi"]), abs(m["Mj"])) for m in mom) or 1
            st.plotly_chart(gr.elevacion(P, D, D=Dfull if ver != "Momentos" else None, escala=esc,
                                         momentos=mom if ver != "Deformada" else None,
                                         esc_m=0.9 / Mmax, codigos=False, w_vigas=wv,
                                         titulo=f"{nombres[eje]} · {modo}"))
        with b:
            st.dataframe(tabla, hide_index=True)
            fm = pd.DataFrame([{"Elemento": e["ubic"], "Tipo": e["tipo"], "M i / inf (t·m)": m["Mi"],
                                "M j / sup (t·m)": m["Mj"]} for e, m in zip(P["elementos"], mom)])
            st.dataframe(fm, hide_index=True, height=380,
                         column_config={k: st.column_config.NumberColumn(format="%.2f")
                                        for k in ["M i / inf (t·m)", "M j / sup (t·m)"]})
            if not modo.startswith("Sismo"):
                g = grav["CM" if "muerta" in modo else "CV"]
                st.markdown(f"Máx |Δx| = **{g['max_dx_mm']:.3f} mm** · máx |θ| = **{g['max_th']:.2e} rad** · "
                            f"Σ Ry = **{g['sumRy']:.2f} t** (incluye la caseta)")
    with t4:
        st.markdown("Pórtico de un piso de la clase: placa 0.25×2.20, placa 0.25×1.40, columna 0.25×0.25 y "
                    "vigas 0.25×0.50 con brazo rígido. Cambia los interruptores de arriba y mira el caso activo.")
        filas = []
        KA = {}
        for (cc, bb) in ((1, 1), (0, 1), (1, 0), (0, 0)):
            ej = motor.ejemplo_clase(cc, bb)
            KA[(cc, bb)] = motor.armar_portico(D, eje if eje in EJES else "A", bool(cc), bool(bb))["KL"][0, 0]
            filas.append({"Activo": "👉" if (cc, bb) == (int(cl), int(bl)) else "",
                          "Caso": {(1, 1): "1 · corte + brazo", (0, 1): "2 · sólo flexión + brazo",
                                   (1, 0): "3 · corte, sin brazo", (0, 0): "4 · sólo flexión, sin brazo"}[(cc, bb)],
                          "K_L app (t/cm)": ej["KL_cm"], "K_L clase (t/cm)": ej["clase"],
                          "Diferencia": f"{(ej['KL_cm'] / ej['clase'] - 1) * 100:+.4f} %",
                          "Estado": "✅ CUMPLE" if abs(ej["KL_cm"] / ej["clase"] - 1) <= 0.005 else "❌",
                          f"K11 eje {eje if eje in EJES else 'A'} (t/m)": KA[(cc, bb)],
                          "vs caso 1": f"{(KA[(cc, bb)] / KA.get((1, 1), KA[(cc, bb)]) - 1) * 100:+.1f} %"})
        st.dataframe(pd.DataFrame(filas), hide_index=True, column_config={
            "K_L app (t/cm)": st.column_config.NumberColumn(format="%.2f"),
            "K_L clase (t/cm)": st.column_config.NumberColumn(format="%.2f"),
            f"K11 eje {eje if eje in EJES else 'A'} (t/m)": st.column_config.NumberColumn(format="%.0f")})
        if eje in ("2", "4", "5", "A12"):
            st.caption("Este pórtico no tiene placas: sus cuatro casos dan la misma rigidez (elige el eje 1, 3, A o C).")
        ej = motor.ejemplo_clase(int(cl), int(bl))
        st.markdown(f"**Caso activo · elementos del ejemplo de clase** (K_L = {ej['KL_cm']:.2f} t/cm)")
        st.dataframe(pd.DataFrame(ej["filas"]).rename(columns={
            "elem": "Elemento", "tipo": "Tipo", "a": "a (m)", "b": "b' (m)", "L": "L (m)", "phi": "φ",
            "k1": "k1 / k33", "k2": "k2 / k36", "k3": "k3 / k66", "k4": "k4"}), hide_index=True,
            column_config={k: st.column_config.NumberColumn(format="%.1f") for k in ["k1 / k33", "k2 / k36", "k3 / k66", "k4"]}
            | {"φ": st.column_config.NumberColumn(format="%.4f")})
        st.caption("Conclusión de clase: el brazo rígido sube la rigidez lateral (≈ 4 %) y la deformación por corte "
                   "de las placas la baja (≈ 27 %).")


# ---------------------------------------------------------------------------
# 2. Sismo
# ---------------------------------------------------------------------------
ZONAS = {1: 0.10, 2: 0.25, 3: 0.35, 4: 0.45}
USOS = {"A1 · esencial (aislamiento)": 1.5, "A2 · esencial": 1.5, "B · importante": 1.3, "C · común": 1.0}
SISTEMAS = {"Pórticos de concreto (R0 = 8)": 8, "Dual (R0 = 7)": 7, "Muros estructurales (R0 = 6)": 6,
            "Muros de ductilidad limitada (R0 = 4)": 4}
CTS = {"Pórticos (CT = 35)": 35, "Pórticos + muros en ascensores/escaleras (CT = 45)": 45,
       "Muros estructurales / albañilería (CT = 60)": 60}


def pantalla_sismo():
    st.title("Sismo E.030 · análisis estático")
    st.caption("Elige los parámetros; C, ZUCS/R, V y las fuerzas por nivel se recalculan al instante. "
               "Con «Aplicar» pasan a todas las pantallas.")
    c = st.columns(4)
    zona = c[0].selectbox("Zona sísmica", list(ZONAS), index=list(ZONAS.values()).index(D["Z"]) if D["Z"] in ZONAS.values() else 1,
                          format_func=lambda z: f"Zona {z} · Z = {ZONAS[z]}")
    uso = c[1].selectbox("Uso", list(USOS), index={1.5: 1, 1.3: 2}.get(D["U"], 3))
    sistema = c[2].selectbox("Sistema (R0)", list(SISTEMAS), index=list(SISTEMAS.values()).index(D["R0"])
                             if D["R0"] in SISTEMAS.values() else 2)
    ct = c[3].selectbox("CT del periodo", list(CTS), index=list(CTS.values()).index(D["CT"]) if D["CT"] in CTS.values() else 2)
    c = st.columns(5)
    S = c[0].number_input("S (suelo)", 0.5, 3.0, float(D["S"]), 0.05, help="Hoja 1: S2 sin Vs30 → 1.30")
    Tp = c[1].number_input("Tp (s)", 0.1, 2.0, float(D["Tp"]), 0.05)
    TL = c[2].number_input("TL (s)", 0.5, 4.0, float(D["TL"]), 0.1)
    Ia = c[3].number_input("Ia (altura)", 0.4, 1.0, float(D["Ia"]), 0.05)
    Ip = c[4].number_input("Ip (planta)", 0.4, 1.0, float(D["Ip"]), 0.05)
    nuevos = dict(Z=ZONAS[zona], U=USOS[uso], R0=SISTEMAS[sistema], CT=CTS[ct], S=S, Tp=Tp, TL=TL, Ia=Ia, Ip=Ip)
    Dn = {**D, **nuevos}
    s = motor.sismo(Dn)
    m = st.columns(6)
    m[0].metric("T = hn/CT", f"{s['T']:.3f} s")
    m[1].metric("C", f"{s['C']:.3f}", help=s["tramo"])
    m[2].metric("R", f"{s['R']:.2f}")
    m[3].metric("ZUCS/R", f"{s['ZUCS_R']:.4f}", delta=f"{s['ZUCS_R'] - R['sis']['ZUCS_R']:+.4f}" if
                abs(s['ZUCS_R'] - R['sis']['ZUCS_R']) > 1e-9 else None, delta_color="inverse")
    m[4].metric("V", f"{s['V']:.2f} t", delta=f"{s['V'] - R['sis']['V']:+.2f} t" if abs(s['V'] - R['sis']['V']) > 1e-6 else None,
                delta_color="inverse")
    m[5].metric("C/R ≥ 0.11", "CUMPLE" if s["C_R"] >= 0.11 else "NO CUMPLE")
    a, b = st.columns([1, 1])
    with a:
        st.plotly_chart(gr.fuerzas_nivel(s, "Fuerzas por nivel Fi = αi·V y cortantes Vi"))
    with b:
        st.plotly_chart(gr.espectro(Dn, s))
    tabla = pd.DataFrame({"Nivel": [f"Piso {i}" for i in range(1, 7)] + ["Caseta"], "Pi (t)": s["P"],
                          "hi (m)": s["hi"], "αi": s["alfa"], "Fi (t)": s["F"], "Vi (t)": s["Vi"]})
    st.dataframe(tabla, hide_index=True, column_config={k: st.column_config.NumberColumn(format="%.3f")
                                                       for k in tabla.columns[1:]})
    st.caption(f"k = {s['k']:.2f} (T ≤ 0.5 s → k = 1). Peso P = CM + 25 % CV del metrado = {s['Ptot']:.2f} t. "
               f"ETABS: V = {D['V_etabs']:.2f} t con W = {D['W_etabs']:.2f} t (sin muros del 1° piso ni desplante).")
    if st.button("Aplicar estos parámetros a todas las pantallas", type="primary"):
        st.session_state["cambios"] = {**st.session_state["cambios"], **nuevos}
        st.rerun()


# ---------------------------------------------------------------------------
# 3. Pseudotridimensional
# ---------------------------------------------------------------------------
def pantalla_pseudo():
    st.title("Análisis pseudotridimensional")
    st.latex(r"K_T=\sum A^T K_L A \qquad \{D\}=[K_T]^{-1}\{Q\} \qquad d=A\,D \qquad q=K_L\,d")
    c = st.columns([1, 1, 1, 1])
    techo = c[0].slider("Techo", 1, 6, 6)
    caso_txt = c[1].selectbox("Caso", ["Sismo X · caso 1", "Sismo X · caso 2", "Sismo Y · caso 1", "Sismo Y · caso 2"])
    caso = (caso_txt[6], int(caso_txt[-1]))
    amp = c[2].slider("Amplificación", 20, 400, 150, step=10)
    i = techo - 1
    c[3].metric("CM − CR", f"ex={p3['ex'][i]:+.2f} · ey={p3['ey'][i]:+.2f} m")
    a, b = st.columns([1, 1])
    with a:
        st.plotly_chart(gr.diafragma_animado(D, p3, caso, techo, amp))
    with b:
        st.plotly_chart(gr.planta(D, p3, techo=techo, titulo=f"CM (ETABS) y CR (matrices) · techo {techo}", h=380))
        cr = pd.DataFrame({"Techo": range(1, 7), "XCM": p3["xcm"], "YCM": p3["ycm"], "XCR": p3["xcr"],
                           "YCR": p3["ycr"], "ex": p3["ex"], "ey": p3["ey"], "XCR ETABS": D["xcr_etabs"],
                           "YCR ETABS": D["ycr_etabs"]})
        st.dataframe(cr, hide_index=True, column_config={k: st.column_config.NumberColumn(format="%.3f")
                                                        for k in cr.columns[1:]})
    Dv = p3["casos"][caso]["D"]
    st.markdown(f"**Desplazamientos del CM** ({caso_txt}): Dx = {Dv[i]*1000:.2f} mm · Dy = {Dv[6+i]*1000:.2f} mm · "
                f"θ = {Dv[12+i]:.2e} rad en el techo {techo}.")
    st.plotly_chart(gr.fuerzas_porticos(p3))
    st.subheader("Derivas por eje · semáforo (límite 0.007)")
    filas = []
    for e in EJES:
        r = p3["res"][e]
        fila = {"Eje": e, "Dir.": r["dir"]}
        for n in range(6):
            fila[f"T{n+1}"] = max(abs(r["deriva1"][n]), abs(r["deriva2"][n]))
        fila["Máx."] = r["deriva_max"]
        fila["Estado"] = "✅ CUMPLE" if r["cumple"] else "❌ NO CUMPLE"
        filas.append(fila)
    df = pd.DataFrame(filas)
    lim = D["deriva_lim"]

    def color(v):
        if not isinstance(v, float):
            return ""
        if v <= 0.8 * lim:
            return "background-color:#dcfce7"
        if v <= lim:
            return "background-color:#fef9c3"
        return "background-color:#fee2e2"
    cols = [f"T{n+1}" for n in range(6)] + ["Máx."]
    st.dataframe(df.style.format({k: "{:.4f}" for k in cols}).map(color, subset=cols), hide_index=True)
    a, b = st.columns(2)
    a.plotly_chart(gr.derivas_por_piso(p3, D, "X", D["deriva_etabs_x"]))
    b.plotly_chart(gr.derivas_por_piso(p3, D, "Y", D["deriva_etabs_y"]))
    st.caption("Torsión como en clase: momento real (−Qθ) ± accidental (0.05·L·Vi). Deriva = 0.75R·Δ/h. "
               "ETABS sólo desplaza el CM ±5 %, por eso sus derivas son menores.")
    with st.expander("Matriz KT del edificio (18 × 18)"):
        lab = [f"Dx{k}" for k in range(1, 7)] + [f"Dy{k}" for k in range(1, 7)] + [f"θ{k}" for k in range(1, 7)]
        st.plotly_chart(gr.heatmap(p3["KT"], "KT = Σ Aᵀ·K_L·A", lab, h=560))


# ---------------------------------------------------------------------------
# 4. Diseño
# ---------------------------------------------------------------------------
def pantalla_diseno():
    st.title("Diseño · viga crítica del eje 2 y muro PL-2")
    t1, t2 = st.tabs(["Vigas del eje 2 (flexión y corte)", "Muro PL-2 (flexocompresión y corte)"])
    with t1:
        nombres = [f["viga"] for f in dv["filas"]]
        k = st.selectbox("Viga", range(len(nombres)), index=dv["icrit"],
                         format_func=lambda j: nombres[j] + ("  ⭐ crítica" if j == dv["icrit"] else ""))
        f = dv["filas"][k]
        m = st.columns(5)
        m[0].metric("|Mu| máx", f"{f['Mu_max']:.2f} t·m")
        m[1].metric("Acero sup. izq / inf / sup. der", f"{f['n_i']} / {f['n_c']} / {f['n_d']} φ5/8\"")
        m[2].metric("Vu diseño", f"{f['Vu']:.2f} t", help=f"análisis {f['Vu_max']:.2f} · capacidad {f['Vu_cap']:.2f}")
        m[3].metric("Vs", f"{f['Vs']:.2f} t")
        m[4].metric("Sismo del eje 2", f"caso {dv['caso']}")
        st.plotly_chart(gr.envolvente(f))
        st.plotly_chart(gr.viga_estribos(f, D["vp_h"]))
        tabla = pd.DataFrame([{"Viga": x["viga"], "Mu− izq": x["Mu_neg_i"], "Mu+ centro": x["Mu_pos_c"],
                               "Mu− der": x["Mu_neg_d"], "As− izq": x["As_i"], "As+": x["As_c"], "As− der": x["As_d"],
                               "Barras": f"{x['n_i']}-{x['n_c']}-{x['n_d']}", "Vu (t)": x["Vu"],
                               "Estribos φ3/8\"": x["distrib"],
                               "As ≤ As máx": "✅" if x["cumple_As"] else "❌",
                               "Vs ≤ 2.1√f'c·bd": "✅" if x["cumple_Vs"] else "❌"} for x in dv["filas"]])
        st.dataframe(tabla, hide_index=True, column_config={
            c: st.column_config.NumberColumn(format="%.2f") for c in
            ["Mu− izq", "Mu+ centro", "Mu− der", "As− izq", "As+", "As− der", "Vu (t)"]})
        st.caption(f"b×h = {dv['b']:.0f}×{dv['h']:.0f} cm, d = {dv['d']:.0f} cm · As mín = {dv['As_min']:.2f} cm² · "
                   f"As máx = {dv['As_max']:.2f} cm² · Vc = {dv['Vc']:.2f} t · s0 = {dv['s0']:.1f} cm · "
                   "U1 = 1.4CM+1.7CV, U2,3 = 1.25(CM+CV)±S, U4,5 = 0.9CM±S · Vu capacidad = (Mn izq + Mn der)/Ln + "
                   "1.25(wCM+wCV)·Ln/2.")
    with t2:
        filas = st.slider("Filas de 2 φ1\" por núcleo", 1, 4, 4)
        dmx = motor.diseno_muro(D, p3, R["porticos"]["1"], filas=filas) if filas != 4 else dm
        m = st.columns(5)
        m[0].metric("Vua (base)", f"{dmx['Vua']:.1f} t", help=f"{dmx['pct']*100:.0f} % del cortante del eje 1")
        m[1].metric("Mua (base)", f"{dmx['Mua']:.1f} t·m")
        m[2].metric("Pu = 1.25(CM+CV)", f"{dmx['Pu1']:.1f} t")
        m[3].metric("φMn a Pu", f"{dmx['chk'][0]['phiMn']:.1f} t·m",
                    delta="CUMPLE" if dmx["chk"][0]["cumple"] else "NO CUMPLE",
                    delta_color="normal" if dmx["chk"][0]["cumple"] else "inverse", delta_arrow="off")
        m[4].metric("Cuantía ρ", f"{dmx['inter']['rho']*100:.2f} %")
        a, b = st.columns([1.2, 1])
        with a:
            st.plotly_chart(gr.interaccion(dmx))
        with b:
            st.plotly_chart(gr.seccion_muro(dmx))
            st.dataframe(pd.DataFrame([{"Combinación": c["comb"], "Pu (t)": c["Pu"], "Mu (t·m)": c["Mu"],
                                        "φMn (t·m)": c["phiMn"], "Estado": "✅ CUMPLE" if c["cumple"] else "❌ NO CUMPLE"}
                                       for c in dmx["chk"]]), hide_index=True,
                         column_config={k: st.column_config.NumberColumn(format="%.1f")
                                        for k in ["Pu (t)", "Mu (t·m)", "φMn (t·m)"]})
            st.markdown(f"**Elementos de borde:** σ = {dmx['sigma']:.1f} kg/cm² vs 0.2f'c = {0.2*D['fc']:.0f} → "
                        f"{'requiere' if dmx['borde'] else 'no requiere'}")
            st.markdown(f"**Corte:** Vu = Vua·(Mn/Mua) = {dmx['Vu']:.1f} t · Vc = {dmx['Vc']:.1f} t · "
                        f"Vs = {dmx['Vs']:.1f} t · Vu/φ ≤ Vn máx ({dmx['Vnmax']:.1f} t): "
                        f"{estado_cumple(dmx['cumple_Vn'])}", unsafe_allow_html=True)
            st.markdown(f"**Alma:** 2 capas φ3/8\" @ {dmx['s_h']:g} cm (horizontal, ρh = {dmx['rho_h']:.4f}) y "
                        f"@ {dmx['s_v']:g} cm (vertical, ρv = {dmx['rho_v']:.4f}).")
        pis = pd.DataFrame([{"Piso": p["piso"], "V placa (t)": p["V"], "M base (t·m)": p["Mb"]} for p in dmx["pisos"]])
        st.dataframe(pis, hide_index=True, column_config={k: st.column_config.NumberColumn(format="%.2f")
                                                         for k in ["V placa (t)", "M base (t·m)"]})


# ---------------------------------------------------------------------------
# 5. ¿Qué pasa si…?
# ---------------------------------------------------------------------------
def pantalla_que_pasa():
    st.title("¿Qué pasa si…? ⭐")
    st.caption("Mueve los deslizadores: el edificio completo (9 pórticos, pseudo-3D, derivas y diseño) se recalcula.")
    c = st.columns(4)
    L1 = c[0].slider("Largo PL-1 (A-4, C-4, Y) [m]", 0.5, 3.0, float(D0["L_pl1"]), 0.05)
    L2 = c[1].slider("Largo PL-2 (B-1, B-6, X) [m]", 0.8, 3.0, float(D0["L_pl2"]), 0.05)
    L3 = c[2].slider("Largo PL-3 (B-3, X) [m]", 0.8, 3.0, float(D0["L_pl3"]), 0.05)
    R0 = c[3].select_slider("R0", options=[4, 6, 7, 8], value=int(D0["R0"]))
    c = st.columns(4)
    c1x = c[0].slider("C1: lado en X [m]", 0.25, 0.60, float(D0["c1_x"]), 0.05)
    c1y = c[1].slider("C1: lado en Y [m]", 0.25, 0.80, float(D0["c1_y"]), 0.05)
    c2y = c[2].slider("C2: lado en Y [m]", 0.25, 0.80, float(D0["c2_y"]), 0.05)
    aj = c[3].checkbox("Ajustar el peso sísmico por el cambio de secciones", value=True)
    cambios = dict(L_pl1=L1, L_pl2=L2, L_pl3=L3, R0=R0, c1_x=c1x, c1_y=c1y, c2_y=c2y)
    t0 = time.perf_counter()
    Dm = motor.modificar(D0, ajustar_peso=aj, **cambios)
    Rm = motor.analizar(Dm, corte=corte, brazo=brazo)
    dt = (time.perf_counter() - t0) * 1000
    Rb = motor.analizar(D0, corte=corte, brazo=brazo)
    st.success(f"Edificio recalculado en {dt:.0f} ms")
    pb, pm = Rb["p3"], Rm["p3"]
    lim = D0["deriva_lim"]
    m = st.columns(6)

    def met(col, nom, vb, vm, fmt_="{:.4f}", inv=True):
        col.metric(nom, fmt_.format(vm), delta=(fmt_.format(vm - vb) if abs(vm - vb) > 1e-12 else None),
                   delta_color="inverse" if inv else "normal")
    met(m[0], "Deriva máx. X", pb["deriva_x"], pm["deriva_x"])
    met(m[1], "Deriva máx. Y", pb["deriva_y"], pm["deriva_y"])
    met(m[2], "V basal (t)", Rb["sis"]["V"], Rm["sis"]["V"], "{:.2f}")
    met(m[3], "|ey| máx CM−CR (m)", np.abs(pb["ey"]).max(), np.abs(pm["ey"]).max(), "{:.3f}")
    met(m[4], "Mu viga crítica (t·m)", Rb["dv"]["filas"][Rb["dv"]["icrit"]]["Mu_max"],
        Rm["dv"]["filas"][Rm["dv"]["icrit"]]["Mu_max"], "{:.2f}")
    met(m[5], "Mua PL-2 (t·m)", Rb["dm"]["Mua"], Rm["dm"]["Mua"], "{:.1f}")
    estado = []
    for nom, v in (("X", pm["deriva_x"]), ("Y", pm["deriva_y"])):
        estado.append(f"Dirección {nom}: {estado_cumple(v <= lim)}")
    st.markdown(" · ".join(estado) + f" · PL-2 flexocompresión: {estado_cumple(Rm['dm']['chk'][0]['cumple'])}",
                unsafe_allow_html=True)
    a, b = st.columns(2)
    import plotly.graph_objects as go
    for col, dirn, ejes in ((a, "X", motor.EJES_X), (b, "Y", motor.EJES_Y)):
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=pb[f"der_piso_{dirn.lower()}"], y=list(range(1, 7)), name="Excel (base)",
                                 line=dict(color=gr.GRIS, dash="dash")))
        fig.add_trace(go.Scatter(x=pm[f"der_piso_{dirn.lower()}"], y=list(range(1, 7)), name="Modificado",
                                 line=dict(color=gr.AZUL, width=4)))
        fig.add_vline(x=lim, line=dict(color=gr.ROJO, dash="dot"), annotation_text="0.007")
        fig.update_xaxes(title="Deriva máx. por piso")
        fig.update_yaxes(title="Piso", dtick=1)
        col.plotly_chart(gr._base(fig, f"Derivas sismo {dirn}", h=380))
    a, b = st.columns([1, 1])
    with a:
        st.plotly_chart(gr.planta(Dm, pm, techo=1, titulo="Planta modificada · CM y CR techo 1", h=520))
    with b:
        filas = [{"Eje": e, "K11 base": pb["KL"][e][0, 0], "K11 nuevo": pm["KL"][e][0, 0],
                  "V base (t)": pb["res"][e]["Vmax"], "V nuevo (t)": pm["res"][e]["Vmax"],
                  "Deriva nueva": pm["res"][e]["deriva_max"],
                  "Estado": "✅" if pm["res"][e]["cumple"] else "❌"} for e in EJES]
        st.dataframe(pd.DataFrame(filas), hide_index=True, column_config={
            "K11 base": st.column_config.NumberColumn(format="%.0f"),
            "K11 nuevo": st.column_config.NumberColumn(format="%.0f"),
            "V base (t)": st.column_config.NumberColumn(format="%.2f"),
            "V nuevo (t)": st.column_config.NumberColumn(format="%.2f"),
            "Deriva nueva": st.column_config.NumberColumn(format="%.4f")}, height=380)
        if aj:
            st.caption(f"Peso sísmico: {Rb['sis']['Ptot']:.1f} → {Rm['sis']['Ptot']:.1f} t "
                       "(γ·h·Δ área de placas y columnas, por piso). El CM se mantiene el de ETABS.")
        if st.button("Usar estos valores en todas las pantallas", type="primary"):
            st.session_state["cambios"] = dict(ajustar_peso=aj, **cambios)
            st.rerun()


# ---------------------------------------------------------------------------
# 6. Validación
# ---------------------------------------------------------------------------
def pantalla_validacion():
    st.title("Validación · app vs. Excel")
    Rbase = motor.analizar(D0, corte=True, brazo=True)
    filas = validacion.tabla(X, Rbase)
    df = pd.DataFrame(filas)
    n_ok = int((df["Estado"] == "CUMPLE").sum())
    m = st.columns(4)
    m[0].metric("Resultados comparados", len(df))
    m[1].metric("CUMPLE", n_ok)
    m[2].metric("NO CUMPLE", len(df) - n_ok)
    num = df[df["Diferencia"].notna()]
    m[3].metric("Máx. diferencia", f"{num['Diferencia'].abs().max()*100:.4f} %")
    st.caption("Se compara con los datos originales del Excel y los interruptores corte = 1, brazo = 1 (como en la hoja 7). "
               "Tolerancia: 0.1 % (0.5 % contra los resultados redondeados de la clase).")
    res = df.groupby("Grupo", sort=False).agg(Comparados=("Estado", "size"),
                                              CUMPLE=("Estado", lambda v: int((v == "CUMPLE").sum())),
                                              Máx_dif=("Diferencia", lambda v: np.nanmax(np.abs(v.astype(float)))
                                                       if v.notna().any() else 0.0)).reset_index()
    res["Máx. diferencia"] = res.pop("Máx_dif").map(lambda v: f"{v*100:.4f} %")
    res["Estado"] = np.where(res["CUMPLE"] == res["Comparados"], "✅ CUMPLE", "❌ REVISAR")
    st.dataframe(res, hide_index=True)
    grupos = ["Todos"] + list(dict.fromkeys(df["Grupo"]))
    g = st.selectbox("Grupo", grupos)
    vista = df if g == "Todos" else df[df["Grupo"] == g]

    def fmt_v(v):
        if isinstance(v, (int, float, np.floating)):
            return f"{v:,.6g}"
        return str(v)
    vista = vista.assign(App=vista["App"].map(fmt_v), Excel=vista["Excel"].map(fmt_v))
    st.dataframe(vista.style.format({"Diferencia": lambda v: "" if v is None or pd.isna(v) else f"{v*100:+.5f} %"})
                 .map(lambda v: "background-color:#dcfce7;color:#166534;font-weight:600" if v == "CUMPLE"
                      else ("background-color:#fee2e2;color:#991b1b;font-weight:600" if v == "NO CUMPLE" else ""),
                      subset=["Estado"]), hide_index=True, height=620)
    st.download_button("Descargar la tabla (CSV)", df.to_csv(index=False).encode("utf-8-sig"),
                       "validacion_app_vs_excel.csv", "text/csv")


{PAGINAS[0]: pantalla_edificio, PAGINAS[1]: pantalla_portico, PAGINAS[2]: pantalla_sismo,
 PAGINAS[3]: pantalla_pseudo, PAGINAS[4]: pantalla_diseno, PAGINAS[5]: pantalla_que_pasa,
 PAGINAS[6]: pantalla_validacion}[pagina]()
