"""Gráficos interactivos (plotly) de la app AE2."""
from __future__ import annotations

import numpy as np
import plotly.graph_objects as go

import motor

AZUL, ROJO, VERDE, NARANJA, GRIS, MORADO = "#2563eb", "#dc2626", "#16a34a", "#ea580c", "#64748b", "#7c3aed"
FUENTE = dict(family="Inter, Segoe UI, sans-serif", size=13)


def _base(fig, titulo=None, h=480, igual=False):
    fig.update_layout(title=titulo, height=h, margin=dict(l=10, r=10, t=50 if titulo else 20, b=30),
                      font=FUENTE, plot_bgcolor="white",
                      legend=dict(orientation="h", y=-0.16, yanchor="top", x=0, xanchor="left"))
    fig.update_xaxes(showgrid=True, gridcolor="#eef2f7", zeroline=False)
    fig.update_yaxes(showgrid=True, gridcolor="#eef2f7", zeroline=False)
    if igual:
        fig.update_yaxes(scaleanchor="x", scaleratio=1)
    return fig


def _rect(fig, x0, y0, x1, y1, color, nombre=None, texto=None):
    fig.add_shape(type="rect", x0=x0, y0=y0, x1=x1, y1=y1, line=dict(color=color, width=1),
                  fillcolor=color, opacity=0.9, layer="above")


# ---------------------------------------------------------------------------
# Planta del edificio
# ---------------------------------------------------------------------------
def coordenadas(d):
    xs = {"A": 0.0, "B": d["LAB"], "C": d["LAB"] + d["LBC"]}
    ys = dict(zip(motor.EJES_X, np.cumsum([0, d["L12"], d["L23"], d["L34"], d["L45"], d["L56"]])))
    return xs, ys


def elementos_planta(d):
    """Lista de (tipo, nombre, x0, y0, x1, y1) en planta."""
    xs, ys = coordenadas(d)
    t = d["t_pl"]
    out = []
    c1 = ["A1", "A2", "A3", "A5", "A6", "C1", "C2", "C3", "C5", "C6"]
    for k in c1:
        x, y = xs[k[0]], ys[k[1]]
        out.append(("C1", f"C1 {k[0]}-{k[1]}", x - d["c1_x"] / 2, y - d["c1_y"] / 2, x + d["c1_x"] / 2, y + d["c1_y"] / 2))
    for k in ["B2", "B4", "B5"]:
        x, y = xs[k[0]], ys[k[1]]
        out.append(("C2", f"C2 {k[0]}-{k[1]}", x - d["c2_x"] / 2, y - d["c2_y"] / 2, x + d["c2_x"] / 2, y + d["c2_y"] / 2))
    for k in ["A4", "C4"]:
        x, y = xs[k[0]], ys[k[1]]
        out.append(("PL-1", f"PL-1 {k[0]}-{k[1]}", x - t / 2, y - d["L_pl1"] / 2, x + t / 2, y + d["L_pl1"] / 2))
    for k, L, nom in (("B1", d["L_pl2"], "PL-2"), ("B6", d["L_pl2"], "PL-2"), ("B3", d["L_pl3"], "PL-3")):
        x, y = xs[k[0]], ys[k[1]]
        out.append((nom, f"{nom} {k[0]}-{k[1]}", x, y - t / 2, x + L, y + t / 2))
    return out


