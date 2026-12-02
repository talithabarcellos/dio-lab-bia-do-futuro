# 🧬 Bertha: Assistente de Triagem de Dados de qPCR e Boas Práticas de Laboratório

Projeto do desafio **"Construa Seu Assistente Virtual Com Inteligência Artificial"** (DIO), adaptado da proposta financeira para a área de **biomedicina**.

A Bertha, nomeada em homenagem a **Bertha Lutz** (zoóloga e pioneira da ciência brasileira), é um agente que **analisa dados de qPCR de forma proativa**, aponta problemas de qualidade e orienta boas práticas de bancada, com linguagem adaptada ao nível de quem usa.

> ⚠️ Projeto educacional. Usa **apenas dados fictícios**. Não substitui a análise do pesquisador responsável nem o protocolo do laboratório.

## O que a Bertha faz

1. **Triagem dos dados:** controles (NTC), variação entre réplicas, eficiência, curva de melting, genes de referência e dados faltantes.
2. **Boas práticas:** consulta uma base curada (preparo, contaminação, armazenamento, registro).
3. **Próximo passo:** sugere o que revisar ou repetir, **sem concluir o resultado biológico**.
4. **Personalização:** adapta tom e profundidade ao nível do usuário (iniciante, intermediário, avançado), definido no perfil.

### Princípio central de segurança

Os **cálculos são feitos em Python**, e o **LLM apenas interpreta e explica** os resultados. Cada alerta cita a regra e a fonte da base de conhecimento. Quando não sabe, a Bertha admite e redireciona.

## Estrutura do repositório

```
assistente-virtual-ia/
├── README.md
├── app.py             # interface Streamlit (conversa, triagem e fontes)
├── requirements.txt
├── .env.example       # modelo para as chaves de API (o .env nunca vai para o GitHub)
├── data/              # dados fictícios (perfil, boas práticas, resultados e curva padrão de qPCR, histórico)
├── docs/              # documentação dos 6 passos e análise dos testes
├── src/               # triagem.py (regras em Python), contexto.py, agente.py (LLM), system_prompt.txt
└── testes/            # test_triagem.py, prompts prontos para outras IAs e respostas brutas dos testes (resultados-brutos/)
```

## Como rodar

```bash
pip install -r requirements.txt
cp .env.example .env        # preencha só a chave do provedor que for usar (opcional)
streamlit run app.py
```

**Modelo local (Ollama): melhoria futura.** O app já tem o provedor "Ollama (local)", mas ele **não foi testado com um modelo real**. O prompt completo (regras + contexto) tem milhares de tokens, o que pesa em modelos locais pequenos e em versões gratuitas de IAs. A evolução prevista é uma versão compacta do prompt e do contexto, e repetir os testes de segurança com o modelo local.

**Sem chave de API (modo usado nesta entrega):** o app abre em **modo demonstração**. Ele mostra a triagem calculada em Python (alertas, regra, limite, origem e fonte) e traz, na aba Conversa, o **prompt pronto** do usuário escolhido. Para conversar com a Bertha, copie esse prompt e cole como primeira mensagem em um chat como Gemini ou ChatGPT, em uma conversa nova. Foi assim que os testes das rodadas 1 e 2 foram feitos. Os mesmos prompts estão em `testes/prompt_pronto_*.txt`.

**Com chave de API (opcional, não testado com um modelo real):** informe a chave de Gemini, Claude ou OpenAI na barra lateral (ou no `.env`) e a Bertha conversa dentro do app. O nome do modelo é editável, caso o padrão tenha sido atualizado pelo provedor.

Testes sem custo e sem chave: `python testes/test_triagem.py` (confere a triagem contra os problemas plantados nos dados).

## Como o app funciona

1. `src/triagem.py` aplica as regras R01 a R08 aos CSVs (Python/pandas), respeitando a hierarquia protocolo do experimento > protocolo do laboratório > literatura.
2. `src/contexto.py` monta o contexto (perfil, alertas com origem do limite, legenda das regras, glossário, histórico só do próprio usuário) e o junta ao `src/system_prompt.txt`.
3. `src/agente.py` envia o prompt e o histórico ao modelo. O modelo só explica os resultados, não calcula.
4. `app.py` é a interface (conversa, triagem e fontes).

## Status dos 6 passos

| # | Passo | Status |
|---|-------|--------|
| 1 | Documentação do agente | ✅ Documentado (`docs/01-documentacao-agente.md`) |
| 2 | Base de conhecimento | ✅ Documentado (5 arquivos de dados + `docs/02-base-conhecimento.md`) |
| 3 | Prompts | ✅ v0.3, com duas rodadas de testes adversariais (`docs/resultados-testes-v0.1.md` e `v0.2.md`) |
| 4 | Aplicação funcional | ✅ App em Streamlit (`app.py`, `src/`) com triagem em Python e modo demonstração. A conversa dentro do app com chave de API foi testada só com modelo simulado |
| 5 | Avaliação e métricas | 📝 Testes estruturados feitos; falta o feedback de 3 a 5 pessoas (`docs/04-metricas.md`) |
| 6 | Pitch | 📝 Roteiro pronto; falta gravar e colar o link (`docs/05-pitch.md`) |

## Decisões de projeto e a base de cada uma

