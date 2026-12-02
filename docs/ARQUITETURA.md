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
    classify.py         Documentos prioritários GIM/GIN/DGII-GIN/CIG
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
| Documento institucional (GIM/GIN/DGII-GIN/CIG) e segmento de texto do documento | Sim | «Autoria individual não identificada» |
| Comentário/alteração de autor não autorizado ou desconhecido | Não | (só com a opção de incluir conteúdo oculto) |
| Texto de documento com autor não autorizado ou desconhecido, não institucional | Não | idem |

Alterar a lista de autores reaplica as regras a todo o índice sem reler os ficheiros.

## 6. Classificação GIM/GIN/DGII-GIN/CIG

Os padrões estão em `priority_document_patterns.yaml`. A pontuação soma evidências por zona com pesos: nome do
ficheiro (4), título e assunto (3), metadados (3), cabeçalhos e primeiras páginas (2), conteúdo integral (1,
limitado a 3 ocorrências). As siglas só contam em maiúsculas no corpo do texto. GIM, GIN, DGII-GIN e CIG são
classificados separadamente; CIG é marcado como ambíguo.

| Nível | Regra | Institucional |
|---|---|---|
| Correspondência forte | Sigla numa zona forte e contexto de contributo (≥ 2) numa zona forte | Sim |
| Correspondência provável | Sigla numa zona forte e contexto só no corpo; sigla só no corpo com contexto forte; CIG com contexto forte | Sim |
| Possível correspondência | Sigla numa zona forte em documento extenso sem contexto; contexto sem sigla; mensagens de correio | Não |
| Correspondência não confirmada | Sigla sem qualquer contexto | Não |

Uma sigla isolada nunca classifica um documento como contributo. A evidência fica registada e é visível; as
decisões manuais (confirmar ou rejeitar) prevalecem e são guardadas por hash do conteúdo. A classificação é
independente do filtro de autores. Variantes encontradas nos nomes de ficheiros são propostas para aprovação.

## 7. Pesquisa

A pesquisa do utilizador é convertida numa expressão FTS5 segura (todos os termos entre aspas): cada palavra é
procurada na forma normalizada e pelos radicais PT e EN; expressões da taxonomia são expandidas para os
conceitos equivalentes; suporta frases, OU, exclusões e prefixos. A ordenação usa BM25 (texto 1,0; texto
comentado 0,6; secção 0,4; radicais 0,35), com reforço para autores autorizados, documentos institucionais,
comentários e relevância temática. Citações idênticas (mesmo texto, tipo e autor) são agrupadas.

A relevância temática (0 a 100) resulta dos temas encontrados, entidades, tipo de conteúdo, extensão e autoria.
A justificação apresentada indica os termos correspondentes, temas, autor autorizado e classificação.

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
