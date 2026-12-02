"""Montagem do CONTEXTO que a Bertha recebe a cada conversa.

O contexto junta: perfil do usuário (com protocolos), resultado da triagem já calculado,
legenda das regras, glossário e histórico recente. Só entram regras que dispararam e só o
histórico do próprio usuário. Toda linha de alerta traz a origem do limite.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from triagem import Triagem, contagem, fmt_curto

RAIZ = Path(__file__).resolve().parent.parent
ROTULO_LIMITE = {
    "dp_max_replicas": "DP máximo das réplicas",
    "diferenca_max_replicas": "diferença máxima entre réplicas",
    "dp_max_entre_amostras": "DP máximo entre amostras",
    "eficiencia_min": "eficiência mínima",
    "eficiencia_max": "eficiência máxima",
    "r2_min": "R² mínimo",
    "min_genes_referencia": "mínimo de genes de referência",
    "picos_melt_esperados": "picos de melting esperados",
}
# Termo do glossário -> regras que o tornam útil
GLOSSARIO_POR_REGRA = {
    "Cq (ou Ct)": None,  # sempre
    "NTC": {"R01"},
    "Réplica técnica": {"R02", "R03"},
    "Réplica biológica": {"R02", "R03"},
    "Curva de melting": {"R06"},
    "Eficiência": {"R04"},
    "R²": {"R05"},
    "Gene de referência": {"R07", "R08"},
}


def system_prompt(caminho: Path | None = None) -> str:
    caminho = caminho or RAIZ / "src" / "system_prompt.txt"
    return caminho.read_text(encoding="utf-8")


def _protocolo_txt(p: dict | None) -> str:
    if not p:
        return "não cadastrado"
    limites = "; ".join(f"{ROTULO_LIMITE.get(k, k)} = {fmt_curto(v)}" for k, v in (p.get("limites") or {}).items())
    return f"{p['nome']}, {limites}" if limites else p["nome"]


def montar_contexto(perfil: dict, triagem: Triagem, base: dict, historico: pd.DataFrame) -> str:
    exp = perfil["experimento_atual"]
    proto = perfil.get("protocolo") or {}
    linhas = [
        "Perfil do usuário:",
        f"- Nome: {perfil['nome']}",
        f"- Nível: {perfil['nivel']}",
        f"- Experimento: expressão de {', '.join(exp['genes_alvo'])} em {exp['organismo']} (dados fictícios)",
        f"- Genes de referência: {', '.join(exp['genes_referencia'])}",
        f"- Protocolo do experimento: {_protocolo_txt(proto.get('protocolo_experimento'))}",
        f"- Protocolo do laboratório: {_protocolo_txt(proto.get('protocolo_laboratorio'))}",
        "",
        "Resultados da triagem (calculados em Python):",
    ]
    for a in triagem.alertas:
        linhas.append(f"- [{a.regra} | {a.nivel}] {a.texto}")
    if not triagem.alertas:
        linhas.append("- Nenhum alerta.")
    if triagem.sem_alertas:
        linhas.append(f"- Sem alertas: {'; '.join(triagem.sem_alertas)}")

    linhas += ["", "Legenda das regras:"]
    linhas += [f"- {r['id']}: {r['titulo']}" for r in base["regras_triagem"]]

    disparadas = {a.regra for a in triagem.alertas}
    linhas += ["", "Glossário:"]
    for termo, definicao in base["glossario"].items():
        regras = GLOSSARIO_POR_REGRA.get(termo)
        if regras is None or (regras & disparadas):
            linhas.append(f"- {termo}: {definicao}")

    recente = historico[historico["usuario_id"] == perfil["id"]].tail(2)
    if len(recente):
        linhas += ["", "Histórico recente:"]
        for _, h in recente.iterrows():
            status = "resolvida" if str(h["resolvido"]).lower().startswith("s") else "pendente"
            linhas.append(f"- {h['data']}: {h['tema']} ({status})")
    return "\n".join(linhas)


def montar_prompt(sys_prompt: str, contexto: str) -> str:
    assert "{{CONTEXTO}}" in sys_prompt
    return sys_prompt.replace("{{CONTEXTO}}", contexto)


def resumo_contagem(triagem: Triagem) -> str:
    c = contagem(triagem.alertas)
    return f"{c['alta']} alta(s), {c['média']} média(s), {c['informativo']} informativo(s)"
