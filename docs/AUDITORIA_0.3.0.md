# Auditoria técnica da versão 0.3.0

> Nota (versão 0.4.0): as siglas GIM e CIG, introduzidas por engano nas versões anteriores, foram substituídas
> neste relatório por GIN e DGII-GIN, as únicas designações institucionais confirmadas. Os resultados medidos não
> foram alterados.

## Etapa 2: lote 1 de correções (decisões D1 a D5)

Estado: implementado e testado localmente; **por gravar (sem commit)** até avaliação do utilizador.
A aplicação **não está aprovada** para documentos reais.

### Decisões do utilizador

| N.º | Decisão |
|---|---|
| D1 | Autor individual conhecido e não autorizado: excluído dos resultados normais, mesmo em documentos GIN/DGII-GIN, em toda a aplicação. Só a autoria verdadeiramente desconhecida pode surgir na categoria institucional. |
| D2 | Exportações nunca incluem autoria não autorizada ou desconhecida, mesmo com a opção de a ver no ecrã. Exportação de auditoria: não implementar nesta fase. |
| D3 | Nomes intermédios desligados por defeito; só nomes, variantes e iniciais configurados no YAML. |
| D4 | Histórico de pesquisas desligado por defeito; opção explícita nas Definições e botão para o eliminar. |
| D5 | Publicação autorizada do ramo 0.3.0, do ramo de referência e da etiqueta `v0.2.0` (sem merge nem release). |
| Nota | «DGII-GIN» é por vezes usado nos comentários de Paulo Serra; continua tratado como identificação de grupo e **nunca** é atribuído automaticamente a uma pessoa (coerente com D3). |

### Publicação (D5)

| Item | Resultado |
|---|---|
| Etiqueta `v0.2.0` | confirmada a apontar para `22e4e09` (0.2.0 validada: GitHub Actions com sucesso); não alterada |
| Ficheiros de auditoria | verificados (sem endereços reais, caminhos pessoais, credenciais ou dados confidenciais); gravados no commit `16809c3` |
| Ramo `claude/dreamy-rubin-m7usrg` (0.3.0 + auditoria) | publicado sem forçar; histórico preservado |
| Ramo `referencia/v0.2.0` | publicado (aponta para `22e4e09`) |
| Etiqueta `v0.2.0` no GitHub | **não publicada**: o intermediário de rede desta sessão corta o envio de etiquetas («unexpected disconnect»). A referência está preservada pelo ramo `referencia/v0.2.0` e pela etiqueta local. |
| GitHub Actions da 0.3.0 (execução 46980722623, commit `16809c3`) | **Windows: 144 aprovados, 3 ignorados** (2 exigem LibreOffice; 1 de ligações simbólicas, substituído pelo teste de junções, que passou); Linux: 144 aprovados, 3 ignorados; executável construído, **arrancou sem ecrã e criou a base de dados**; instalador e ZIP portátil gerados (artefacto de 232 MB, ainda com a PyMuPDF 2.2). O lote 1 ainda não foi testado em Windows (não publicado). |

### Correções e testes de regressão (`tests/test_lote1.py`, 19 testes)

Antes das correções, 13 dos testes falhavam com o código 0.3.0, o que confirma que reproduzem os problemas.