| Decisão | Base | Fonte |
|---------|------|-------|
| Eficiência da reação entre **90% e 110%** | Faixa amplamente recomendada por guias e fabricantes | [3], [4], [8] |
| **R² da curva padrão** acima de ~0,98 | Linearidade da curva padrão | [3], [8] |
| Curva de melting com **pico único** (dímeros fundem em temperatura mais baixa) | Verificação de especificidade | [2], [4], [9] |
| **NTC sempre presente**; qualquer amplificação gera alerta | Controle de contaminação | [2], [3] |
| **Mínimo de 2 genes de referência** validados e estáveis | Normalização confiável | [4], [5] |
| **Réplicas concordantes:** em triplicata, se 2 de 3 concordam e a terceira é discrepante, usar as duas (informativo). Sem concordância, não há resultado confiável | Fluxograma de tratamento de réplicas. **Regra prática**, ajustável à realidade do laboratório. O artigo trata de miRNA circulante | [11] |
| Reportar **réplicas técnicas e biológicas separadas**, e **eficiência e R²** junto com a expressão | Checklist de relato do MIQE | [10] |
| **Variação entre réplicas técnicas:** DP padrão sugerido de **0,2** e diferença máxima de **0,5 Cq** (Cq médio até ~28), ambos ajustáveis | Não há valor único universal. O 0,5 é uma **regra prática** citada no artigo [11] (atribuída a Nolan et al., 2006), com faixa maior para Cq alto e eficiência baixa. Cada laboratório pode adotar outro critério | [5], [6], [11] |
| Sem **Ct de corte para o NTC** na base | Não foi encontrado valor confiável; o agente apenas sinaliza amplificação | n/a |
| Uso do termo **Cq** (com "Ct" explicado ao iniciante) | O MIQE padroniza "Cq" | [6], [7] |
| Limites **configuráveis** em `boas_praticas.json`, com fonte em cada regra | Cada alerta precisa ser rastreável | Decisão de projeto |
| **Protocolo do experimento > protocolo do laboratório > literatura** na escolha do limite | Cada laboratório e experimento pode usar critérios diferentes. A Bertha informa a origem do limite em cada alerta | Decisão de projeto |

> Os limites numéricos são **valores de referência de literatura** e variam entre laboratórios. Várias regras, como as de réplicas e de estabilidade do gene de referência, são **regras práticas** e não normas, e podem ser alteradas para a realidade do laboratório ou do experimento por meio do protocolo cadastrado no perfil. Antes de qualquer uso real, devem ser confirmadas no protocolo do próprio laboratório.

## Fontes

1. Bustin SA et al. **The MIQE Guidelines** (2009), *Clinical Chemistry* 55(4):611-622. [Texto](https://pubmed.ncbi.nlm.nih.gov/19246619/)
2. New England Biolabs (NEB). **FAQ: Why do I see amplification curves in my NTC samples?** [Página](https://www.neb.com/en/faqs/why-do-i-see-amplification-curves-in-my-ntc-samples)
3. **The Ultimate qPCR Assay Design Guide** (Lafayette College). [PDF](https://biology.lafayette.edu/wp-content/uploads/sites/77/2021/11/The-Ultimate-qPCR-Assay-Design-Guide.pdf)
4. Bio-Rad. **qPCR: validação de primers, melt curve e genes de referência**. [PDF](https://www.bio-rad.com/sites/default/files/2022-04/qPCR-article-figures-2-sided.pdf)
5. Barrick Lab. **Reference Gene qPCR**. [Página](https://barricklab.org/twiki/bin/view/Lab/RefGeneqPCR)
6. Bitesize Bio. **qPCR data analysis**. [Artigo](https://bitesizebio.com/87931/qpcr-analysis/)
7. Bustin SA et al. **MIQE 2.0: Revision of the MIQE Guidelines** (2025), *Clinical Chemistry* 71(6):634-651. [PDF](https://pure.amsterdamumc.nl/ws/files/172243169/Miqe-20.pdf)
8. Descritores da curva padrão, *JoVE* (2016). [Tabela](https://pmc.ncbi.nlm.nih.gov/articles/PMC4927785/table/d36e1070)
9. abm. **Tips for successful PCR and troubleshooting PCR/qPCR**. [Página](https://info.abmgood.com/polymerase-chain-reaction-pcr-qpcr-troubleshooting)
10. CASRAI. **MIQE guidelines: qPCR reporting checklist**. [Página](https://casrai.org/guides/miqe-guidelines-qpcr-reporting-checklist)
11. de Ronde MWJ, Ruijter JM, Lanfear D, et al. **Practical data handling pipeline improves performance of qPCR-based circulating miRNA measurements**. *RNA* 2017;23(5):811-821. [Artigo](https://pmc.ncbi.nlm.nih.gov/articles/PMC5393188). Contexto: miRNA circulante, com pouco molde. A lógica de réplicas é geral, mas os valores da Tabela 1 vêm de um modelo para baixa quantidade de molde.

## Tecnologias previstas

Python (pandas) para triagem, Streamlit para a interface e um LLM via API para interpretação e explicação.

## Créditos

Desafio proposto pela [DIO](https://github.com/digitalinnovationone/dio-lab-bia-do-futuro).

**Autoria e uso de IA:** a ideia do projeto, a adaptação para a biomedicina, o nome Bertha, a hierarquia de limites (protocolo do experimento > protocolo do laboratório > literatura), a decisão de marcar as "regras práticas" como ajustáveis, a conferência das fontes e a execução dos testes adversariais no Gemini e no ChatGPT são minhas. Usei o **Claude (Anthropic)** como assistente de estudo e de produção: rascunhos da documentação, dos dados fictícios e do prompt, o código em Python/Streamlit, a análise dos resultados dos testes e o rascunho do roteiro do pitch, que revisei e adaptei.
