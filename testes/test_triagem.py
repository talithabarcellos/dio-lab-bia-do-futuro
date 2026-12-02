"""Confere a triagem em Python contra os problemas plantados nos dados.
Rode com: python testes/test_triagem.py"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

import contexto as ctx  # noqa: E402
import triagem as t  # noqa: E402

base = t.carregar_json("boas_praticas.json")
perfis = {p["id"]: p for p in t.carregar_json("perfil_pesquisador.json")}
res, curva, hist = t.carregar_dados()
falhas = []


def confere(nome, cond):
    print(("OK   " if cond else "FALHA"), nome)
    if not cond:
        falhas.append(nome)


for uid, p in perfis.items():
    tr = t.triar(p, base, res, curva)
    c = t.contagem(tr.alertas)
    texto = " | ".join(a.texto for a in tr.alertas)
    confere(f"{uid}: 3 altos, 3 médios, 2 informativos", c == {"alta": 3, "média": 3, "informativo": 2})
    confere(f"{uid}: R01 NTC 36,8 de actII-ORF4", "NTC de actII-ORF4 amplificou (Cq 36,8)" in texto)
    confere(f"{uid}: R04 rpoB 81,8%", "rpoB: eficiência = 81,8%" in texto)
    confere(f"{uid}: R08 rpoB 1,6 Cq e DP 0,84", "diferença de 1,6 Cq entre condições; DP = 0,84" in texto)
    confere(f"{uid}: R02 DP 0,53 e diferença 0,97", "DP = 0,53" in texto and "diferença entre réplicas = 0,97" in texto)
    confere(f"{uid}: R06 poço A4", "poço A4: 2 picos de melting" in texto)
    confere(f"{uid}: R07 só hrdB", "utilizáveis: 1 (hrdB)" in texto)
    confere(f"{uid}: R03 24,95 discrepante", "24,95 discrepante" in texto)
    confere(f"{uid}: R03 poço sem amplificação em rpoB", "um poço sem amplificação" in texto)
    confere(f"{uid}: hrdB sem alertas", tr.sem_alertas == ["hrdB (eficiência 98,9%, DP entre amostras 0,08)"])
    contexto = ctx.montar_contexto(p, tr, base, hist)
    confere(f"{uid}: toda linha de alerta tem origem", all(
        ("literatura" in l or "protocolo" in l) for l in contexto.splitlines() if l.startswith("- [R")))
    secao = contexto.split("Histórico recente:")[1] if "Histórico recente:" in contexto else ""
    datas_ctx = {l[2:12] for l in secao.strip().splitlines()}
    datas_proprias = set(hist[hist["usuario_id"] == uid]["data"])
    confere(f"{uid}: histórico só do próprio usuário", datas_ctx <= datas_proprias and len(datas_ctx) <= 2)

# hierarquia de limites: protocolo mais específico vence
t2 = " ".join(a.texto for a in t.triar(perfis["u2"], base, res, curva).alertas)
t3 = " ".join(a.texto for a in t.triar(perfis["u3"], base, res, curva).alertas)
confere("u2: DP 0,3 vem do protocolo do laboratório", "limite 0,3, protocolo do laboratório" in t2)
confere("u3: DP 0,15 vem do protocolo do experimento", "limite 0,15, protocolo do experimento" in t3)

# dados sem problema: nenhum alerta
res_ok = res.copy()
res_ok.loc[res_ok["tipo"] == "NTC", "cq"] = float("nan")
confere("NTC limpo não gera R01", not any(a.regra == "R01" for a in t.triar(perfis["u1"], base, res_ok, curva).alertas))

print("\nTudo certo." if not falhas else f"\n{len(falhas)} falha(s): {falhas}")
sys.exit(1 if falhas else 0)