| Problema (gravidade) | Correção | Testes de regressão | Antes → depois |
|---|---|---|---|
| GIN de autor não autorizado visível como «autoria não identificada» (Crítico) | Regra de visibilidade: autor individual conhecido e não autorizado → sempre oculto; aplicada na indexação, ao reaplicar autores, nas decisões manuais e ao arrancar a aplicação (índices antigos) | pesquisa, pesquisa por documento, fichas, relações, análise de documento novo, painel, índice antigo | visível → excluído em todas as funcionalidades |
| Exportação com autores não autorizados (Decisão D2) | `exportable()`: CSV e fichas só com conteúdo autorizado ou institucional; mensagem indica quantos ficaram de fora | exportação com a opção «incluir» ativa | autor não autorizado no CSV → ausente |
| Nomes intermédios ativos (Médio, D3) | desligados por defeito; definições antigas migradas | «Carlos da Costa», «Francisco Vieira Correia» | associados → não associados |
| Texto das pesquisas guardado (D4) | histórico desligado por defeito; opção e eliminação nas Definições; nunca registado nos ficheiros de registo | sem registos por defeito; ativar e eliminar; registos técnicos sem o texto | guardado → não guardado |
| Agendas e atas como contributos (Alto) | penalização sempre aplicada; títulos/nomes que começam por Ata, Agenda, Convocatória, Lista de presenças ou que contêm «ata da reunião», «ordem de trabalhos»; «Agenda Digital» não é afetada | 4 falsos positivos e 2 títulos legítimos | forte/provável → não confirmada; legítimos mantêm «forte» |
| Correio sem indicação de codificação (Médio) | corpo e cabeçalhos descodificados a partir dos bytes (codificação declarada, UTF-8, cp1252) | UTF-8 e cp1252 sem `charset` | «sat\ufffd\ufffdlites» → «satélites» |
| ONNX Runtime e outros componentes instalados sem uso (Médio) | `pymupdf>=1.24,<2` (1.28.2, sem dependências); removidos ONNX Runtime, numpy, networkx, psutil, pymupdf4llm | metadados da dependência e versões fixadas | instalados → ausentes; OCR e PDF verificados com 1.28.2 |

### Resultados depois do lote 1

| Verificação | Resultado |
|---|---|
| Testes automáticos (Linux) | **164 aprovados**, 1 ignorado (junções do Windows), 0 falhados |
| Auditoria de comunicações | 0 tentativas de rede; único processo externo: LibreOffice |
| Pesquisa: afinação | P@10 0,982 / R@10 1,000 (igual) |
| Pesquisa: validação | P@10 0,833 / R@10 1,000 (igual) |
| Pesquisa: independente | P@5 0,944, R@5 1,000, P@10 0,944, R@10 1,000 (igual); 0 proibidos; 0 duplicados |
| Casos difíceis de classificação | 2 falsos positivos → 0; 2 falsos negativos mantêm-se (lote 2) |

Nota: os valores de pesquisa não mudaram porque o lote 1 não alterou o motor; as medições confirmam a ausência
de regressões. A versão continua identificada como 0.3.0 (alterar a numeração exige autorização).

### Problemas que permanecem (plano das etapas seguintes)

| Prioridade | Problema | Lote |
|---|---|---|
| Médio | Âncora de comentário Word com vários parágrafos sem separador | 2 |
| Médio | Respostas a respostas nos comentários Word | 2 |
| Médio | Texto de terceiros em mensagens reencaminhadas atribuído ao remetente | 2 |
| Médio | Ficheiros com o mesmo nome e conteúdo diferente classificados como «versão» | 2 |
| Médio | Conversões de .doc/.ppt na pasta temporária do sistema | 2 |
| Médio | Restauro guiado de cópias de segurança | 2 |
| Médio | Falsos negativos: respostas institucionais sem sigla (com novo conjunto de validação) | 2 |
| Alto | Testes de instalação, atualização e desinstalação em Windows | 3 (posto Windows) |
| Alto | AppLocker/WDAC e execução a partir de pen cifrada | 3 (posto Windows) |
| Alto | Proteção da base de dados com BitLocker (verificação no posto) | 3 (posto Windows) |
| Baixo | OCR por parágrafos e mensagem «indisponível»; indicadores do painel; LibreOffice no CI; PST → MSG; documentação | 3 |
| — | Publicação da etiqueta `v0.2.0` no GitHub (bloqueada pelo ambiente) | a decidir |

---

## Etapa 1: inspeção, testes e diagnóstico

