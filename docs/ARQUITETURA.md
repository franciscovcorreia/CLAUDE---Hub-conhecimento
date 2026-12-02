# Arquitetura técnica

## 1. Decisão de arquitetura

Aplicação de ambiente de trabalho em Python, com interface PySide6 (Qt 6) e base de dados SQLite com FTS5,
empacotada com PyInstaller. Foi mantida a arquitetura proposta, por ser a mais adequada aos requisitos:

| Requisito | Escolha | Alternativas avaliadas |
|---|---|---|
| Funcionamento local e sem Internet | Processo único, ficheiro SQLite local | Elasticsearch/OpenSearch, Solr (servidor Java, manutenção pesada para uma equipa); Tantivy/Whoosh (sem transações nem SQL para filtros) |
| Pesquisa textual | SQLite FTS5, `unicode61 remove_diacritics 2`, BM25 com pesos por coluna | Pesquisa vetorial (exige modelo de embeddings; adiada, ver 9) |
| Morfologia PT/EN | Radicais Snowball (português e inglês) numa coluna própria do índice | Lematizadores spaCy (modelos grandes, sem ganho claro para pesquisa) |
| Interface Windows | PySide6 (LGPL) | Electron/aplicação web local (servidor HTTP local, maior superfície de ataque) |
| Distribuição | PyInstaller + Inno Setup, instalação por utilizador | MSIX (assinatura obrigatória) |

## 2. Módulos

```
src/knowledge_hub/
  config.py            Definições, autores e taxonomia (JSON locais)
  security.py          Bloqueio de ligações de rede no processo
  core/
    models.py          Segment, ExtractedDocument, tipos de conteúdo e de autoria
    text.py            Normalização, deteção de língua, radicais
    authors.py         Correspondência de autores autorizados
    taxonomy.py        Temas e conceitos equivalentes
    classify.py        Deteção de contributos GIM/GIN/DGII-GIN/CIG
    entities.py        Entidades e referências normativas
  extractors/          Um módulo por família de formatos (ver 4)
  indexing/
    library.py         Pastas, exclusões, limpeza de órfãos
    scanner.py         Leitura recursiva, ligações, erros de acesso
    analysis.py        Autoria, temas, relevância, visibilidade, sugestões de termos
    service.py         Indexação incremental, deduplicação, retoma, anexos
  search/engine.py     Tradução da pesquisa para FTS5, filtros, justificação, agrupamento
  storage/db.py        Esquema, integridade, cópias de segurança
  ui/                  Janela principal e páginas (Qt)
  demo/                Gerador de dados fictícios (inclui escritor OLE para .msg)
```

A interface não acede diretamente aos ficheiros: usa os serviços `Library`, `IndexService` e `SearchEngine`,
que também são usados pelos testes.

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

Pontuação por evidências em zonas com pesos: nome do ficheiro (4), título e assunto (3), metadados (3),
cabeçalhos e primeiras páginas (2), conteúdo integral (1, limitado a 3 ocorrências). Os acrónimos só contam em
maiúsculas no corpo do texto. São procuradas expressões de contributo (contributo(s), contribution(s),
resposta(s) a consulta, consultation response, position paper, documento de posição, parecer, comentários
consolidados, contributo técnico, nota técnica, observações) e de consulta pública. Separadores `_ - .` no nome
do ficheiro são normalizados.

- Institucional: grupo GIM/GIN/DGII-GIN numa zona forte e (expressão de contributo ou documento com ≥ 300
  palavras); e-mails não são documentos autónomos (os anexos são avaliados separadamente).
- CIG: tratado como ambíguo; só é institucional com expressão de contributo/consulta em zona forte.
- Candidato: evidência parcial (confiança baixa), listado para revisão.
- Toda a evidência fica registada e é visível na interface; decisões manuais prevalecem.
- Novas variantes encontradas nos nomes de ficheiros são propostas como termos de classificação.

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

- Sem módulos de rede no código (teste automático) e bloqueio de ligações não locais no processo.
- XML sem entidades externas (proteção XXE, testada), limites de tamanho e de descompressão.
- Registos sem conteúdo dos documentos.
- Base de dados local com excertos: proteger com cifra de disco (BitLocker).
- Licenças: PyMuPDF é AGPL-3.0 (uso interno sem distribuição a terceiros não levanta obrigações adicionais;
  se o executável for distribuído fora da organização, avaliar a licença comercial ou a substituição por
  pypdfium2); PySide6 é LGPL-3.0.
