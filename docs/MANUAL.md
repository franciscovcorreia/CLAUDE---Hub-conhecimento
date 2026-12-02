# Manual de utilização

## 1. Primeiros passos

1. Abrir o Knowledge Hub.
2. No **Painel**, clicar em **+ Adicionar pasta** e escolher uma pasta no explorador do Windows. Repetir para
   cada pasta (por exemplo, `C:\Documentos\Inovacao\5G`, `D:\Trabalho\Contributos\IA`,
   `C:\Arquivo\Consultas Publicas`). As pastas anteriores mantêm-se.
3. Confirmar a indexação. O progresso aparece na página Biblioteca; pode continuar a usar a aplicação.
4. Pesquisar no Painel ou na página Pesquisa.

Para experimentar sem documentos reais: Biblioteca vazia › Painel › Biblioteca › «Criar biblioteca de
demonstração», ou `python -m knowledge_hub.demo.generate <pasta>`. Os ficheiros de demonstração são fictícios e
têm o prefixo `EXEMPLO_`.

## 2. Painel

Mostra o **estado geral da biblioteca** (atualizada, indexação incompleta, pastas indisponíveis, erros) e os
indicadores: documentos identificados, documentos processados, contributos identificados (comentários,
respostas, alterações, anotações e mensagens de autores autorizados), comentários extraídos (de qualquer autor),
temas indexados, documentos prioritários GIM/GIN/CIG e última atualização.

Gráficos: **temas com maior número de contributos** e **evolução dos contributos por ano**. Clicar numa barra
abre a pesquisa com o tema ou o ano correspondente. Clicar no indicador de documentos prioritários abre a página
Contributos GIM/GIN/CIG.

## 3. Pesquisa documental

Escreva os termos e prima Enter.

| Sintaxe | Exemplo | Efeito |
|---|---|---|
| palavras | `cabos submarinos resiliência` | todas as palavras têm de ocorrer |
| aspas | `"partilha de espectro"` | expressão exata |
| OU / OR | `5G OU 6G` | qualquer dos termos |
| hífen | `drones -U-space` | exclui o termo |
| asterisco | `licenc*` | prefixo |

A pesquisa ignora acentos e maiúsculas, reconhece formas flexionadas em português e inglês e usa os sinónimos
da gestão temática («centros de dados» encontra também «data centres» e «data centers»).

Filtros combináveis: tema, autor, documento (nome ou título), tipo de documento, tipo de conteúdo (comentário,
resposta, texto acrescentado ou eliminado, anotação, nota de célula, mensagem…), classificação, pasta, entidade,
relevância, intervalo de datas (AAAA-MM-DD ou só o ano) e **Apenas documentos GIM/GIN/CIG**. Ordenação por
relevância ou por data.

**Resultados diretos e por expansão.** Quando a pesquisa direta encontra poucos resultados, a aplicação procura
também conceitos próximos do mesmo tema (por exemplo, «drones» → «UAS», «U-space»). Esses resultados aparecem
depois dos diretos, marcados **EXPANSÃO**, com a razão. A linha por baixo do resumo indica os termos usados.
Frases entre aspas nunca são alargadas.

**Separadores.** «Contributos» lista os excertos; «Documentos» agrupa por documento e encontra também
documentos em que os termos estão em secções diferentes. O resumo indica os resultados por autor e por ano.
**Exportar resultados (CSV)** guarda a lista, só com conteúdo visível.

**O que aparece por defeito**: contributos individuais dos autores autorizados e o texto dos documentos
institucionais GIM/GIN/DGII-GIN/CIG (correspondência forte ou provável), com a indicação «Autoria individual não
identificada» quando não há autor autorizado. Conteúdo de outros autores só com a opção **Incluir autoria não
autorizada ou desconhecida**.

## 4. Detalhe do contributo

O painel à direita da pesquisa, e a janela própria aberta com duplo clique ou **Ver detalhe numa janela**,
mostram: citação original integral, texto comentado ou realçado, autor identificado e tipo de autoria (autor do
documento, do comentário, da alteração ou remetente), datas (comentário ou alteração, documento, modificação,
ficheiro), nome do documento, caminho completo de todas as cópias, página, secção, diapositivo, folha e célula
(com a fórmula, se existir), tipo de conteúdo, contexto original, conversa do comentário, mensagens da mesma
conversa de correio, classificação, temas, entidades, relevância e **justificação da correspondência**.

Botões: **Abrir documento** (programa associado do Windows), **Abrir pasta** e **Copiar citação e referência**.

A secção **Documentos relacionados** indica duplicados, versões, mensagens da mesma conversa, referências
cruzadas e documentos relacionados, com a razão de cada relação.

## 5. Biblioteca

