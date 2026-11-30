"""Motor de cálculo del proyecto AE2 (mismas fórmulas que el Excel).

Unidades: t, m, rad (acero en cm², esfuerzos en kg/cm²). Giro horario positivo.
EA = ∞: un desplazamiento lateral por nivel + un giro por nudo.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field

import numpy as np

NIV = 6
EJES_X = ["1", "2", "3", "4", "5", "6"]
EJES_Y = ["A", "B", "C"]
IGUAL_A = {"4": "2", "5": "2", "6": "1", "C": "A"}  # pórticos de geometría idéntica


# ---------------------------------------------------------------------------
# 1. Coeficientes de rigidez de elementos
# ---------------------------------------------------------------------------
def k_columna(E, G, b, h, L, placa=False, corte=True):
    """k1..k4 de una barra vertical con deformación por corte (Timoshenko)."""
    I = b * h ** 3 / 12
    EI = E * I
    phi = 12 * EI / (G * (b * h / 1.2) * L ** 2) if (placa and corte) else 0.0
    k1 = 12 * EI / ((1 + phi) * L ** 3)
    k2 = 6 * EI / ((1 + phi) * L ** 2)
    k3 = (4 + phi) * EI / ((1 + phi) * L)
    k4 = (2 - phi) * EI / ((1 + phi) * L)
    return dict(I=I, EI=EI, phi=phi, k1=k1, k2=k2, k3=k3, k4=k4)


def k_viga_brazo(E, b, h, L, a=0.0, bb=0.0):
    """k33, k36, k66 de una viga con brazos rígidos a (izq.) y b (der.); L = luz libre."""
    EI = E * b * h ** 3 / 12
    k33 = 4 * EI / L + 12 * EI * a / L ** 2 + 12 * EI * a ** 2 / L ** 3
    k36 = 2 * EI / L + 6 * EI * (a + bb) / L ** 2 + 12 * EI * a * bb / L ** 3
    k66 = 4 * EI / L + 12 * EI * bb / L ** 2 + 12 * EI * bb ** 2 / L ** 3
    return dict(EI=EI, k33=k33, k36=k36, k66=k66)


# ---------------------------------------------------------------------------
# 2. Definición de los pórticos del edificio
# ---------------------------------------------------------------------------
def definir_portico(d, eje, corte=True, brazo=True):
    """Devuelve la geometría del pórtico: líneas de columnas y vigas con brazos."""
    eje = IGUAL_A.get(eje, eje)
    t, E = d["t_pl"], d["E"]
    if eje in ("1", "2", "3"):
        lineas = ["A", "B", "C"]
        c1 = ("C1", d["c1_y"], d["c1_x"], False)        # (nombre, b fuera, h en plano, es placa)
        c2 = ("C2", d["c2_y"], d["c2_x"], False)
        centro = {"1": ("PL-2", t, d["L_pl2"], True),
                  "2": c2,
                  "3": ("PL-3", t, d["L_pl3"], True)}[eje]
        secc = [c1, centro, c1]
        vb, vh = d["vp_b"], d["vp_h"]
        if eje == "2":
            vigas = [("A–B", d["LAB"], 0.0, 0.0), ("B–C", d["LBC"], 0.0, 0.0)]
        else:  # placa desde el eje B hacia C: el nudo está en su centro
            Lp = d["L_pl2"] if eje == "1" else d["L_pl3"]
            arm = Lp / 2 if brazo else 0.0
            vigas = [("A–B", d["LAB"] + Lp / 2, 0.0, arm), ("B–C", d["LBC"] - Lp / 2, arm, 0.0)]
        xB = d["LAB"] + (0.0 if eje == "2" else Lp / 2)  # nudo en el centro de la placa
        x = [0.0, xB, d["LAB"] + d["LBC"]]
    elif eje in ("A", "B", "A12"):
        luces = [d["L12"], d["L23"], d["L34"], d["L45"], d["L56"]]
        vb, vh = d["vs_b"], d["vs_h"]
        c1 = ("C1", d["c1_x"], d["c1_y"], False)
        if eje == "A12":
            lineas, secc = ["1", "2"], [c1, c1]
            vigas = [("1–2", d["L12"], 0.0, 0.0)]
        elif eje == "A":
            lineas = ["1", "2", "3", "4", "5", "6"]
            secc = [c1, c1, c1, ("PL-1", t, d["L_pl1"], True), c1, c1]
            arm = d["L_pl1"] / 2 if brazo else 0.0
            vigas = [("1–2", luces[0], 0, 0), ("2–3", luces[1], 0, 0), ("3–4", luces[2], 0, arm),
                     ("4–5", luces[3], arm, 0), ("5–6", luces[4], 0, 0)]
        else:  # eje B: placas por su eje débil, sin corte ni brazo
            lineas = ["1", "2", "3", "4", "5", "6"]
            c2 = ("C2", d["c2_x"], d["c2_y"], False)
            pl2 = ("PL-2 (débil)", d["L_pl2"], t, False)
            pl3 = ("PL-3 (débil)", d["L_pl3"], t, False)
            secc = [pl2, c2, pl3, c2, c2, pl2]
            vigas = [(f"{lineas[i]}–{lineas[i+1]}", luces[i], 0, 0) for i in range(5)]
        x = list(np.cumsum([0.0] + luces))[: len(lineas)]
    else:
        raise ValueError(eje)
    return dict(eje=eje, lineas=lineas, secc=secc, vigas=vigas, x=x, vb=vb, vh=vh,
                corte=corte, brazo=brazo)


def armar_portico(d, eje, corte=True, brazo=True, niveles=NIV):
    """Ensambla [K] por códigos y condensa a [K_L] (niveles × niveles)."""
    g = definir_portico(d, eje, corte, brazo)
    E, G = d["E"], d["G"]
    nl = len(g["lineas"])
    h = d["h"][:niveles]

    def cod_theta(nivel, j):  # nivel 1..6, j = línea 0..nl-1
        return niveles + (nivel - 1) * nl + j + 1

    ndof = niveles + niveles * nl
    K = np.zeros((ndof, ndof))
    elementos = []
    for n in range(1, niveles + 1):
        for j, (nom, b, hh, es_placa) in enumerate(g["secc"]):
            k = k_columna(E, G, b, hh, h[n - 1], placa=es_placa, corte=corte)
            cods = [n - 1 if n > 1 else 0, cod_theta(n - 1, j) if n > 1 else 0, n, cod_theta(n, j)]
            km = np.array([[k["k1"], k["k2"], -k["k1"], k["k2"]],
                           [k["k2"], k["k3"], -k["k2"], k["k4"]],
                           [-k["k1"], -k["k2"], k["k1"], -k["k2"]],
                           [k["k2"], k["k4"], -k["k2"], k["k3"]]])
            _ensamblar(K, km, cods)
            elementos.append(dict(tipo="Placa" if es_placa else "Columna", nombre=nom,
                                  ubic=f"{g['lineas'][j]} · piso {n}", nivel=n, linea=j,
                                  b=b, h=hh, L=h[n - 1], cods=cods, km=km, **k))
        for j, (nom, Le, a, bb) in enumerate(g["vigas"]):
            Lc = Le - a - bb
            k = k_viga_brazo(E, g["vb"], g["vh"], Lc, a, bb)
            cods = [cod_theta(n, j), cod_theta(n, j + 1)]
            km = np.array([[k["k33"], k["k36"]], [k["k36"], k["k66"]]])
            _ensamblar(K, km, cods)
            elementos.append(dict(tipo="Viga", nombre="VP" if eje in "123" else "VS",
                                  ubic=f"{nom} · techo {n}", nivel=n, linea=j,
                                  b=g["vb"], h=g["vh"], L_eje=Le, a=a, bb=bb, L=Lc,
                                  cods=cods, km=km, **k))
    t = np.arange(niveles)
    o = np.arange(niveles, ndof)
    Ktt, Kto, Koo = K[np.ix_(t, t)], K[np.ix_(t, o)], K[np.ix_(o, o)]
    KL = Ktt - Kto @ np.linalg.solve(Koo, Kto.T)
    return dict(geo=g, K=K, KL=KL, Ktt=Ktt, Kto=Kto, Koo=Koo, ndof=ndof, elementos=elementos,
                cod_theta=cod_theta, nl=nl, niveles=niveles)


def _ensamblar(K, km, cods):
    for a, ca in enumerate(cods):
        if ca == 0:
            continue
        for b, cb in enumerate(cods):
            if cb == 0:
                continue
            K[ca - 1, cb - 1] += km[a, b]


def giros_condensados(P, dlat):
    """{θ} = −[Koo]⁻¹[Kot]{d}"""
    return -np.linalg.solve(P["Koo"], P["Kto"].T @ dlat)


def fuerzas_elementos(P, D, w_vigas=None):
    """Momentos de extremo de cada elemento (convención de diseño: + tracción abajo/derecha).

    D: vector completo (laterales + giros). w_vigas: lista de cargas w por viga (o None).
    Devuelve una lista paralela a P['elementos'] con Mi, Mj (diseño) y w.
    """
    out = []
    iv = 0
    for e in P["elementos"]:
        u = np.array([D[c - 1] if c else 0.0 for c in e["cods"]])
        f = e["km"] @ u
        if e["tipo"] == "Viga":
            w = w_vigas[iv] if w_vigas is not None else 0.0
            iv += 1
            Mi = f[0] - w * e["L"] ** 2 / 12
            Mj = f[1] + w * e["L"] ** 2 / 12
            out.append(dict(Mi=Mi, Mj=-Mj, w=w, V=None))
        else:
            out.append(dict(Mi=f[1], Mj=-f[3], w=0.0, V=f[0]))
    return out


def respuesta_sismica(P, dlat):
    """Vector completo D del pórtico para desplazamientos laterales dados."""
    th = giros_condensados(P, dlat)
    return np.concatenate([dlat, th])


# ---------------------------------------------------------------------------
# 3. Gravedad del pórtico del eje 2 (hoja 5.1)
# ---------------------------------------------------------------------------
def gravedad_eje2(d, P=None):
    if P is None:
        P = armar_portico(d, "2", corte=False, brazo=False)
    vigas = [e for e in P["elementos"] if e["tipo"] == "Viga"]
    out = {}
    for caso, idx in (("CM", 0), ("CV", 1)):
        Q = np.zeros(P["ndof"])
        ws = []
        for e in vigas:
            az = e["nivel"] == NIV
            w = (d["w2_AB_az"] if az else d["w2_AB"]) if e["linea"] == 0 else \
                (d["w2_BC_az"] if az else d["w2_BC"])
            w = w[idx]
            Mf = w * e["L"] ** 2 / 12
            Q[e["cods"][0] - 1] += Mf
            Q[e["cods"][1] - 1] -= Mf
            ws.append(w)
        D = np.linalg.solve(P["K"], Q)
        res = []
        for e, w in zip(vigas, ws):
            ti, tj = D[e["cods"][0] - 1], D[e["cods"][1] - 1]
            L = e["L"]
            k = e["k33"], e["k36"], e["k66"]
            Mi = k[0] * ti + k[1] * tj - w * L ** 2 / 12
            Mj = k[1] * ti + k[2] * tj + w * L ** 2 / 12
            dd = 6 * e["EI"] / L ** 2
            Fyi = -dd * ti - dd * tj + w * L / 2
            res.append(dict(viga=e["ubic"], w=w, L=L, Mizq=Mi, Mcen=Mi + Fyi * L / 2 - w * L ** 2 / 8,
                            Mder=-Mj, Vizq=Fyi))
        # caseta: cargas en nudos B y C del techo 6
        Pcas = d["w_caseta"][idx] * d["LBC"] / 2 + (d["c1_x"] * d["c1_y"] * d["h_caseta"] * d["gamma"]
                                                    if idx == 0 else 0)
        sumR = sum(r["w"] * r["L"] for r in res) + 2 * Pcas
        out[caso] = dict(D=D, vigas=res, sumRy=sumR, P_caseta=Pcas,
                         max_dx_mm=np.max(np.abs(D[:NIV])) * 1000, max_th=np.max(np.abs(D[NIV:])))
    # CM+CV
    Dt = out["CM"]["D"] + out["CV"]["D"]
    out["max_dx_total_mm"] = np.max(np.abs(Dt[:NIV])) * 1000
    out["max_th_total"] = np.max(np.abs(Dt[NIV:]))
    U1 = [1.4 * a["Mizq"] + 1.7 * b["Mizq"] for a, b in zip(out["CM"]["vigas"], out["CV"]["vigas"])]
    U1 += [1.4 * a["Mder"] + 1.7 * b["Mder"] for a, b in zip(out["CM"]["vigas"], out["CV"]["vigas"])]
    U1c = [1.4 * a["Mcen"] + 1.7 * b["Mcen"] for a, b in zip(out["CM"]["vigas"], out["CV"]["vigas"])]
    out["Mneg_U1"] = min(U1)
    out["Mpos_U1"] = max(U1c)
    return out


# ---------------------------------------------------------------------------
# 4. Sismo estático E.030
# ---------------------------------------------------------------------------
def factor_C(T, Tp, TL):
    if T < 0.2 * Tp:
        return 1 + 7.5 * T / Tp
    if T <= Tp:
        return 2.5
    if T < TL:
        return 2.5 * Tp / T
    return 2.5 * Tp * TL / T ** 2


def sismo(d):
    hn = sum(d["h"])
    T = hn / d["CT"]
    C = factor_C(T, d["Tp"], d["TL"])
    R = d["R0"] * d["Ia"] * d["Ip"]
    ZUCS_R = d["Z"] * d["U"] * C * d["S"] / R
    P = np.array(d["P"], dtype=float)
    Ptot = P.sum()
    V = ZUCS_R * Ptot
    k = 1.0 if T <= 0.5 else min(0.75 + 0.5 * T, 2.0)
    hs = list(d["h"]) + [d["h_caseta"]]
    hi = np.cumsum(hs)
    Ph = P * hi ** k
    alfa = Ph / Ph.sum()
    F = alfa * V
    Vi = np.cumsum(F[::-1])[::-1]
    return dict(hn=hn, T=T, C=C, R=R, ZUCS_R=ZUCS_R, C_R=C / R, Ptot=Ptot, V=V, k=k,
                hi=hi, P=P, alfa=alfa, F=F, Vi=Vi, tramo=_tramo(T, d["Tp"], d["TL"]))


def _tramo(T, Tp, TL):
    if T < 0.2 * Tp:
        return "T < 0.2Tp"
    if T <= Tp:
        return "0.2Tp ≤ T ≤ Tp"
    if T < TL:
        return "Tp < T < TL"
    return "T > TL"


# ---------------------------------------------------------------------------
# 5. Análisis pseudotridimensional (hoja 8)
# ---------------------------------------------------------------------------
def posiciones(d):
    yA = np.cumsum([0, d["L12"], d["L23"], d["L34"], d["L45"], d["L56"]])
    pos = {e: dict(dir="X", alfa=0.0, xp=0.0, yp=float(yA[i])) for i, e in enumerate(EJES_X)}
    pos["A"] = dict(dir="Y", alfa=90.0, xp=0.0, yp=0.0)
    pos["B"] = dict(dir="Y", alfa=90.0, xp=d["LAB"], yp=0.0)
    pos["C"] = dict(dir="Y", alfa=90.0, xp=d["LAB"] + d["LBC"], yp=0.0)
    return pos


def pseudo3d(d, sis=None, porticos=None, corte=True, brazo=True):
    if sis is None:
        sis = sismo(d)
    if porticos is None:
        porticos = {e: armar_portico(d, e, corte, brazo) for e in ["1", "2", "3", "A", "B"]}
    F = np.array(sis["F"][:NIV], dtype=float)
    F[-1] += sis["F"][NIV]          # caseta al techo 6
    Vi = np.cumsum(F[::-1])[::-1]
    xcm, ycm = np.array(d["xcm"], float), np.array(d["ycm"], float)
    pos = posiciones(d)
    A, KLs, KT = {}, {}, np.zeros((3 * NIV, 3 * NIV))
    for e, p in pos.items():
        KL = porticos[IGUAL_A.get(e, e)]["KL"]
        ca = round(math.cos(math.radians(p["alfa"])), 10)
        sa = round(math.sin(math.radians(p["alfa"])), 10)
        Am = np.zeros((NIV, 3 * NIV))
        for i in range(NIV):
            Am[i, i] = ca
            Am[i, NIV + i] = sa
            Am[i, 2 * NIV + i] = -(p["yp"] - ycm[i]) * ca + (p["xp"] - xcm[i]) * sa
        A[e], KLs[e] = Am, KL
        KT += Am.T @ KL @ Am
    ix, iy, it = np.arange(NIV), np.arange(NIV, 2 * NIV), np.arange(2 * NIV, 3 * NIV)
    Kxx, Kyy = KT[np.ix_(ix, ix)], KT[np.ix_(iy, iy)]
    dx = np.linalg.solve(Kxx, F)
    QtX = KT[np.ix_(it, ix)] @ dx
    ey = -QtX / F
    dy = np.linalg.solve(Kyy, F)
    QtY = KT[np.ix_(it, iy)] @ dy
    ex = QtY / F
    ycr, xcr = ycm - ey, xcm - ex
    eaX, eaY = 0.05 * d["Ly"], 0.05 * d["Lx"]
    MTx, MTy = -QtX, -QtY
    casos = {}
    for dirn, MT, ea in (("X", MTx, eaX), ("Y", MTy, eaY)):
        for c, sgn in ((1, -1), (2, +1)):
            Q = np.zeros(3 * NIV)
            if dirn == "X":
                Q[ix] = F
            else:
                Q[iy] = F
            Q[it] = MT + sgn * ea * Vi
            casos[(dirn, c)] = dict(Q=Q, D=np.linalg.solve(KT, Q))
    fact = 0.75 * sis["R"]
    h = np.array(d["h"], float)
    res = {}
    for e, p in pos.items():
        r = dict(dir=p["dir"], xp=p["xp"], yp=p["yp"])
        for c in (1, 2):
            dd = A[e] @ casos[(p["dir"], c)]["D"]
            q = KLs[e] @ dd
            drift = fact * np.diff(np.concatenate([[0.0], dd])) / h
            r[f"d{c}"], r[f"q{c}"], r[f"deriva{c}"] = dd, q, drift
            # para mostrar también la respuesta a la otra dirección
            od = "Y" if p["dir"] == "X" else "X"
            r[f"d{c}_otra"] = A[e] @ casos[(od, c)]["D"]
        r["V1"], r["V2"] = r["q1"].sum(), r["q2"].sum()
        r["Vmax"] = max(abs(r["V1"]), abs(r["V2"]))
        r["caso_gob"] = 1 if abs(r["V1"]) >= abs(r["V2"]) else 2
        r["deriva_max"] = float(np.max(np.abs(np.concatenate([r["deriva1"], r["deriva2"]]))))
        r["nivel_max"] = int(np.argmax(np.maximum(np.abs(r["deriva1"]), np.abs(r["deriva2"]))) + 1)
        r["cumple"] = r["deriva_max"] <= d["deriva_lim"]
        res[e] = r
    der_x = max(res[e]["deriva_max"] for e in EJES_X)
    der_y = max(res[e]["deriva_max"] for e in EJES_Y)
    der_piso_x = np.max([np.maximum(abs(res[e]["deriva1"]), abs(res[e]["deriva2"])) for e in EJES_X], axis=0)
    der_piso_y = np.max([np.maximum(abs(res[e]["deriva1"]), abs(res[e]["deriva2"])) for e in EJES_Y], axis=0)
    return dict(F=F, Vi=Vi, xcm=xcm, ycm=ycm, xcr=xcr, ycr=ycr, ex=ex, ey=ey, QtX=QtX, QtY=QtY,
                eaX=eaX, eaY=eaY, MTx=MTx, MTy=MTy, KT=KT, A=A, KL=KLs, casos=casos, res=res,
                pos=pos, deriva_x=der_x, deriva_y=der_y, der_piso_x=der_piso_x,
                der_piso_y=der_piso_y, fact=fact, porticos=porticos,
                sumVx=sum(res[e]["V1"] for e in EJES_X), sumVy=sum(res[e]["V1"] for e in EJES_Y))


# ---------------------------------------------------------------------------
# 6. Diseño de las vigas del eje 2 (hoja 9)
# ---------------------------------------------------------------------------
BARRA_58 = dict(area=1.99, db=1.59)
ESTRIBO_38 = dict(Av=1.42, dbe=0.95)


def diseno_eje2(d, p3, grav=None, P2=None):
    if P2 is None:
        P2 = armar_portico(d, "2", corte=False, brazo=False)
    if grav is None:
        grav = gravedad_eje2(d, P2)
    r2 = p3["res"]["2"]
    caso = r2["caso_gob"]
    q = r2[f"q{caso}"]
    Q = np.zeros(P2["ndof"])
    Q[:NIV] = q
    Ds = np.linalg.solve(P2["K"], Q)
    vigas = [e for e in P2["elementos"] if e["tipo"] == "Viga"]
    fc, fy = d["fc"], d["fy"]
    b, hcm = d["vp_b"] * 100, d["vp_h"] * 100
    dd = hcm - 6
    As_min = 0.7 * math.sqrt(fc) * b * dd / fy
    rho_b = 0.85 * 0.85 * fc / fy * 6000 / (6000 + fy)
    As_max = 0.75 * rho_b * b * dd
    Ab = BARRA_58["area"]
    phi = 0.9

    def As_req(Mu):
        x = max(0.0, 1 - 2 * abs(Mu) * 1e5 / (phi * 0.85 * fc * b * dd ** 2))
        return max(As_min, 0.85 * fc * b * dd / fy * (1 - math.sqrt(x)))

    def Mn(n):
        As = n * Ab
        return As * fy * (dd - As * fy / (0.85 * fc * b) / 2) / 1e5

    Vc = 0.53 * math.sqrt(fc) * b * dd / 1000
    s0 = min(dd / 4, 10 * BARRA_58["db"], 24 * ESTRIBO_38["dbe"], 30)
    smax = dd / 2
    ancho_col = d["c1_x"]
    filas = []
    for i, e in enumerate(vigas):
        cm, cv = grav["CM"]["vigas"][i], grav["CV"]["vigas"][i]
        L = e["L"]
        ti, tj = Ds[e["cods"][0] - 1], Ds[e["cods"][1] - 1]
        MSi = e["k33"] * ti + e["k36"] * tj
        MSd = -(e["k36"] * ti + e["k66"] * tj)
        G = dict(i=cm["Mizq"], c=cm["Mcen"], d=cm["Mder"])
        Vv = dict(i=cv["Mizq"], c=cv["Mcen"], d=cv["Mder"])
        S = dict(i=MSi, c=(MSi + MSd) / 2, d=MSd)

        def combos(p):
            return [1.4 * G[p] + 1.7 * Vv[p], 1.25 * (G[p] + Vv[p]) + S[p], 1.25 * (G[p] + Vv[p]) - S[p],
                    0.9 * G[p] + S[p], 0.9 * G[p] - S[p]]
        Mu_neg_i, Mu_pos_i = min(combos("i")), max([0] + combos("i"))
        Mu_pos_c = max(combos("c"))
        Mu_neg_d, Mu_pos_d = min(combos("d")), max([0] + combos("d"))
        Mu_max = max(abs(Mu_neg_i), abs(Mu_neg_d), Mu_pos_c)
        wcm, wcv = cm["w"], cv["w"]

        def cortes(signo):
            vals = []
            for (a, bwv, cS) in ((1.4, 1.7, 0), (1.25, 1.25, 1), (1.25, 1.25, -1), (0.9, 0, 1), (0.9, 0, -1)):
                Mi = a * G["i"] + bwv * Vv["i"] + cS * S["i"]
                Md = a * G["d"] + bwv * Vv["d"] + cS * S["d"]
                vals.append(abs(signo * (a * wcm + bwv * wcv) * L / 2 + (Md - Mi) / L))
            return max(vals)
        Vu_i, Vu_d = cortes(+1), cortes(-1)
        As_i, As_d = As_req(Mu_neg_i), As_req(Mu_neg_d)
        As_c = max(As_req(Mu_pos_c), As_req(Mu_pos_i), As_req(Mu_pos_d), As_i / 3, As_d / 3)
        n_i, n_c, n_d = (max(2, math.ceil(As / Ab - 1e-12)) for As in (As_i, As_c, As_d))
        Mn_i, Mn_c, Mn_d = Mn(n_i), Mn(n_c), Mn(n_d)
        Ln = L - ancho_col
        Vu_an = max(Vu_i, Vu_d)
        Vu_cap = max(Mn_i + Mn_c, Mn_c + Mn_d) / Ln + 1.25 * (wcm + wcv) * Ln / 2
        Vu = max(Vu_an, Vu_cap)
        Vs = max(0.0, Vu / 0.85 - Vc)
        s_calc = smax if Vs == 0 else ESTRIBO_38["Av"] * fy * dd / (Vs * 1000)
        s_conf = math.floor(min(s_calc, s0) / 2.5) * 2.5
        s_resto = math.floor(min(s_calc, smax) / 2.5) * 2.5
        n_conf = math.ceil((2 * hcm - 5) / s_conf - 1e-9)
        filas.append(dict(viga=f"V{i+1} ({e['ubic'].replace('techo ', 'T')})", L=L, wcm=wcm, wcv=wcv,
                          G=G, CV=Vv, S=S, Mu_neg_i=Mu_neg_i, Mu_pos_i=Mu_pos_i, Mu_pos_c=Mu_pos_c,
                          Mu_neg_d=Mu_neg_d, Mu_pos_d=Mu_pos_d, Mu_max=Mu_max, Vu_i=Vu_i, Vu_d=Vu_d,
                          Vu_max=Vu_an, As_i=As_i, As_c=As_c, As_d=As_d, n_i=n_i, n_c=n_c, n_d=n_d,
                          Mn_i=Mn_i, Mn_c=Mn_c, Mn_d=Mn_d, cumple_As=max(n_i, n_c, n_d) * Ab <= As_max,
                          Ln=Ln, Vu_cap=Vu_cap, Vu=Vu, Vs=Vs,
                          cumple_Vs=Vs <= 2.1 * math.sqrt(fc) * b * dd / 1000,
                          s_calc=s_calc, s_conf=s_conf, s_resto=s_resto, n_conf=n_conf,
                          distrib=f"1@5, {n_conf}@{_fmt(s_conf)}, resto@{_fmt(s_resto)} cm"))
    icrit = int(np.argmax([f["Mu_max"] for f in filas]))
    return dict(caso=caso, q=q, Ds=Ds, filas=filas, icrit=icrit, As_min=As_min, As_max=As_max,
                rho_b=rho_b, d=dd, b=b, h=hcm, Vc=Vc, s0=s0, smax=smax)


def _fmt(x):
    return f"{x:g}"


def diagrama_viga(f, n=61):
    """M(x) de cada estado y combinación para la viga f (salida de diseno_eje2)."""
    L = f["L"]
    x = np.linspace(0, L, n)

    def M(Mi, Md, w):
        return Mi + (Md - Mi) * x / L + w * x * (L - x) / 2
    CM = M(f["G"]["i"], f["G"]["d"], f["wcm"])
    CV = M(f["CV"]["i"], f["CV"]["d"], f["wcv"])
    S = M(f["S"]["i"], f["S"]["d"], 0.0)
    comb = {"U1 = 1.4CM+1.7CV": 1.4 * CM + 1.7 * CV,
            "U2 = 1.25(CM+CV)+S": 1.25 * (CM + CV) + S, "U3 = 1.25(CM+CV)−S": 1.25 * (CM + CV) - S,
            "U4 = 0.9CM+S": 0.9 * CM + S, "U5 = 0.9CM−S": 0.9 * CM - S}
    arr = np.array(list(comb.values()))
    return dict(x=x, CM=CM, CV=CV, S=S, comb=comb, env_max=arr.max(0), env_min=arr.min(0))


# ---------------------------------------------------------------------------
# 7. Diseño del muro PL-2 (hoja 10)
# ---------------------------------------------------------------------------
C_FRACC = [0.03, 0.05, 0.07, 0.09, 0.11, 0.13, 0.16, 0.19, 0.22, 0.26, 0.30, 0.35, 0.40, 0.47,
           0.55, 0.65, 0.75, 0.90, 1.05, 1.25, 1.6]


def interaccion_muro(t, Lw, fc, fy, filas=4, A_barra=5.1, A_malla=1.42):
    Lcm, tcm = Lw * 100, t * 100
    y = [5.0, 12.5, 20.0, 27.5] + [35 + k * (Lcm - 70) / 4 for k in range(5)] + \
        [Lcm - 27.5, Lcm - 20.0, Lcm - 12.5, Lcm - 5.0]
    nucleo = [2 * A_barra if filas >= k else 0 for k in (1, 2, 3, 4)]
    As = nucleo + [A_malla] * 5 + nucleo[::-1]
    y, As = np.array(y), np.array(As)
    As_tot = As.sum()
    Ag = tcm * Lcm
    Po = (0.85 * fc * (Ag - As_tot) + As_tot * fy) / 1000
    phiPn_max = 0.8 * 0.7 * Po
    pts = [dict(c=None, Pn=-As_tot * fy / 1000, Mn=0.0, phi=0.9)]
    for fr in C_FRACC:
        c = fr * Lcm
        a = min(0.85 * c, Lcm)
        Cc = 0.85 * fc * a * tcm / 1000
        fs = np.clip(6000 * (c - y) / c, -fy, fy)
        Pn = Cc + (As * fs).sum() / 1000
        Mn = Cc * (Lcm / 2 - a / 2) / 100 + (As * fs * (Lcm / 2 - y)).sum() / 1e5
        et = 0.003 * (y.max() - c) / c
        phi = 0.7 if et <= 0.002 else (0.9 if et >= 0.005 else 0.7 + 0.2 * (et - 0.002) / 0.003)
        pts.append(dict(c=c, Pn=Pn, Mn=Mn, phi=phi))
    pts.append(dict(c=None, Pn=Po, Mn=0.0, phi=0.7))
    for p in pts:
        p["phiPn"] = min(p["phi"] * p["Pn"], phiPn_max) if p["c"] is not None else (
            p["phi"] * p["Pn"] if p["Pn"] < 0 else phiPn_max)
        p["phiMn"] = p["phi"] * p["Mn"]
    return dict(y=y, As=As, As_tot=As_tot, Ag=Ag, rho=As_tot / Ag, Po=Po, phiPn_max=phiPn_max,
                pts=pts, barras_nucleo=2 * filas)


def phiMn_a(Pu, inter):
    W = np.array([p["phiPn"] for p in inter["pts"]])
    X = np.array([p["phiMn"] for p in inter["pts"]])
    # MATCH(...,1) sobre W ascendente + interpolación lineal (igual que Excel)
    k = int(np.searchsorted(W, Pu, side="right") - 1)
    k = min(max(k, 0), len(W) - 2)
    return X[k] + (X[k + 1] - X[k]) * (Pu - W[k]) / (W[k + 1] - W[k])


def diseno_muro(d, p3, P1=None, filas=4):
    if P1 is None:
        P1 = p3["porticos"]["1"]
    r1 = p3["res"]["1"]
    caso = r1["caso_gob"]
    dl = r1[f"d{caso}"]
    th = giros_condensados(P1, dl)
    placas = [e for e in P1["elementos"] if e["tipo"] == "Placa"]
    pisos = []
    for e in placas:
        n = e["nivel"]
        Di = dl[n - 2] if n > 1 else 0.0
        Ti = th[P1["cod_theta"](n - 1, 1) - NIV - 1] if n > 1 else 0.0
        Ds_ = dl[n - 1]
        Ts = th[P1["cod_theta"](n, 1) - NIV - 1]
        V = abs(e["k1"] * Di + e["k2"] * Ti - e["k1"] * Ds_ + e["k2"] * Ts)
        Mb = abs(e["k2"] * Di + e["k3"] * Ti - e["k2"] * Ds_ + e["k4"] * Ts)
        pisos.append(dict(piso=n, h=e["L"], k1=e["k1"], k2=e["k2"], k3=e["k3"], k4=e["k4"], Di=Di,
                          Ti=Ti, Ds=Ds_, Ts=Ts, V=V, Mb=Mb))
    Vport = r1[f"V{caso}"]
    t, Lw, fc, fy = d["t_pl"], d["L_pl2"], d["fc"], d["fy"]
    hw = sum(d["h"])
    PCM, PCV = d["P_B1"]
    Vua, Mua = pisos[0]["V"], pisos[0]["Mb"]
    Pu1, Pu2, Pu0 = 1.25 * (PCM + PCV), 0.9 * PCM, 1.4 * PCM + 1.7 * PCV
    inter = interaccion_muro(t, Lw, fc, fy, filas=filas)
    chk = [dict(comb="1.25(CM+CV) ± S", Pu=Pu1, Mu=Mua), dict(comb="0.9CM ± S", Pu=Pu2, Mu=Mua),
           dict(comb="1.4CM + 1.7CV", Pu=Pu0, Mu=0.0)]
    for c in chk:
        c["phiMn"] = phiMn_a(c["Pu"], inter)
        c["cumple"] = c["Mu"] <= c["phiMn"]
    tcm, Lcm = t * 100, Lw * 100
    sigma = Pu1 * 1000 / (tcm * Lcm) + Mua * 1e5 * (Lcm / 2) / (tcm * Lcm ** 3 / 12)
    borde = sigma >= 0.2 * fc
    Acw = tcm * Lcm
    rel = hw / Lw
    alfa_c = 0.53 if rel >= 2 else (0.8 if rel <= 1.5 else 0.8 - (0.8 - 0.53) * (rel - 1.5) / 0.5)
    R = d["R0"] * d["Ia"] * d["Ip"]
    Mn1 = chk[0]["phiMn"] / 0.9
    factor = min(R, max(1.0, Mn1 / Mua))
    Vu = Vua * factor
    Vc = alfa_c * math.sqrt(fc) * Acw / 1000
    Vs = max(0.0, Vu / 0.85 - Vc)
    Vnmax = 2.6 * math.sqrt(fc) * Acw / 1000
    rho_h = max(0.0025, Vs * 1000 / (Acw * fy))
    rho_v = max(0.0025, 0.0025 + 0.5 * (2.5 - rel) * (rho_h - 0.0025))
    s_h = math.floor(min(1.42 / (rho_h * tcm), 3 * tcm, 40) / 2.5) * 2.5
    s_v = math.floor(min(1.42 / (rho_v * tcm), 3 * tcm, 40) / 2.5) * 2.5
    return dict(caso=caso, d=dl, theta=th, pisos=pisos, Vport=Vport, pct=pisos[0]["V"] / abs(Vport),
                PCM=PCM, PCV=PCV, Pu1=Pu1, Pu2=Pu2, Pu0=Pu0, Vua=Vua, Mua=Mua, inter=inter,
                chk=chk, sigma=sigma, borde=borde, Acw=Acw, alfa_c=alfa_c, Mn1=Mn1, factor=factor,
                Vu=Vu, Vc=Vc, Vs=Vs, Vnmax=Vnmax, cumple_Vn=Vu / 0.85 <= Vnmax, rho_h=rho_h,
                rho_v=rho_v, s_h=s_h, s_v=s_v, t=t, Lw=Lw, hw=hw)


# ---------------------------------------------------------------------------
# 8. Ejemplo de clase (hoja 6): pórtico de 1 piso con 2 placas y 1 columna
# ---------------------------------------------------------------------------
CLASE_KL = {(1, 1): 569.72, (0, 1): 785.32, (1, 0): 545.96, (0, 0): 744.93}  # t/cm


def ejemplo_clase(corte=1, brazo=1):
    E, G, h = 2170000.0, 0.4 * 2170000.0, 2.95
    els = [("Placa B 0.25×2.20", 0.25, 2.20, True, 2), ("Placa C 0.25×1.40", 0.25, 1.40, True, 3),
           ("Columna E 0.25×0.25", 0.25, 0.25, False, 4)]
    K = np.zeros((4, 4))
    filas = []
    for nom, b, hh, pl, cod in els:
        k = k_columna(E, G, b, hh, h, placa=pl, corte=bool(corte))
        km = np.array([[k["k1"], -k["k2"]], [-k["k2"], k["k3"]]])
        _ensamblar(K, km, [1, cod])
        filas.append(dict(elem=nom, tipo="Columna", a=0, b=0, L=h, phi=k["phi"], k1=k["k1"], k2=k["k2"],
                          k3=k["k3"], k4=k["k4"]))
    for nom, Le, a, bb, ci, cj in (("Viga B–C", 6.8, 1.1, 0.7, 2, 3), ("Viga C–E", 5.825, 0.7, 0.0, 3, 4)):
        a, bb = a * brazo, bb * brazo
        Lc = Le - a - bb  # sin brazo la viga va de eje a eje
        k = k_viga_brazo(E, 0.25, 0.50, Lc, a, bb)
        km = np.array([[k["k33"], k["k36"]], [k["k36"], k["k66"]]])
        _ensamblar(K, km, [ci, cj])
        filas.append(dict(elem=nom, tipo="Viga", a=a, b=bb, L=Lc, phi=0.0, k1=k["k33"], k2=k["k36"],
                          k3=k["k66"], k4=None))
    KL = K[0, 0] - K[0, 1:] @ np.linalg.solve(K[1:, 1:], K[1:, 0])
    return dict(K=K, KL=KL, KL_cm=KL / 100, filas=filas, clase=CLASE_KL[(corte, brazo)])


# ---------------------------------------------------------------------------
# 9. Todo el edificio de una vez
# ---------------------------------------------------------------------------
def analizar(d, corte=True, brazo=True):
    sis = sismo(d)
    porticos = {e: armar_portico(d, e, corte, brazo) for e in ["1", "2", "3", "A", "B"]}
    p3 = pseudo3d(d, sis, porticos, corte, brazo)
    P2 = armar_portico(d, "2", corte=False, brazo=False)
    grav = gravedad_eje2(d, P2)
    dv = diseno_eje2(d, p3, grav, P2)
    dm = diseno_muro(d, p3, porticos["1"])
    return dict(d=d, sis=sis, porticos=porticos, p3=p3, grav=grav, dv=dv, dm=dm)


def modificar(d, **cambios):
    """Copia de los datos con cambios; ajusta el peso por nivel si cambian secciones."""
    d2 = copy.deepcopy(d)
    ajustar = cambios.pop("ajustar_peso", True)
    d2.update(cambios)
    if ajustar:
        g = d["gamma"]
        dA = (d["n_pl1"] * d["t_pl"] * (d2["L_pl1"] - d["L_pl1"]) +
              d["n_pl2"] * d["t_pl"] * (d2["L_pl2"] - d["L_pl2"]) +
              d["n_pl3"] * d["t_pl"] * (d2["L_pl3"] - d["L_pl3"]) +
              d["n_c1"] * (d2["c1_x"] * d2["c1_y"] - d["c1_x"] * d["c1_y"]) +
              d["n_c2"] * (d2["c2_x"] * d2["c2_y"] - d["c2_x"] * d["c2_y"]))
        P = list(d["P"])
        for i in range(NIV):
            P[i] += g * dA * d["h"][i]
        d2["P"] = P
    return d2
