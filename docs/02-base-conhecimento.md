# Base de Conhecimento

## Dados Utilizados

Todos os dados são **fictícios**. Os nomes de genes e organismo são ilustrativos e devem ser revisados antes de qualquer uso além do protótipo.

| Arquivo | Formato | Utilização no Agente |
|---------|---------|---------------------|
| `perfil_pesquisador.json` | JSON | Define o **nível** do usuário (iniciante, intermediário, avançado), as preferências e o experimento em andamento. Personaliza o tom e a profundidade |
| `boas_praticas.json` | JSON | Regras de triagem com limites e fonte, boas práticas de bancada, glossário e lista de fontes. É a única origem de critérios que o agente pode citar |
| `resultados_qpcr.csv` | CSV | Dados da corrida (Cq por poço, controles, picos de melting) que o módulo Python analisa |
| `curva_padrao.csv` | CSV | Curva padrão por gene (5 diluições seriadas 1:10 em triplicata), usada para calcular eficiência e R² |
| `historico_atendimento.csv` | CSV | Contextualiza interações anteriores (dúvidas já esclarecidas, pendências) |

---

## Adaptações nos Dados

Os arquivos originais do desafio eram financeiros. Troquei todos por equivalentes de laboratório, mantendo a mesma lógica de uso:

| Original (financeiro) | Adaptação (laboratório) |
|---|---|
| `perfil_investidor.json` | `perfil_pesquisador.json`, com 3 perfis de teste (um por nível) |
| `produtos_financeiros.json` | `boas_praticas.json` (regras, boas práticas e glossário) |
| `transacoes.csv` | `resultados_qpcr.csv` e `curva_padrao.csv` |
| `historico_atendimento.csv` | `historico_atendimento.csv` (mesmo formato, novo conteúdo) |

### Problemas plantados nos dados de qPCR

Para testar a triagem, os dados de `resultados_qpcr.csv` e `curva_padrao.csv` contêm problemas conhecidos e rastreáveis a uma regra:

| Problema | Onde | Regra |
|---|---|---|
| NTC do gene alvo amplificou (Cq 36,8) | `actII-ORF4`, poço NTC | R01 |
| Réplica discrepante (DP = 0,53 e diferença de 0,97 Cq entre réplicas técnicas) | `actII-ORF4`, estresse nutricional, replicata biológica 2 | R02 |
| Triplicata com 2 réplicas concordantes (24,10 e 23,98) e 1 discrepante (24,95) | `actII-ORF4`, estresse nutricional, replicata biológica 2 | R03 (informativo) |
| Poço sem amplificação; as 2 réplicas restantes concordam | `rpoB`, controle, replicata biológica 1 | R03 (informativo) |
| Eficiência fora da faixa (81,8%) | Curva padrão do `rpoB` | R04 |
| Dois picos na curva de melting | `actII-ORF4`, controle, replicata biológica 2, poço A4 | R06 |
| Gene de referência instável (diferença de 1,6 Cq entre condições, DP = 0,84) | `rpoB` | R08 |
| Apenas 1 gene de referência utilizável (`hrdB`) | Experimento completo | R07 |
| Tudo dentro do esperado (eficiência de 98,9%, DP entre amostras de 0,08) | `hrdB` | Caso de controle sem alertas |

Esses números foram conferidos em Python ao gerar os arquivos. Eles servem de gabarito nos testes do Passo 5.

---

## Estratégia de Integração

### Como os dados são carregados?

1. Os JSON e CSV são carregados **no início da sessão**.
2. O módulo de triagem em Python (pandas) **calcula** média, DP, eficiência, R², diferenças entre condições e gera uma lista de alertas, cada um ligado a uma regra do `boas_praticas.json`.
3. Somente depois o LLM entra, para interpretar e explicar.

> O código ainda será escrito no Passo 4. Esta seção descreve o desenho adotado.

### Como os dados são usados no prompt?

O contexto enviado ao LLM é **montado dinamicamente**, com apenas o necessário:

- o **perfil** do usuário (nível e preferências);
- os **resultados já calculados** pela triagem (o LLM não recebe a tabela bruta para calcular);
- **somente as regras que dispararam** e as boas práticas relacionadas, com suas fontes;
- os termos do **glossário** que a explicação usar (apenas para o nível iniciante);
- um **resumo do histórico** recente do usuário.

Esse recorte reduz o risco de alucinação, porque o modelo só tem acesso ao que pode citar.

---

## Exemplo de Contexto Montado

> Exemplo ilustrativo e simplificado. O contexto real é gerado por `src/contexto.py` (veja `testes/prompt_pronto_iniciante.txt`), e nele toda linha de alerta traz a origem do limite.

```
Perfil do usuário:
- Nome: Ana Souza
- Nível: iniciante (explicar termos e sugerir passo a passo)
- Experimento: expressão de actII-ORF4 em Streptomyces sp. (dados fictícios)
- Genes de referência: hrdB, rpoB

Resultados da triagem (calculados em Python):
- [R01 | alta] NTC de actII-ORF4 amplificou (Cq 36,8)
- [R02 | média] actII-ORF4, estresse_nutricional, BR2: DP = 0,53 (limite 0,2, regra prática da literatura); diferença entre réplicas = 0,97 (limite 0,5, regra prática)
- [R06 | média] actII-ORF4, controle, BR2, poço A4: 2 picos de melting
- [R03 | informativo] actII-ORF4, estresse_nutricional, BR2: 2 de 3 réplicas concordantes (24,10 e 23,98); 24,95 discrepante
- [R03 | informativo] rpoB, controle, BR1: 2 de 3 réplicas (um poço sem amplificação; as duas restantes concordam)
- [R04 | alta] rpoB: eficiência = 81,8% (faixa 90 a 110%)
- [R08 | alta] rpoB: diferença de 1,6 Cq entre condições; DP = 0,84 (limite 0,5)
- [R07 | média] genes de referência utilizáveis: 1 (hrdB)
- Sem alertas: hrdB (eficiência 98,9%, DP entre amostras 0,08)

Fontes das regras acionadas: [2], [3], [4], [5], [6], [8], [9], [11]

Histórico recente:
- 2026-10-19: dúvida sobre réplicas diferentes (resolvida)
- 2026-11-16: dúvida sobre registro no caderno de laboratório (resolvida)
```