Data: 2 de dezembro de 2026. Âmbito: commit local `3f2f620` (versão 0.3.0). Dados exclusivamente fictícios.
Nesta etapa não foram feitas correções ao código da aplicação, commits nem push. Foram acrescentados, sem
commit, instrumentos de auditoria: `scripts/auditar_rede.py`, `scripts/medir_desempenho.py`, o conjunto
`independente` em `knowledge_hub/demo/benchmark.py` e métricas @5 e de duplicação em `scripts/avaliar_pesquisa.py`.

## 1. Resumo executivo

A aplicação funciona localmente e sem rede, não usa APIs externas, não altera os documentos originais e o
repositório não contém dados sensíveis. A pesquisa melhorou de forma medida num conjunto independente da
afinação. Contudo, a auditoria encontrou **um problema crítico**: um documento classificado como contributo GIN
cujo autor identificado não está autorizado é apresentado na pesquisa normal, com a indicação incorreta
«Autoria individual não identificada». Foram também encontrados problemas altos na classificação (agendas e atas
classificadas como contributos) e a versão 0.3.0 nunca foi testada em Windows.

**Conclusão: C. NÃO APROVADO** para testes com dados reais nesta data. O caminho para a aprovação está na secção 9.

## 2. Estado do repositório (confirmado)

| Item | Estado |
|---|---|
| Ramo de trabalho | `claude/dreamy-rubin-m7usrg`, 1 commit à frente do GitHub (`3f2f620`, versão 0.3.0) |
| GitHub | na versão 0.2.0 (`22e4e09`); a 0.3.0 **não está publicada** |
| Referência 0.2.0 | etiqueta `v0.2.0` e ramo `referencia/v0.2.0`, **apenas locais** |
| Testes Windows da 0.3.0 | **nunca executados** (o GitHub Actions só corre após push); os últimos (0.2.0) passaram: 127 aprovados, 3 ignorados |
| Histórico (96 ficheiros distintos, todos os ramos) | sem documentos, bases de dados, registos, arquivos, credenciais ou endereços reais; só `@exemplo.invalid` |
| Teste de higiene | 15 testes aprovados; `.gitignore` exclui PDF, Office, Outlook, bases de dados, cópias, registos, configuração local e temporários |
| Dados pessoais no código | nomes dos autores autorizados em `author_allowlist.yaml` e nos dados de demonstração (necessários; repositório privado) |

## 3. Testes automáticos

| Ambiente | Aprovados | Ignorados | Falhados | Não executados |
|---|---|---|---|---|
| Linux, com rede, LibreOffice e Tesseract | 146 | 1 (junções: só Windows) | 0 | — |
| Linux, **sem qualquer rede** (`unshare -n`) | 146 | 1 | 0 | — |
| Windows (GitHub Actions) | — | — | — | **todos** (0.3.0 não publicada) |

Nota: numa primeira execução sem rede falhou 1 teste por a interface local (127.0.0.1) estar desligada no
ambiente de teste; com a interface local ativa, todos passaram. Não é um defeito da aplicação.

## 4. Segurança e privacidade

### 4.1 Comunicações (evidência)

| Teste | Resultado |
|---|---|
| Eventos de auditoria do Python (PEP 578) durante geração, indexação, OCR, conversão, reindexação, cópia de segurança, pesquisa, expansão, relações, fichas, exportações e análise de documento novo | **0** tentativas de ligação, resolução de nomes ou pedidos HTTP, com e sem o bloqueio ativo |
| Processos externos lançados | apenas o LibreOffice (6 conversões de formatos antigos) |
| `strace` do LibreOffice durante uma conversão | só ligações locais: serviço de impressão (127.0.0.1:631), comunicação interna (socket local) e serviço de nomes do sistema; **nenhuma ligação externa** |
| Ciclo completo e 146 testes num espaço de rede sem Internet | funcionamento integral |
| Análise estática | nenhum módulo de rede importado pelo código da aplicação (teste existente) |

