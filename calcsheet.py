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
    return f'''<svg viewBox="0 0 220 125" width="215" height="122" style="border:1px solid #ccc;background:#fff">
      <line x1="28" y1="18" x2="28" y2="108" stroke="#333"/><line x1="28" y1="108" x2="205" y2="108" stroke="#333"/>
      <line x1="28" y1="63" x2="205" y2="63" stroke="#dc3545" stroke-dasharray="3,3"/>
      <text x="4" y="22" font-size="8">1.0</text><text x="4" y="66" font-size="8" fill="#dc3545">0.75</text><text x="4" y="110" font-size="8">0.5</text>
      <text x="110" y="121" font-size="8">P = {P:.3f} (R = {R:.2f})</text>{poly}
      <circle cx="{cx:.1f}" cy="{cy:.1f}" r="4" fill="#dc3545"/>
      <text x="{min(cx+6,155):.1f}" y="{max(cy-4,14):.1f}" font-size="8.5" font-weight="bold" fill="#dc3545">ε={ft:.3f}</text>
    </svg>'''

def _step1_balance_rows(p, bal, st):
    Q_w, G1, t1i, t1o = bal["Q_kw"] * 1000.0, bal["G1"], bal["t1_in"], bal["t1_out"]
    G2, t2i, t2o, cp1, cp2 = bal["G2"], bal["t2_in"], bal["t2_out"], p["cp1"], p["cp2"]
    miss = set(bal.get("missing") or [])
    if "Q_kw" in miss and not ({"G1", "t1_in", "t1_out"} & miss):
        q_eq = f"Q = G₁·c₁·(t₁' - t₁'') = {G1}·{cp1:.0f}·({t1i} - {t1o}) = {Q_w:.0f} Вт"
    elif "Q_kw" in miss:
        q_eq = f"Q = G₂·c₂·(t₂'' - t₂') = {G2}·{cp2:.0f}·({t2o} - {t2i}) = {Q_w:.0f} Вт"
    else:
        q_eq = f"Q = {bal['Q_kw']} кВт = {Q_w:.0f} Вт (задано исходными данными)"
    solved = []
    if "G1" in miss: solved.append(f"G₁ = Q / [c₁·(t₁' - t₁'')] = {Q_w:.0f} / [{cp1:.0f}·({t1i} - {t1o})] = {G1:.4f} кг/с")
    if "t1_out" in miss: solved.append(f"t₁'' = t₁' - Q / (G₁·c₁) = {t1i} - {Q_w:.0f} / ({G1}·{cp1:.0f}) = {t1o:.2f} °C")
    if "t1_in" in miss: solved.append(f"t₁' = t₁'' + Q / (G₁·c₁) = {t1o} + {Q_w:.0f} / ({G1}·{cp1:.0f}) = {t1i:.2f} °C")
    if "G2" in miss: solved.append(f"G₂ = Q / [c₂·(t₂'' - t₂')] = {Q_w:.0f} / [{cp2:.0f}·({t2o} - {t2i})] = {G2:.4f} кг/с")
    if "t2_out" in miss: solved.append(f"t₂'' = t₂' + Q / (G₂·c₂) = {t2i} + {Q_w:.0f} / ({G2}·{cp2:.0f}) = {t2o:.2f} °C")
    if "t2_in" in miss: solved.append(f"t₂' = t₂'' - Q / (G₂·c₂) = {t2o} - {Q_w:.0f} / ({G2}·{cp2:.0f}) = {t2i:.2f} °C")
    if not solved:
        solved.append(f"Проверка по потоку 2: Q₂ = {G2}·{cp2:.0f}·({t2o} - {t2i}) / 1000 = {G2*cp2*(t2o-t2i)/1000:.2f} кВт")
    return q_eq, "; ".join(solved)
