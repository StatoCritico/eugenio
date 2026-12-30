"""FORMULE.md, parte A: calendario civile, meteo dell'ora, sole, irradianza sul piano, perdite come PVGIS, inverter."""
from __future__ import annotations

import datetime as dt

import numpy as np

ORE = 8760
SPETTRO = 1.009
AR = 0.16
K_RECENTI, K_PRECEDENTI = (-0.006756, -0.016444), (-0.017237, -0.040465)
PEREZ = np.array([[-0.008, 0.588, -0.062, -0.060, 0.072, -0.022], [0.130, 0.683, -0.151, -0.019, 0.066, -0.029],
                  [0.330, 0.487, -0.221, 0.055, -0.064, -0.026], [0.568, 0.187, -0.295, 0.109, -0.152, -0.014],
                  [0.873, -0.392, -0.362, 0.226, -0.462, 0.001], [1.132, -1.237, -0.412, 0.288, -0.823, 0.056],
                  [1.060, -1.600, -0.359, 0.264, -1.127, 0.131], [0.678, -0.327, -0.250, 0.156, -1.377, 0.251]])
TAU, UU = np.array([-.375, -.125, .125, .375]), np.array([1, -3, 3, -1]) / 5 ** .5       # forma dentro l'ora (A7)
PEREZ_EPS = np.array([1.065, 1.23, 1.5, 1.95, 2.8, 4.5, 6.2])


def pos(x):
    return np.maximum(0.0, x)


