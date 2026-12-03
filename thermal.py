import math
from rules import MATERIALS, TK_MAX_SHELL_P, check_table11, format_tu_name, get_prelim_k
from fluids import get_props

def lmtd_ft(t1i, t1o, t2i, t2o, z, flow="counter"):
    if flow == "co":
        dt1, dt2 = max(t1i - t2i, 1e-6), max(t1o - t2o, 1e-6)
        dtb, dtm = max(dt1, dt2), min(dt1, dt2)
        lmtd = dtb if abs(dtb - dtm) < 1e-4 else (dtb - dtm) / math.log(dtb / dtm)
        return lmtd, 1.0, dict(dt1=dt1, dt2=dt2, dtb=dtb, dtm=dtm, P=0.0, R=0.0)
    dt1, dt2 = max(t1i - t2o, 1e-6), max(t1o - t2i, 1e-6)
    dtb, dtm = max(dt1, dt2), min(dt1, dt2)
    lmtd = dtb if abs(dtb - dtm) < 1e-4 else (dtb - dtm) / math.log(dtb / dtm)
    if z == 1:
        return lmtd, 1.0, dict(dt1=dt1, dt2=dt2, dtb=dtb, dtm=dtm, P=0.0, R=0.0)
    P, R = (t2o - t2i) / (t1i - t2i), (t1i - t1o) / (t2o - t2i)
    eta = math.sqrt(R * R + 1.0)
    if P >= 2.0 / (1.0 + R + eta) - 1e-4:
        return lmtd, 0.0, dict(dt1=dt1, dt2=dt2, dtb=dtb, dtm=dtm, P=P, R=R)
    dlt = (1.0 - P)/P if abs(R - 1.0) < 1e-5 else (R - 1.0)/math.log((1.0 - P)/(1.0 - R*P))
    den = math.log((2.0 - P * (1.0 + R - eta)) / (2.0 - P * (1.0 + R + eta)))
    ft = max(0.0, min(1.0, (eta / dlt) / den if den > 0 else 0.0))
    return lmtd, ft, dict(dt1=dt1, dt2=dt2, dtb=dtb, dtm=dtm, P=P, R=R)

def refine_mean_temps(p, t1i, t1o, t2i, t2o, dtb, dtm, dt_eff):
    ratio = dtb / max(dtm, 1e-6)
    dt_hot, dt_cold = abs(t1i - t1o), abs(t2o - t2i)
    if ratio <= 2.0:
        tm1, tm2, rule = 0.5 * (t1i + t1o), 0.5 * (t2i + t2o), "arith"
    elif dt_hot <= dt_cold:
        tm1 = 0.5 * (t1i + t1o)
        tm2, rule = tm1 - dt_eff, "lmtd_cold"
    else:
        tm2 = 0.5 * (t2i + t2o)
        tm1, rule = tm2 + dt_eff, "lmtd_hot"
    pr1 = get_props(p["fl1"], tm1, float(p.get("pop1", 0.6)), float(p.get("c1", 30))) if p.get("fl1") else dict(rho=p["rho1"], cp=p["cp1"], mu=p["mu1"], k=p["k1"])
    pr2 = get_props(p["fl2"], tm2, float(p.get("pop2", 0.6)), float(p.get("c2", 30))) if p.get("fl2") else dict(rho=p["rho2"], cp=p["cp2"], mu=p["mu2"], k=p["k2"])
    return tm1, tm2, ratio, rule, pr1, pr2

def screen_prelim_re(Gt, rhot, mut, din, F_est):
    from catalog import CATALOG
    tiers = []
    chosen_re, chosen_nz, chosen_w = 2300, None, 0.0
    for re_t in (15000, 10000, 2300):
        w_p = (re_t * mut) / (rhot * din)
        nz_p = (4.0 * Gt) / (math.pi * (din ** 2) * rhot * w_p)
        hits = [x for x in CATALOG if 0.5 * F_est <= x["F"] <= 2.5 * F_est and (x["N"] / x["z"]) <= nz_p * 1.15]
        tiers.append(dict(re=re_t, w=round(w_p, 3), nz=round(nz_p, 1), count=len(hits)))
        if hits and chosen_nz is None:
            chosen_re, chosen_nz, chosen_w = re_t, nz_p, w_p
    if chosen_nz is None:
        w_p = (2300 * mut) / (rhot * din)
        chosen_nz, chosen_w = (4.0 * Gt) / (math.pi * (din ** 2) * rhot * w_p), w_p
    return dict(re=chosen_re, w=chosen_w, nz=chosen_nz, tiers=tiers)