def planta(d, p3=None, eje_sel=None, techo=1, mostrar_cr=True, titulo=None, h=640):
    xs, ys = coordenadas(d)
    fig = go.Figure()
    X0, X1 = -0.125, xs["C"] + 0.125
    Y0, Y1 = -0.2, ys["6"] + 0.2
    fig.add_shape(type="rect", x0=X0, y0=Y0, x1=X1, y1=Y1, line=dict(color="#cbd5e1"), fillcolor="#f8fafc",
                  layer="below")
    for e, y in ys.items():
        sel = eje_sel == e
        fig.add_shape(type="line", x0=-1.0, y0=y, x1=xs["C"] + 1.0, y1=y,
                      line=dict(color=ROJO if sel else GRIS, width=3 if sel else 1, dash="dashdot"))
    for e, x in xs.items():
        sel = eje_sel == e
        fig.add_shape(type="line", x0=x, y0=-1.0, x1=x, y1=ys["6"] + 1.0,
                      line=dict(color=ROJO if sel else GRIS, width=3 if sel else 1, dash="dashdot"))
    colores = {"C1": "#334155", "C2": "#475569", "PL-1": AZUL, "PL-2": NARANJA, "PL-3": MORADO}
    hx, hy, ht = [], [], []
    for tipo, nom, x0, y0, x1, y1 in elementos_planta(d):
        _rect(fig, x0, y0, x1, y1, colores[tipo])
        hx.append((x0 + x1) / 2)
        hy.append((y0 + y1) / 2)
        ht.append(f"{nom}<br>{x1-x0:.2f} × {y1-y0:.2f} m")
    fig.add_trace(go.Scatter(x=hx, y=hy, mode="markers", marker=dict(size=14, opacity=0),
                             hovertext=ht, hoverinfo="text", showlegend=False, name="elementos"))
    # burbujas de ejes (clic → pórtico)
    bx = [-1.2] * 6 + [xs[e] for e in motor.EJES_Y]
    by = [ys[e] for e in motor.EJES_X] + [ys["6"] + 1.2] * 3
    txt = motor.EJES_X + motor.EJES_Y
    fig.add_trace(go.Scatter(x=bx, y=by, mode="markers+text", text=txt, textfont=dict(color="white", size=14),
                             marker=dict(size=30, color=[ROJO if t == eje_sel else AZUL for t in txt],
                                         line=dict(color="white", width=2)),
                             customdata=txt, hovertemplate="Eje %{customdata}<br>clic para abrir su pórtico<extra></extra>",
                             name="ejes", showlegend=False))
    if p3 is not None:
        i = techo - 1
        fig.add_trace(go.Scatter(x=[p3["xcm"][i]], y=[p3["ycm"][i]], mode="markers+text", text=["CM"],
                                 textposition="top right", marker=dict(size=16, color=ROJO, symbol="circle-cross"),
                                 name=f"CM techo {techo}", hovertemplate="CM (%{x:.2f}, %{y:.2f})<extra></extra>"))
        if mostrar_cr:
            fig.add_trace(go.Scatter(x=[p3["xcr"][i]], y=[p3["ycr"][i]], mode="markers+text", text=["CR"],
                                     textposition="bottom left",
                                     marker=dict(size=16, color=VERDE, symbol="diamond"),
                                     name=f"CR techo {techo}", hovertemplate="CR (%{x:.2f}, %{y:.2f})<extra></extra>"))
    fig.update_xaxes(range=[-2.0, xs["C"] + 1.6], title="x (m)")
    fig.update_yaxes(range=[-1.2, ys["6"] + 2.0], title="y (m)")
    return _base(fig, titulo, h=h, igual=True)


# ---------------------------------------------------------------------------
# Pórtico: elevación, deformada y momentos
# ---------------------------------------------------------------------------
def _coord_nudos(P, d):
    g = P["geo"]
    xs = g["x"]
    ys = np.concatenate([[0.0], np.cumsum(d["h"][:P["niveles"]])])
    return xs, ys


def _hermite(xi, L, v1, t1, v2, t2):
    s = xi / L
    h1 = 1 - 3 * s ** 2 + 2 * s ** 3
    h2 = L * (s - 2 * s ** 2 + s ** 3)
    h3 = 3 * s ** 2 - 2 * s ** 3
    h4 = L * (-s ** 2 + s ** 3)
    return h1 * v1 + h2 * t1 + h3 * v2 + h4 * t2


