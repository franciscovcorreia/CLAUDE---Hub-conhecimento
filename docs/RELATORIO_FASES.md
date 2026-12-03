# Relatório de progresso por fase

## Versão 0.4.0 (auditoria da 0.3.0 e consolidação para os primeiros testes locais)

Preservação: a 0.3.0 original é o commit `3f2f620` (etiqueta local `v0.3.0`); a 0.2.0 está no ramo
`referencia/v0.2.0` (publicado) e na etiqueta local `v0.2.0`. As etiquetas não chegam ao GitHub porque o envio de
etiquetas é cortado pelo intermediário de rede desta sessão; a criação pela API do GitHub não foi autorizada
pelo ambiente. Nenhum commit anterior foi reescrito.

| Tema | Alterações | Commits |
|---|---|---|
| Auditoria | Relatório da 0.3.0 e instrumentos (rede, desempenho, avaliação) | `16809c3` |
| Lote 1 | Autoria (autor conhecido e não autorizado nunca aparece como desconhecido), exportações só com conteúdo visível, histórico de pesquisas desativado por defeito, classificação, correio, dependências | `1ffcf52` |
| Nomenclatura | Apenas GIN e DGII-GIN; GIM e CIG removidos, com migração da base de dados (esquema 4) e das configurações; consultas públicas deixam de ser categoria privilegiada; proveniência; taxonomia aberta com subtemas | `4ecf743` |
| Lote 2: comentários Word | Âncoras com vários parágrafos, respostas a respostas, conversa completa por nível | `fab387b` |
| Lote 2: restantes | Correio citado e reencaminhado (autor indicado, não verificado, oculto); tipos de relação (duplicado exato, versão confirmada, possível versão, independentes com nomes iguais, terminologia comum); pasta de temporários controlada; reposição guiada de cópias; contributos institucionais sem sigla | `761fd24` |
| Lote 3 | Autoteste (`--autoteste`), versão 0.4.0, testes de instalação, atualização, desinstalação e versão portátil no Windows; formatos antigos e OCR no Windows | `9090302`, `2b9732c` |
| Validação final | Conjunto pré-registado `final` | `1b8e632` |
| Confidencialidade | Aviso de pastas sincronizadas (OneDrive, SharePoint, Dropbox, Google Drive) | `705135d` |
| Interface | Separador Documentos com filtros sem texto, rótulos de proveniência, taxonomia aberta, termos característicos, botão da biblioteca de demonstração | `efb2730`, `e0c30e9` |
| Relações | Título comum a muitos documentos deixa de contar como citação | `461c9df` |
| Testes | OCR real com o Tesseract; proveniência coletiva | `2a199e2` |
| Documentação | Manual, instalação, cifragem, pastas sincronizadas, validação final, limitações, primeira utilização, auditoria | `15c3bf1` e seguintes |

Métricas: ver AVALIACAO_PESQUISA.md, secção 4. Testes: 203 passaram e 1 foi ignorado (Linux, a omissão é o teste
específico do Windows). Relatório final: AUDITORIA_0.4.0.md.

## Versão 0.3.0 (Prompt 03: descoberta documental avançada)

Preservação: etiqueta `v0.2.0` e ramo `referencia/v0.2.0` criados antes de qualquer alteração (árvore limpa e
igual ao GitHub; 129 testes passaram nessa altura). Base de dados 0.2.0 migrada para o esquema 3 e reindexada
sem erros (verificado com uma base criada pelo código 0.2.0).

