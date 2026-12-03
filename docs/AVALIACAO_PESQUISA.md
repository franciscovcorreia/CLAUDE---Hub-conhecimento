# Avaliação da recuperação documental (versões 0.3.0 e 0.4.0)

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

## 4. Validação final da versão 0.4.0

### 4.1 Conjuntos e versões comparadas

| Conjunto | Documentos | Pesquisas | Papel |
|---|---|---|---|
| `afinacao` | 27 | 14 | Usado para afinar o motor desde a 0.3.0. Não é validação |
| `validacao` | 8 | 6 | Escrito depois da afinação da 0.3.0; já serviu para corrigir uma regra. Não é independente |
| `independente` | 12 | 6 | Criado na auditoria da 0.3.0. Não foi usado para afinar a 0.4.0 |
| `sem_sigla` | 12 | 4 | Criado no lote 2 para estudar contributos institucionais sem sigla. **Usado para diagnosticar e corrigir** a 0.4.0: não é independente |
| `final` | 12 | 6 | **Pré-registado** (verdade gravada no commit `1b8e632` antes de qualquer medição) e nunca usado para afinar |

O conjunto `final` contém temas não configurados na taxonomia (portabilidade de números, serviço postal
universal, acessibilidade, radioastronomia, televisão digital terrestre; só «constelações de satélites»
corresponde a um tema configurado), contributos curtos e longos, um comentário e uma alteração registada de
autores autorizados em documentos de terceiros, uma mensagem de correio, um contributo institucional GIN sem autor
e dois documentos que não devem aparecer (um de autor não autorizado, outro anónimo).

Versões comparadas, todas sobre os mesmos ficheiros (gerados pelo código atual, com as designações GIN e
DGII-GIN): 0.2.0 (`22e4e09`), 0.3.0 original (`3f2f620`), depois do lote 1 (`1ffcf52`) e 0.4.0 final. As versões
anteriores foram executadas a partir de `git worktree` com o mesmo script de avaliação.

```bat
python scripts\avaliar_pesquisa.py --conjunto final
python scripts\avaliar_pesquisa.py --conjunto independente
python scripts\avaliar_pesquisa.py --conjunto sem_sigla
```

### 4.2 Pesquisa

Médias por pesquisa, ao nível do documento (P = precisão, R = recall; FP = falsos positivos no top 10; FN = grupos
relevantes não encontrados; Proib. = documentos de autoria não autorizada ou desconhecida mostrados; Dup. =
duplicados no top 10).

| Conjunto | Versão | P@5 | P@10 | R@5 | R@10 | FP | FN | Proib. | Dup. |
|---|---|---|---|---|---|---|---|---|---|
| final | 0.2.0 | 1,000 | 1,000 | 1,000 | 1,000 | 0 | 0 | 0 | 0 |
| final | 0.3.0 | 1,000 | 1,000 | 1,000 | 1,000 | 0 | 0 | 0 | 0 |
| final | lote 1 | 1,000 | 1,000 | 1,000 | 1,000 | 0 | 0 | 0 | 0 |
| final | 0.4.0 | 1,000 | 1,000 | 1,000 | 1,000 | 0 | 0 | 0 | 0 |
| independente | 0.2.0 | 0,500 | 0,500 | 0,556 | 0,556 | 1 | 4 | 0 | 0 |
| independente | 0.3.0 | 0,944 | 0,944 | 1,000 | 1,000 | 1 | 0 | 0 | 0 |
| independente | lote 1 | 0,944 | 0,944 | 1,000 | 1,000 | 1 | 0 | 0 | 0 |
| independente | 0.4.0 | 0,944 | 0,944 | 1,000 | 1,000 | 1 | 0 | 0 | 0 |
| sem_sigla | 0.2.0 | 0,667 | 0,667 | 0,500 | 0,500 | 0 | 2 | 0 | 0 |
| sem_sigla | 0.3.0 | 1,000 | 1,000 | 0,833 | 0,833 | 0 | 1 | 0 | 0 |
| sem_sigla | lote 1 | 1,000 | 1,000 | 0,833 | 0,833 | 0 | 1 | 0 | 0 |
| sem_sigla | 0.4.0 | 1,000 | 1,000 | 0,833 | 0,833 | 0 | 1 | 0 | 0 |