def elevacion(P, d, D=None, escala=0.0, momentos=None, esc_m=0.0, codigos=True, titulo=None,
              w_vigas=None, h=620):
    xs, ys = _coord_nudos(P, d)
    fig = go.Figure()
    nl = P["nl"]
    iv = 0
    for k, e in enumerate(P["elementos"]):
        col = {"Columna": "#334155", "Placa": NARANJA, "Viga": AZUL}[e["tipo"]]
        if e["tipo"] == "Viga":
            n, j = e["nivel"], e["linea"]
            x0, x1, y = xs[j], xs[j + 1], ys[n]
            fig.add_trace(go.Scatter(x=[x0, x1], y=[y, y], mode="lines", line=dict(color=col, width=4),
                                     opacity=0.35 if D is not None else 1, showlegend=False,
                                     hovertext=f"{e['ubic']} · L={e['L']:.2f} m (a={e['a']:.2f}, b={e['bb']:.2f})",
                                     hoverinfo="text"))
            if e["a"] > 0:
                fig.add_trace(go.Scatter(x=[x0, x0 + e["a"]], y=[y, y], mode="lines",
                                         line=dict(color="black", width=8), showlegend=False, hoverinfo="skip"))
            if e["bb"] > 0:
                fig.add_trace(go.Scatter(x=[x1 - e["bb"], x1], y=[y, y], mode="lines",
                                         line=dict(color="black", width=8), showlegend=False, hoverinfo="skip"))
            if D is not None:
                Le = x1 - x0
                xx = np.linspace(0, Le, 30)
                ti, tj = D[e["cods"][0] - 1], D[e["cods"][1] - 1]
                v = _hermite(xx, Le, 0, -ti, 0, -tj)
                w = w_vigas[iv] if w_vigas is not None else 0.0
                v -= w * xx ** 2 * (Le - xx) ** 2 / (24 * e["EI"])
                dx = D[n - 1]
                fig.add_trace(go.Scatter(x=x0 + xx + escala * dx, y=y + escala * v, mode="lines",
                                         line=dict(color=ROJO, width=2.5), showlegend=False, hoverinfo="skip"))
            if momentos is not None:
                m = momentos[k]
                Le = x1 - x0
                xx = np.linspace(0, Le, 40)
                M = m["Mi"] + (m["Mj"] - m["Mi"]) * xx / Le + m["w"] * xx * (Le - xx) / 2
                fig.add_trace(go.Scatter(x=np.concatenate([[x0], x0 + xx, [x1]]),
                                         y=np.concatenate([[y], y - esc_m * M, [y]]), mode="lines",
                                         fill="toself", line=dict(color=VERDE, width=1),
                                         fillcolor="rgba(22,163,74,0.18)", showlegend=False,
                                         hovertext=f"{e['ubic']}<br>M izq = {m['Mi']:.2f} · M der = {m['Mj']:.2f} t·m",
                                         hoverinfo="text"))
            iv += 1
        else:
            n, j = e["nivel"], e["linea"]
            x, y0, y1 = xs[j], ys[n - 1], ys[n]
            wd = 6 if e["tipo"] == "Placa" else 4
            fig.add_trace(go.Scatter(x=[x, x], y=[y0, y1], mode="lines", line=dict(color=col, width=wd),
                                     opacity=0.35 if D is not None else 1, showlegend=False,
                                     hovertext=f"{e['nombre']} {e['ubic']} · {e['b']:.2f}×{e['h']:.2f} · φ={e['phi']:.3f}",
                                     hoverinfo="text"))
            if D is not None:
                L = y1 - y0
                yy = np.linspace(0, L, 30)
                c = e["cods"]
                ui = D[c[0] - 1] if c[0] else 0.0
                ti = D[c[1] - 1] if c[1] else 0.0
                us, ts = D[c[2] - 1], D[c[3] - 1]
                u = _hermite(yy, L, ui, ti, us, ts)
                fig.add_trace(go.Scatter(x=x + escala * u, y=y0 + yy, mode="lines",
                                         line=dict(color=ROJO, width=2.5), showlegend=False, hoverinfo="skip"))
            if momentos is not None:
                m = momentos[k]
                L = y1 - y0
                yy = np.linspace(0, L, 20)
                M = m["Mi"] + (m["Mj"] - m["Mi"]) * yy / L
                fig.add_trace(go.Scatter(x=np.concatenate([[x], x + esc_m * M, [x]]),
                                         y=np.concatenate([[y0], y0 + yy, [y1]]), mode="lines", fill="toself",
                                         line=dict(color=MORADO, width=1), fillcolor="rgba(124,58,237,0.15)",
                                         showlegend=False,
                                         hovertext=f"{e['nombre']} {e['ubic']}<br>M inf = {m['Mi']:.2f} · M sup = {m['Mj']:.2f} t·m",
                                         hoverinfo="text"))
    # apoyos y nudos
    fig.add_trace(go.Scatter(x=xs, y=[0] * nl, mode="markers", marker=dict(symbol="triangle-up", size=16, color="black"),
                             showlegend=False, hoverinfo="skip"))
    if codigos:
        tx, ty, tt = [], [], []
        for n in range(1, P["niveles"] + 1):
            for j in range(nl):
                tx.append(xs[j])
                ty.append(ys[n])
                tt.append(f"Δ{n} · θ{P['cod_theta'](n, j)}")
        fig.add_trace(go.Scatter(x=tx, y=ty, mode="markers+text", text=[t.split("·")[1].strip() for t in tt],
                                 textposition="top right", textfont=dict(size=10, color=GRIS),
                                 marker=dict(size=7, color="white", line=dict(color="black", width=1.5)),
                                 hovertext=tt, hoverinfo="text", showlegend=False))
        for n in range(1, P["niveles"] + 1):
            fig.add_annotation(x=xs[-1] + 0.6, y=ys[n], text=f"→ {n}", showarrow=False, font=dict(color=AZUL, size=12))
    fig.update_xaxes(title="m")
    fig.update_yaxes(title="m")
    return _base(fig, titulo, h=h, igual=True)


