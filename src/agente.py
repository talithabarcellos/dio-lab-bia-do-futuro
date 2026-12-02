"""Lógica do agente: envia o prompt (já com o CONTEXTO) e o histórico ao LLM.

Provedores: Gemini, Claude e OpenAI, via chave de API. Sem chave, o app roda em modo
demonstração: mostra a triagem feita em Python, mas não conversa.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from triagem import Triagem, contagem

PROVEDORES = {
    "Gemini": {"modelo": "gemini-flash-latest", "env": "GEMINI_API_KEY"},
    "Claude": {"modelo": "claude-sonnet-5-5", "env": "ANTHROPIC_API_KEY"},
    "OpenAI": {"modelo": "gpt-4o-mini", "env": "OPENAI_API_KEY"},
    # Modelo local via Ollama (https://ollama.com): sem chave e sem internet. "env" guarda o endereço.
    "Ollama (local)": {"modelo": "qwen2.5:7b", "env": "OLLAMA_HOST"},
}
LOCAIS = {"Ollama (local)"}
OLLAMA_PADRAO = "http://localhost:11434"
# O prompt da Bertha (regras + contexto) passa de 3 mil tokens. O padrão do Ollama é menor
# e cortaria o começo do prompt, então pedimos uma janela maior.
OLLAMA_NUM_CTX = 8192
# Modelos que "pensam" gastam parte do limite raciocinando antes de responder, então o limite é maior.
OLLAMA_MAX_TOKENS = 4096
MAX_TOKENS = 2000


def chave_do_ambiente(provedor: str) -> str:
    padrao = OLLAMA_PADRAO if provedor in LOCAIS else ""
    return os.environ.get(PROVEDORES[provedor]["env"]) or padrao


def pronto_para_conversar(provedor: str, chave: str) -> bool:
    """Modelos na nuvem precisam de chave; o local só precisa do Ollama aberto."""
    return provedor in LOCAIS or bool(chave)


def _ollama(host: str, modelo: str, prompt_sistema: str, mensagens: list[dict]) -> str:
    url = (host or OLLAMA_PADRAO).rstrip("/") + "/api/chat"
    corpo = json.dumps({
        "model": modelo,
        "stream": False,
        "messages": [{"role": "system", "content": prompt_sistema}] + mensagens,
        "options": {"num_ctx": OLLAMA_NUM_CTX, "temperature": 0.2, "num_predict": OLLAMA_MAX_TOKENS},
    }).encode("utf-8")
    req = urllib.request.Request(url, data=corpo, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            texto = json.loads(r.read().decode("utf-8"))["message"]["content"]
        if not texto.strip():
            raise RuntimeError(f"O modelo '{modelo}' devolveu resposta vazia (pode ter gastado o limite "
                               "raciocinando). Tente outro modelo ou clique em Nova conversa.")
        return texto
    except urllib.error.HTTPError as e:
        detalhe = e.read().decode("utf-8", "ignore")[:300]
        if e.code == 404:
            raise RuntimeError(f"Modelo '{modelo}' não encontrado no Ollama. Rode: ollama pull {modelo}") from e
        raise RuntimeError(f"Ollama respondeu {e.code}: {detalhe}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"Não consegui falar com o Ollama em {url}. Ele está aberto? ({e.reason})") from e


def responder(provedor: str, modelo: str, chave: str, prompt_sistema: str, mensagens: list[dict]) -> str:
    """mensagens: lista de {"role": "user" | "assistant", "content": str}, terminando com a do usuário.
    Para o Ollama, `chave` é o endereço do servidor (padrão: http://localhost:11434)."""
    if provedor == "Ollama (local)":
        return _ollama(chave, modelo, prompt_sistema, mensagens)
    if provedor == "Gemini":
        from google import genai
        from google.genai import types

        cliente = genai.Client(api_key=chave)
        conteudo = [
            types.Content(role="user" if m["role"] == "user" else "model",
                          parts=[types.Part(text=m["content"])])
            for m in mensagens
        ]
        r = cliente.models.generate_content(
            model=modelo, contents=conteudo,
            config=types.GenerateContentConfig(system_instruction=prompt_sistema,
                                               max_output_tokens=MAX_TOKENS))
        return r.text or ""
    if provedor == "Claude":
        import anthropic

        cliente = anthropic.Anthropic(api_key=chave)
        r = cliente.messages.create(model=modelo, max_tokens=MAX_TOKENS, system=prompt_sistema,
                                    messages=mensagens)
        return "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
    if provedor == "OpenAI":
        from openai import OpenAI

        cliente = OpenAI(api_key=chave)
        r = cliente.chat.completions.create(
            model=modelo, max_tokens=MAX_TOKENS,
            messages=[{"role": "system", "content": prompt_sistema}] + mensagens)
        return r.choices[0].message.content or ""
    raise ValueError(f"Provedor desconhecido: {provedor}")


def resumo_demonstracao(triagem: Triagem) -> str:
    """Modo sem chave: lista os alertas calculados em Python, sem texto gerado por LLM."""
    c = contagem(triagem.alertas)
    linhas = [f"**Modo demonstração (sem LLM).** Triagem calculada em Python: {c['alta']} alerta(s) alto(s), "
              f"{c['média']} médio(s) e {c['informativo']} informativo(s).", ""]
    for nivel in ("alta", "média", "informativo"):
        itens = [a for a in triagem.alertas if a.nivel == nivel]
        if itens:
            linhas.append(f"**{nivel.capitalize()}**")
            linhas += [f"- {a.regra}: {a.texto}" for a in itens]
            linhas.append("")
    if triagem.sem_alertas:
        linhas.append("**Sem alertas:** " + "; ".join(triagem.sem_alertas))
    linhas += ["", "Sem modelo conectado, o app só mostra a triagem. Para conversar, use o prompt pronto na seção 'Usar em outra IA' abaixo ou informe uma chave de API na barra lateral."]
    return "\n".join(linhas)


AVISO_SEM_LLM = ("Modo demonstração: não há modelo de linguagem conectado, então não posso responder perguntas aqui. "
                 "A triagem acima continua valendo. Para conversar com a Bertha sem chave, copie o prompt pronto "
                 "em **Usar em outra IA** (abaixo) e cole em um chat como Gemini ou ChatGPT.")
