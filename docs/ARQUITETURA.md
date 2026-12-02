# Arquitetura técnica

## 1. Decisão de arquitetura

Aplicação de ambiente de trabalho em Python, com interface PySide6 (Qt 6) e base de dados SQLite com FTS5,
empacotada com PyInstaller. Foi mantida a arquitetura proposta, por ser a mais adequada aos requisitos:

| Requisito | Escolha | Alternativas avaliadas |
|---|---|---|
| Funcionamento local e sem Internet | Processo único, ficheiro SQLite local | Elasticsearch/OpenSearch, Solr (servidor Java, manutenção pesada para uma equipa); Tantivy/Whoosh (sem transações nem SQL para filtros) |
| Pesquisa textual | SQLite FTS5, `unicode61 remove_diacritics 2`, BM25 com pesos por coluna | Pesquisa vetorial (exige modelo de embeddings; adiada, ver 9) |
| Morfologia PT/EN | Radicais Snowball (português e inglês) numa coluna própria do índice | Lematizadores spaCy (modelos grandes, sem ganho claro para pesquisa) |
| Interface Windows | PySide6 (LGPL) | Electron/aplicação web local; Streamlit (servidor HTTP local, telemetria por defeito, sem diálogos nativos; ver INSTALACAO.md) |
| Distribuição sem administrador | ZIP portátil e instalador Inno Setup por utilizador | MSIX (assinatura obrigatória); instalação por máquina (exige administrador) |

## 2. Módulos

```
src/knowledge_hub/
  app.py, __main__.py   Arranque (bloqueio de rede, registos, janela)
  config.py             Definições e ficheiros YAML editáveis (autores, padrões, taxonomia)
  security.py           Bloqueio de comunicações externas
  resources/            Configuração por defeito (YAML)
  core/
    models.py           Segment, ExtractedDocument, tipos de conteúdo e de autoria
    text.py             Normalização, língua, radicais
    authors.py          Identificação de autores autorizados
    classify.py         Documentos prioritários GIN/DGII-GIN
    taxonomy.py         Temas e sinónimos
    entities.py         Entidades e referências normativas
  extractors/           Leitura e extração por formato (texto, comentários, alterações)
  indexing/
    library.py          Gestão de pastas e exclusões
    scanner.py          Leitura recursiva
    analysis.py         Autoria, temas, relevância, visibilidade
    service.py          Indexação incremental, deduplicação, retoma
  search/engine.py      Pesquisa, filtros, justificação
  services/related.py   Análise de documentos novos
  storage/db.py         Base de dados, migrações, integridade, cópias de segurança
  ui/                   Interface (uma página por ficheiro, detalhe e gráficos reutilizáveis)
  demo/                 Dados fictícios de demonstração e teste
```

Correspondência com a organização sugerida no Prompt 02, que foi adaptada para evitar pacotes com um único
ficheiro:

| Sugerido | Implementado |
|---|---|
| app/, ui/ | `app.py`, `ui/` |
| config/ | `config.py` + `resources/*.yaml` (por defeito) + `config/` na pasta de dados (em uso) |
| database/ | `storage/db.py` |
| ingestion/ | `indexing/library.py`, `indexing/scanner.py`, `indexing/service.py` |
| extractors/ | `extractors/` |
| authors/ | `core/authors.py` |
| classification/ | `core/classify.py`, `core/taxonomy.py`, `core/entities.py` |
| search/ | `search/engine.py` |
| services/ | `services/related.py`, `indexing/service.py` |
| logs/ | pasta `logs/` na pasta de dados (registos rotativos) e tabelas `runs`/`errors` (auditoria) |
| tests/, docs/, scripts/ | idem |

A interface não acede diretamente aos ficheiros: usa `Library`, `IndexService`, `SearchEngine` e
`analyse_new_document`, que também são usados pelos testes.

### Configuração editável sem alterar o código

| Ficheiro (pasta `config/` dos dados) | Conteúdo | Edição |
|---|---|---|
| `author_allowlist.yaml` | Autores autorizados, variantes, iniciais, e-mails | Página Autores ou editor de texto |
| `priority_document_patterns.yaml` | Siglas de grupo, expressões de contributo, pesos por zona, limiares | Editor de texto; variantes aprovadas na Gestão temática |
| `taxonomia.yaml` | Temas, conceitos e sinónimos | Página Gestão temática ou editor de texto |