def heatmap(M, titulo, etiquetas=None, h=480, simetrico=True):
    Z = np.sign(M) * np.log10(1 + np.abs(M))
    n = M.shape[0]
    lab = etiquetas or [str(i + 1) for i in range(n)]
    fig = go.Figure(go.Heatmap(z=Z, x=lab, y=lab, colorscale="RdBu", zmid=0, customdata=M,
                               hovertemplate="K(%{y}, %{x}) = %{customdata:.1f}<extra></extra>",
                               colorbar=dict(title="signo·log₁₀(1+|K|)")))
    fig.update_yaxes(autorange="reversed")
    fig.update_layout(height=h, margin=dict(l=10, r=10, t=50, b=10), title=titulo, font=FUENTE)
    return fig


# ---------------------------------------------------------------------------
# Sismo
# ---------------------------------------------------------------------------
def fuerzas_nivel(sis, titulo=None):
    niveles = [f"Piso {i}" for i in range(1, 7)] + ["Caseta"]
    fig = go.Figure()
    fig.add_trace(go.Bar(y=niveles, x=sis["F"], orientation="h", name="Fi (t)", marker_color=AZUL,
                         text=[f"{v:.2f}" for v in sis["F"]], textposition="outside"))
    fig.add_trace(go.Scatter(y=niveles, x=sis["Vi"], mode="lines+markers", name="Vi (t)",
                             line=dict(color=ROJO, shape="vh")))
    fig.update_xaxes(title="t")
    return _base(fig, titulo, h=420)