Limites desta evidência: o bloqueio da aplicação cobre o código Python; o LibreOffice e o Tesseract são
programas externos (o LibreOffice é executado com um proxy inválido, o que impede HTTP mas não ligações diretas).
Não foi feita auditoria em Windows (Process Monitor ou firewall), que é recomendada antes de dados reais.

### 4.2 Dependências

`pymupdf>=1.24` instala a versão 2.2, que arrasta **ONNX Runtime** (motor de inferência de IA), numpy, networkx,
pymupdf4llm e psutil (cerca de 106 MB só em ONNX Runtime e numpy). Verificou-se que **não são carregados** ao ler
PDF. Recomenda-se fixar `pymupdf>=1.24,<2` (1.28.2 não tem estas dependências), para não incluir componentes de IA
não autorizados e reduzir o executável.

### 4.3 Base de dados e ficheiros

| Verificação | Resultado |
|---|---|
| Documentos originais | inalterados após indexação, reindexação e retoma (SHA-256, data e tamanho de 23 ficheiros) |
| Texto armazenado | **em claro** no SQLite, incluindo excertos de autores ocultos (necessário para reaplicar a lista de autores) e os nomes de autores não autorizados |
| Pesquisas | a tabela `search_audit` guarda o texto das pesquisas (dado potencialmente sensível) |
| Cifragem | **não existe** cifragem da base nem das cópias; recomenda-se BitLocker (disco) e BitLocker To Go (pen) |
| Permissões | herdadas da pasta: `%LOCALAPPDATA%` é privada do utilizador; uma pen FAT/exFAT não tem permissões |
| Temporários | anexos de e-mail na pasta `tmp/` da aplicação; **a conversão de .doc/.ppt usa a pasta temporária do sistema** (removida no fim, mas contém cópias durante a conversão) |
| Integridade | `integrity_check` e verificação FTS5 aprovadas; uma corrupção real é detetada e a aplicação recusa abrir a base |
| Cópias de segurança | íntegras; **não existe restauro guiado** (a aplicação só mostra um erro no arranque) |
| Migração 0.2.0 → 0.3.0 | aprovada com uma base criada pelo código 0.2.0 (esquema 3, integridade, reindexação de 25 documentos) |

## 5. Autoria (filtro de autores autorizados)

| Caso | Resultado | Gravidade |
|---|---|---|
| Variantes de nomes (39 casos: maiúsculas, acentos, espaços, «Apelido, Nome», e-mail, iniciais) | corretas e conservadoras | — |
| Iniciais em minúsculas, iniciais não configuradas (MF, LH, MM) | não associadas (correto) | — |
| Nomes intermédios: «Carlos da Costa» → Carlos Costa | associado; risco de homónimos com nomes portugueses comuns | Médio (decisão) |
| **Documento «Contributos GIN» com autor identificado não autorizado** | **mostrado na pesquisa normal, com «Autoria individual não identificada»** | **Crítico** |
| E-mail de autor autorizado que reencaminha texto de terceiro sem cabeçalho reconhecível | o texto do terceiro fica atribuído ao remetente | Médio |
| Exportação CSV com «Incluir autoria não autorizada» ativo | inclui nomes e texto de autores não autorizados | Decisão |
| Página Documentos e lista de nomes desconhecidos (página Autores) | mostram nomes de autores não autorizados (páginas de gestão) | Baixo (decisão) |
| Pesquisa, fichas, relações, análise de documento novo, conversa de comentários | filtro aplicado (testes existentes e novos) | — |
| DGII-GIN | tratado como grupo e não como pessoa | — |

## 6. Classificação GIN/DGII-GIN (casos novos, não usados na afinação)