Na primeira utilização são copiados de `src/knowledge_hub/resources/`. A versão 0.1 (JSON) é migrada
automaticamente.

## 3. Modelo de dados (SQLite)

| Tabela | Função |
|---|---|
| `folders`, `folder_exclusions` | Pastas da biblioteca e subpastas excluídas |
| `files` | Um registo por caminho físico (caminho original preservado, chave normalizada, tamanho, data, SHA-256, estado) |
| `file_folders` | Ligação ficheiro ↔ pasta (permite pastas sobrepostas) |
| `documents` | Um registo por conteúdo distinto (SHA-256): metadados, classificação, evidência, anexos (`parent_id`) |
| `segments` | Unidade pesquisável: parágrafo, célula, diapositivo, comentário, resposta, inserção, eliminação, anotação, mensagem. Guarda autor original, papel de autoria, data, página, secção, diapositivo, folha/célula, texto comentado, relação de resposta, relevância e visibilidade |
| `segments_fts` | Índice FTS5 (conteúdo externo) sobre texto, texto comentado, secção e radicais, mantido por gatilhos |
| `segment_themes`, `segment_entities`, `document_labels` | Facetas para filtros |
| `runs`, `errors` | Histórico de indexações e erros |
| `term_suggestions` | Termos propostos, por aprovar |
| `classification_overrides` | Decisões manuais sobre contributos institucionais (por SHA-256) |

## 4. Extração

| Formato | Método |
|---|---|
| DOCX/DOCM | Leitura direta do XML (lxml, sem resolução de entidades): parágrafos com secção (estilos de título e `outlineLvl`), tabelas, `w:ins`/`w:del`/`w:moveTo`/`w:moveFrom` com autor e data, comentários com `commentRangeStart/End` (texto comentado), respostas (`commentsExtended`), datas UTC (`commentsExtensible`), cabeçalhos, rodapés, notas, metadados |
| PDF | PyMuPDF: blocos por página, secção a partir do índice (marcadores), anotações (autor, conteúdo, datas, texto realçado, respostas `IRT`), OCR local com Tesseract quando a página não tem texto |
| XLSX/XLSM | openpyxl (valores e notas) + XML para comentários em conversa (`threadedComments`, `persons`) |
| XLS | xlrd (valores e notas com autor) |
| PPTX/PPTM | python-pptx (texto, tabelas, notas) + XML para comentários clássicos e modernos com respostas |
| DOC, PPT | Conversão local (LibreOffice ou Microsoft Office via COM) para OOXML e extração completa; sem conversor, leitura binária do texto principal do Word 97-2003 (piece table) e metadados OLE, marcada como parcial |
| EML | Biblioteca padrão `email`: cabeçalhos, corpo, separação de texto citado, remoção de assinaturas e avisos de confidencialidade, anexos |
| MSG | Leitura direta das propriedades MAPI com olefile, incluindo anexos |
| ODT/ODS/ODP | XML: texto, comentários (`office:annotation`) e controlo de alterações |
| TXT, MD, CSV, HTML, RTF | Leitores próprios / striprtf |
| PST/OST | Opcional via libpff; não testado |

Cada extração corre num processo separado (`ProcessPoolExecutor`), para que um ficheiro malformado não
interrompa a indexação. Proteções: limite de tamanho por ficheiro, limite de descompressão dos pacotes ZIP,
analisador XML sem entidades externas nem rede.

## 5. Autoria

Papéis distintos em cada segmento: autor do documento (metadados), autor do comentário, autor da alteração,
remetente. A correspondência com a lista de autores é determinística (ver `core/authors.py`): nome
normalizado, variantes configuradas, «Apelido, Nome», e-mail configurado, iniciais exatas configuradas, e
opcionalmente nome com apelidos intermédios. Nomes genéricos são autoria desconhecida. Nada é inferido por
semelhança.

Regra de visibilidade na pesquisa normal (critérios separados de autoria e classificação):

| Situação | Visível por defeito | Autor apresentado |
|---|---|---|
| Autor do segmento autorizado | Sim | Nome do autor e método de correspondência |
| Documento institucional (GIN/DGII-GIN) e segmento de texto do documento | Sim | «Autoria individual não identificada» |
| Comentário/alteração de autor não autorizado ou desconhecido | Não | (só com a opção de incluir conteúdo oculto) |
| Texto de documento com autor não autorizado ou desconhecido, não institucional | Não | idem |