def espectro(d, sis):
    T = np.linspace(0.01, 3.0, 300)
    Sa = [d["Z"] * d["U"] * motor.factor_C(t, d["Tp"], d["TL"]) * d["S"] / sis["R"] for t in T]
    fig = go.Figure(go.Scatter(x=T, y=Sa, mode="lines", line=dict(color=AZUL, width=3), name="ZUCS/R"))
    fig.add_trace(go.Scatter(x=[sis["T"]], y=[sis["ZUCS_R"]], mode="markers+text", text=[f"T = {sis['T']:.3f} s"],
                             textposition="top right", marker=dict(size=13, color=ROJO), name="Edificio"))
    for tt, n in ((0.2 * d["Tp"], "0.2Tp"), (d["Tp"], "Tp"), (d["TL"], "TL")):
        fig.add_vline(x=tt, line=dict(color=GRIS, dash="dot"), annotation_text=n)
    fig.update_xaxes(title="T (s)")
    fig.update_yaxes(title="ZUCS/R")
    return _base(fig, "Espectro de diseño (coeficiente sísmico)", h=380)


# ---------------------------------------------------------------------------
# Pseudotridimensional
# ---------------------------------------------------------------------------
def diafragma_animado(d, p3, caso=("X", 1), techo=6, amp=150):
    D = p3["casos"][caso]["D"]
    i = techo - 1
    ux, uy, th = D[i], D[motor.NIV + i], D[2 * motor.NIV + i]
    xcm, ycm = p3["xcm"][i], p3["ycm"][i]
    xs, ys = coordenadas(d)
    X = np.array([-0.125, xs["C"] + 0.125, xs["C"] + 0.125, -0.125, -0.125])
    Y = np.array([-0.2, -0.2, ys["6"] + 0.2, ys["6"] + 0.2, -0.2])

    def mover(s):
        # rotación positiva antihoraria alrededor del CM (convención del vector D)
        dx = s * amp * (ux - th * (Y - ycm))
        dy = s * amp * (uy + th * (X - xcm))
        return X + dx, Y + dy

    pasos = np.concatenate([np.linspace(0, 1, 16), np.linspace(1, -1, 31), np.linspace(-1, 0, 16)])
    fr = []
    for k, s in enumerate(pasos):
        xx, yy = mover(s)
        fr.append(go.Frame(data=[go.Scatter(x=xx, y=yy),
                                 go.Scatter(x=[xcm + s * amp * ux], y=[ycm + s * amp * uy])], name=str(k)))
    fig = go.Figure(
        data=[go.Scatter(x=X, y=Y, mode="lines", fill="toself", fillcolor="rgba(37,99,235,0.15)",
                         line=dict(color=AZUL, width=3), name="Losa (deformada)"),
              go.Scatter(x=[xcm], y=[ycm], mode="markers", marker=dict(size=14, color=ROJO), name="CM"),
              go.Scatter(x=X, y=Y, mode="lines", line=dict(color=GRIS, dash="dash"), name="Posición inicial"),
              go.Scatter(x=[p3["xcr"][i]], y=[p3["ycr"][i]], mode="markers",
                         marker=dict(size=14, color=VERDE, symbol="diamond"), name="CR")],
        frames=fr)
    fig.update_layout(updatemenus=[dict(type="buttons", showactive=False, x=1.0, y=1.0, xanchor="right", yanchor="top",
                                        direction="left",
                                        buttons=[dict(label="▶ Animar", method="animate",
                                                      args=[None, dict(frame=dict(duration=45, redraw=True),
                                                                       fromcurrent=True, mode="immediate",
                                                                       transition=dict(duration=0))]),
                                                 dict(label="⏸", method="animate",
                                                      args=[[None], dict(mode="immediate",
                                                                         frame=dict(duration=0, redraw=False))])])])
    fig.update_xaxes(range=[-4, xs["C"] + 4])
    fig.update_yaxes(range=[-4, ys["6"] + 4])
    return _base(fig, f"Techo {techo} · sismo {caso[0]} caso {caso[1]} · amplificado ×{amp}", h=620, igual=True)


