import math
from rules import MAT_PARTS

def _svg_pr_chart(P, R, ft):
    pts = []
    for i in range(1, 95):
        pv = i / 100.0
        eta = math.sqrt(R * R + 1.0)
        if pv >= 2.0 / (1.0 + R + eta) - 1e-4:
            break
        dlt = (1.0 - pv)/pv if abs(R - 1.0) < 1e-5 else (R - 1.0)/math.log((1.0 - pv)/(1.0 - R*pv))
        den = math.log((2.0 - pv * (1.0 + R - eta)) / (2.0 - pv * (1.0 + R + eta)))
        fv = max(0.0, min(1.0, (eta / dlt) / den if den > 0 else 0.0))
        if fv < 0.5:
            break
        pts.append(f"{28 + pv*170:.1f},{108 - (fv - 0.5)*180:.1f}")
    cx, cy = 28 + min(P, 0.95) * 170, 108 - (max(ft, 0.5) - 0.5) * 180
    poly = f'<polyline fill="none" stroke="#0b5ed7" stroke-width="2" points="{" ".join(pts)}"/>' if pts else ""
    return (
        f'<svg viewBox="0 0 220 125" width="215" height="122" style="border:1px solid #ccc;background:#fff">'
        '<line x1="28" y1="18" x2="28" y2="108" stroke="#333"/><line x1="28" y1="108" x2="205" y2="108" stroke="#333"/>'
        '<line x1="28" y1="63" x2="205" y2="63" stroke="#dc3545" stroke-dasharray="3,3"/>'
        '<text x="4" y="22" font-size="8">1.0</text><text x="4" y="66" font-size="8" fill="#dc3545">0.75</text><text x="4" y="110" font-size="8">0.5</text>'
        f'<text x="110" y="121" font-size="8">P = {P:.3f} (R = {R:.2f})</text>{poly}'
        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="4" fill="#dc3545"/>'
        f'<text x="{min(cx+6,155):.1f}" y="{max(cy-4,14):.1f}" font-size="8.5" font-weight="bold" fill="#dc3545">ε={ft:.3f}</text></svg>'
    )

def _step1_balance(p, bal):
    Q_w, G1, t1i, t1o = bal["Q_kw"] * 1000.0, bal["G1"], bal["t1_in"], bal["t1_out"]
    G2, t2i, t2o, cp1, cp2 = bal["G2"], bal["t2_in"], bal["t2_out"], p["cp1"], p["cp2"]
    miss = set(bal.get("missing") or [])
    if "Q_kw" in miss and not ({"G1", "t1_in", "t1_out"} & miss):
        q_f, q_s = "Q = G₁ · c₁ · (t₁' − t₁'')", f"{G1} · {cp1:.0f} · ({t1i} − {t1o}) = {Q_w:.0f} Вт"
    elif "Q_kw" in miss:
        q_f, q_s = "Q = G₂ · c₂ · (t₂'' − t₂')", f"{G2} · {cp2:.0f} · ({t2o} − {t2i}) = {Q_w:.0f} Вт"
    else:
        q_f, q_s = "Q = const (задано)", f"Q = {bal['Q_kw']} кВт = {Q_w:.0f} Вт"
    if "G1" in miss: u_f, u_s = "G₁ = Q / [c₁·(t₁'−t₁'')]", f"{Q_w:.0f} / [{cp1:.0f}·({t1i}−{t1o})] = {G1:.4f} кг/с"
    elif "t1_out" in miss: u_f, u_s = "t₁'' = t₁' − Q/(G₁·c₁)", f"{t1i} − {Q_w:.0f}/({G1}·{cp1:.0f}) = {t1o:.2f} °C"
    elif "t1_in" in miss: u_f, u_s = "t₁' = t₁'' + Q/(G₁·c₁)", f"{t1o} + {Q_w:.0f}/({G1}·{cp1:.0f}) = {t1i:.2f} °C"
    elif "G2" in miss: u_f, u_s = "G₂ = Q / [c₂·(t₂''−t₂')]", f"{Q_w:.0f} / [{cp2:.0f}·({t2o}−{t2i})] = {G2:.4f} кг/с"
    elif "t2_out" in miss: u_f, u_s = "t₂'' = t₂' + Q/(G₂·c₂)", f"{t2i} + {Q_w:.0f}/({G2}·{cp2:.0f}) = {t2o:.2f} °C"
    elif "t2_in" in miss: u_f, u_s = "t₂' = t₂'' − Q/(G₂·c₂)", f"{t2o} − {Q_w:.0f}/({G2}·{cp2:.0f}) = {t2i:.2f} °C"
    else: u_f, u_s = "Q₂ = G₂·c₂·(t₂''−t₂')", f"{G2}·{cp2:.0f}·({t2o}−{t2i})/1000 = {G2*cp2*(t2o-t2i)/1000:.2f} кВт"
    return q_f, q_s, u_f, u_s
