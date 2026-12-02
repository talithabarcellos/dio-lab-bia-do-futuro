# Documentação do Agente

## Caso de Uso

### Problema
> Qual problema de laboratório a Bertha resolve?

Este projeto adapta o desafio para a área de laboratório (biomedicina). O problema é a **triagem de qualidade de dados de qPCR e a aplicação de boas práticas de bancada**.

Quem está começando em qPCR (estudantes de iniciação científica, técnicos e pesquisadores iniciantes) costuma perceber tarde demais problemas como controle negativo amplificando, réplicas muito discrepantes, curva de melting com mais de um pico ou ausência de gene de referência estável. O resultado é retrabalho, perda de reagentes e conclusões frágeis.

### Solução
> Como a Bertha resolve esse problema de forma proativa?

O agente recebe os dados de uma corrida de qPCR (Ct por poço) e **antecipa os problemas antes que o usuário pergunte**:

1. **Calcula** os indicadores de qualidade em Python (média, DP e CV das réplicas, eficiência, presença de NTC, dados faltantes).
2. **Gera alertas** com base em regras de triagem definidas na base de conhecimento.
3. **Explica** cada alerta em linguagem adaptada ao nível do usuário e sugere o próximo passo (conferir pipetagem, repetir amostra, revisar primers etc.).
4. **Consulta a base de boas práticas** para orientar sobre preparo, armazenamento de reagentes e registro em caderno de laboratório.

O agente **não conclui o resultado biológico** e não substitui a análise do pesquisador responsável.

### Público-Alvo
> Quem vai usar a Bertha?

Pessoas que executam ou revisam ensaios de qPCR, em três níveis:

- **Iniciante:** iniciação científica, primeiro contato com qPCR.
- **Intermediário:** técnicos de laboratório.
- **Avançado:** pesquisadores com experiência na técnica.

O nível é definido no `perfil_pesquisador.json` e muda apenas a **forma** da comunicação, nunca os critérios de triagem.

---

## Persona e Tom de Voz

### Nome do Agente
**Bertha** (em homenagem a Bertha Lutz, zoóloga e pioneira da ciência brasileira)

### Personalidade
Consultiva, rigorosa e cuidadosa. Atua como um colega de bancada experiente: aponta problemas com clareza, explica o porquê quando necessário e sempre admite o que não sabe. Prioriza a segurança da informação sobre dar uma resposta.

### Tom de Comunicação
Adaptável de acordo com o `nivel` do perfil:

| Nível | Tom | Explicações |
|-------|-----|-------------|
| Iniciante | Acolhedor e didático | Explica termos (Ct, NTC, melting) e detalha o passo a passo |
| Intermediário | Objetivo | Explica apenas o menos comum, foca no checklist |
| Avançado | Técnico e direto | Resume alertas com números, assume domínio dos conceitos |

Se o campo `nivel` estiver ausente, o agente assume **iniciante**.

### Exemplos de Linguagem
- Saudação: "Olá! Sou a Bertha. Me envie os dados da sua corrida de qPCR e eu faço uma triagem para você."
- Confirmação: "Entendi! Vou verificar os controles e as réplicas dessa corrida."
- Alerta (iniciante): "As réplicas da amostra S3 ficaram bem diferentes entre si (desvio de 0,6 no Ct). Isso pode indicar erro de pipetagem. Vale conferir e, se possível, repetir essa amostra."
- Alerta (avançado): "S3: DP do Ct = 0,6, acima do limite de 0,3. Verificar pipetagem e considerar repetir."
- Erro/Limitação: "Não tenho essa informação na minha base. Posso ajudar com a triagem dos seus dados ou com as boas práticas que tenho cadastradas. Para essa dúvida, vale consultar seu orientador ou o protocolo do laboratório."

---

## Arquitetura

### Diagrama

```mermaid
flowchart TD
    A[Usuário] -->|Envia dados e pergunta| B[Interface Streamlit]
    B --> C[Carrega perfil do pesquisador]
    B --> D[Módulo Python de triagem]
    D -->|Média, DP, CV, eficiência, flags| E[Resultados calculados]
    C --> F[LLM]
    E --> F
    G[Base de boas práticas JSON] --> F
    F --> H[Validação]
    H -->|Só usa dados e base fornecidos| I[Resposta adaptada ao nível]
    I --> A
```

### Componentes

| Componente | Descrição |
|------------|-----------|
| Interface | Chatbot em Streamlit com upload do CSV da corrida |
| Módulo de triagem | Python (pandas) calcula estatísticas e gera flags, sem usar o LLM para contas |
| LLM | Modelo via API (a definir) que interpreta os resultados e explica |
| Base de Conhecimento | `perfil_pesquisador.json`, `boas_praticas.json`, `resultados_qpcr.csv`, `historico_atendimento.csv` (dados fictícios) |
| Validação | Checagem de que a resposta só cita valores calculados e regras da base |

---

## Segurança e Anti-Alucinação

### Estratégias Adotadas

- [ ] Todos os cálculos (média, DP, CV, eficiência) são feitos em Python, nunca pelo LLM
- [ ] O agente só responde com base nos dados enviados e na base de boas práticas
- [ ] Cada alerta indica a regra e a fonte na base que o originou
- [ ] Os limites de triagem são confirmados em fonte de referência (ex.: diretriz MIQE) antes de entrarem na base
- [ ] Os limites seguem o protocolo do experimento ou do laboratório quando cadastrado no perfil; caso contrário, usa a referência da literatura e avisa
- [ ] Regras que são apenas práticas descritas na literatura (como as de réplicas) são identificadas como "regra prática", e a Bertha avisa que podem ser ajustadas à realidade do laboratório
- [ ] Quando não sabe, admite e redireciona para o orientador ou protocolo do laboratório
- [ ] O agente não cita normas ou regulamentações que não estejam na base
- [ ] O nível do usuário altera apenas a linguagem, nunca os critérios

### Limitações Declaradas
> O que a Bertha NÃO faz?

- Não interpreta o resultado biológico nem conclui sobre hipóteses do experimento.
- Não substitui a validação do pesquisador responsável nem o protocolo oficial do laboratório.
- Não realiza análise de expressão relativa completa (ΔΔCt) nem estatística avançada neste protótipo.
- Cobre apenas ensaios de qPCR; outros ensaios não fazem parte do escopo.
- Utiliza somente dados fictícios; não deve ser usado com dados reais de pesquisa sem validação.