def calc_hydraulics_and_k(u, p, G1, t1i, t1o, G2, t2i, t2o, dt_eff=None, dt_info=None):
    dtb = dt_info["dtb"] if dt_info else max(abs(t1i - t2o), abs(t1o - t2i), 1.0)
    dtm = dt_info["dtm"] if dt_info else max(min(abs(t1i - t2o), abs(t1o - t2i)), 1.0)
    dt_use = dt_eff if dt_eff is not None else (dtb if abs(dtb - dtm) < 1e-4 else (dtb - dtm) / math.log(dtb / dtm))
    tm1, tm2, dt_ratio, tm_rule, pr1, pr2 = refine_mean_temps(p, t1i, t1o, t2i, t2o, dtb, dtm, dt_use)

    if p["hot_side"] == "tube":
        Gt, tti, tto, tmt, rhot, cpt, mut, kt, rft = G1, t1i, t1o, tm1, pr1["rho"], pr1["cp"], pr1["mu"], pr1["k"], p["rf1"]
        Gs, tsi, tso, tms, rhos, cps, mus, ks, rfs = G2, t2i, t2o, tm2, pr2["rho"], pr2["cp"], pr2["mu"], pr2["k"], p["rf2"]
        flt, fls, pt_op, ps_op, ct, cs = p.get("fl1",""), p.get("fl2",""), p.get("pop1",0.6), p.get("pop2",0.6), p.get("c1",30), p.get("c2",30)
    else:
        Gs, tsi, tso, tms, rhos, cps, mus, ks, rfs = G1, t1i, t1o, tm1, pr1["rho"], pr1["cp"], pr1["mu"], pr1["k"], p["rf1"]
        Gt, tti, tto, tmt, rhot, cpt, mut, kt, rft = G2, t2i, t2o, tm2, pr2["rho"], pr2["cp"], pr2["mu"], pr2["k"], p["rf2"]
        fls, flt, ps_op, pt_op, cs, ct = p.get("fl1",""), p.get("fl2",""), p.get("pop1",0.6), p.get("pop2",0.6), p.get("c1",30), p.get("c2",30)

    dyt_eff = int(p["dy_tube"]) if p.get("dy_tube") else u["dyt"]
    dys_eff = int(p["dy_shell"]) if p.get("dy_shell") else u["dys"]
    dout, din, L, z = u["dt"] / 1000.0, (u["dt"] - 2 * u["w"]) / 1000.0, u["L"], u["z"]

    wt = Gt / (rhot * u["At"])
    Ret, Prt = rhot * wt * din / mut, cpt * mut / kt
    if Ret >= 2300:
        Nut0 = 0.023 * (Ret ** 0.8) * (Prt ** 0.4)
        lf = 0.25 * (math.log10(0.2e-3 / (3.7 * din) + (6.81 / Ret) ** 0.9)) ** -2
    else:
        gz = Ret * Prt * (din / L)
        Nut0, lf = (1.61 * (gz ** (1.0 / 3.0)) if gz > 12 else 3.66), 64.0 / max(Ret, 1.0)
    wtn = 4.0 * Gt / (math.pi * (dyt_eff / 1000.0) ** 2 * rhot)
    dpt_tr = lf * (L * z / din) * (rhot * wt ** 2 / 2.0)
    dpt_loc = (2.5 * (z - 1) + 2.0 * z) * (rhot * wt ** 2 / 2.0)
    dpt_noz = 3.0 * (rhot * wtn ** 2 / 2.0)
    dpt = dpt_tr + dpt_loc + dpt_noz

    ws = Gs / (rhos * u["Ac"])
    Res, Prs = rhos * ws * dout / mus, cps * mus / ks
    wsn = 4.0 * Gs / (math.pi * (dys_eff / 1000.0) ** 2 * rhos)
    mr = u["nr"] if p["use_tu_rows"] else math.ceil(math.sqrt((u["N"] - 1)/3.0 + 0.25))

    if p["method"] == "dytnerskiy":
        Nus0 = 0.24*(Res**0.6)*(Prs**0.36) if Res >= 1000 else 0.34*(Res**0.5)*(Prs**0.36)
        dps_bun = (3.0*mr*(u["nb"]+1)/(max(Res,10.0)**0.2))*(rhos*ws**2/2.0)
        dps_baf = 1.5*u["nb"]*(rhos*ws**2/2.0)
        dps_noz = 3.0*(rhos*wsn**2/2.0)
        dps = dps_bun + dps_baf + dps_noz
    else:
        Nus0 = 0.27 * (Res ** 0.63) * (Prs ** 0.36)
        rlm, rs, Jc, Js = 0.18, 0.35, 1.02, 0.92
        Jl = 0.44 * (1.0 - rs) + (1.0 - 0.44 * (1.0 - rs)) * math.exp(-2.2 * rlm)
        Fbp = 0.14 + (0.04 if z > 1 else 0.0)
        Jb = math.exp(-1.35 * Fbp)
        Jr = 1.0 if Res >= 100 else (10.0 / max(mr * (u["nb"] + 1), 1)) ** 0.18
        Nus0 *= Jc * Jl * Jb * Js * Jr
        dpbi = 4.0 * (0.35 * (Res ** -0.2)) * mr * (rhos * ws ** 2 / 2.0)
        Rl, Rb = math.exp(-1.33 * (1.0 + rs) * (rlm ** 0.8)), math.exp(-3.7 * Fbp)
        ww = Gs / (rhos * math.sqrt(u["Ac"] * u["Aw"]))
        dpw = (2.0 + 0.6 * mr) * (rhos * ww ** 2 / 2.0) * Rl
        dps_bun, dps_baf, dps_noz = (u["nb"]-1)*dpbi*Rb*Rl, u["nb"]*dpw + 2.0*dpbi*Rb*0.92, 3.0*(rhos*wsn**2/2.0)
        dps = dps_bun + dps_baf + dps_noz
    at0, as0 = Nut0 * kt / din, Nus0 * ks / dout
    _, k_wall, _ = MATERIALS.get(p["mat"], ("", 45.0, 1.0))
    rm_th, rf_th = (u["w"] / 1000.0) / k_wall, rft + rfs
    phi_t, phi_s, prw_t, prw_s = 1.0, 1.0, Prt, Prs
    at, as_ = at0, as0
    K = 1.0 / (1.0 / as_ + rm_th + rf_th + (1.0 / at) * (dout / din))
    tw_t, tw_s = tmt, tms
    iter_log = [dict(it=0, tw_t=round(tmt,2), tw_s=round(tms,2), prw_t=round(Prt,2), prw_s=round(Prs,2),
                     phi_t=1.0, phi_s=1.0, at=round(at,1), as_=round(as_,1), K=round(K,2))]

    if p.get("use_visc_corr") and flt and fls and not flt.startswith("0") and not fls.startswith("0"):
        for it in range(1, 11):
            K_prev = K
            q_fl = K * dt_use
            sgn = 1.0 if tmt > tms else -1.0
            tw_t = tmt - sgn * (q_fl / at) * (dout / din)
            tw_s = tms + sgn * (q_fl / as_)
            pwt, pws = get_props(flt, tw_t, pt_op, ct), get_props(fls, tw_s, ps_op, cs)
            prw_t = pwt["cp"] * pwt["mu"] / pwt["k"]
            prw_s = pws["cp"] * pws["mu"] / pws["k"]
            phi_t_raw = max(0.6, min(1.4, (Prt / prw_t) ** 0.25))
            phi_s_raw = max(0.6, min(1.4, (Prs / prw_s) ** 0.25))
            phi_t = 0.5 * (phi_t + phi_t_raw)
            phi_s = 0.5 * (phi_s + phi_s_raw)
            at, as_ = at0 * phi_t, as0 * phi_s
            K = 1.0 / (1.0 / as_ + rm_th + rf_th + (1.0 / at) * (dout / din))
            iter_log.append(dict(it=it, tw_t=round(tw_t,2), tw_s=round(tw_s,2), prw_t=round(prw_t,2), prw_s=round(prw_s,2),
                                 phi_t=round(phi_t,4), phi_s=round(phi_s,4), at=round(at,1), as_=round(as_,1), K=round(K,2)))
            if abs(K - K_prev) / max(K_prev, 1e-6) < 1e-4:
                break

    rs_th, rt_th = 1.0 / as_, (1.0 / at) * (dout / din)
    R_tot = rs_th + rt_th + rm_th + rf_th
    steps = dict(
        din=din, dout=dout, wtn=wtn, wsn=wsn, Ret=Ret, Prt=Prt, Nut0=Nut0, at0=at0, lf=lf,
        phi_t=phi_t, prw_t=prw_t, dpt_tr=dpt_tr, dpt_loc=dpt_loc, dpt_noz=dpt_noz,
        Res=Res, Prs=Prs, Nus0=Nus0, as0=as0, mr=mr, phi_s=phi_s, prw_s=prw_s,
        dps_bun=dps_bun, dps_baf=dps_baf, dps_noz=dps_noz,
        k_wall=k_wall, rs_th=rs_th, rt_th=rt_th, rm_th=rm_th, rf_th=rf_th, R_tot=R_tot,
        tw_t=tw_t, tw_s=tw_s, tmt=tmt, tms=tms, tm1=tm1, tm2=tm2, dt_ratio=dt_ratio, tm_rule=tm_rule,
        iter_log=iter_log
    )
    extra = dict(
        K_clean=round(1.0 / (rs_th + rt_th + rm_th), 1), dys_eff=dys_eff, dyt_eff=dyt_eff,
        Gt=round(Gt, 3), Gs=round(Gs, 3), rhot=rhot, rhos=rhos, cpt=cpt, cps=cps, mut=mut, mus=mus, kt=kt, ks=ks, rft=rft, rfs=rfs,
        steps=steps
    )
    return K, at, as_, wt, ws, dpt, dps, tti, tto, tsi, tso, extra