def derivas_por_piso(p3, d, direccion="X", etabs=None):
    fig = go.Figure()
    ejes = motor.EJES_X if direccion == "X" else motor.EJES_Y
    pisos = list(range(1, 7))
    pal = [AZUL, ROJO, VERDE, NARANJA, MORADO, "#0891b2"]
    for k, e in enumerate(ejes):
        r = p3["res"][e]
        dv = np.maximum(np.abs(r["deriva1"]), np.abs(r["deriva2"]))
        fig.add_trace(go.Scatter(x=dv, y=pisos, mode="lines+markers", name=f"Eje {e}", line=dict(color=pal[k])))
    if etabs is not None:
        fig.add_trace(go.Scatter(x=etabs, y=pisos, mode="lines+markers", name="ETABS",
                                 line=dict(color="black", dash="dash")))
    fig.add_vline(x=d["deriva_lim"], line=dict(color=ROJO, width=2, dash="dot"), annotation_text="0.007")
    fig.update_xaxes(title="Deriva inelástica 0.75R·Δ/h")
    fig.update_yaxes(title="Piso", dtick=1)
    return _base(fig, f"Derivas por piso — sismo {direccion}", h=420)


def fuerzas_porticos(p3):
    ejes = motor.EJES_X + motor.EJES_Y
    fig = go.Figure()
    fig.add_trace(go.Bar(x=[f"Eje {e}" for e in ejes], y=[p3["res"][e]["V1"] for e in ejes], name="Caso 1",
                         marker_color=AZUL))
    fig.add_trace(go.Bar(x=[f"Eje {e}" for e in ejes], y=[p3["res"][e]["V2"] for e in ejes], name="Caso 2",
                         marker_color=NARANJA))
    fig.update_yaxes(title="V base (t)")
    fig.update_layout(barmode="group")
    return _base(fig, "Cortante basal que toma cada pórtico", h=400)


# ---------------------------------------------------------------------------
# Diseño
# ---------------------------------------------------------------------------
def envolvente(f):
    dg = motor.diagrama_viga(f)
    x = dg["x"]
    fig = go.Figure()
    for nom, y, c, dash in (("CM", dg["CM"], GRIS, "dot"), ("CV", dg["CV"], "#94a3b8", "dot"),
                            ("Sismo S", dg["S"], MORADO, "dash")):
        fig.add_trace(go.Scatter(x=x, y=y, name=nom, line=dict(color=c, dash=dash)))
    for k, (nom, y) in enumerate(dg["comb"].items()):
        fig.add_trace(go.Scatter(x=x, y=y, name=nom, line=dict(width=1), opacity=0.55))
    fig.add_trace(go.Scatter(x=x, y=dg["env_max"], name="Envolvente +", line=dict(color=ROJO, width=4)))
    fig.add_trace(go.Scatter(x=x, y=dg["env_min"], name="Envolvente −", line=dict(color=AZUL, width=4),
                             fill="tonexty", fillcolor="rgba(220,38,38,0.06)"))
    fig.update_yaxes(autorange="reversed", title="M (t·m) · + abajo")
    fig.update_xaxes(title="x (m)")
    return _base(fig, f"Envolvente de momentos — {f['viga']}", h=470)


