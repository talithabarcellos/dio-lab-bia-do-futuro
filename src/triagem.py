"""Triagem de qualidade de dados de qPCR (regras R01 a R08).

Todo cálculo da Bertha acontece aqui, em Python. O LLM nunca calcula: ele só recebe
o resultado pronto (ver contexto.py) e o explica.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "data"
EPS = 1e-9
NIVEIS = {"alta": 0, "média": 1, "informativo": 2}

# Nome de cada limite que um protocolo pode sobrescrever (chaves de "limites" no perfil).
ROTULO_PROTOCOLO = {
    "protocolo_experimento": "protocolo do experimento",
    "protocolo_laboratorio": "protocolo do laboratório",
}


@dataclass
class Alerta:
    regra: str
    nivel: str  # "alta" | "média" | "informativo"
    texto: str
    fontes: list[int] = field(default_factory=list)
    gene: str | None = None


# ---------------------------------------------------------------- formatação (pt-BR)
def fmt(x: float, casas: int = 2) -> str:
    return f"{x:.{casas}f}".replace(".", ",")


def fmt_curto(x: float) -> str:
    """No mínimo 1 e no máximo 2 casas decimais (36.8 -> 36,8; 0.97 -> 0,97)."""
    s = f"{x:.2f}".rstrip("0")
    if s.endswith("."):
        s += "0"
    return s.replace(".", ",")


def fmt_num(x: float) -> str:
    """Inteiro sem casas (90), senão no máximo 2 casas (0,15)."""
    return str(int(round(x))) if abs(x - round(x)) < 1e-9 else fmt_curto(x)


def fontes_txt(ids: list[int]) -> str:
    return ("Fonte " if len(ids) == 1 else "Fontes ") + ", ".join(str(i) for i in ids)


# ---------------------------------------------------------------- carga dos dados
def carregar_json(nome: str):
    with open(DATA / nome, encoding="utf-8") as f:
        return json.load(f)


def carregar_dados(pasta: Path = DATA):
    resultados = pd.read_csv(pasta / "resultados_qpcr.csv")
    resultados["cq"] = pd.to_numeric(resultados["cq"], errors="coerce")  # "Undetermined" -> NaN
    curva = pd.read_csv(pasta / "curva_padrao.csv")
    historico = pd.read_csv(pasta / "historico_atendimento.csv")
    return resultados, curva, historico


# ---------------------------------------------------------------- hierarquia de limites
def limite(base_regra: dict, chave: str, valor_literatura: float, perfil: dict):
    """Devolve (valor, origem). Ordem: protocolo do experimento > protocolo do laboratório > literatura."""
    protocolo = perfil.get("protocolo") or {}
    for campo, rotulo in ROTULO_PROTOCOLO.items():
        p = protocolo.get(campo)
        if p and chave in (p.get("limites") or {}):
            return float(p["limites"][chave]), rotulo
    origem = "regra prática da literatura" if base_regra.get("regra_pratica") else "referência da literatura"
    return float(valor_literatura), origem


def _regras(base: dict) -> dict:
    return {r["id"]: r for r in base["regras_triagem"]}


# ---------------------------------------------------------------- regras
def r01_ntc(res: pd.DataFrame, genes: list[str], regra: dict) -> list[Alerta]:
    out = []
    ntc = res[res["tipo"] == "NTC"]
    fontes = regra["fonte_ids"]
    for _, linha in ntc.iterrows():
        if pd.notna(linha["cq"]):
            out.append(Alerta(
                "R01", "alta",
                f"NTC de {linha['gene']} amplificou (Cq {fmt_curto(linha['cq'])}). "
                f"Critério: qualquer amplificação (referência da literatura). {fontes_txt(fontes)}",
                fontes, linha["gene"]))
    for g in genes:
        if g not in set(ntc["gene"]):
            out.append(Alerta("R01", "alta",
                              f"{g}: sem NTC na corrida. Critério: um NTC por gene (referência da literatura). "
                              f"{fontes_txt(fontes)}", fontes, g))
    return out


def grupos_amostra(res: pd.DataFrame):
    a = res[res["tipo"] == "amostra"]
    return a.groupby(["gene", "condicao", "rep_biologica"], sort=False)


def r02_r03_replicas(res: pd.DataFrame, perfil: dict, base: dict, n_tecnicas: int) -> list[Alerta]:
    regras = _regras(base)
    r02, r03 = regras["R02"], regras["R03"]
    dp_lit = r02["parametro"]["dp_max_replicas"]["valor"]
    dif_lit = r02["parametro"]["diferenca_max_replicas"]["valor"]
    dp_max, dp_orig = limite(r02, "dp_max_replicas", dp_lit, perfil)
    dif_max, dif_orig = limite(r02, "diferenca_max_replicas", dif_lit, perfil)
    out = []
    for (gene, cond, bio), g in grupos_amostra(res):
        vals = sorted(g["cq"].dropna().tolist())
        local = f"{gene}, {cond}, BR{int(bio)}"
        n = len(vals)
        # R02: variação entre réplicas
        if n >= 2:
            dp = float(np.std(vals, ddof=1))
            dif = max(vals) - min(vals)
            partes = []
            if dp > dp_max + EPS:
                partes.append(f"DP = {fmt(dp)} (limite {fmt_curto(dp_max)}, {dp_orig})")
            if dif > dif_max + EPS:
                partes.append(f"diferença entre réplicas = {fmt(dif)} (limite {fmt_curto(dif_max)}, {dif_orig})")
            if partes:
                out.append(Alerta("R02", "média", f"{local}: {' e '.join(partes)}. "
                                  f"{fontes_txt(r02['fonte_ids'])}", r02["fonte_ids"], gene))
        # R03: réplicas concordantes (duas de três bastam, mas fica registrado)
        if n == n_tecnicas:
            if vals[-1] - vals[0] <= dif_max + EPS:
                continue
            d_baixo, d_alto = vals[1] - vals[0], vals[2] - vals[1]
            if min(d_baixo, d_alto) > dif_max + EPS:
                par, fora = None, None
            elif d_baixo <= d_alto:
                par, fora = (vals[0], vals[1]), vals[2]
            else:
                par, fora = (vals[1], vals[2]), vals[0]
            if par:
                texto = (f"{local}: 2 de {n_tecnicas} réplicas concordantes ({fmt(par[0])} e {fmt(par[1])}); "
                         f"{fmt(fora)} discrepante. Regra prática da literatura. {fontes_txt(r03['fonte_ids'])}")
                out.append(Alerta("R03", "informativo", texto, r03["fonte_ids"], gene))
                continue
        elif n >= 2 and vals[-1] - vals[0] <= dif_max + EPS:
            faltam = n_tecnicas - n
            quais = "um poço sem amplificação" if faltam == 1 else f"{faltam} poços sem amplificação"
            texto = (f"{local}: {n} de {n_tecnicas} réplicas ({quais}; as restantes concordam). "
                     f"Regra prática da literatura. {fontes_txt(r03['fonte_ids'])}")
            out.append(Alerta("R03", "informativo", texto, r03["fonte_ids"], gene))
            continue
        # nenhuma réplica concorda, ou quase todos os poços sem amplificação
        out.append(Alerta("R03", "alta",
                          f"{local}: sem réplicas concordantes ({n} de {n_tecnicas} poços com Cq). "
                          f"Não há resultado confiável para o grupo. Regra prática da literatura. "
                          f"{fontes_txt(r03['fonte_ids'])}", r03["fonte_ids"], gene))
    return out


def curva_padrao(curva: pd.DataFrame) -> dict[str, dict]:
    """Eficiência e R² por gene (regressão de Cq contra log10 da quantidade)."""
    res = {}
    for gene, df in curva.groupby("gene"):
        cols = [c for c in df.columns if c.startswith("cq_rep")]
        x = np.repeat(df["log10_quantidade"].to_numpy(), len(cols))
        y = df[cols].to_numpy().flatten()
        ok = ~np.isnan(y)
        slope, _ = np.polyfit(x[ok], y[ok], 1)
        r2 = float(np.corrcoef(x[ok], y[ok])[0, 1] ** 2)
        res[gene] = {"eficiencia": float((10 ** (-1 / slope) - 1) * 100), "r2": r2}
    return res


def r04_r05_curva(curva: pd.DataFrame, perfil: dict, base: dict) -> tuple[list[Alerta], dict]:
    regras = _regras(base)
    r04, r05 = regras["R04"], regras["R05"]
    emin, eo1 = limite(r04, "eficiencia_min", r04["parametro"]["min"], perfil)
    emax, eo2 = limite(r04, "eficiencia_max", r04["parametro"]["max"], perfil)
    r2min, r2o = limite(r05, "r2_min", r05["parametro"]["valor"], perfil)
    stats = curva_padrao(curva)
    out = []
    for gene, s in stats.items():
        if s["eficiencia"] < emin - EPS or s["eficiencia"] > emax + EPS:
            out.append(Alerta("R04", "alta",
                              f"{gene}: eficiência = {fmt(s['eficiencia'], 1)}%. Faixa {fmt_num(emin)} a "
                              f"{fmt_num(emax)}% ({eo1}). {fontes_txt(r04['fonte_ids'])}",
                              r04["fonte_ids"], gene))
        if s["r2"] < r2min - EPS:
            out.append(Alerta("R05", "média",
                              f"{gene}: R² da curva padrão = {fmt(s['r2'], 3)}. Mínimo {fmt_num(r2min)} ({r2o}). "
                              f"{fontes_txt(r05['fonte_ids'])}", r05["fonte_ids"], gene))
    return out, stats


def r06_melting(res: pd.DataFrame, perfil: dict, base: dict) -> list[Alerta]:
    r06 = _regras(base)["R06"]
    esperado, orig = limite(r06, "picos_melt_esperados", r06["parametro"]["valor"], perfil)
    out = []
    a = res[(res["tipo"] == "amostra") & (res["picos_melt"] > esperado)]
    for _, l in a.iterrows():
        out.append(Alerta("R06", "média",
                          f"{l['gene']}, {l['condicao']}, BR{int(l['rep_biologica'])}, poço {l['poco']}: "
                          f"{int(l['picos_melt'])} picos de melting. Esperado: {int(esperado)} ({orig}). "
                          f"{fontes_txt(r06['fonte_ids'])}", r06["fonte_ids"], l["gene"]))
    return out


def r08_estabilidade(res: pd.DataFrame, refs: list[str], perfil: dict, base: dict) -> tuple[list[Alerta], dict]:
    r08 = _regras(base)["R08"]
    dp_max, orig = limite(r08, "dp_max_entre_amostras", r08["parametro"]["valor"], perfil)
    out, stats = [], {}
    a = res[res["tipo"] == "amostra"]
    for g in refs:
        v = a[a["gene"] == g]["cq"].dropna()
        if len(v) < 2:
            continue
        dp = float(v.std(ddof=1))
        medias = a[a["gene"] == g].groupby("condicao")["cq"].mean()
        dif = float(medias.max() - medias.min()) if len(medias) > 1 else 0.0
        stats[g] = {"dp": dp, "dif": dif}
        if dp > dp_max + EPS:
            out.append(Alerta("R08", "alta",
                              f"{g}: diferença de {fmt_curto(dif)} Cq entre condições; DP = {fmt(dp)}. "
                              f"Limite {fmt_curto(dp_max)} ({orig}). {fontes_txt(r08['fonte_ids'])}",
                              r08["fonte_ids"], g))
    return out, stats


def r07_numero_refs(refs: list[str], alertas: list[Alerta], perfil: dict, base: dict) -> list[Alerta]:
    r07 = _regras(base)["R07"]
    minimo, orig = limite(r07, "min_genes_referencia", r07["parametro"]["valor"], perfil)
    problematicos = {a.gene for a in alertas if a.regra in ("R04", "R05", "R08") and a.gene in refs}
    ok = [g for g in refs if g not in problematicos]
    if len(ok) < minimo:
        nomes = ", ".join(ok) if ok else "nenhum"
        return [Alerta("R07", "média",
                       f"genes de referência utilizáveis: {len(ok)} ({nomes}). Mínimo: {int(minimo)} ({orig}). "
                       f"{fontes_txt(r07['fonte_ids'])}", r07["fonte_ids"])]
    return []


# ---------------------------------------------------------------- orquestração
@dataclass
class Triagem:
    alertas: list[Alerta]
    sem_alertas: list[str]
    curva: dict[str, dict]
    estabilidade: dict[str, dict]


def triar(perfil: dict, base: dict, res: pd.DataFrame, curva: pd.DataFrame) -> Triagem:
    exp = perfil["experimento_atual"]
    refs = exp["genes_referencia"]
    genes = exp["genes_alvo"] + refs
    n_tec = int(exp.get("replicas_tecnicas", 3))
    regras = _regras(base)

    alertas: list[Alerta] = []
    alertas += r01_ntc(res, genes, regras["R01"])
    alertas += r02_r03_replicas(res, perfil, base, n_tec)
    a45, stats_curva = r04_r05_curva(curva, perfil, base)
    alertas += a45
    alertas += r06_melting(res, perfil, base)
    a08, stats_est = r08_estabilidade(res, refs, perfil, base)
    alertas += a08
    alertas += r07_numero_refs(refs, alertas, perfil, base)

    alertas.sort(key=lambda a: (NIVEIS[a.nivel], a.regra))

    com_alerta = {a.gene for a in alertas if a.gene}
    sem = []
    for g in genes:
        if g in com_alerta:
            continue
        partes = []
        if g in stats_curva:
            partes.append(f"eficiência {fmt(stats_curva[g]['eficiencia'], 1)}%")
        if g in stats_est:
            partes.append(f"DP entre amostras {fmt(stats_est[g]['dp'])}")
        if partes:
            sem.append(f"{g} ({', '.join(partes)})")
    return Triagem(alertas, sem, stats_curva, stats_est)


def contagem(alertas: list[Alerta]) -> dict[str, int]:
    c = {"alta": 0, "média": 0, "informativo": 0}
    for a in alertas:
        c[a.nivel] += 1
    return c