| Caso | Resultado | Avaliação |
|---|---|---|
| Agenda com ponto «contributos GIN» | **forte, institucional** | Falso positivo (Alto): a penalização de agendas e atas é anulada por contexto forte |
| Ata do GIN com «Recomendações:» e «proposta de alteração» | **provável, institucional** | Falso positivo (Alto) |
| «Exmos. Senhores, … comentar o projeto de decisão. Na generalidade…» | não detetado | Falso negativo (Médio) |
| «Response of the Portuguese NRA to the European Commission consultation…» | não detetado | Falso negativo (Médio) |
| «CONTRIBUTOS GIN» no início de um documento genérico | forte | Correto |
| Apresentação de formação GIN, relatório mensal, questionário recebido | não classificados como contributos | Correto |

Cada classificação tem explicação legível (verificado na base de dados e na interface).

## 7. Extração documental

| Formato / caso | Estado | Observações |
|---|---|---|
| DOCX: comentários, autor, data, âncora, tabelas, sobreposição, alterações dentro de comentários | Aprovado com limitações | âncora de comentário que abrange 2 parágrafos junta-os sem separador («sobreposiçãoe segundo»); resposta a resposta não aparece na conversa do comentário original; sem `commentsExtended.xml` (Word até 2010) as respostas surgem como comentários; origem de texto movido não registada |
| PDF com texto, secções, anotações | Aprovado (sintético) | — |
| PDF digitalizado com OCR (Tesseract 5.3.4, por+eng) | **Aprovado com limitações (testado em Linux)** | 3 páginas em 1,2 s, 282 MB; páginas corretas; caracteres isolados errados («§2»→«92», «ç»→«¢»); cada linha fica num excerto separado; mensagem «OCR indisponível» quando o OCR foi apenas desligado |
| XLSX, XLS, PPTX, PPT | Aprovado (sintético; XLS e PPT via LibreOffice) | as datas de PPTX vêm dos metadados do ficheiro; nos dados de demonstração foi corrigido o valor por defeito da biblioteca (2013) |
| DOC | Aprovado com LibreOffice; leitura binária parcial sem conversor | — |
| EML, MSG | Aprovado com limitações | **mensagens sem indicação de codificação perdem acentos** (Médio); deteção de texto citado heurística |
| PST, OST | **Não suportado / não testado** | `libpff` não tem pacote Windows; alternativa testada: exportar para MSG/EML |
| Conversão com Microsoft Office (COM) | **Não testado** | sem Office neste ambiente nem no GitHub Actions |

## 8. Qualidade da pesquisa (conjunto independente)

**Método.** Novo conjunto `independente` (13 ficheiros, 9 pesquisas), com resultados esperados registados
**antes** de qualquer medição (SHA-256 de `verdade.json`:
`87ffa0e8351e20eaa7f389060236ecc52d1e9d0bbc655acac52512ace95d9d85`) e não usado para afinar o motor. Métricas ao
nível do documento, média por pesquisa (macro): precisão@k = relevantes no top k ÷ documentos devolvidos no top k
(até k); recall@k = grupos relevantes com pelo menos um documento no top k ÷ grupos relevantes (versões e mensagens
da mesma conversa formam um grupo); duplicados = posições do top 10 com conteúdo idêntico (SHA-256) a uma posição
anterior; proibidos = documentos de autoria não autorizada ou desconhecida no top 10.

| Motor | Precisão@5 | Recall@5 | Precisão@10 | Recall@10 | Falsos positivos | Falsos negativos (grupos) | Duplicados | Proibidos |
|---|---|---|---|---|---|---|---|---|
| 0.2.0 | 0,500 | 0,556 | 0,500 | 0,556 | 1 | 4 de 9 | 0 | 0 |
| 0.3.0 | 0,944 | 1,000 | 0,944 | 1,000 | 1 | 0 de 9 | 0 | 0 |

Classificação neste conjunto: institucional 2/2 e contributos autónomos 4/4 em ambas as versões (casos fáceis;
os casos difíceis da secção 6 são a evidência mais relevante). O falso positivo restante é o contributo GIN sobre
mundos virtuais que menciona «satélite» (2.º lugar, abaixo do documento relevante).