def render_calcsheet(p, bal, r, p_test):
    u, ex, st = r["geo"], r["extra"], r["extra"]["steps"]
    hot_tube = (p["hot_side"] == "tube")
    fl_t, fl_s = (p["fl1"], p["fl2"]) if hot_tube else (p["fl2"], p["fl1"])
    q_f, q_s, u_f, u_s = _step1_balance(p, bal)
    scr = st["re_scr"]
    tiers_txt = " → ".join([f"Re={t['re']}: n/z={t['nz']} ({t['count']} шт.)" for t in scr["tiers"]])

    if st["tm_rule"] == "arith":
        tm_f = "T_ср1 = (t₁'+t₁'')/2; t_ср2 = (t₂'+t₂'')/2"
        tm_s = f"Δt_б/Δt_м = {st['dt_ratio']:.2f} ≤ 2 → ({bal['t1_in']}+{bal['t1_out']})/2 = {st['tm1']:.2f}°C; ({bal['t2_in']}+{bal['t2_out']})/2 = {st['tm2']:.2f}°C"
    elif st["tm_rule"] == "lmtd_cold":
        tm_f = "T_ср1 = (t₁'+t₁'')/2; t_ср2 = T_ср1 − Δt_ср"
        tm_s = f"Δt_б/Δt_м = {st['dt_ratio']:.2f} > 2 → T_ср1 = {st['tm1']:.2f}°C; t_ср2 = {st['tm1']:.2f} − {r['lmtd_corr']} = {st['tm2']:.2f}°C"
    else:
        tm_f = "t_ср2 = (t₂'+t₂'')/2; T_ср1 = t_ср2 + Δt_ср"
        tm_s = f"Δt_б/Δt_м = {st['dt_ratio']:.2f} > 2 → t_ср2 = {st['tm2']:.2f}°C; T_ср1 = {st['tm2']:.2f} + {r['lmtd_corr']} = {st['tm1']:.2f}°C"

    if u["z"] == 1:
        fl_name = "Прямоток" if p.get("flow_type") == "co" else "Противоток"
        ft_f, ft_s = "Δt_ср = Δt_л · ε_Δt (ε_Δt = 1)", f"z = 1 ({fl_name}): Δt_ср = {st['lmtd']:.2f} · 1.000 = {r['lmtd_corr']} °C"
        svg_pr = ""
    else:
        ft_f = "P=(t₂''−t₂')/(t₁'−t₂'); R=(t₁'−t₁'')/(t₂''−t₂'); Δt_ср=Δt_л·ε_Δt"
        ft_s = f"P={st['P']:.3f}, R={st['R']:.3f} → ε_Δt={st['ft']:.3f}; Δt_ср = {st['lmtd']:.2f}·{st['ft']:.3f} = {r['lmtd_corr']} °C"
        svg_pr = _svg_pr_chart(st["P"], st["R"], st["ft"])

    if st["Ret"] >= 2300:
        nu_t_f = "Nu_тр,0 = 0.023 · Re_тр^0.8 · Pr_тр^0.4"
        nu_t_s = f"0.023 · {st['Ret']:.0f}^0.8 · {st['Prt']:.2f}^0.4 = {st['Nut0']:.2f}"
        lf_f = "λ = 0.25·[lg(Δ/(3.7·d_вн) + (6.81/Re)^0.9)]⁻²"
    else:
        nu_t_f = "Nu_тр,0 = 1.61 · (Re_тр·Pr_тр·d_вн/L)^(1/3)"
        nu_t_s = f"1.61 · ({st['Ret']:.0f}·{st['Prt']:.2f}·{st['din']:.4f}/{u['L']})^(1/3) = {st['Nut0']:.2f}"
        lf_f = "λ = 64 / Re_тр (ламинарный режим)"

    nu_s_f = "Nu_мтр,0 = 0.24 · Re_мтр^0.6 · Pr_мтр^0.36" if st["Res"] >= 1000 else "Nu_мтр,0 = 0.34 · Re_мтр^0.5 · Pr_мтр^0.36"
    nu_s_s = f"{'0.24' if st['Res']>=1000 else '0.34'} · {st['Res']:.0f}^{'0.6' if st['Res']>=1000 else '0.5'} · {st['Prs']:.2f}^0.36 = {st['Nus0']:.2f}"
    iter_rows = "".join([f"<tr><td>{it['it']}</td><td>{it['tw_t']}</td><td>{it['tw_s']}</td><td>{it['prw_t']}</td><td>{it['prw_s']}</td><td>{it['phi_t']}</td><td>{it['phi_s']}</td><td>{it['at']}</td><td>{it['as_']}</td><td><b>{it['K']}</b></td></tr>" for it in st["iter_log"]])
    mat_ru, _ = MAT_PARTS.get(p["mat"], (p["mat"], p["mat"]))
    css = (
        "body{font-family:Arial,sans-serif;font-size:11px;margin:12px;color:#111;max-width:1020px}"
        "h2{margin:0 0 6px;border-bottom:2px solid #000;padding-bottom:4px;font-size:15px}"
        "h3{background:#e9ecef;padding:4px 8px;margin:10px 0 5px;border-left:4px solid #0b5ed7;font-size:12px}"
        "table{width:100%;border-collapse:collapse;margin-bottom:6px}"
        "td,th{border:1px solid #bbb;padding:3.5px 5px;text-align:left;vertical-align:top}"
        "th{background:#f8f9fa;font-size:10.5px}"
        "td.eq{font-family:Cambria,Georgia,serif;font-style:italic;color:#0b3d91;width:235px;font-size:11px}"
        "td.f{color:#222;font-size:10.8px}"
        "td.v{font-family:Consolas,monospace;font-weight:bold;text-align:right;width:140px}"
        "table.it th,table.it td{text-align:center;font-family:Consolas,monospace;font-size:10.5px;padding:2.5px 4px}"
        "@media print{button{display:none}body{margin:0}}"
    )
    th4 = "<tr><th>Величина</th><th>Расчетная формула</th><th>Подстановка чисел</th><th>Результат</th></tr>"
    h_top = (
        f'<!doctype html><html><head><meta charset="utf-8"><title>Расчет по шагам — {r["model"]}</title>'
        f'<style>{css}</style></head><body>'
        '<button onclick="window.print()" style="padding:6px 14px;background:#198754;color:#fff;border:none;border-radius:4px;font-weight:bold;cursor:pointer;margin-bottom:8px">Печать / Сохранить в PDF</button>'
        '<h2>ПОШАГОВЫЙ ТЕПЛОВОЙ И ГИДРАВЛИЧЕСКИЙ РАСЧЕТ (по Дытнерскому Ю.И.)</h2>'
        f'<p style="margin:4px 0"><b>Аппарат по ТУ 3612-024-00220302-02:</b> {r["model"]} | <b>Позиция:</b> {p.get("item_no","E-101")} | <b>Назначение:</b> {p.get("service","")}</p>'
    )
    s1 = (
        f'<h3>Шаг 1. Тепловой баланс и предварительная оценка числа труб в ходе (n/z)</h3><table>{th4}'
        f'<tr><td>1.1 Тепловая нагрузка Q</td><td class="eq">{q_f}</td><td class="f">{q_s}</td><td class="v">{bal["Q_kw"]} кВт</td></tr>'
        f'<tr><td>1.1 Неизвестный параметр</td><td class="eq">{u_f}</td><td class="f">{u_s}</td><td class="v">Баланс замкнут</td></tr>'
        f'<tr><td>1.2 Оценка (n/z)_пред</td><td class="eq">w_пред = Re·μ/(ρ·d_вн); (n/z)_пред = 4·G/(π·d_вн²·ρ·w)</td>'
        f'<td class="f">{tiers_txt}; принято Re={scr["re"]}, w={scr["w"]:.3f} м/с</td><td class="v">(n/z)_пред = {scr["nz"]:.1f}</td></tr></table>'
    )
    s2 = (
        f'<h3>Шаг 2. Концевые разности температур, средние температуры и свойства сред</h3><table>{th4}'
        f'<tr><td>2.1 Концевые разности и Δt_л</td><td class="eq">Δt_л = (Δt_б − Δt_м) / ln(Δt_б / Δt_м)</td>'
        f'<td class="f">Δt₁={st["dt1"]:.2f}°C, Δt₂={st["dt2"]:.2f}°C → ({st["dtb"]:.2f}−{st["dtm"]:.2f})/ln({st["dtb"]:.2f}/{st["dtm"]:.2f})</td>'
        f'<td class="v">{st["dtb"]:.2f} / {st["dtm"]:.2f} °C</td></tr>'
        f'<tr><td>2.2 Средние температуры</td><td class="eq">{tm_f}</td><td class="f">{tm_s}</td><td class="v">{st["tm1"]:.2f} / {st["tm2"]:.2f} °C</td></tr>'
        f'<tr><td>2.3 Свойства в трубах ({fl_t})</td><td class="eq">Pr_тр = c_p · μ / λ</td>'
        f'<td class="f">ρ={ex["rhot"]}, c_p={ex["cpt"]:.0f}, μ={ex["mut"]:.5f}, λ={ex["kt"]:.4f} → {ex["cpt"]:.0f}·{ex["mut"]:.5f}/{ex["kt"]:.4f}</td>'
        f'<td class="v">Pr_тр = {st["Prt"]:.2f}</td></tr>'
        f'<tr><td>2.4 Свойства в межтр. ({fl_s})</td><td class="eq">Pr_мтр = c_p · μ / λ</td>'
        f'<td class="f">ρ={ex["rhos"]}, c_p={ex["cps"]:.0f}, μ={ex["mus"]:.5f}, λ={ex["ks"]:.4f} → {ex["cps"]:.0f}·{ex["mus"]:.5f}/{ex["ks"]:.4f}</td>'
        f'<td class="v">Pr_мтр = {st["Prs"]:.2f}</td></tr></table>'
    )
    s35 = (
        f'<h3>Шаг 3–5. Ориентировочная поверхность F_ор, поправка ε_Δt и выбор аппарата по ТУ</h3><table>{th4}'
        f'<tr><td>3.1–3.2 Ориентир. F_ор</td><td class="eq">F_ор = Q / (K_min · Δt_л)</td>'
        f'<td class="f">{st["k_desc"]} [{st["k_min"]}…{st["k_max"]}]; F_ор = {bal["Q_kw"]*1000:.0f} / ({st["k_min"]} · {st["lmtd"]:.2f})</td>'
        f'<td class="v">F_ор = {st["f_prelim0"]:.2f} м²</td></tr>'
        f'<tr><td>4. Поправка ε_Δt и Δt_ср</td><td class="eq">{ft_f}</td><td class="f">{ft_s}</td><td class="v">Δt_ср = {r["lmtd_corr"]} °C</td></tr>'
        f'<tr><td>5–5.1 Уточн. F_ор и паспорт</td><td class="eq">F_ор.уточн = Q / (K_min · Δt_ср)</td>'
        f'<td class="f">F_ор.уточн = {bal["Q_kw"]*1000:.0f}/({st["k_min"]}·{r["lmtd_corr"]}) = {st["f_prelim1"]:.2f} м²; D={u["D"]}, {u["dt"]}×{u["w"]}, L={u["L"]} м, N={u["N"]}, z={u["z"]} (N/z={u["N"]/u["z"]:.1f})</td>'
        f'<td class="v">F_кат = {u["F"]} м²</td></tr></table>'
        + (f'<div style="text-align:right;margin:4px 0">{svg_pr}</div>' if svg_pr else '')
    )
    s67 = (
        f'<h3>Шаг 6–7. Теплоотдача в трубном (α_тр) и межтрубном (α_мтр) пространствах (0-е приближение)</h3><table>{th4}'
        f'<tr><td>6.1 Скорость и Re_тр</td><td class="eq">w_тр = G_тр/(ρ·A_тр); Re_тр = ρ·w_тр·d_вн/μ</td>'
        f'<td class="f">w = {ex["Gt"]}/({ex["rhot"]}·{u["At"]}) = {r["wt"]} м/с; Re = {ex["rhot"]}·{r["wt"]}·{st["din"]:.4f}/{ex["mut"]:.5f}</td>'
        f'<td class="v">Re_тр = {st["Ret"]:.0f}</td></tr>'
        f'<tr><td>6.2 Nu_тр,0 и α_тр^(0)</td><td class="eq">{nu_t_f}; α_тр^(0) = Nu·λ/d_вн</td>'
        f'<td class="f">{nu_t_s}; α = {st["Nut0"]:.2f}·{ex["kt"]:.4f}/{st["din"]:.4f}</td><td class="v">{st["at0"]:.0f} Вт/(м²·К)</td></tr>'
        f'<tr><td>7.1 Скорость и Re_мтр</td><td class="eq">w_мтр = G_мтр/(ρ·A_мтр); Re_мтр = ρ·w_мтр·d_нар/μ</td>'
        f'<td class="f">w = {ex["Gs"]}/({ex["rhos"]}·{u["Ac"]}) = {r["ws"]} м/с; Re = {ex["rhos"]}·{r["ws"]}·{st["dout"]:.4f}/{ex["mus"]:.5f}</td>'
        f'<td class="v">Re_мтр = {st["Res"]:.0f}</td></tr>'
        f'<tr><td>7.2 Nu_мтр,0 и α_мтр^(0)</td><td class="eq">{nu_s_f}; α_мтр^(0) = Nu·λ/d_нар</td>'
        f'<td class="f">{nu_s_s}; α = {st["Nus0"]:.2f}·{ex["ks"]:.4f}/{st["dout"]:.4f}</td><td class="v">{st["as0"]:.0f} Вт/(м²·К)</td></tr></table>'
    )
    s89 = (
        '<h3>Шаг 8–9. Итерационное уточнение t_ст, поправки (Pr/Pr_ст)^0.25, K и запас поверхности</h3><table class="it">'
        f'<tr><th>Итер.</th><th>t_ст.тр °C</th><th>t_ст.мтр °C</th><th>Pr_ст.тр</th><th>Pr_ст.мтр</th><th>φ_тр</th><th>φ_мтр</th><th>α_тр</th><th>α_мтр</th><th>K Вт/(м²·К)</th></tr>{iter_rows}</table>'
        f'<table>{th4}'
        f'<tr><td>9.1 Стенка и загрязнения</td><td class="eq">R_ст = δ_ст/λ_ст; R_загр = r_тр + r_мтр</td>'
        f'<td class="f">R_ст = {u["w"]/1000:.4f}/{st["k_wall"]} = {st["rm_th"]:.5f}; R_загр = {ex["rft"]} + {ex["rfs"]} = {st["rf_th"]:.5f}</td>'
        f'<td class="v">K_чист = {ex["K_clean"]} Вт/(м²·К)</td></tr>'
        f'<tr><td>9.2 Коэф. теплопередачи K</td><td class="eq">K = 1 / (1/α_мтр + R_ст + R_загр + d_нар/(α_тр·d_вн))</td>'
        f'<td class="f">1 / ({st["rs_th"]:.5f} + {st["rm_th"]:.5f} + {st["rf_th"]:.5f} + {st["rt_th"]:.5f}) = 1 / {st["R_tot"]:.5f}</td><td class="v">{r["K"]} Вт/(м²·К)</td></tr>'
        f'<tr><td>9.3 Площадь и запас ΔF</td><td class="eq">F_расч = Q/(K·Δt_ср); ΔF = (F_кат−F_расч)/F_расч·100%</td>'
        f'<td class="f">F_расч = {bal["Q_kw"]*1000:.0f}/({r["K"]}·{r["lmtd_corr"]}) = {r["F_req"]} м²; ({u["F"]}−{r["F_req"]})/{r["F_req"]}·100%</td><td class="v">{r["margin"]} %</td></tr></table>'
    )
    s1012 = (
        f'<h3>Шаг 10–12. Гидравлический расчет ΔP и проверки по ТУ 3612-024 / ГОСТ 34347</h3><table>{th4}'
        f'<tr><td>10. Потери в трубах ΔP_тр</td><td class="eq">{lf_f}; ΔP_тр = [λ·(L·z/d_вн) + Σζ]·(ρ·w²/2) + ΔP_шт</td>'
        f'<td class="f">λ={st["lf"]:.4f}, Σζ={2.0*u["z"]+2.5*(u["z"]-1):.1f}, w_шт={st["wtn"]:.2f} (Dy {ex["dyt_eff"]}): {st["dpt_tr"]/1000:.2f} + {st["dpt_loc"]/1000:.2f} + {st["dpt_noz"]/1000:.2f} кПа</td>'
        f'<td class="v">{r["dp_t"]} / {p["max_dp_t"]} кПа</td></tr>'
        f'<tr><td>11. Потери в межтр. ΔP_мтр</td><td class="eq">ΔP_мтр = [3·n·(n_пер+1)/Re^0.2 + 1.5·n_пер]·(ρ·w²/2) + ΔP_шт</td>'
        f'<td class="f">n={st["mr"]}, n_пер={u["nb"]}, w_шт={st["wsn"]:.2f} (Dy {ex["dys_eff"]}): {st["dps_bun"]/1000:.2f} + {st["dps_baf"]/1000:.2f} + {st["dps_noz"]/1000:.2f} кПа</td>'
        f'<td class="v">{r["dp_s"]} / {p["max_dp_s"]} кПа</td></tr>'
        f'<tr><td>12.1 Проверка Δt_ст (Табл. 11)</td><td class="eq">Δt_ст = |t_ст.тр − t_корп| ≤ [Δt]_доп</td>'
        f'<td class="f">|{st["tw_t"]:.1f} − {st["tms"]:.1f}| = {abs(st["tw_t"]-st["tms"]):.1f} °C; материалы ({p["mat"]}): {mat_ru}</td><td class="v">{r["dt_wall"]} °C</td></tr>'
        f'<tr><td>12.2 Пробное давл. P_исп</td><td class="eq">P_исп = 1.25 · P_расч · ([σ]₂₀ / [σ]_t)</td>'
        f'<td class="f">1.25 · {max(p["p_des_t"],p["p_des_s"])} · ([σ]₂₀/[σ]_t) при T_расч = {p["t_des"]} °C</td><td class="v">{p_test} МПа</td></tr></table>'
        f'<p style="margin-top:6px"><b>Заключение:</b> {r["warn"] or "Аппарат соответствует требованиям ТУ 3612-024-00220302-02 и ГОСТ 34347."}</p></body></html>'
    )
    return h_top + s1 + s2 + s35 + s67 + s89 + s1012