| Ação | Descrição |
|---|---|
| + Adicionar pasta | Inclui a pasta e todas as subpastas, sem limite de profundidade |
| Remover pasta | Retira a pasta do índice; os ficheiros no disco nunca são alterados |
| Excluir subpasta… | Ignora uma subpasta da pasta selecionada |
| Atualizar pasta | Processa apenas a pasta selecionada |
| Atualizar toda a biblioteca | Só lê ficheiros novos ou alterados |
| Retomar indexação | Continua uma indexação interrompida |
| Cancelar | Interrompe depois do ficheiro em curso |

A tabela mostra, por pasta: caminho completo, estado, número de subpastas, documentos, processados, pendentes,
erros, documentos prioritários GIM/GIN/CIG, formatos encontrados e data da última atualização. Por baixo, os
documentos da pasta selecionada, com estado e mensagem de erro.

Pastas sobrepostas são aceites (cada ficheiro é processado uma vez). Cópias idênticas em locais diferentes são
detetadas por hash e todas as localizações são preservadas. Ligações simbólicas e junções do Windows não são
seguidas, salvo indicação em Definições.

## 6. Contributos GIM/GIN/CIG

Lista os documentos autónomos de contributos por nível de confiança:

| Nível | Significado | Na pesquisa normal |
|---|---|---|
| Correspondência forte | Sigla e contexto de contributo nas zonas principais (nome, título, cabeçalho, início) | Sim |
| Correspondência provável | Sigla com contexto só no texto, ou CIG com contexto forte | Sim (validar) |
| Possível correspondência | Sigla sem contexto em documento extenso, contributo sem sigla, mensagens | Não (validar) |
| Correspondência não confirmada | Sigla isolada, sem contexto | Não |

Para cada documento é apresentada a evidência encontrada. **Confirmar** ou **Rejeitar** prevalece sobre a
classificação automática e mantém-se nas reindexações. **Abrir ficheiro de padrões** permite editar
`priority_document_patterns.yaml` (expressões, pesos e limiares); depois use **Aplicar padrões**.

## 7. Analisar documento novo

Escolha um documento recebido (por exemplo, uma nova consulta pública). É lido apenas neste computador e não é
acrescentado à biblioteca. A página mostra temas, entidades, termos característicos e a classificação provável,
e lista os contributos históricos da equipa relacionados, com o mesmo detalhe da pesquisa. Mostra também os
documentos relacionados, os comentários de autores autorizados, a comparação, por tema, entre o texto novo e os
contributos históricos, e **possíveis divergências** (formulações com indícios de concordância ou discordância
diferentes). Estas são indícios a verificar, não conclusões. **Acrescentar à biblioteca e indexar** só indexa o
documento depois de confirmar.

## 7-A. Fichas temáticas

Para cada tema: definição, sinónimos e conceitos, temas relacionados, contributos históricos, documentos
associados, documentos GIM/GIN/CIG, autores autorizados, evolução anual, referências cruzadas e últimas
atualizações. **Exportar ficha (HTML)** gera um ficheiro local. A frequência não representa posição
institucional.

## 8. Documentos, Processamento e erros

**Documentos**: todos os ficheiros, com estado, autor dos metadados, classificação e notas. **Processamento e
erros**: histórico das indexações, erros por ficheiro, reprocessamento, exportação para CSV, verificação de
integridade, cópia de segurança e reindexação completa.

## 9. Gestão temática

Árvore de temas e conceitos. Cada conceito é uma lista de termos equivalentes (PT-PT e inglês), separados por
ponto e vírgula. Botões: Novo tema, Novo conceito, Editar (ou duplo clique), Remover e Abrir ficheiro
(`taxonomia.yaml`). À direita, os termos sugeridos a partir dos documentos e as variantes de designação de
contributos encontradas nos nomes de ficheiros; nada é aprovado automaticamente. Depois de alterar, use
**Processamento › Reindexar tudo**.

## 10. Autores autorizados

Tabela editável: nome, tipo (pessoa ou grupo), variantes, iniciais e e-mails (separados por `;`). **Guardar e
aplicar ao índice** reavalia o índice sem reler os ficheiros. A lista está também no ficheiro
`author_allowlist.yaml` (botões **Abrir** e **Recarregar do ficheiro**). A tabela inferior lista nomes encontrados
que não constam da lista; nenhum é associado automaticamente.

Regras: comparação sem acentos, maiúsculas ou pontuação; «Apelido, Nome» é reconhecido; iniciais só quando o
campo de autor contém exatamente as iniciais configuradas; nomes genéricos («Utilizador», «Windows User»…) são
autoria desconhecida; o autor do documento nunca é assumido como autor dos comentários.

## 11. Definições

Confidencialidade (**Bloquear comunicações externas**, ativo por defeito), pastas (ligações, ficheiros ocultos),
tamanho máximo, processos em paralelo, OCR local, conversão de formatos antigos, anexos de e-mail, nomes com
apelidos intermédios, cópias de segurança, tamanho de letra e acesso à pasta de configuração.