def render_calcsheet(p, bal, r, p_test):
    u, ex, st = r["geo"], r["extra"], r["extra"]["steps"]
    hot_tube = (p["hot_side"] == "tube")
    fl_t, fl_s = (p["fl1"], p["fl2"]) if hot_tube else (p["fl2"], p["fl1"])
    q_eq, unk_eq = _step1_balance_rows(p, bal, st)
    scr = st["re_scr"]
    tiers_txt = " → ".join([f"Re={t['re']}: n/z={t['nz']} ({t['count']} шт.)" for t in scr["tiers"]])

    if st["tm_rule"] == "arith":
        tm_note = f"Δt_б / Δt_м = {st['dt_ratio']:.2f} ≤ 2 → среднеарифметические T_ср1 = ({bal['t1_in']}+{bal['t1_out']})/2, t_ср2 = ({bal['t2_in']}+{bal['t2_out']})/2"
    elif st["tm_rule"] == "lmtd_cold":
        tm_note = f"Δt_б / Δt_м = {st['dt_ratio']:.2f} > 2 (|Δt₁|≤|Δt₂|) → T_ср1 = ({bal['t1_in']}+{bal['t1_out']})/2 = {st['tm1']:.2f}°C; t_ср2 = T_ср1 - Δt_ср = {st['tm1']:.2f} - {r['lmtd_corr']} = {st['tm2']:.2f}°C"
    else:
        tm_note = f"Δt_б / Δt_м = {st['dt_ratio']:.2f} > 2 (|Δt₂|<|Δt₁|) → t_ср2 = ({bal['t2_in']}+{bal['t2_out']})/2 = {st['tm2']:.2f}°C; T_ср1 = t_ср2 + Δt_ср = {st['tm2']:.2f} + {r['lmtd_corr']} = {st['tm1']:.2f}°C"

    if u["z"] == 1:
        fl_name = "Прямоток" if p.get("flow_type") == "co" else "Противоток"
        ft_block = f"z = 1 ({fl_name}): поправка не требуется, ε_Δt = 1.000 → Δt_ср = {st['lmtd']:.2f} °C"
        svg_pr = ""
    else:
        ft_block = f"P = ({bal['t2_out']}-{bal['t2_in']})/({bal['t1_in']}-{bal['t2_in']}) = {st['P']:.3f}; R = ({bal['t1_in']}-{bal['t1_out']})/({bal['t2_out']}-{bal['t2_in']}) = {st['R']:.3f} → ε_Δt = {st['ft']:.3f}; Δt_ср = {st['lmtd']:.2f}·{st['ft']:.3f} = {r['lmtd_corr']} °C"
        svg_pr = _svg_pr_chart(st["P"], st["R"], st["ft"])

    if st["Ret"] >= 10000: reg_t, nu_t_f = "Турбулентный (Re ≥ 10 000)", f"0.023 · {st['Ret']:.0f}⁰·⁸ · {st['Prt']:.2f}⁰·⁴ = {st['Nut0']:.2f}"
    elif st["Ret"] >= 2300: reg_t, nu_t_f = "Переходный (2300 ≤ Re < 10 000)", f"0.023 · {st['Ret']:.0f}⁰·⁸ · {st['Prt']:.2f}⁰·⁴ = {st['Nut0']:.2f}"
    else: reg_t, nu_t_f = "Ламинарный (Re < 2300)", f"1.61·(Re·Pr·d/L)¹/³ = {st['Nut0']:.2f}"

    reg_s = "Турбулентный/смешанный (Re ≥ 1000)" if st["Res"] >= 1000 else "Переходный/ламинарный (Re < 1000)"
    nu_s_f = f"{'0.24' if st['Res']>=1000 else '0.34'} · {st['Res']:.0f}^{'0.6' if st['Res']>=1000 else '0.5'} · {st['Prs']:.2f}⁰·³⁶ = {st['Nus0']:.2f}"
    iter_rows = "".join([f"<tr><td>{it['it']}</td><td>{it['tw_t']}</td><td>{it['tw_s']}</td><td>{it['prw_t']}</td><td>{it['prw_s']}</td><td>{it['phi_t']}</td><td>{it['phi_s']}</td><td>{it['at']}</td><td>{it['as_']}</td><td><b>{it['K']}</b></td></tr>" for it in st["iter_log"]])
    mat_ru, _ = MAT_PARTS.get(p["mat"], (p["mat"], p["mat"]))
    return f'''<!doctype html><html><head><meta charset="utf-8"><title>Расчет по шагам — {r["model"]}</title>
<style>
body{{font-family:Arial,sans-serif;font-size:11.5px;margin:14px;color:#111;max-width:920px}}
h2{{margin:0 0 6px;border-bottom:2px solid #000;padding-bottom:4px;font-size:15px}}
h3{{background:#e9ecef;padding:4px 8px;margin:10px 0 5px;border-left:4px solid #0b5ed7;font-size:12.5px}}
table{{width:100%;border-collapse:collapse;margin-bottom:6px}}
td,th{{border:1px solid #bbb;padding:3.5px 6px;text-align:left}}
td.v{{font-family:Consolas,monospace;font-weight:bold;text-align:right;width:155px}}
td.f{{color:#333;font-size:11px}}
table.it th,table.it td{{text-align:center;font-family:Consolas,monospace;font-size:10.5px;padding:2.5px 4px}}
@media print{{button{{display:none}}body{{margin:0}}}}
</style></head><body>
<button onclick="window.print()" style="padding:6px 14px;background:#198754;color:#fff;border:none;border-radius:4px;font-weight:bold;cursor:pointer;margin-bottom:8px">Печать / Сохранить в PDF</button>
<h2>ПОШАГОВЫЙ ТЕПЛОВОЙ И ГИДРАВЛИЧЕСКИЙ РАСЧЕТ (по Дытнерскому Ю.И.)</h2>
<p style="margin:4px 0"><b>Аппарат по ТУ 3612-024-00220302-02:</b> {r["model"]} | <b>Позиция:</b> {p.get("item_no","E-101")} | <b>Назначение:</b> {p.get("service","")}</p>

<h3>Шаг 1. Тепловой баланс и предварительная оценка числа труб в ходе (n/z)</h3>
<table>
<tr><td>1.1 Тепловая нагрузка Q</td><td class="f">{q_eq}</td><td class="v">{bal["Q_kw"]} кВт</td></tr>
<tr><td>1.1 Неизвестный параметр баланса</td><td class="f">{unk_eq}</td><td class="v">Баланс замкнут</td></tr>
<tr><td>1.2 Подбор (n/z)_пред (ступенчатый Re)</td><td class="f">{tiers_txt}; принято Re_пред = {scr["re"]}, w_пред = {scr["w"]:.2f} м/с</td><td class="v">(n/z)_пред = {scr["nz"]:.1f}</td></tr>
</table>

<h3>Шаг 2. Концевые разности температур, средние температуры и свойства сред</h3>
<table>
<tr><td>2.1 Концевые разности Δt_б и Δt_м</td><td class="f">Δt₁ = {st["dt1"]:.2f} °C, Δt₂ = {st["dt2"]:.2f} °C → Δt_л = ({st["dtb"]:.2f}-{st["dtm"]:.2f})/ln({st["dtb"]:.2f}/{st["dtm"]:.2f})</td><td class="v">{st["dtb"]:.2f} / {st["dtm"]:.2f} °C</td></tr>
<tr><td>2.2 Средние температуры потоков</td><td class="f">{tm_note}</td><td class="v">{st["tm1"]:.2f} / {st["tm2"]:.2f} °C</td></tr>
<tr><td>2.3 Свойства трубн. среды ({fl_t})</td><td class="f">ρ = {ex["rhot"]} кг/м³, c_p = {ex["cpt"]:.0f} Дж/(кг·К), μ = {ex["mut"]:.5f} Па·с, λ = {ex["kt"]:.4f} Вт/(м·К)</td><td class="v">Pr_тр = {st["Prt"]:.2f}</td></tr>
<tr><td>2.4 Свойства межтр. среды ({fl_s})</td><td class="f">ρ = {ex["rhos"]} кг/м³, c_p = {ex["cps"]:.0f} Дж/(кг·К), μ = {ex["mus"]:.5f} Па·с, λ = {ex["ks"]:.4f} Вт/(м·К)</td><td class="v">Pr_мтр = {st["Prs"]:.2f}</td></tr>
</table>

<h3>Шаг 3–5. Ориентировочная поверхность F_ор, поправка ε_Δt и выбор аппарата по ТУ</h3>
<table>
<tr><td>3.1–3.2 Ориентир. K_min и F_ор (до ε_Δt)</td><td class="f">{st["k_desc"]} [{st["k_min"]}…{st["k_max"]}]; F_ор = {bal["Q_kw"]*1000:.0f} / ({st["k_min"]} · {st["lmtd"]:.2f})</td><td class="v">F_ор = {st["f_prelim0"]:.2f} м²</td></tr>
<tr><td>4. Поправочный коэффициент ε_Δt и Δt_ср</td><td class="f">{ft_block}</td><td class="v">Δt_ср = {r["lmtd_corr"]} °C</td></tr>
<tr><td>5–5.1 Уточн. F_ор и паспорт аппарата</td><td class="f">F_ор.уточн = {st["f_prelim1"]:.2f} м²; выбран: D={u["D"]} мм, трубы {u["dt"]}×{u["w"]} мм, L={u["L"]} м, N={u["N"]}, z={u["z"]} (N/z={u["N"]/u["z"]:.1f}), перег.={u["nb"]}</td><td class="v">F_кат = {u["F"]} м²</td></tr>
</table>
{f'<div style="text-align:right;margin:4px 0">{svg_pr}</div>' if svg_pr else ''}
<h3>Шаг 6–7. Теплоотдача в трубном (α_тр) и межтрубном (α_мтр) пространствах (0-е приближение)</h3>
<table>
<tr><td>6.1 Скорость и Re_тр (A_тр = {u["At"]} м²)</td><td class="f">w_тр = {ex["Gt"]}/({ex["rhot"]}·{u["At"]}) = {r["wt"]} м/с; Re_тр = {ex["rhot"]}·{r["wt"]}·{st["din"]:.4f}/{ex["mut"]:.5f} ({reg_t})</td><td class="v">Re_тр = {st["Ret"]:.0f}</td></tr>
<tr><td>6.2 Нуссельт Nu_тр,0 и α_тр^(0)</td><td class="f">Nu_тр,0 = {nu_t_f}; α_тр^(0) = {st["Nut0"]:.2f} · {ex["kt"]:.4f} / {st["din"]:.4f}</td><td class="v">{st["at0"]:.0f} Вт/(м²·К)</td></tr>
<tr><td>7.1 Скорость и Re_мтр (A_мтр = {u["Ac"]} м²)</td><td class="f">w_мтр = {ex["Gs"]}/({ex["rhos"]}·{u["Ac"]}) = {r["ws"]} м/с; Re_мтр = {ex["rhos"]}·{r["ws"]}·{st["dout"]:.4f}/{ex["mus"]:.5f} ({reg_s})</td><td class="v">Re_мтр = {st["Res"]:.0f}</td></tr>
<tr><td>7.2 Нуссельт Nu_мтр,0 и α_мтр^(0)</td><td class="f">Nu_мтр,0 = {nu_s_f}; α_мтр^(0) = {st["Nus0"]:.2f} · {ex["ks"]:.4f} / {st["dout"]:.4f}</td><td class="v">{st["as0"]:.0f} Вт/(м²·К)</td></tr>
</table>

<h3>Шаг 8–9. Итерационное уточнение t_ст, поправки (Pr/Pr_ст)^0.25, K и запас поверхности</h3>
<table class="it">
<tr><th>Итер.</th><th>t_ст.тр °C</th><th>t_ст.мтр °C</th><th>Pr_ст.тр</th><th>Pr_ст.мтр</th><th>φ_тр</th><th>φ_мтр</th><th>α_тр</th><th>α_мтр</th><th>K Вт/(м²·К)</th></tr>
{iter_rows}
</table>
<table>
<tr><td>9.1 Сопротивление стенки и загрязнений</td><td class="f">R_ст = {u["w"]/1000:.4f}/{st["k_wall"]} = {st["rm_th"]:.5f}; R_загр = {ex["rft"]} + {ex["rfs"]} = {st["rf_th"]:.5f} м²·К/Вт</td><td class="v">K_чист = {ex["K_clean"]} Вт/(м²·К)</td></tr>
<tr><td>9.2 Коэффициент теплопередачи K</td><td class="f">K = 1 / ({st["rs_th"]:.5f} + {st["rm_th"]:.5f} + {st["rf_th"]:.5f} + {st["rt_th"]:.5f}) = 1 / {st["R_tot"]:.5f}</td><td class="v">{r["K"]} Вт/(м²·К)</td></tr>
<tr><td>9.3 Расчетная поверхность и запас ΔF</td><td class="f">F_расч = {bal["Q_kw"]*1000:.0f}/({r["K"]}·{r["lmtd_corr"]}) = {r["F_req"]} м²; ΔF = ({u["F"]}-{r["F_req"]})/{r["F_req"]}·100%</td><td class="v">{r["margin"]} %</td></tr>
</table>

<h3>Шаг 10–12. Гидравлический расчет ΔP и проверки по ТУ 3612-024 / ГОСТ 34347</h3>
<table>
<tr><td>10. Потери в трубном пространстве ΔP_тр</td><td class="f">λ={st["lf"]:.4f}, Σζ_пуч={2.0*u["z"]+2.5*(u["z"]-1):.1f}, w_шт={st["wtn"]:.2f} м/с (Dy {ex["dyt_eff"]}): трен. {st["dpt_tr"]/1000:.2f} + местн. {st["dpt_loc"]/1000:.2f} + штуц. {st["dpt_noz"]/1000:.2f}</td><td class="v">{r["dp_t"]} / {p["max_dp_t"]} кПа</td></tr>
<tr><td>11. Потери в межтр. пространстве ΔP_мтр</td><td class="f">n_рядов={st["mr"]}, перег.={u["nb"]}, w_шт={st["wsn"]:.2f} м/с (Dy {ex["dys_eff"]}): пучок {st["dps_bun"]/1000:.2f} + перег. {st["dps_baf"]/1000:.2f} + штуц. {st["dps_noz"]/1000:.2f}</td><td class="v">{r["dp_s"]} / {p["max_dp_s"]} кПа</td></tr>
<tr><td>12.1 Проверка Δt_ст (Табл. 11 ТУ)</td><td class="f">t_ст.тр = {st["tw_t"]:.1f} °C, t_корп ≈ {st["tms"]:.1f} °C; материалы ({p["mat"]}): {mat_ru}</td><td class="v">{r["dt_wall"]} °C</td></tr>
<tr><td>12.2 Пробное давление P_исп (ГОСТ 34347)</td><td class="f">P_исп = 1.25 · P_расч · ([σ]₂₀/[σ]_t) при T_расч = {p["t_des"]} °C</td><td class="v">{p_test} МПа</td></tr>
</table>
<p style="margin-top:6px"><b>Заключение:</b> {r["warn"] or "Аппарат соответствует требованиям ТУ 3612-024-00220302-02 и ГОСТ 34347."}</p>
</body></html>'''
