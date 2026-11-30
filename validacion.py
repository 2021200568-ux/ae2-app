"""Tabla app vs. Excel: cada resultado del motor contra el valor guardado en el Excel."""
from __future__ import annotations

import numpy as np

import motor

TOL = 0.001  # 0.1 %


def _fila(grupo, nombre, app, excel, unidad="", tol=TOL, abs_tol=1e-9):
    if isinstance(excel, str) or isinstance(app, str):
        ok = str(app).strip() == str(excel).strip()
        dif = None
    else:
        app, excel = float(app), float(excel)
        dif = (app / excel - 1) if abs(excel) > 1e-12 else app - excel
        ok = abs(app - excel) <= max(abs_tol, tol * abs(excel))
    return dict(Grupo=grupo, Resultado=nombre, App=app, Excel=excel, Unidad=unidad,
                Diferencia=dif, Estado="CUMPLE" if ok else "NO CUMPLE")


def tabla(x: dict, R: dict):
    """x: celdas leídas por lector.leer_excel; R: salida de motor.analizar (caso base)."""
    S, MR, P51, PL, RL, P3, DV, DM = (x[k] for k in ("sismo", "mr", "p51", "placas", "rl", "p3d", "dv", "dm"))
    sis, p3, grav, dv, dm = R["sis"], R["p3"], R["grav"], R["dv"], R["dm"]
    f = []
    # --- sismo
    f.append(_fila("Sismo E.030", "Periodo T = hn/CT", sis["T"], S["D191"], "s"))
    f.append(_fila("Sismo E.030", "Factor C", sis["C"], S["H217"]))
    f.append(_fila("Sismo E.030", "R = R0·Ia·Ip", sis["R"], S["D245"]))
    f.append(_fila("Sismo E.030", "ZUCS/R", sis["ZUCS_R"], S["D284"]))
    f.append(_fila("Sismo E.030", "Cortante basal V", sis["V"], S["H285"], "t"))
    for i in range(7):
        f.append(_fila("Sismo E.030", f"F{i+1} ({'caseta' if i == 6 else 'piso ' + str(i+1)})",
                       sis["F"][i], S[f"K{297+i}"], "t"))
    # --- método directo eje 2 (hoja 5.1)
    f.append(_fila("Pórtico eje 2 (5.1)", "Máx |Δx| CM", grav["CM"]["max_dx_mm"], P51["E258"], "mm"))
    f.append(_fila("Pórtico eje 2 (5.1)", "Máx |θ| CM", grav["CM"]["max_th"], P51["J258"], "rad"))
    f.append(_fila("Pórtico eje 2 (5.1)", "Máx |Δx| CM+CV", grav["max_dx_total_mm"], P51["E259"], "mm"))
    f.append(_fila("Pórtico eje 2 (5.1)", "Máx |θ| CM+CV", grav["max_th_total"], P51["J259"], "rad"))
    f.append(_fila("Pórtico eje 2 (5.1)", "Σ Ry CM", grav["CM"]["sumRy"], P51["E365"], "t"))
    f.append(_fila("Pórtico eje 2 (5.1)", "Σ Ry CV", grav["CV"]["sumRy"], P51["H365"], "t"))
    f.append(_fila("Pórtico eje 2 (5.1)", "M− máx U1 vigas", grav["Mneg_U1"], P51["E387"], "t·m"))
    f.append(_fila("Pórtico eje 2 (5.1)", "M+ máx U1 vigas", grav["Mpos_U1"], P51["J387"], "t·m"))
    KL2 = R["porticos"]["2"]["KL"]
    cols = "DEGHIK"
    for i in range(6):
        for j in range(6):
            if j >= i:
                f.append(_fila("[K_L] eje 2 (hoja 5)", f"K{i+1}{j+1}", KL2[i, j], MR[f"{cols[j]}{284+i}"],
                               "t/m", abs_tol=0.01))
    PA = motor.armar_portico(R["d"], "A12", corte=False, brazo=False)
    for i in range(6):
        f.append(_fila("[K_L] eje A tramo 1–2 (5.2)", f"K{i+1}{i+1}", PA["KL"][i, i], MR[f"{cols[i]}{398+i}"], "t/m"))
    # --- placas y brazo rígido: ejemplo de clase
    for k, (c, b) in enumerate(((1, 1), (0, 1), (1, 0), (0, 0))):
        ej = motor.ejemplo_clase(c, b)
        f.append(_fila("Clase: corte / brazo (hoja 6)", f"Caso {k+1} (corte={c}, brazo={b})",
                       ej["KL_cm"], PL[f"D{193+k}"], "t/cm"))
        f.append(_fila("Clase: corte / brazo (hoja 6)", f"Caso {k+1} vs. resultado de clase",
                       ej["KL_cm"], ej["clase"], "t/cm", tol=0.005))
    refA = {(0, 1): (48068, "D203"), (1, 0): (38851, "D204"), (0, 0): (46479, "D205")}
    for (c, b), (val, cel) in refA.items():
        KA = motor.armar_portico(R["d"], "A", bool(c), bool(b))["KL"][0, 0]
        f.append(_fila("Clase: corte / brazo (hoja 6)", f"Eje A · K11 con corte={c}, brazo={b}",
                       KA, PL.get(cel, val), "t/m", tol=0.0005))
    # --- rigidez lateral de los 9 pórticos (hoja 7)
    ejes = ["1", "2", "3", "4", "5", "6", "A", "B", "C"]
    colr = "GHIKLM"
    for r, e in enumerate(ejes):
        KL = R["porticos"][motor.IGUAL_A.get(e, e)]["KL"]
        for i in range(6):
            f.append(_fila("[K_L] 9 pórticos (hoja 7)", f"Eje {e} · K{i+1}{i+1}", KL[i, i], RL[f"{colr[i]}{532+r}"], "t/m"))
        f.append(_fila("[K_L] 9 pórticos (hoja 7)", f"Eje {e} · Σ fila 1", KL[0].sum(), RL[f"N{532+r}"], "t/m"))
    # --- pseudotridimensional (hoja 8)
    for i in range(6):
        f.append(_fila("Pseudo-3D: CR (hoja 8)", f"YCR techo {i+1}", p3["ycr"][i], P3[f"G{202+i}"], "m"))
        f.append(_fila("Pseudo-3D: CR (hoja 8)", f"XCR techo {i+1}", p3["xcr"][i], P3[f"L{202+i}"], "m"))
    for r, e in enumerate(ejes):
        re = p3["res"][e]
        f.append(_fila("Pseudo-3D: pórticos (hoja 8)", f"Eje {e} · deriva máx.", re["deriva_max"], P3[f"E{333+r}"]))
        f.append(_fila("Pseudo-3D: pórticos (hoja 8)", f"Eje {e} · V base caso 1", re["V1"], P3[f"I{333+r}"], "t", abs_tol=1e-6))
        f.append(_fila("Pseudo-3D: pórticos (hoja 8)", f"Eje {e} · V base caso 2", re["V2"], P3[f"J{333+r}"], "t", abs_tol=1e-6))
    f.append(_fila("Pseudo-3D: pórticos (hoja 8)", "Deriva máx. sismo X", p3["deriva_x"], P3["D345"]))
    f.append(_fila("Pseudo-3D: pórticos (hoja 8)", "Deriva máx. sismo Y", p3["deriva_y"], P3["D346"]))
    # --- diseño vigas eje 2 (hoja 9)
    for i, fv in enumerate(dv["filas"]):
        r = 82 + i
        g = f"Diseño vigas eje 2 (hoja 9)"
        f.append(_fila(g, f"{fv['viga']} · Mu− izq", fv["Mu_neg_i"], DV[f"D{r}"], "t·m", abs_tol=1e-6))
        f.append(_fila(g, f"{fv['viga']} · Mu+ centro", fv["Mu_pos_c"], DV[f"F{r}"], "t·m", abs_tol=1e-6))
        f.append(_fila(g, f"{fv['viga']} · Mu− der", fv["Mu_neg_d"], DV[f"G{r}"], "t·m", abs_tol=1e-6))
        f.append(_fila(g, f"{fv['viga']} · Vu máx", fv["Vu_max"], DV[f"L{r}"], "t"))
        r2 = 143 + i
        f.append(_fila(g, f"{fv['viga']} · barras sup. izq / inf. / sup. der",
                       f"{fv['n_i']} / {fv['n_c']} / {fv['n_d']}",
                       f"{DV[f'G{r2}']} / {DV[f'H{r2}']} / {DV[f'I{r2}']}"))
        r3 = 168 + i
        f.append(_fila(g, f"{fv['viga']} · Vu diseño", fv["Vu"], DV[f"G{r3}"], "t"))
        f.append(_fila(g, f"{fv['viga']} · estribos", fv["distrib"], DV[f"M{r3}"]))
    f.append(_fila("Diseño vigas eje 2 (hoja 9)", "Viga crítica (n°)", dv["icrit"] + 1, DV["D95"]))
    # --- muro PL-2 (hoja 10)
    g = "Diseño muro PL-2 (hoja 10)"
    for i, p in enumerate(dm["pisos"]):
        f.append(_fila(g, f"Piso {i+1} · V placa", p["V"], DM[f"M{62+i}"], "t"))
        f.append(_fila(g, f"Piso {i+1} · M base", p["Mb"], DM[f"N{62+i}"], "t·m"))
    f.append(_fila(g, "% del cortante que toma la placa", dm["pct"], DM["H69"]))
    f.append(_fila(g, "Pu1 = 1.25(CM+CV)", dm["Pu1"], DM["D77"], "t"))
    f.append(_fila(g, "As total", dm["inter"]["As_tot"], DM["L84"], "cm²"))
    f.append(_fila(g, "Po", dm["inter"]["Po"], DM["H85"], "t"))
    for k, c in enumerate(dm["chk"]):
        f.append(_fila(g, f"φMn a Pu ({c['comb']})", c["phiMn"], DM[f"F{121+k}"], "t·m"))
    for k, p in enumerate(dm["inter"]["pts"]):
        f.append(_fila(g, f"Diagrama: punto {k+1} · φPn", p["phiPn"], DM[f"W{96+k}"], "t", abs_tol=1e-6))
        f.append(_fila(g, f"Diagrama: punto {k+1} · φMn", p["phiMn"], DM[f"X{96+k}"], "t·m", abs_tol=1e-6))
    f.append(_fila(g, "σ borde = Pu/Ag + Mu·c/Ig", dm["sigma"], DM["D146"], "kg/cm²"))
    f.append(_fila(g, "Elementos de borde",
                   "Requiere elementos de borde" if dm["borde"] else "No requiere", DM["K146"]))
    f.append(_fila(g, "Vu diseño", dm["Vu"], DM["L153"], "t"))
    f.append(_fila(g, "Vc", dm["Vc"], DM["D154"], "t"))
    f.append(_fila(g, "ρh", dm["rho_h"], DM["H155"]))
    f.append(_fila(g, "s horizontal", dm["s_h"], DM["D156"], "cm"))
    f.append(_fila(g, "s vertical", dm["s_v"], DM["H156"], "cm"))
    return f