| Área | Diagnóstico (0.2.0) | Melhoria (0.3.0) |
|---|---|---|
| Expansão | Só equivalências | Proximidade e relação conceptual, tipadas, controladas e auditadas |
| Informação distribuída | Exigia todos os termos no mesmo excerto | Pesquisa ao nível do documento |
| Relevância | Reforço institucional +25 % e de autor +30 % | Textual primeiro; institucional/autor +3 %; sinais de frase, secção e tema |
| GIN/DGII-GIN | Siglas e expressões | + sinais estruturais, penalizações, categorias e explicação |
| Autoria | DGII-GIN tratado como autor individual | DGII-GIN como identificação de grupo (institucional) |
| Relações | Só conversas de correio | Duplicados, versões, referências, relacionados, terminologia |
| Documentos novos | Contributos relacionados | + documentos, comentários, comparação, possíveis divergências, indexação só com autorização |
| Fichas temáticas | Não existiam | Implementadas, com exportação HTML |
| Exportação | Não existia | CSV de resultados e HTML de fichas, só com conteúdo visível |
| Editor de temas | Sem teste automático | Testado |

Métricas medidas (detalhe em AVALIACAO_PESQUISA.md):

| Conjunto | Medida | 0.2.0 | 0.3.0 |
|---|---|---|---|
| Afinação | Precisão@10 / Recall@10 | 0,607 / 0,595 | 0,982 / 1,000 |
| Afinação | Recall institucional / autónomos | 0,80 / 0,818 | 1,00 / 1,00 |
| Validação (primeira medição independente) | Precisão@10 / Recall@10 | 0,417 / 0,500 | 0,750 / 0,833 |
| Validação (final) | Precisão@10 / Recall@10 | 0,417 / 0,500 | 0,833 / 1,000 |

Testes locais (Linux, Python 3.13, LibreOffice disponível), resultado real: **146 passed, 1 skipped** (junções do
Windows). Novos: test_discovery.py (12), test_related.py (+2), test_ui.py (+2, incluindo o editor de temas),
test_authors.py (+1, DGII-GIN como grupo). Os testes em Windows (GitHub Actions) só correm depois do push, que
aguarda autorização.

---


## Versão 0.2.0 (Prompt 02 e regras adicionais de arquitetura)

Análise prévia: o repositório já cumpria a maior parte do Prompt 02 (versão 0.1.0, descrita mais abaixo). Foram
implementadas as diferenças encontradas:

| Requisito | Implementação | Teste |
|---|---|---|
| Regras de arquitetura 1 a 5 | `CLAUDE.md`; `.gitignore` rigoroso; teste de higiene do repositório; bloqueio de comunicações configurável nas Definições; LibreOffice sem rede | test_repository_hygiene.py, test_security.py |
| Uso sem administrador | ZIP portátil e instalador por utilizador; modo portátil com pasta `dados`; avaliação do Streamlit em INSTALACAO.md | CI (construção) |
| `author_allowlist.yaml` editável | Pasta `config/` dos dados, migração da versão anterior | test_authors.py |
| `priority_document_patterns.yaml` editável | Classificador guiado pelo ficheiro; variantes aprovadas acrescentadas ao ficheiro | test_classify.py |
| Quatro níveis de confiança; sigla isolada não classifica | forte, provável, possível, não confirmada | test_classify.py |
| Dashboard (Página 1) | Estado geral, 7 indicadores, gráficos de temas e de evolução anual | test_ui.py |
| Pesquisa (Página 2) | Filtro por documento, filtro GIN/DGII-GIN, ordenação por relevância ou data | test_search.py, test_ui.py |
| Detalhe do contributo (Página 3) | Painel e janela própria; mensagens da mesma conversa | test_ui.py |
| Biblioteca (Página 4) | Subpastas, formatos encontrados e documentos prioritários por pasta | test_library_scanner.py |
| Gestão temática (Página 6) | Criar, editar e remover temas, conceitos e sinónimos (`taxonomia.yaml`) | manual (capturas) |
| Documentos novos (Página 7) | Leitura local, temas, termos e contributos históricos relacionados | test_related.py, test_ui.py |
| Fórmulas Excel | Fórmula registada na localização de cada célula calculada | test_extractors.py |
| Relações entre mensagens | Conversa por Message-ID, In-Reply-To, References (EML) ou cabeçalhos/tópico (MSG) | test_search.py |