def pasquetta(anno: int) -> dt.date:
    a, b, c = anno % 19, anno // 100, anno % 100
    d, e, g = b // 4, b % 4, (8 * b + 13) // 25
    j = (19 * a + b - d - g + 15) % 30
    k, l_ = c // 4, c % 4
    n = (32 + 2 * e + 2 * k - j - l_) % 7
    q = (a + 11 * j + 22 * n) // 451
    x = j + n - 7 * q + 114
    return dt.date(anno, x // 31, x % 31 + 1) + dt.timedelta(days=1)


class Calendario:
    """Vettori delle 8.760 ore civili: mese 0-11, ora, fascia 0-2, tipo (0 feriale, 1 sabato, 2 festivo), ol, fisiche, jd."""

    def __init__(self, anno: int, ora_legale: bool = True, festivi=(), quattro_ottobre=None):
        self.anno = anno
        giorni = [dt.date(anno, 1, 1) + dt.timedelta(days=i) for i in range(366)]
        giorni = [g for g in giorni if g.year == anno and (g.month, g.day) != (2, 29)]
        assert len(giorni) == 365
        ott4 = anno >= 2026 if quattro_ottobre is None else quattro_ottobre
        fest = {pasquetta(anno) if f == "pasquetta" else dt.date(anno, *map(int, f.split("-"))) for f in festivi if f and (f != "10-04" or ott4)}
        ultima = {m: max(g for g in giorni if g.month == m and g.weekday() == 6) for m in (3, 10)}
        mese, ora, fascia, tipo, ol, fis, jd = ([] for _ in range(7))
        for g in giorni:
            t = 2 if g in fest or g.weekday() == 6 else 1 if g.weekday() == 5 else 0
            for h in range(24):
                if t == 2:
                    f = 3
                elif t == 1:
                    f = 2 if 7 <= h < 23 else 3
                else:
                    f = 1 if 8 <= h < 19 else 2 if 7 <= h < 23 else 3
                legale = ora_legale and (g, h) >= (ultima[3], 2) and (g, h) < (ultima[10], 3)
                mese.append(g.month - 1); ora.append(h); fascia.append(f - 1); tipo.append(t); ol.append(int(legale))
                fis.append(0 if ora_legale and (g, h) == (ultima[3], 2) else 2 if ora_legale and (g, h) == (ultima[10], 2) else 1)
                jd.append(g.toordinal() + 1721424.5 + (h + 0.5 - 1 - legale) / 24)
        self.mese, self.ora, self.fascia, self.tipo, self.ol, self.fisiche = (np.array(x) for x in (mese, ora, fascia, tipo, ol, fis))
        self.jd = np.array(jd)
        self.giorno = np.arange(ORE) // 24
        self.mf = self.mese * 3 + self.fascia


def sole(jd, lat, lon):
    """(altezza con rifrazione, azimut da nord, irradianza extraterrestre)."""
    r = np.radians
    T = (jd - 2451545) / 36525
    L0 = (280.46646 + T * (36000.76983 + T * 0.0003032)) % 360
    M = 357.52911 + T * (35999.05029 - 0.0001537 * T)
    e = 0.016708634 - T * (0.000042037 + 0.0000001267 * T)
    C = np.sin(r(M)) * (1.914602 - T * (0.004817 + 0.000014 * T)) + np.sin(r(2 * M)) * (0.019993 - 0.000101 * T) + np.sin(r(3 * M)) * 0.000289
    om = 125.04 - 1934.136 * T
    lam = L0 + C - 0.00569 - 0.00478 * np.sin(r(om))
    eps = 23 + (26 + (21.448 - T * (46.815 + T * (0.00059 - T * 0.001813))) / 60) / 60 + 0.00256 * np.cos(r(om))
    decl = np.arcsin(np.sin(r(eps)) * np.sin(r(lam)))
    y = np.tan(r(eps) / 2) ** 2
    eqt = 4 * np.degrees(y * np.sin(r(2 * L0)) - 2 * e * np.sin(r(M)) + 4 * e * y * np.sin(r(M)) * np.cos(r(2 * L0))
                         - 0.5 * y * y * np.sin(r(4 * L0)) - 1.25 * e * e * np.sin(r(2 * M)))
    minuti = np.round(((jd - 0.5) % 1) * 1440, 6)
    ha = r((minuti + eqt + 4 * lon) / 4 - 180)
    fi = r(lat)
    cz = np.clip(np.sin(fi) * np.sin(decl) + np.cos(fi) * np.cos(decl) * np.cos(ha), -1, 1)
    az = np.degrees(np.arctan2(np.sin(ha), np.cos(ha) * np.sin(fi) - np.tan(decl) * np.cos(fi))) + 180
    alt = 90 - np.degrees(np.arccos(cz))
    alt = np.where(alt > -0.575, alt + 1.02 / np.tan(r(alt + 10.3 / (alt + 5.11))) / 60, alt)
    extra = 1367 * (1 + 0.033 * np.cos(2 * np.pi * np.floor((jd - 2451544.5) % 365.25) / 365.25))
    return alt, az % 360, extra


def erbs(ghi, extra, cz):
    kt = np.minimum(1, ghi / (extra * np.maximum(cz, 1e-9)))
    f = np.where(kt <= 0.22, 1 - 0.09 * kt, np.where(kt <= 0.8, 0.9511 - 0.1604 * kt + 4.388 * kt ** 2 - 16.638 * kt ** 3 + 12.336 * kt ** 4, 0.165))
    return ghi * np.where(cz <= 0.01, 1.0, f)


def vetro_diffusa(beta):
    b = max(1e-6, np.radians(beta))
    c1, c2, s = 4 / (3 * np.pi), 0.5 * AR - 0.154, np.sin(b)
    tc, tt = s + (np.pi - b - s) / (1 + np.cos(b)), s + (b - s) / (1 - np.cos(b))
    return tuple(1 - np.exp(-(c1 + c2 * t) * t / AR) for t in (tc, tt))


def piano(ghi, dhi, alt, az, extra, beta, azimut, albedo, modello="perez", bif=0.0):
    """(POA, efficace dopo il vetro) in W/m²; azimut 0 = sud."""
    su = (alt > 0) & (ghi > 0)
    alt = np.where(su, alt, 45.0)
    cz, z, zr = np.sin(np.radians(alt)), 90 - alt, np.radians(90 - alt)
    b = np.radians(beta)
    dni = np.where(cz > 0.087, np.minimum(1100, pos(ghi - dhi) / cz), 0.0)
    cosi = np.cos(np.radians(alt)) * np.sin(b) * np.cos(np.radians(az - azimut - 180)) + cz * np.cos(b)
    dire, rif = dni * pos(cosi), ghi * albedo * (1 - np.cos(b)) / 2
    if modello == "haydavies":
        ai = np.minimum(1, dni / extra)
        iso, circ, oriz = dhi * (1 - ai) * (1 + np.cos(b)) / 2, dhi * ai * pos(cosi) / np.maximum(cz, 0.01745), np.zeros_like(cz)
    else:
        d = np.where(dhi > 0, dhi, 1.0)
        am = 1 / (np.cos(np.radians(z)) + 0.50572 * (96.07995 - z) ** -1.6364)
        eps = ((d + dni) / d + 1.041 * zr ** 3) / (1 + 1.041 * zr ** 3)
        c = PEREZ[np.searchsorted(PEREZ_EPS, eps, side="right")]
        delta = dhi * am / extra
        f1, f2 = pos(c[:, 0] + c[:, 1] * delta + c[:, 2] * zr), c[:, 3] + c[:, 4] * delta + c[:, 5] * zr
        iso = dhi * (1 - f1) * (1 + np.cos(b)) / 2
        circ = dhi * f1 * pos(cosi) / np.maximum(np.cos(np.radians(85)), np.cos(np.radians(z)))
        oriz = dhi * f2 * np.sin(b)
        nul = (iso + circ + oriz < 0) | ~(dhi > 0)
        iso, circ, oriz = (np.where(nul, 0, x) for x in (iso, circ, oriz))
    kd, kr = vetro_diffusa(beta)
    kb = (1 - np.exp(-pos(cosi) / AR)) / (1 - np.exp(-1 / AR))
    eff = kb * (dire + circ) + kd * (iso + oriz) + kr * rif
    if bif > 0:
        eff = eff + bif * (dni * pos(-cosi) + dhi * (1 - np.cos(b)) / 2 + ghi * albedo * (1 + np.cos(b)) / 2)
    return np.where(su, dire + iso + circ + oriz + rif, 0.0), np.where(su, eff, 0.0)


def potenza_dc(eff, poa, ta, gamma, noct):
    """kW per kWp prima delle perdite di sistema; gamma in %/°C."""
    g = pos(eff) * SPETTRO / 1000
    k1, k2 = K_RECENTI if gamma >= -0.32 - 1e-9 else K_PRECEDENTI
    ln = np.log(np.where(g > 0, g, 1.0))
    return np.where(g > 0, pos(g * pos(1 + k1 * ln + k2 * ln ** 2) * (1 + gamma / 100 * (ta + poa * (noct - 20) / 800 - 25))), 0.0)


def forma(ghi, alt, pin, fisiche):
    """Fattori dei quattro quarti d'ora [8760 × 4], media 1 (FORMULE A7)."""
    cz = np.sin(np.radians(alt))
    ok = (alt > 0) & (ghi > 0) & (cz > 0.1) & (fisiche > 0)
    h = np.where(ok, np.minimum(1.2, ghi / (1098 * np.maximum(cz, .1) * np.exp(-0.057 / np.maximum(cz, .1)))), np.nan)
    pr, su = np.r_[np.nan, h[:-1]], np.r_[h[1:], np.nan]
    pr, su = np.where(np.isnan(pr), h, pr), np.where(np.isnan(su), h, su)
    sg = np.where(ok, np.minimum(0.45, 0.8 * h * pos(1 - h) + 0.5 * np.sqrt(((h - pr) ** 2 + (h - su) ** 2) / 2)), 0.0)
    t = np.where(pin > 0, np.clip((np.r_[pin[1:], 0] - np.r_[0, pin[:-1]]) / 2 / np.where(pin > 0, pin, 1), -1, 1), 0.0)
    return 1 + t[:, None] * TAU + sg[:, None] * UU


def verso_rete(pu, k, pac, k0, distacchi):
    """Uscita dell'inverter quarto per quarto → (kWh dei quarti, kW medi dell'inverter, kWh tagliati)."""
    x = pu[:, None] * k
    i, taglio = np.minimum(x, pac), pos(x - pac).sum(1) / 4
    return (i - k0 * i ** 2) * np.where(i > 0.7 * pac, 1 - distacchi / 100, 1) / 4, pu - taglio, taglio


def produzione(v: dict, cal: Calendario, ghi, dhi, t, pac=None) -> dict:
    """`v`: valori completi (id di campi.json). Serie nel riferimento `riferimento_orario_meteo`, NaN = vuoto."""
    h = np.arange(ORE)
    riga = (h - {"civile": 0 * h, "solare": cal.ol, "utc": 1 + cal.ol}[v["riferimento_orario_meteo"]]) % ORE
    g = np.nan_to_num(np.asarray(ghi, float)[riga], nan=0.0).clip(0)
    tm = np.array([np.nan if x is None else x for x in v["temperatura_mensile"]], float)[cal.mese]
    es = np.array([x or 0 for x in v["escursione_mensile"]], float)[cal.mese]
    ripiego = np.where(np.isnan(tm), 15.0, tm + es / 2 * np.cos(2 * np.pi * (cal.ora - 15) / 24))
    ta = np.asarray(t, float)[riga] if t is not None else np.full(ORE, np.nan)
    ta = np.where(np.isnan(ta), ripiego, ta)
    alt, az, extra = sole(cal.jd, v["lat"], v["lon"])
    d = np.asarray(dhi, float)[riga] if dhi is not None else np.full(ORE, np.nan)
    d = np.where(np.isnan(d), erbs(g, extra, np.sin(np.radians(np.maximum(alt, 0)))), np.minimum(pos(d), g))
    g = np.where(cal.fisiche == 0, 0.0, g)
    alb = np.array(v["albedo"], float)[cal.mese]
    campi = [(v["potenza_kwp" + s], v["inclinazione" + s], v["azimut" + s], v["ombre" + s] or 0) for s in ("", "_2", "_3") if (v["potenza_kwp" + s] or 0) > 0]
    kwp = sum(c[0] for c in campi)
    dc, poa_tot, per_campo = np.zeros(ORE), np.zeros(ORE), []
    for p, beta, azim, omb in campi:
        poa, eff = piano(g, d, alt, az, extra, beta, azim, alb, v["trasposizione"], v["bifaccialita"])
        e = p * potenza_dc(eff, poa, ta, v["gamma"], v["noct"]) * (1 - omb / 100)
        dc += e; poa_tot += p * poa
        per_campo.append((p, poa.sum() / 1000, e.sum()))
    eta = v["rendimento_inverter"] / 100
    pac = pac or v["potenza_ac"] or kwp / v["dc_ac"]
    pin = min(1, (1 - v["perdite"] / 100) / eta) * dc
    x = 100 * pin * eta / pac
    xs, ys = ([y for y in r if y is not None] for r in v["curva_inverter"])
    pu = np.where(x < v["soglia_avvio"], 0.0, pin * eta * np.interp(x, xs, ys) / 100)
    L, S = v["cavo_lunghezza"] or 0, v["cavo_sezione"] or 0
    kc = 0.0 if not (L > 0 and S > 0) else (2 * 0.0225 * L * pac * 1000 / (S * 230 ** 2) if v["fornitura"] == "monofase" else 0.0225 * L * pac * 1000 / (S * 400 ** 2))
    k = forma(g, alt, pin, cal.fisiche)
    Q, pinv, tinv = verso_rete(pu, k, pac, kc / pac, v["perdita_distacchi"])
    return {"P": Q.sum(1), "Q": Q, "k": k, "Pu": pu, "Pinv": pinv, "Tinv": tinv, "pac": pac, "kwp": kwp, "ta": ta, "poa": poa_tot / kwp, "campi": per_campo, "dc": dc, "k0": kc / pac}