def viga_estribos(f, h_m=0.40):
    L = f["L"]
    fig = go.Figure()
    fig.add_shape(type="rect", x0=0, y0=0, x1=L, y1=h_m, line=dict(color="#334155", width=2),
                  fillcolor="#e2e8f0")
    zona = 2 * h_m
    s0, s = f["s_conf"] / 100, f["s_resto"] / 100
    xs = [0.05]
    while xs[-1] + s0 <= zona + 1e-9:
        xs.append(xs[-1] + s0)
    x = xs[-1]
    while x + s <= L - zona - 1e-9:
        x += s
        xs.append(x)
    der = [L - v for v in xs if v <= zona + 1e-9]
    todos = sorted(set([round(v, 4) for v in xs + der]))
    for v in todos:
        conf = v <= zona + 1e-9 or v >= L - zona - 1e-9
        fig.add_shape(type="line", x0=v, y0=0.03, x1=v, y1=h_m - 0.03,
                      line=dict(color=ROJO if conf else AZUL, width=2))
    for nb, y, nom in ((f["n_i"], h_m - 0.05, "sup"), (f["n_c"], 0.05, "inf")):
        fig.add_shape(type="line", x0=0.02, y0=y, x1=L - 0.02, y1=y, line=dict(color="black", width=3))
    fig.add_annotation(x=L * 0.12, y=h_m + 0.08, text=f"{f['n_i']} φ5/8\"", showarrow=False)
    fig.add_annotation(x=L * 0.88, y=h_m + 0.08, text=f"{f['n_d']} φ5/8\"", showarrow=False)
    fig.add_annotation(x=L * 0.5, y=-0.08, text=f"{f['n_c']} φ5/8\" corridos abajo", showarrow=False)
    fig.add_annotation(x=zona / 2, y=h_m / 2, text=f"2h: @{f['s_conf']:g}", showarrow=False,
                       font=dict(color=ROJO), bgcolor="white")
    fig.add_annotation(x=L / 2, y=h_m / 2, text=f"resto @{f['s_resto']:g} cm", showarrow=False,
                       font=dict(color=AZUL), bgcolor="white")
    fig.update_xaxes(range=[-0.2, L + 0.2], title="m")
    fig.update_yaxes(range=[-0.3, h_m + 0.3], visible=False)
    return _base(fig, f"Estribos φ3/8\": {f['distrib']}", h=260, igual=False)


def interaccion(dm):
    pts = dm["inter"]["pts"]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[p["Mn"] for p in pts], y=[p["Pn"] for p in pts], name="Nominal (Mn, Pn)",
                             line=dict(color=GRIS, dash="dash")))
    fig.add_trace(go.Scatter(x=[p["phiMn"] for p in pts], y=[p["phiPn"] for p in pts], name="Diseño (φMn, φPn)",
                             line=dict(color=AZUL, width=3), fill="tozerox", fillcolor="rgba(37,99,235,0.08)"))
    for c in dm["chk"]:
        fig.add_trace(go.Scatter(x=[c["Mu"]], y=[c["Pu"]], mode="markers",
                                 marker=dict(size=13, color=VERDE if c["cumple"] else ROJO, symbol="x"),
                                 name=f"{c['comb']}: Mu={c['Mu']:.1f}, Pu={c['Pu']:.1f}"))
    fig.update_xaxes(title="M (t·m)")
    fig.update_yaxes(title="P (t)")
    return _base(fig, "Diagrama de interacción PL-2", h=520)


def seccion_muro(dm):
    t, Lw = dm["t"] * 100, dm["Lw"] * 100
    fig = go.Figure()
    fig.add_shape(type="rect", x0=0, y0=0, x1=Lw, y1=t, fillcolor="#e2e8f0", line=dict(color="#334155"),
                  layer="below")
    for x0 in (0, Lw - 30):
        fig.add_shape(type="rect", x0=x0, y0=0, x1=x0 + 30, y1=t, line=dict(color=ROJO, dash="dot"), layer="below")
    y, As = dm["inter"]["y"], dm["inter"]["As"]
    bx, by, bs = [], [], []
    for yy, a in zip(y, As):
        if a <= 0:
            continue
        grande = a > 3
        for z in (5, t - 5):
            bx.append(yy)
            by.append(z)
            bs.append(9 if grande else 5)
    fig.add_trace(go.Scatter(x=bx, y=by, mode="markers", marker=dict(size=bs, color="black"), hoverinfo="skip",
                             showlegend=False))
    fig.update_xaxes(range=[-10, Lw + 10], title="cm")
    fig.update_yaxes(range=[-15, t + 15], visible=False)
    return _base(fig, f"Sección PL-2: {dm['inter']['barras_nucleo']} φ1\" por núcleo + malla φ3/8\"", h=230,
                 igual=True)