Resultado real da execução local (Linux, Python 3.13, LibreOffice disponível):

```
129 passed, 1 skipped
SKIPPED tests/test_library_scanner.py: junções (junctions) só existem no Windows
```

| Ficheiro | Testes |
|---|---|
| test_authors.py | 11 |
| test_classify.py | 30 |
| test_extractors.py | 17 |
| test_indexing.py | 13 |
| test_library_scanner.py | 16 |
| test_related.py | 1 |
| test_repository_hygiene.py | 15 |
| test_search.py | 21 |
| test_security.py | 5 |
| test_ui.py | 1 |

Resultados no GitHub Actions (execução 46881124925, commit 33e9708):

| Tarefa | Resultado |
|---|---|
| Testes em Windows (Python 3.12) | 127 passed, 3 skipped (2 exigem LibreOffice; 1 de ligações simbólicas, substituído pelo teste de junções, que passou) |
| Testes em Linux | Sucesso |
| Executável | Construído; arrancou sem ecrã e criou a base de dados local |
| Instalador por utilizador e ZIP portátil | Gerados no artefacto «KnowledgeHub-Windows» |

---

## Versão 0.1.0

Data: 2 de dezembro de 2026. Versão 0.1.0. Desenvolvimento feito com dados fictícios apenas.

## Fase A: estrutura técnica e configuração

Concluída. Pacote Python modular (`src/knowledge_hub`), separado em configuração, núcleo, extração,
indexação, pesquisa, base de dados e interface. Configuração em JSON locais (definições, autores, taxonomia
personalizada), registos rotativos sem conteúdo dos documentos, bloqueio de rede no processo.

## Fase B: interface e dashboard

Concluída. Interface PySide6 em PT-PT, com navegação lateral: Início (pesquisa central, indicadores, temas,
contributos institucionais, ações rápidas), Pesquisa, Biblioteca, Documentos, Contributos institucionais,
Processamento e erros, Temas e termos, Autores autorizados, Definições. Indexação em segundo plano com
progresso e cancelamento. Verificada com teste automático sem ecrã e capturas de ecrã.
Limitação: não testada manualmente num posto Windows.

## Fase C: gestão de múltiplas pastas

Concluída e testada: adicionar, remover, consultar caminhos completos e documentos de cada pasta, excluir e
voltar a incluir subpastas, atualizar uma pasta ou toda a biblioteca, retomar, pastas sobrepostas sem
duplicação, pastas indisponíveis sem perda do índice.

## Fase D: leitura recursiva e identificação documental

Concluída e testada: profundidade ilimitada (teste com 40 níveis), ligações simbólicas não seguidas por defeito
e ciclos evitados quando ativadas, junções do Windows (teste específico em Windows), erros de permissão
registados sem interromper, ficheiros temporários do Office ignorados, caminhos longos no Windows.

## Fase E: extração de conteúdos e metadados

Concluída para DOCX, DOC, PDF, XLSX, XLS, PPTX, PPT, EML, MSG, ODT, TXT, CSV, HTML e RTF (ver matriz em
LIMITACOES.md). PST/OST e OCR implementados como componentes opcionais, não testados neste ambiente.

Problemas encontrados e corrigidos durante a fase: confusão entre os atributos `id` e `r:id` nas relações do
PowerPoint e Excel (comentários não lidos); expressão regular de «parecer» incorreta; cumprimentos isolados
em e-mails tratados como contributos; «Unknown Author» não reconhecido como autoria desconhecida.

## Fase F: autores autorizados e documentos prioritários

Concluída e testada: normalização de acentos, maiúsculas e espaços, «Apelido, Nome», iniciais só exatas e
configuradas, nomes genéricos como desconhecidos, lista editável com reaplicação imediata ao índice;
classificação GIN e DGII-GIN separada da autoria, com evidência por zona, candidatos a rever e
decisões manuais.

## Fase G: base de dados e indexação

