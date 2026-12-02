"""Bertha, assistente de triagem de qPCR e boas práticas de laboratório. Rode com: streamlit run app.py"""
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import agente  # noqa: E402
import contexto  # noqa: E402
import triagem as tri  # noqa: E402

try:  # .env opcional
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

st.set_page_config(page_title="Bertha | Triagem de qPCR", page_icon="🧬", layout="wide")


@st.cache_data
def carregar():
    base = tri.carregar_json("boas_praticas.json")
    perfis = tri.carregar_json("perfil_pesquisador.json")
    res, curva, hist = tri.carregar_dados()
    return base, perfis, res, curva, hist


base, perfis, res, curva, hist = carregar()

# ---------------------------------------------------------------- barra lateral
with st.sidebar:
    st.header("Bertha")
    st.caption("Assistente de triagem de dados de qPCR e boas práticas de laboratório. "
               "Dados fictícios (Streptomyces).")
    nomes = {f"{p['nome']} ({p['nivel']})": p for p in perfis}
    escolhido = st.selectbox("Usuário", list(nomes))
    perfil = nomes[escolhido]

    st.divider()
    provedor = st.selectbox("Modelo de linguagem", list(agente.PROVEDORES))
    modelo = st.text_input("Nome do modelo", agente.PROVEDORES[provedor]["modelo"],
                           help="Se der erro de modelo, copie o nome atual na documentação do provedor.")
    local = provedor in agente.LOCAIS
    if local:
        chave = st.text_input("Endereço do Ollama", value=agente.chave_do_ambiente(provedor),
                              help="Padrão: http://localhost:11434. Rode antes: ollama pull " + modelo)
        st.caption("Modelo local: nada sai do seu computador. Modelos pequenos seguem as regras com menos "
                   "firmeza que os da nuvem, então repita os testes de segurança.")
    else:
        chave = st.text_input("Chave de API", value=agente.chave_do_ambiente(provedor), type="password",
                              help="Fica só na memória desta sessão. Também pode vir de um arquivo .env.")
    pronto = agente.pronto_para_conversar(provedor, chave)
    if not pronto:
        st.info("Sem chave: modo demonstração (mostra a triagem em Python, sem conversa).")

    st.divider()
    if st.button("Nova conversa"):
        st.session_state.pop("mensagens", None)
        st.rerun()

# ---------------------------------------------------------------- triagem e contexto
resultado = tri.triar(perfil, base, res, curva)
ctx = contexto.montar_contexto(perfil, resultado, base, hist)
prompt_sistema = contexto.montar_prompt(contexto.system_prompt(), ctx)

if st.session_state.get("usuario") != perfil["id"]:  # trocou de usuário: recomeça
    st.session_state["usuario"] = perfil["id"]
    st.session_state["mensagens"] = []
mensagens = st.session_state.setdefault("mensagens", [])

aba_chat, aba_triagem, aba_fontes = st.tabs(["Conversa", "Triagem (Python)", "Fontes"])

# ---------------------------------------------------------------- aba: triagem
with aba_triagem:
    c = tri.contagem(resultado.alertas)
    col1, col2, col3 = st.columns(3)
    col1.metric("Alertas altos", c["alta"])
    col2.metric("Alertas médios", c["média"])
    col3.metric("Informativos", c["informativo"])
    st.caption("Todos os números abaixo são calculados em Python. O modelo de linguagem só os explica.")
    for a in resultado.alertas:
        icone = {"alta": "🔴", "média": "🟠", "informativo": "🔵"}[a.nivel]
        st.markdown(f"{icone} **{a.regra}** ({a.nivel}): {a.texto}")
    if resultado.sem_alertas:
        st.markdown("🟢 **Sem alertas:** " + "; ".join(resultado.sem_alertas))
    with st.expander("Contexto enviado ao modelo"):
        st.code(ctx, language="text")

# ---------------------------------------------------------------- aba: fontes
with aba_fontes:
    st.caption("Fontes citadas pelos alertas. Os limites são referências da literatura ou regras práticas "
               "e devem ser confirmados no protocolo do laboratório.")
    for f in base["fontes"]:
        st.markdown(f"[{f['id']}] [{f['titulo']}]({f['url']})" if f.get("url") else f"[{f['id']}] {f['titulo']}")


# ---------------------------------------------------------------- aba: conversa
def enviar(texto: str):
    mensagens.append({"role": "user", "content": texto})
    if not pronto:
        ja_analisou = any(m["role"] == "assistant" for m in mensagens)
        mensagens.append({"role": "assistant",
                          "content": agente.AVISO_SEM_LLM if ja_analisou else agente.resumo_demonstracao(resultado)})
        return
    try:
        resp = agente.responder(provedor, modelo, chave, prompt_sistema, mensagens)
    except Exception as e:  # mostra o erro sem derrubar o app
        mensagens.pop()
        st.session_state["erro"] = f"Não foi possível falar com o modelo: {type(e).__name__}: {e}"
        return
    mensagens.append({"role": "assistant", "content": resp})


with aba_chat:
    st.subheader(f"Olá, {perfil['nome'].split()[0]}!")
    if not mensagens:
        st.write("Clique em **Analisar minha corrida** ou escreva sua pergunta.")
        if st.button("Analisar minha corrida", type="primary"):
            enviar("Olá! Pode analisar minha corrida?")
            st.rerun()
    with st.expander("Usar em outra IA (sem chave de API)"):
        st.write("Copie o prompt abaixo (já com a triagem deste usuário) e cole como **primeira mensagem** em um "
                 "chat como Gemini ou ChatGPT. A Bertha analisa a corrida sozinha. Use uma conversa nova.")
        st.code(prompt_sistema, language="text")
    for m in mensagens:
        with st.chat_message("user" if m["role"] == "user" else "assistant"):
            st.markdown(m["content"])
    if "erro" in st.session_state:
        st.error(st.session_state.pop("erro"))
    pergunta = st.chat_input("Pergunte sobre a corrida ou sobre boas práticas")
    if pergunta:
        enviar(pergunta)
        st.rerun()