**Limitação.** O conjunto é independente da afinação, mas foi escrito pelo mesmo autor do motor, que conhece a
taxonomia. A medição que mais importa será com uma amostra real anotada pela equipa, localmente.

## 9. Desempenho

Medido com `scripts/medir_desempenho.py` (Linux, 4 núcleos, 16 GB, 3 processos de leitura). Bibliotecas
sintéticas: dois terços DOCX (3 a 12 parágrafos, metade com um comentário) e um terço TXT, em 20 pastas com 3
níveis. Em cada dimensão a indexação foi interrompida a meio e retomada.

| Documentos | Excertos | Indexação total | Documentos/s | Retoma (2.ª metade) | Atualização sem alterações | Pesquisa (média) | Pesquisa por documento | Base de dados | Memória máx. | Erros |
|---|---|---|---|---|---|---|---|---|---|---|
| 100 | 873 | 1,9 s | 52 | 0,9 s | 0,00 s | 16 ms | 22 ms | 2,6 MB | 39 MB | 0 |
| 1 000 | 9 211 | 21,4 s | 47 | 11,0 s | 0,03 s | 82 ms | 101 ms | 25 MB | 46 MB | 0 |
| 5 000 | 46 213 | 103,4 s | 48 | 53,5 s | 0,09 s | 137 ms | 135 ms | 125 MB | 48 MB | 0 |
| 10 000 | 91 886 | 208,4 s | 48 | 104,6 s | 0,19 s | 190 ms | 172 ms | 250 MB | 50 MB | 0 |

Observações:
- A indexação escala de forma linear (cerca de 48 documentos por segundo) e a retoma processa exatamente os
  pendentes. A pesquisa mantém-se abaixo de 0,2 s com 10 000 documentos.
- A base de dados ocupa cerca de 25 KB por documento sintético (texto, índice FTS5 e radicais); documentos reais
  maiores ocuparão proporcionalmente mais.
- OCR: cerca de 0,4 s por página simples (300 ppp), 282 MB de memória no processo (secção 7).
- O ponto de estrangulamento é a extração (CPU); PDF extensos, OCR e conversões LibreOffice (vários segundos por
  ficheiro) serão os passos mais lentos com dados reais.
- Não medido: responsividade da interface com estas dimensões, documentos reais de grande dimensão, Windows.

## 10. Matriz de auditoria