Alterar a lista de autores reaplica as regras a todo o índice sem reler os ficheiros.

## 6. Classificação GIN/DGII-GIN

Os padrões estão em `priority_document_patterns.yaml`. Três famílias de evidência, combinadas:

1. **Siglas de grupo** (GIN, DGII-GIN), pesadas por zona: nome do ficheiro (4), título e assunto (3),
   metadados (3), cabeçalhos e primeiras páginas (2), texto integral (1, máximo 3 ocorrências). No corpo só
   contam em maiúsculas. Na versão 0.4.0 as siglas GIM e CIG, introduzidas por engano, foram retiradas
   (padrões, base de dados e configurações do utilizador são migrados automaticamente).
2. **Contexto de contributo**: tipos documentais genéricos (contributo, parecer, documento de posição, nota ou
   contributo técnico, observações e comentários, proposta ou recomendação, análise ou estudo, resposta
   institucional a qualquer pedido externo), com frases e expressões regulares editáveis. Nenhum tipo de
   processo (por exemplo, consultas públicas) é privilegiado.
3. **Sinais estruturais** (0.3.0), independentes da sigla e do nome: perguntas e respostas, recomendações ou
   conclusões, propostas de alteração ou de redação, observações na generalidade ou na especialidade,
   destinatário institucional, questionário, identificador de processo. Com soma ≥ 3, valem como contexto forte.

**Penalizações**: título ou nome com «ata», «presenças», «agenda», «ordem de trabalhos»: a sigla isolada fica não
confirmada.

| Nível | Regra | Institucional |
|---|---|---|
| Correspondência forte | Sigla em zona forte e contexto forte (expressões ou estrutura) | Sim |
| Correspondência provável | Sigla em zona forte com contexto só no corpo; sigla só no corpo com contexto forte | Sim |
| Possível correspondência | Sigla em zona forte em documento extenso sem contexto; contributo autónomo sem sigla; mensagens | Não |
| Correspondência não confirmada | Sigla sem contexto, ou documento penalizado | Não |

Cada documento recebe **categorias documentais** (GIN, DGII-GIN, Parecer, Documento de posição, Contributo
autónomo, Documento relacionado) e uma **explicação legível** gravada na base de dados
(`class_explanation`). A classificação é independente do filtro de autores. As decisões manuais prevalecem.

**Proveniência** (0.4.0, coluna `documents.provenance`), separada do nível de classificação e do filtro de
autores, calculada só a partir de evidência:

| Proveniência | Regra |
|---|---|
| Contributo institucional (GIN) ou (DGII-GIN) | Classificação forte ou provável; ou autor do documento é a identificação de grupo DGII-GIN |
| Documento produzido pela equipa | Autor do documento é um membro autorizado |
| Contributo coletivo | Comentários, alterações ou mensagens de dois ou mais autores autorizados num documento de terceiros |
| Contributo individual | Contributos de um único autor autorizado num documento de terceiros |
| Potencialmente relevante | Contexto de contributo sem identificação nem autoria da equipa (por validar) |
| Apenas menciona a equipa | A sigla surge sem contexto de contributo |
| Sem evidência | Nenhum dos anteriores |

Uma identificação de grupo (DGII-GIN) nunca é atribuída a uma pessoa: é apresentada como «DGII-GIN
(identificação de grupo; autoria individual não identificada)».

**Taxonomia aberta**: os temas servem para expandir e organizar a pesquisa, nunca para a restringir. Qualquer
termo é pesquisável por texto livre, mesmo sem tema configurado. Os temas podem ter subtemas (`tema_pai`); o
filtro por um tema inclui os subtemas.

## 7. Pesquisa

### 7.1 Pesquisa direta

A pesquisa é dividida em grupos (conceitos da taxonomia, frases entre aspas, palavras). Cada palavra é
procurada na forma normalizada e pelos radicais PT e EN; cada conceito pelos termos equivalentes. FTS5 com
BM25 (texto 1,0; texto comentado 0,6; secção 0,4; radicais 0,35).

### 7.2 Relevância (0.3.0)

