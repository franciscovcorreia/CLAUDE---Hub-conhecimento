# Relatório final da versão 0.4.0

Data: 2026-12-03. Todos os resultados abaixo foram medidos ou observados nesta fase, com dados fictícios. Nenhum
documento real foi usado.

## 1. Versão e estado

| Item | Estado |
|---|---|
| Versão atual | 0.4.0 (`pyproject.toml`, `knowledge_hub.__version__`, instalador, nome do ZIP, interface) |
| Estado do projeto | Fase de desenvolvimento concluída; preparado para a primeira utilização local com dados fictícios ou não confidenciais |
| Release | Não publicada (por decisão do utilizador) |
| Ramo de desenvolvimento | `claude/dreamy-rubin-m7usrg`, publicado no GitHub; sem merge para outro ramo |
| Ramo de referência | `referencia/v0.2.0`, publicado e inalterado |
| Etiquetas | `v0.2.0` (inalterada) e `v0.3.0` (nova, aponta para a 0.3.0 original `3f2f620`) existem só localmente: o envio de etiquetas por git é cortado pelo intermediário de rede desta sessão («unexpected disconnect») e a criação pela API do GitHub não foi autorizada pelo ambiente. As versões anteriores estão preservadas no ramo `referencia/v0.2.0` e no histórico do ramo de desenvolvimento (nenhum commit foi reescrito) |

Commits desta fase (do mais antigo para o mais recente), todos no ramo de desenvolvimento:

| Commit | Tema |
|---|---|
| `16809c3` | Auditoria da 0.3.0 (etapa 1): relatório e instrumentos |
| `1ffcf52` | Lote 1: autoria, exportações, histórico, classificação, correio e dependências |
| `4ecf743` | Nomenclatura institucional (GIN/DGII-GIN) e abrangência temática |
| `fab387b` | Lote 2: comentários Word com âncoras multiparágrafo e conversas completas |
| `761fd24` | Lote 2: correio citado, relações, temporários, reposição e contributos sem sigla |
| `9090302` | Lote 3: autoteste, versão 0.4.0 e testes de instalação no Windows |
| `1b8e632` | Validação final: conjunto pré-registado |
| `705135d` | Aviso de pastas sincronizadas |
| `efb2730` | Interface: filtros, proveniência, taxonomia aberta, termos característicos |
| `2b9732c` | CI: utilizador de teste sem privilégios |
| `461c9df` | Relações: título comum deixa de contar como citação |
| `2a199e2` | Testes: OCR real e proveniência coletiva |
| `15c3bf1` | Documentação 0.4.0 |
| `e0c30e9` | Interface: botão «Biblioteca de demonstração» |
| (seguinte) | Este relatório, guia de primeira utilização e histórico de alterações |

## 2. Testes

| Testes | Resultado |
|---|---|
| Linux (desenvolvimento) | 203 passaram, 1 ignorado (teste de junções, só existe no Windows) |
| Linux e Windows (GitHub Actions, job `testes`) | Com êxito em todos os commits desta fase |
| Executável Windows (job `executavel-windows`) | Construção, arranque e autoteste do executável aprovados |
| Instalação Windows (job `instalacao-windows`) | Instalação silenciosa por utilizador (registo só em `HKCU`), autoteste da versão instalada, primeiro arranque, reinstalação com base de dados e configurações preservadas (hash verificado), desinstalação com dados preservados, versão portátil numa pasta com espaços e acentos, instalação e autoteste com uma conta local sem privilégios de administrador (`"administrador": false`): todos aprovados |
| Formatos no Windows (job `formatos-windows`) | LibreOffice e Tesseract instalados no executor; testes de extração, temporários e autoteste aprovados |
| Regressão | Cada correção desta fase tem teste de regressão (por exemplo, `test_titulo_comum_nao_e_citacao`, `test_contributo_coletivo_e_individual`, `test_comentario_assinado_dgii_gin_nao_e_atribuido_a_pessoa`, testes `test_lote2_*`, `test_nomenclatura.py`) |
| Interface | Testes sem ecrã de todas as páginas e capturas de ecrã revistas (painel, pesquisa, documentos, biblioteca, Contributos GIN, análise de documento novo, fichas, gestão temática, autores, processamento, definições, reposição) |

## 3. Pesquisa

Detalhe em [AVALIACAO_PESQUISA.md](AVALIACAO_PESQUISA.md), secção 4.

| Conjunto | 0.2.0 | 0.3.0 | Lote 1 | 0.4.0 |
|---|---|---|---|---|
| `final` (pré-registado), P@10 / R@10 | 1,000 / 1,000 | 1,000 / 1,000 | 1,000 / 1,000 | 1,000 / 1,000 |
| `independente`, P@10 / R@10 | 0,500 / 0,556 | 0,944 / 1,000 | 0,944 / 1,000 | 0,944 / 1,000 |
| `sem_sigla` (usado para corrigir), P@10 / R@10 | 0,667 / 0,500 | 1,000 / 0,833 | 1,000 / 0,833 | 1,000 / 0,833 |
| `sem_sigla`, F1 contributos autónomos | 0,286 | 0,545 | 0,545 | 1,000 |