| Funcionalidade | Estado | Teste realizado | Resultado | Gravidade | Correção proposta |
|---|---|---|---|---|---|
| Funcionamento local, sem APIs de IA | Aprovado | eventos de auditoria, strace, análise estática | 0 comunicações externas | — | — |
| Funcionamento offline | Aprovado (Linux) | ciclo completo e 146 testes sem rede | sem falhas | — | repetir em Windows |
| Bloqueio de comunicações | Aprovado com limitações | testes de bloqueio | cobre Python; não cobre processos externos | Baixo | firewall do Windows para o executável |
| Dependências | Aprovado com limitações | inventário | ONNX Runtime e numpy instalados (não usados) | Médio | fixar `pymupdf<2` |
| Repositório e histórico | Aprovado | histórico completo, higiene | limpo | — | publicar etiqueta e ramo de referência (com autorização) |
| Múltiplas pastas, recursividade, sobreposição, exclusões, permissões, pastas indisponíveis | Aprovado (Linux) | 16 testes | correto | — | testar unidades diferentes e caminhos > 260 caracteres em Windows |
| Junções e ligações simbólicas | Aprovado (junções: só 0.2.0 em Windows) | testes | não seguidas por defeito | — | CI Windows da 0.3.0 |
| Identificação de autores | Aprovado com limitações | 39 variantes | conservadora | Médio | decidir a regra dos nomes intermédios |
| Filtro de autoria em toda a aplicação | **Reprovado** | tentativa de contorno | GIN de autor não autorizado visível | **Crítico** | ocultar contributos de autor individual identificado não autorizado, mesmo se GIN/DGII-GIN |
| Texto reencaminhado em e-mail | Aprovado com limitações | caso sintético | atribuído ao remetente | Médio | melhorar deteção de citações; assinalar incerteza |
| Classificação GIN/DGII-GIN | Aprovado com limitações | 9 casos novos | 2 falsos positivos, 2 falsos negativos | **Alto** | penalização de agendas/atas sempre aplicada; novos padrões de resposta; novo conjunto de validação |
| Word (comentários, respostas, alterações) | Aprovado com limitações | documento com 6 casos difíceis | 4 problemas de fidelidade | Médio | separador entre parágrafos na âncora; conversas encadeadas; texto movido |
| PDF e OCR | Aprovado com limitações (Linux) | 2 PDF digitalizados | funciona; erros em caracteres isolados | Baixo | agrupar linhas OCR em parágrafos; corrigir mensagem |
| Excel e PowerPoint | Aprovado (sintético) | testes | correto | — | — |
| EML e MSG | Aprovado com limitações | testes e caso sem codificação | acentos perdidos sem charset | Médio | tentar UTF-8 e cp1252 |
| PST e OST | Não testado | — | sem leitor Windows disponível | — | exportação para MSG/EML (documentar procedimento) |
| DOC e PPT | Aprovado com LibreOffice (Linux); COM não testado | testes | correto | — | testar em posto com Office; instalar LibreOffice no CI |
| Pesquisa e expansão | Aprovado com limitações | conjunto independente e testes | P@10 0,944, R@10 1,0 | — | validar com amostra real |
| Pesquisa por documento | Aprovado com limitações | testes | não inventa citações contínuas; aceita termos em qualquer secção | Baixo | considerar proximidade mínima |
| Relações entre documentos | Aprovado com limitações | 6 documentos de teste | mesmo nome e conteúdo diferente → «versão»; ruído de texto-modelo | Médio | exigir conteúdo comum para «versão» |
| Fichas temáticas e exportações | Aprovado com limitações | testes | filtro aplicado; exportação com conteúdo oculto se o utilizador o incluir | Decisão | — |
| Análise de documentos novos | Aprovado com limitações | testes | heurística identificada como tal; indexação só com confirmação | — | — |
| Base de dados, cópias, recuperação | Aprovado com limitações | integridade, corrupção, cópia | sem restauro guiado; texto em claro | Médio | restauro guiado; documentar cifragem de disco |
| Ficheiros temporários | Aprovado com limitações | inspeção | conversões na pasta temporária do sistema | Médio | usar a pasta `tmp/` da aplicação |
| Documentos originais | Aprovado | SHA-256 antes e depois | inalterados | — | — |
| Migrações | Aprovado | base 0.2.0 real | correto | — | — |
| Interface | Aprovado com limitações | capturas, testes | painel sem contagem de duplicados e de autoria não identificada | Baixo | acrescentar indicadores |
| Testes e instalação Windows (0.3.0) | **Não testado** | — | não publicado | Alto | push autorizado e CI |
| Instalação, atualização, desinstalação, AppLocker/WDAC, pen cifrada | **Não testado** | — | requer posto Windows | Alto | validação num posto da ANACOM |

## 11. Prioridades propostas (etapas seguintes, por lotes)

**Lote 1 (crítico e alto; alterações pequenas e localizadas)**
1. Filtro de autoria: um documento cujo autor individual identificado não está autorizado nunca é apresentado
   como contributo institucional na pesquisa normal (fica na página de contributos para validação). Requer a sua
   decisão D1.
2. Classificação: aplicar sempre a penalização de agendas, atas e listas de presenças (máximo «possível»).
3. E-mail: recuperar acentos em mensagens sem indicação de codificação.
4. Dependências: fixar `pymupdf>=1.24,<2`.
5. Com autorização: publicar a 0.3.0 e as referências, e executar o CI Windows (testes, executável, instalador).