A relevância textual (BM25) é o critério principal. Reforços aplicados só a resultados que já correspondem:
expressão completa no excerto (+25 %), termo no título da secção (+10 %), tema do excerto igual ao do conceito
pesquisado (+15 %), todos os termos no excerto (+10 %), comentário ou alteração (+5 %). Autoria autorizada ou
documento institucional: +3 % apenas (antes +30 % e +25 %), para não confundir relevância textual com
institucional. A data não influencia a ordem por relevância.

### 7.3 Expansão tipada e auditável

| Relação | Origem | Quando é usada |
|---|---|---|
| Equivalência | termos do mesmo conceito | sempre |
| Proximidade | outros conceitos do mesmo tema | sem resultados diretos; ou com menos de 5 documentos, só para o conceito principal do tema |
| Relação conceptual | conceitos de `temas_relacionados` (só termos com 4+ letras) | só se as anteriores não encontrarem nada |

Não há expansão com frases entre aspas, com OU explícito, nem quando o utilizador a desliga. Os resultados
expandidos ficam marcados «EXPANSÃO», com a razão (termo, tema e relação), e pontuação reduzida (×0,6 ou ×0,4).
Cada pesquisa é registada localmente na tabela `search_audit` (pesquisa, filtros, estratégia e contagens).

### 7.4 Pesquisa ao nível do documento

`search_documents` encontra documentos em que todos os elementos da pesquisa ocorrem, mesmo em secções
diferentes, e devolve os excertos de cada elemento, as secções e as razões. A interface apresenta-a no
separador «Documentos».

### 7.5 Relações entre documentos

`services/relations.py`, calculadas a pedido: duplicado (≥ 90 % de parágrafos iguais e tamanho semelhante),
versão (≥ 30 % de parágrafos comuns, ou mesmo nome base ou título não genérico), mesma conversa, referência
cruzada (identificador comum ou título citado), relacionado (temas e entidades comuns e vocabulário
característico semelhante, por TF-IDF sobre o vocabulário FTS5) e apenas terminologia comum. Documentos sem
conteúdo visível não são mostrados.

### 7.6 Avaliação

Ver [AVALIACAO_PESQUISA.md](AVALIACAO_PESQUISA.md).

## 8. Indexação incremental, deduplicação e retoma

1. Leitura das pastas: ficheiros novos ou com tamanho/data diferentes ficam «pendentes»; os desaparecidos
   perdem a ligação à pasta (exceto se a subpasta estiver inacessível por erro).
2. Indexação: SHA-256; conteúdo já indexado é reaproveitado (deduplicação, todos os caminhos preservados).
3. Cada documento é gravado numa transação. Uma interrupção deixa os restantes «pendentes»; no arranque, a
   execução interrompida é assinalada e a retoma é proposta.
4. Cópia de segurança antes de cada indexação (API de backup do SQLite), com rotação.
5. Verificação de integridade: `PRAGMA integrity_check`, chaves estrangeiras e `integrity-check` do FTS5.

## 9. Possibilidades futuras com IA local (não implementadas)

Todas executadas no computador, sem APIs externas:

- Pesquisa semântica com embeddings locais (por exemplo, modelos multilingues de frase com ONNX Runtime) e
  `sqlite-vec`, combinada com o FTS5 (pesquisa híbrida).
- Classificação temática supervisionada a partir das aprovações manuais.
- Resumo de documentos e agrupamento de comentários com um modelo de linguagem executado localmente
  (llama.cpp ou Ollama em modo isolado), sempre com citações rastreáveis.
- Deteção de quase-duplicados (MinHash) entre versões de documentos.

## 10. Segurança

- Regras do projeto em `CLAUDE.md`: o GitHub serve só para código; nada de documentos, bases de dados, registos
  ou cópias no repositório (`.gitignore` rigoroso e teste `test_repository_hygiene.py`).
- Bloqueio de comunicações externas configurável (ativo por defeito); o LibreOffice é executado sem rede.

- Sem módulos de rede no código (teste automático) e bloqueio de ligações não locais no processo.
- XML sem entidades externas (proteção XXE, testada), limites de tamanho e de descompressão.
- Registos sem conteúdo dos documentos.
- Base de dados local com excertos: proteger com cifra de disco (BitLocker).
- Licenças: PyMuPDF é AGPL-3.0 (uso interno sem distribuição a terceiros não levanta obrigações adicionais;
  se o executável for distribuído fora da organização, avaliar a licença comercial ou a substituição por
  pypdfium2); PySide6 é LGPL-3.0.