def solve_unit(u, p, bal, rating_mode=False):
    flow = p.get("flow_type", "counter")
    if flow == "co" and u["z"] > 1 and not rating_mode: return None
    p_req = max(p["p_des_t"], p["p_des_s"])
    valid_pys = [py for py in u["pys"] if py >= p_req - 1e-6]
    if not valid_pys and not rating_mode: return None
    Py = next(iter(valid_pys)) if valid_pys else max(u["pys"])

    Q = bal["Q_kw"] * 1000.0
    lmtd, ft, dt_info = lmtd_ft(bal["t1_in"], bal["t1_out"], bal["t2_in"], bal["t2_out"], u["z"], flow)
    if ft < 0.75 and not rating_mode: return None
    ft = max(ft, 0.5)
    dt_eff = lmtd * ft

    K, at, as_, wt, ws, dpt, dps, tti, tto, tsi, tso, extra = calc_hydraulics_and_k(
        u, p, bal["G1"], bal["t1_in"], bal["t1_out"], bal["G2"], bal["t2_in"], bal["t2_out"], dt_eff, dt_info
    )
    k_min, k_max, k_desc = get_prelim_k(p.get("fl1",""), p["rho1"], p["mu1"], p.get("fl2",""), p["rho2"], p["mu2"])
    f_prelim0 = Q / (k_min * lmtd)
    f_prelim1 = Q / (k_min * dt_eff)
    st = extra["steps"]
    re_scr = screen_prelim_re(extra["Gt"], extra["rhot"], extra["mut"], st["din"], f_prelim1)
    st.update(lmtd=lmtd, ft=ft, **dt_info, k_min=k_min, k_max=k_max, k_desc=k_desc,
              f_prelim0=f_prelim0, f_prelim1=f_prelim1, re_scr=re_scr)

    Freq = Q / (K * dt_eff)
    mrg = (u["F"] - Freq) / Freq * 100.0
    if not rating_mode:
        if not (p["min_margin"] <= mrg <= p["max_margin"]): return None
        if dpt / 1000.0 > p["max_dp_t"] or dps / 1000.0 > p["max_dp_s"]: return None

    ok_t11, dt_allow, dt_act = check_table11(u["D"], Py, p["mat"], st["tw_t"], st["tms"])
    req_type, warns = p["unit_type"], []
    if req_type in ("AUTO_T", "AUTO_X"):
        base_n, base_k = ("ТН", "ТК") if req_type == "AUTO_T" else ("ХН", "ХК")
        chosen_type = base_n if ok_t11 else base_k
        if not ok_t11 and p["p_des_s"] > TK_MAX_SHELL_P + 1e-6:
            warns.append(f"⚠ Δt_ст={dt_act}°C > доп. и P_корп={p['p_des_s']}>{TK_MAX_SHELL_P} МПа: нужен ТП (ГОСТ 15119 / ТУ 3612-024)")
    else:
        chosen_type = req_type
        if chosen_type in ("ТН", "ХН") and not ok_t11:
            warns.append(f"⚠ Δt_ст={dt_act}°C > доп.{dt_allow}°C: нужен ТК/ХК или ТП (ТУ 3612-024, Табл. 11)")
        if chosen_type in ("ТК", "ХК") and p["p_des_s"] > TK_MAX_SHELL_P + 1e-6:
            warns.append(f"⚠ Для ТК/ХК макс P_корп={TK_MAX_SHELL_P} МПа: нужен ТП (ТУ 3612-024, Табл. 1)")

    if flow == "co" and u["z"] > 1: warns.append("⚠ Прямоток допустим только при z=1 (Дытнерский, гл. 2)")
    if chosen_type not in u["types"]:
        if not rating_mode: return None
        warns.append(f"⚠ Типоразмер не входит в сортамент {chosen_type} (ТУ 3612-024, Табл. 2–6)")
    if chosen_type in ("ТК", "ХК") and p["orient"] == "В":
        warns.append("⚠ Аппараты ТК/ХК изготавливаются только горизонтальными Г (ТУ 3612-024, п. 1.2)")
    if not valid_pys: warns.append(f"⚠ P_расч={p_req} МПа > макс Py={Py} МПа (ТУ 3612-024, Табл. 1)")

    model, ins_warn = format_tu_name(u["D"], chosen_type, p["orient"], Py, p["mat"], u["dt"], u["L"], u["z"], p["climate"], p.get("ins_mode", "auto"), max(tsi, tso), min(tsi, tso))
    if ins_warn: warns.append(ins_warn)
    return dict(idx=u["idx"], model=model, F_cat=u["F"], F_req=round(Freq, 2), margin=round(mrg, 1), K=round(K, 1),
                lmtd_corr=round(dt_eff, 2), alpha_t=round(at, 0), alpha_s=round(as_, 0), wt=round(wt, 2), ws=round(ws, 2),
                dp_t=round(dpt / 1000.0, 2), dp_s=round(dps / 1000.0, 2), dt_wall=f"{dt_act}/{dt_allow}", warn="; ".join(warns),
                tti=tti, tto=tto, tsi=tsi, tso=tso, geo=u, extra=extra)