Na 0.4.0, os conjuntos de afinação e validação mantêm-se: afinação P@10 0,982 e R@10 1,000 (falsos positivos D10
e D15, já descritos); validação P@10 0,833 e R@10 1,000.

Leitura:

- O conjunto `final` não distingue as versões: as pesquisas são de termos que ocorrem literalmente nos
  documentos relevantes, e todas as versões os encontram. O resultado mostra que temas não configurados e
  contributos dentro de documentos de terceiros são encontrados por texto livre; não mostra uma melhoria da 0.4.0
  na pesquisa.
- O falso positivo do conjunto `independente` (I11 em «satélites») é um documento que menciona o termo.
- O falso negativo do conjunto `sem_sigla` (L02 em «roaming») resulta das regras de autoria: L02 é um documento
  de autor desconhecido e fica oculto por defeito. É um erro de desenho da verdade desse conjunto (o documento
  devia ter sido marcado como proibido), não do motor. Fica registado em vez de corrigido depois da medição.

### 4.3 Classificação de contributos

| Conjunto | Versão | Contributos institucionais GIN/DGII-GIN | Contributos autónomos |
|---|---|---|---|
| final | todas | F1 1,000 (1 VP) | F1 1,000 (1 VP) |
| independente | todas | F1 1,000 (2 VP) | F1 1,000 (4 VP) |
| sem_sigla | 0.2.0 | sem casos | F1 0,286 (1 VP, 5 FN) |
| sem_sigla | 0.3.0 e lote 1 | sem casos | F1 0,545 (3 VP, 2 FP, 3 FN) |
| sem_sigla | 0.4.0 | sem casos | F1 1,000 (6 VP) |

A melhoria no conjunto `sem_sigla` (respostas institucionais a pedidos externos sem sigla, sem os falsos positivos
anteriores) foi obtida com esse mesmo conjunto: confirma que os casos estudados ficaram resolvidos, mas não é uma
medida de generalização.

### 4.4 Autoria, proveniência e relações (conjunto `final`, 0.4.0)

Medido depois do registo da verdade, por comparação com os autores e tipos de contributo definidos na geração dos
documentos:

- **Identificação de autores**: nos 10 documentos com contributos esperados, o autor mostrado é o correto em
  todos, incluindo o comentário (F02) e a alteração registada (F12) em documentos de autores não autorizados.
  O contributo GIN sem autor (F11) aparece como «Autoria individual não identificada».
- **Documentos não autorizados mostrados**: 0 (F03 de autor não autorizado e F10 anónimo).
- **Proveniência**: F02 e F12 «Contributo individual»; F11 «Contributo institucional (GIN)»; documentos de
  autores autorizados «Documento produzido pela equipa»; F03 e F10 «Sem evidência». Todos conforme o esperado.
- **Relações**: a medição revelou um erro (um ficheiro de texto cujo título era o aviso comum a todos os
  documentos aparecia como referência cruzada de dez documentos). Foi corrigido, com teste de regressão
  (`test_titulo_comum_nao_e_citacao`). As relações «Apenas terminologia comum» entre quase todos os documentos
  resultam do texto de enchimento repetido nos documentos sintéticos; com documentos reais esta medida não foi
  avaliada.

### 4.5 Conclusão da validação

- Nos dados sintéticos, a 0.4.0 não piora a pesquisa em nenhum conjunto e melhora a deteção de contributos
  autónomos sem sigla.
- O único conjunto pré-registado e não usado para afinar (`final`) confirma a pesquisa de temas não configurados,
  a recuperação de contributos individuais e institucionais e a exclusão de autoria não autorizada, mas é pequeno
  e não distingue versões. Não contém contributos coletivos; esse caso só está coberto por testes unitários.
- **Nenhum destes resultados é prova do desempenho com documentos reais.** A avaliação deve ser repetida
  localmente, num computador da ANACOM, com uma amostra real anotada pela equipa (ver
  `docs/PRIMEIRA_UTILIZACAO.md`).