Documentos de autoria não autorizada ou desconhecida mostrados: 0 em todos os conjuntos e versões. Duplicados no
top 10: 0. Autores identificados corretamente no conjunto `final`: 10 em 10. Temas não configurados encontrados:
5 em 5. Os conjuntos são sintéticos e pequenos: não são prova do desempenho com documentos reais.

## 4. Auditorias

| Auditoria | Resultado |
|---|---|
| Segurança e confidencialidade | Sem APIs externas de IA, OCR, indexação ou armazenamento; sem telemetria; bloqueio de rede ativo por defeito; histórico de pesquisas desativado por defeito; exportações só com conteúdo visível; teste de higiene do repositório sem documentos, bases de dados, registos ou credenciais; aviso de pastas sincronizadas |
| Rede (`scripts/auditar_rede.py`) | 0 tentativas de rede, com e sem o bloqueio da aplicação, numa indexação completa da demonstração. Únicos processos externos: o LibreOffice (conversão local de formatos antigos), executado sem acesso à rede |
| Rede (autoteste no Windows) | 0 tentativas registadas e 0 bloqueadas, na versão instalada, na versão portátil e com a conta sem privilégios |
| Desempenho (`scripts/medir_desempenho.py`, Linux, documentos sintéticos) | 1 000 documentos (9 122 excertos) indexados em 13,1 s (76 documentos por segundo); retoma após interrupção 6,6 s; reindexação sem alterações 0,02 s; pesquisa média 74 ms; base de dados 25,1 MB; memória máxima 47 MB. Documentos reais (maiores, com OCR e conversões) serão mais lentos |

## 5. Estado por área

| Área | Estado |
|---|---|
| OCR | Tesseract local, opcional. OCR real testado (português e inglês) sobre digitalização fictícia, em Linux e no Windows do GitHub. Qualidade com digitalizações reais não medida |
| Word | Texto, títulos, tabelas, cabeçalhos, comentários com âncoras de vários parágrafos, respostas a respostas, alterações registadas (inserções, eliminações, movimentos sem duplicação), metadados |
| PDF | Texto, secções, anotações com autor, OCR de páginas digitalizadas |
| Excel | Células, folhas, fórmulas (valor guardado), notas e comentários com autor |
| PowerPoint | Diapositivos, notas, comentários |
| Correio eletrónico | `.eml` e `.msg`, conversas, anexos, texto citado e reencaminhado separado (autor indicado não verificado e oculto). `.pst`/`.ost` não testados |
| Formatos antigos | `.doc`, `.xls`, `.ppt` por conversão local com o LibreOffice (testado no Windows); via Microsoft Office implementado mas não testado |
| Cópias de segurança | Automáticas antes da indexação e manuais; base de dados e configurações; verificação de integridade |
| Reposição | Guiada, com cópia «antes da reposição» e proposta automática no arranque se a base estiver danificada; testada em unidade e no autoteste (Windows) |
| Taxonomia temática | Aberta, com subtemas; serve para sinónimos e organização e nunca restringe a pesquisa |
| Temas livres | Pesquisáveis por texto livre sem configuração (medido no conjunto `final`) |
| Contributos individuais | Recuperados, incluindo comentários e alterações em documentos de terceiros; distinguidos de posições institucionais |
| Contributos institucionais | Apenas GIN e DGII-GIN; identificação de grupo nunca atribuída a uma pessoa; contributos sem sigla reconhecidos por sinais estruturais |
| Executável | PyInstaller (pasta), não assinado |
| Instalador | Inno Setup por utilizador, sem administrador; atualização e desinstalação preservam os dados |
| ZIP portátil | Funciona em pasta pessoal; modo portátil com a pasta `dados` |

## 6. Problemas corrigidos nesta fase (resumo)

Autor conhecido e não autorizado apresentado como desconhecido; exportações com conteúdo oculto; siglas GIM e
CIG e categoria «consultas públicas»; comentário DGII-GIN atribuído a uma pessoa; âncoras de comentários com
vários parágrafos e respostas a respostas; autor do texto citado em correio confundido com o remetente;
versões confundidas com documentos com o mesmo nome; duplicados exatos com parágrafos curtos ignorados;
temporários fora do controlo da aplicação; ausência de reposição guiada; contributos institucionais sem sigla não
detetados e falsos positivos; título comum tratado como citação; separador Documentos vazio com pesquisa só por
filtros; rótulos cortados no painel; vocabulário genérico nos termos característicos da análise de documentos
novos; botão da biblioteca de demonstração em falta; criação do utilizador de teste no CI.

## 7. Problemas ainda existentes, limitações e riscos residuais

Lista completa em [LIMITACOES.md](LIMITACOES.md). Os principais:

| Tipo | Descrição | Pode ser resolvido no ambiente atual? |
|---|---|---|
| Limitação | Qualidade da pesquisa e da classificação medida só em dados sintéticos | Não: exige uma amostra real anotada, num posto da ANACOM |
| Risco residual | Base de dados, cópias e temporários sem cifragem própria; dependem do BitLocker, que não protege com a sessão desbloqueada | Sim, com SQLCipher, mas é uma alteração estrutural não justificada nesta fase (ver INSTALACAO.md) |
| Risco residual | Pastas sincronizadas: deteção heurística | Parcialmente; a regra organizacional é o controlo principal |
| Limitação | Executável não assinado; AppLocker, WDAC e antivírus podem bloqueá-lo | Não: exige o certificado e a decisão da equipa de informática |
| Limitação | Conversão via Microsoft Office e arquivos `.pst`/`.ost` não testados | Não: exige o Office e arquivos de teste num posto Windows |
| Limitação | Cópias de segurança no mesmo disco | Procedimento manual documentado |
| Limitação | Relações «Apenas terminologia comum» pouco seletivas em texto muito repetitivo | Avaliar com documentos reais |

## 8. Testes não executados e validações necessárias no computador da ANACOM

Não executados nesta fase: interface gráfica usada manualmente num Windows real; AppLocker, WDAC, antivírus e
políticas de grupo da ANACOM; BitLocker e BitLocker To Go; conversão via Microsoft Office; `.pst`/`.ost`;
desempenho com documentos reais e volumes de dezenas de milhares de ficheiros; qualidade da pesquisa com
documentos reais. Procedimento em [INSTALACAO.md](INSTALACAO.md) («Procedimento de teste num posto da ANACOM») e
checklist em [PRIMEIRA_UTILIZACAO.md](PRIMEIRA_UTILIZACAO.md).

## 9. Ligações

| Item | Ligação |
|---|---|
| Repositório | https://github.com/franciscovcorreia/CLAUDE---Hub-conhecimento |
| Ramo de desenvolvimento | https://github.com/franciscovcorreia/CLAUDE---Hub-conhecimento/tree/claude/dreamy-rubin-m7usrg |
| Commits | https://github.com/franciscovcorreia/CLAUDE---Hub-conhecimento/commits/claude/dreamy-rubin-m7usrg |
| Execuções do GitHub Actions | https://github.com/franciscovcorreia/CLAUDE---Hub-conhecimento/actions?query=branch%3Aclaude%2Fdreamy-rubin-m7usrg |
| Artefactos Windows (instalador e ZIP portátil, no artefacto «KnowledgeHub-Windows») | Na página da execução mais recente com êxito, secção «Artifacts» |
| Manual de instalação | [docs/INSTALACAO.md](INSTALACAO.md) |
| Manual de utilização | [docs/MANUAL.md](MANUAL.md) |
| Primeira utilização | [docs/PRIMEIRA_UTILIZACAO.md](PRIMEIRA_UTILIZACAO.md) |
| Avaliação da pesquisa | [docs/AVALIACAO_PESQUISA.md](AVALIACAO_PESQUISA.md) |
| Auditoria da 0.3.0 | [docs/AUDITORIA_0.3.0.md](AUDITORIA_0.3.0.md) |

## 10. Conclusão

**A. APROVADO PARA TESTES CONTROLADOS COM DADOS REAIS, após validação local e autorização organizacional.**

Fundamentação:

* não existem problemas críticos conhecidos por resolver: os problemas de autoria, confidencialidade e
  nomenclatura identificados na auditoria da 0.3.0 foram corrigidos e têm testes de regressão;
* a aplicação funciona offline, sem comunicações de rede medidas, e sem privilégios de administrador, incluindo
  com uma conta Windows sem privilégios (instalação, autoteste, atualização e desinstalação testadas no Windows);
* os dados do utilizador são preservados na atualização e na desinstalação, e existe reposição guiada de cópias;
* a pesquisa não depende de temas configurados e não mostra autoria não autorizada nos conjuntos medidos.

Condições, que dependem exclusivamente do ambiente institucional:

1. checklist de validação local de [PRIMEIRA_UTILIZACAO.md](PRIMEIRA_UTILIZACAO.md) concluída num posto da ANACOM,
   com dados fictícios, incluindo AppLocker/WDAC e BitLocker;
2. autorização organizacional para o tratamento de documentos reais na aplicação;
3. primeiros testes com documentos reais num conjunto pequeno e controlado, com os dados em
   `%LOCALAPPDATA%\KnowledgeHub` num disco cifrado e fora de pastas sincronizadas;
4. avaliação da pesquisa com uma amostra real anotada pela equipa, antes de alargar a utilização.

Sem estas condições, a aplicação deve ser considerada **aprovada apenas para testes com dados fictícios ou não
confidenciais**. Os resultados medidos nesta fase não demonstram o desempenho com documentos reais.