def simulate_unit(u, p):
    flow = p.get("flow_type", "counter")
    G1, t1i, G2, t2i = float(p["G1"]), float(p["t1_in"]), float(p["G2"]), float(p["t2_in"])
    C1, C2 = G1 * float(p["cp1"]), G2 * float(p["cp2"])
    Cmin, Cmax = min(C1, C2), max(C1, C2)
    Cr = Cmin / Cmax
    t1o, t2o = t1i - 0.5 * (t1i - t2i) * (Cmin / C1), t2i + 0.5 * (t1i - t2i) * (Cmin / C2)

    for _ in range(15):
        K, at, as_, wt, ws, dpt, dps, _, _, _, _, _ = calc_hydraulics_and_k(u, p, G1, t1i, t1o, G2, t2i, t2o)
        _, ft, _ = lmtd_ft(t1i, t1o, t2i, t2o, u["z"], flow)
        ft = max(ft, 0.6)
        ntu = (K * u["F"] * ft) / Cmin
        if flow == "co": eps = (1.0 - math.exp(-ntu * (1.0 + Cr))) / (1.0 + Cr)
        elif abs(1.0 - Cr) < 1e-4: eps = ntu / (1.0 + ntu)
        else:
            e_term = math.exp(-ntu * (1.0 - Cr))
            eps = (1.0 - e_term) / (1.0 - Cr * e_term)
        Q = eps * Cmin * (t1i - t2i)
        t1o, t2o = t1i - Q / C1, t2i + Q / C2

    bal = dict(Q_kw=round(Q/1000.0, 3), G1=G1, t1_in=round(t1i, 2), t1_out=round(t1o, 2),
               G2=G2, t2_in=round(t2i, 2), t2_out=round(t2o, 2))
    res = solve_unit(u, p, bal, rating_mode=True)
    res["margin"], res["F_req"] = 0.0, u["F"]
    return bal, res
