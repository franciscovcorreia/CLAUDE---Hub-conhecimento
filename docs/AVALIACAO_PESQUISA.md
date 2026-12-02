# Avaliação da recuperação documental (versão 0.3.0)

Todas as medições abaixo foram executadas e não estimadas. Dados exclusivamente fictícios.

## 1. Método

- **Biblioteca de afinação** (`knowledge_hub.demo.benchmark`, conjunto `afinacao`): 27 documentos fictícios
  (D01 a D23, com versões e e-mails), com:
  - GIN no nome, GIN só no título, DGII-GIN só no texto (na versão 0.4.0 as siglas GIM e CIG dos documentos
    fictícios foram substituídas por GIN e DGII-GIN, sem outra alteração ao texto);
  - contributos sem qualquer sigla e títulos genéricos («Documento», «doc1», «Documento_final_v3»);
  - respostas a questionários em inglês e documentos extensos antigos (2019);
  - versões do mesmo documento, referências cruzadas (BoR (24) 123) e conversas de correio;
  - autores autorizados, não autorizados e desconhecidos;
  - armadilhas: lista de presenças com siglas, ata com GIN no cabeçalho, relatório que só menciona uma
    consulta, contributo GIN sobre outro tema.
- **Resultados esperados** definidos manualmente (`GROUND_TRUTH`), para 14 pesquisas: documentos relevantes,
  documentos proibidos (autoria não autorizada ou desconhecida) e classificação esperada de cada documento.
- **Biblioteca de validação** (conjunto `validacao`, 8 documentos e 6 pesquisas): escrita depois da afinação,
  com terminologia diferente, para medir a generalização.
- **Métricas**:
  - por pesquisa, ao nível do documento: precisão@10, recall@10 (por grupo de relevância; versões contam como
    um grupo), F1, falsos positivos no top 10 e documentos proibidos mostrados;
  - classificação: precisão e recall na identificação institucional e na deteção de contributos autónomos.
- **Comparação**: o mesmo script (`scripts/avaliar_pesquisa.py`) corre o motor da versão 0.2.0 (etiqueta
  `v0.2.0`, através de `git worktree`) e o motor atual, sobre os mesmos ficheiros.

```bat
python scripts\avaliar_pesquisa.py --conjunto afinacao
python scripts\avaliar_pesquisa.py --conjunto validacao
```

## 2. Resultados

### Biblioteca de afinação

| Medida | 0.2.0 | 0.3.0 |
|---|---|---|
| Precisão@10 (média) | 0,607 | 0,982 |
| Recall@10 (média) | 0,595 | 1,000 |
| F1 (média) | 0,600 | 0,990 |
| Grupos relevantes encontrados | 14/23 | 23/23 |
| Falsos positivos no top 10 | 2 | 2 |
| Documentos proibidos mostrados | 0 | 0 |
| Classificação institucional: recall | 0,80 | 1,00 |
| Classificação institucional: precisão | 1,00 | 1,00 |
| Contributos autónomos: recall | 0,818 | 1,000 |
| Contributos autónomos: precisão | 1,00 | 1,00 |

Pesquisas que falhavam na 0.2.0 e passaram a funcionar:

| Pesquisa | Causa da falha na 0.2.0 | Mecanismo na 0.3.0 |
|---|---|---|
| agentes de IA | documento só em inglês (*agentic AI*, *autonomous agents*) | expansão por proximidade temática |
| drones | documento usa «UAS» e «U-space» | expansão por proximidade temática |
| leilão 700 MHz obrigações de cobertura | termos em secções diferentes | pesquisa ao nível do documento |
| redes privadas 5G licenças locais | termos em secções diferentes | pesquisa ao nível do documento |
| Gigabit Infrastructure Act | documento sem autor, GIN só no corpo, não reconhecido como institucional | sinais estruturais (perguntas e respostas, recomendações) |
| espectro (recall 0,33 → 1,0) | só correspondência literal | expansão do conceito principal do tema |

Falsos positivos restantes («espectro»): D10 (menciona *spectrum sharing*) e D15 (contributo GIN sobre o
metaverso que menciona «espectro adicional»). Ambos contêm o termo; D15 surge abaixo dos documentos centrais
(teste `test_documento_institucional_nao_sobe_sem_relacao_com_a_pesquisa`).

### Biblioteca de validação

| Medida | 0.2.0 | 0.3.0 (primeira medição, independente) | 0.3.0 (final) |
|---|---|---|---|
| Precisão@10 | 0,417 | 0,750 | 0,833 |
| Recall@10 | 0,500 | 0,833 | 1,000 |
| Documentos proibidos mostrados | 0 | 0 | 0 |

A primeira medição da 0.3.0 é a única totalmente independente. Revelou que «satélites» não era reconhecido
como conceito principal do tema «Espaço e comunicações por satélite»; a regra foi generalizada (um conceito cujo
termo, com 4 ou mais letras, faz parte do nome do tema) e a medição final já beneficia dessa correção. O falso
positivo restante é uma agenda de reunião de um autor autorizado que menciona «Satélites» e «Serviço universal».

## 3. Limitações da avaliação

- As bibliotecas são pequenas e sintéticas, escritas pelo mesmo autor do motor. Os valores **não** são uma
  estimativa do desempenho com documentos reais.
- Os resultados esperados refletem as regras de autoria (o que deve aparecer na pesquisa normal).
- A avaliação deve ser repetida com uma amostra real anotada pela equipa, localmente (nunca no GitHub), usando o
  mesmo script com um ficheiro `verdade.json` próprio.
- As métricas mínimas ficam protegidas por um teste de regressão (`test_metricas_de_qualidade_minimas`).