**Lote 2 (médio)**: relações «versão» só com conteúdo comum; âncoras e conversas de comentários Word;
conversões na pasta `tmp/` da aplicação; restauro guiado de cópia de segurança; padrões para respostas
institucionais sem sigla (seguido de um **novo** conjunto de validação, como exige o ponto 13.1); deteção de
texto reencaminhado.

**Lote 3 (baixo)**: OCR por parágrafos e mensagem; indicadores no painel; LibreOffice no CI Windows;
procedimento de exportação PST → MSG; limpeza de código duplicado; correções de documentação (secção 12).

## 12. Inconsistências de documentação encontradas

- LIMITACOES.md indica OCR «não testado neste ambiente»: passou a estar testado em Linux.
- INSTALACAO.md afirma que o LibreOffice é executado «sem acesso à rede»: é executado com um proxy inválido, o que
  impede HTTP mas não garante a ausência de outras ligações (a auditoria com strace não encontrou nenhuma).
- MANUAL.md: numeração «7-A».
- A documentação não refere: o tratamento de um contributo GIN com autor não autorizado (secção 5), a tabela `search_audit`
  com o texto das pesquisas, nem o comportamento sem `commentsExtended.xml`.

## 13. Decisões que dependem do utilizador

| N.º | Decisão | Recomendação |
|---|---|---|
| D1 | Documento GIN/DGII-GIN com autor individual identificado não autorizado | Não mostrar na pesquisa normal; listar em «Contributos GIN» para validação manual |
| D2 | Exportações quando «Incluir autoria não autorizada» está ativo | Bloquear a exportação desse conteúdo, ou marcar cada linha como «não autorizado» |
| D3 | Regra dos nomes intermédios («Carlos da Costa» → Carlos Costa) | Desligar por defeito; usar variantes explícitas no YAML |
| D4 | Registo de pesquisas (`search_audit`) | Manter, com opção para desligar e limpar |
| D5 | Publicar a 0.3.0, a etiqueta `v0.2.0` e o ramo de referência no GitHub | Necessário para os testes Windows |

## 14. Riscos residuais para utilização com dados reais

- **Pastas sincronizadas (OneDrive, SharePoint, Teams)**: o Windows pode transferir ficheiros para a cloud
  independentemente da aplicação; ficheiros «só online» podem ser descarregados quando a aplicação os lê. A base
  de dados e as cópias **não** devem ficar em pastas sincronizadas.
- A base de dados contém texto integral em claro: a proteção depende da cifragem do disco e do perfil do utilizador.
- O funcionamento local da aplicação não garante a confidencialidade de todo o ambiente Windows (antivírus com
  envio de amostras para a cloud, cópias de segurança automáticas do perfil, indexação do Windows).
- Classificação e pesquisa validadas apenas com dados sintéticos.

## 15. Checklist de passagem para utilização real (controlada)

- [ ] Problema crítico corrigido e testado; problemas altos corrigidos.
- [ ] 0.3.0 (ou seguinte) publicada com autorização; CI Windows aprovado (testes, executável, instalador, ZIP).
- [ ] Teste num posto Windows da ANACOM: arranque, instalação por utilizador e portátil, AppLocker/WDAC, desinstalação.
- [ ] Auditoria de rede em Windows (Process Monitor ou firewall) durante um ciclo completo.
- [ ] BitLocker ativo no disco (e BitLocker To Go se for usada uma pen); pasta de dados fora de pastas sincronizadas.
- [ ] Cópias de segurança verificadas e restauro testado.
- [ ] Autorização organizacional (segurança da informação e proteção de dados).
- [ ] Primeira utilização com uma pasta não confidencial: leitura recursiva, autores, GIN/DGII-GIN, citações,
      localizações, base de dados e cópias.
- [ ] Amostra real anotada pela equipa e avaliação local com `scripts/avaliar_pesquisa.py`.
- [ ] Só depois, outras pastas, mediante autorização.