Concluída e testada: SQLite com FTS5, indexação incremental (tamanho e data, depois SHA-256), deduplicação com
preservação de todas as localizações, extração em processos paralelos, retoma após interrupção, cópias de
segurança com rotação, verificação de integridade, anexos de e-mail indexados como documentos associados.

## Fase H: pesquisa e apresentação dos resultados

Concluída e testada: pesquisa por palavras, frases, OU, exclusões e prefixos; insensível a acentos;
radicais PT/EN; sinónimos da taxonomia; filtros combinados (tema, autor, data, tipo de documento, tipo de
conteúdo, pasta, entidade, classificação, relevância); citação, autor e papel, datas, documento, caminho,
página, secção, diapositivo, folha e célula, contexto, conversa do comentário, justificação; abertura do
documento e da pasta; agrupamento de citações repetidas.

## Fase I: testes e consolidação

Resultado real da execução local (Linux, Python 3.13, LibreOffice disponível):

```
98 passed, 1 skipped
SKIPPED tests/test_library_scanner.py: junções (junctions) só existem no Windows
```

| Ficheiro | Testes | Âmbito |
|---|---|---|
| test_authors.py | 9 | Normalização de nomes, variantes, iniciais, nomes genéricos, não autorizados, lista editável |
| test_classify.py | 23 | Variantes GIN/DGII-GIN, zonas, tipos documentais, e-mails |
| test_extractors.py | 16 | Comentários e respostas Word, controlo de alterações, PDF, Excel, PowerPoint, EML, MSG, formatos antigos, proteção XXE |
| test_library_scanner.py | 15 | Várias pastas, adição e remoção, recursividade, sobreposição, exclusões, ligações, permissões, caminhos |
| test_indexing.py | 13 | Deduplicação, incremental, remoção, retoma, erros, limites, integridade, cópias, anexos, autores, decisões manuais |
| test_search.py | 19 | Sinónimos, acentos, radicais, sintaxe, autoria oculta, institucionais, rastreabilidade, filtros |
| test_security.py | 3 | Ausência de módulos de rede, bloqueio de ligações externas |
| test_ui.py | 1 | Construção das páginas, pesquisa, detalhe e cópia de citação |

Execução no GitHub Actions (Windows e Linux, Python 3.12, sem LibreOffice): ver secção seguinte.

## Resultados no GitHub Actions

Execução 46873386427 (commit 79310e1), resultado real:

| Tarefa | Resultado |
|---|---|
| Testes em Windows (windows-latest, Python 3.12) | 96 passed, 3 skipped (2 exigem LibreOffice; 1 de ligações simbólicas, substituído pelo teste de junções, que correu e passou) |
| Testes em Linux (ubuntu-latest, Python 3.12) | Sucesso |
| Executável Windows (PyInstaller) | Construído; arrancou sem ecrã e criou a base de dados local |
| Instalador (Inno Setup 6) | `KnowledgeHub-Instalador-0.1.0.exe` compilado |
| Artefacto | «KnowledgeHub-Windows» (cerca de 232 MB, retenção de 30 dias) |

A primeira execução falhou num teste (agrupamento de duplicados) que pressupunha o LibreOffice; o teste foi
corrigido para aceitar os dois comportamentos corretos (mesmo documento com vários caminhos, ou citação
agrupada).

## Próximos passos recomendados

1. Validar num posto Windows da ANACOM com uma amostra de documentos reais, sem os partilhar com serviços
   externos: verificar comentários, alterações, datas e classificação GIN/DGII-GIN.
2. Aprovar variantes de designação e termos sugeridos, e afinar a lista de nomes genéricos e de autores.
3. Testar a conversão de .doc/.ppt com o Microsoft Office (COM) e o OCR com o Tesseract.
4. Decidir sobre PST/OST (libpff ou exportação para .msg).
5. Avaliar a pesquisa semântica local (ARQUITETURA.md, secção 9).
