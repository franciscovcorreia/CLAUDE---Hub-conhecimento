# Manual de utilização

## 1. Primeiros passos

1. Abrir o Knowledge Hub.
2. No **Painel**, clicar em **+ Adicionar pasta** e escolher uma pasta no explorador do Windows. Repetir para
   cada pasta (por exemplo, `C:\Documentos\Inovacao\5G`, `D:\Trabalho\Contributos\IA`,
   `C:\Arquivo\Historico`). As pastas anteriores mantêm-se.
3. Confirmar a indexação. O progresso aparece na página Biblioteca; pode continuar a usar a aplicação.
4. Pesquisar no Painel ou na página Pesquisa.

Para experimentar sem documentos reais: **Biblioteca › Biblioteca de demonstração…**, escolher uma pasta e
confirmar (ou, a partir do código-fonte, `python -m knowledge_hub.demo.generate <pasta>`). Os ficheiros de demonstração são fictícios e
têm o prefixo `EXEMPLO_`.

## 2. Painel

Mostra o **estado geral da biblioteca** (atualizada, indexação incompleta, pastas indisponíveis, erros) e os
indicadores: documentos identificados, documentos processados, contributos identificados (comentários,
respostas, alterações, anotações e mensagens de autores autorizados), comentários extraídos (de qualquer autor),
temas indexados, contributos institucionais GIN e última atualização.

Gráficos: **temas com maior número de contributos**, **evolução dos contributos por ano** e **documentos por
proveniência** (ver secção 6-A). Clicar numa barra abre a pesquisa com o tema, o ano ou a proveniência
correspondente. Por baixo, o número de contributos sem tema configurado: continuam pesquisáveis por texto livre.
Se a pasta de dados estiver numa pasta sincronizada, aparece um aviso (ver secção 12). Clicar no indicador de documentos prioritários abre a página
Contributos GIN.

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
relevância, **proveniência**, intervalo de datas (AAAA-MM-DD ou só o ano) e **Apenas contributos institucionais
GIN**. Os filtros podem ser usados sem texto (por exemplo, todos os contributos individuais de 2024). Ordenação por
relevância ou por data.

**Resultados diretos e por expansão.** Quando a pesquisa direta encontra poucos resultados, a aplicação procura
também conceitos próximos do mesmo tema (por exemplo, «drones» → «UAS», «U-space»). Esses resultados aparecem
depois dos diretos, marcados **EXPANSÃO**, com a razão. A linha por baixo do resumo indica os termos usados.
Frases entre aspas nunca são alargadas.

**Separadores.** «Contributos» lista os excertos; «Documentos» agrupa por documento e encontra também
documentos em que os termos estão em secções diferentes. O resumo indica os resultados por autor e por ano.
**Exportar resultados (CSV)** guarda a lista, só com conteúdo visível.

**Correio citado ou reencaminhado.** O texto citado numa resposta («Em … escreveu:», «-----Original
Message-----») ou reencaminhado é separado da mensagem nova. O autor indicado no texto citado é mostrado como
«indicado no texto citado; não verificado» e esse texto fica oculto por defeito, porque o remetente da mensagem
não é o seu autor.

**O que aparece por defeito**: contributos individuais dos autores autorizados e o texto dos documentos
institucionais GIN/DGII-GIN (correspondência forte ou provável), com a indicação «Autoria individual não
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

A secção **Documentos relacionados** indica, com a razão de cada relação:

| Relação | Significado |
|---|---|
| Duplicado exato | Mesmo texto integral (ficheiros diferentes, por exemplo .docx e .pdf) |
| Duplicado | Texto quase igual |
| Versão confirmada | Mesmo nome ou título e grande parte do texto em comum |
| Possível versão | Mesmo nome ou título e parte do texto em comum; validar |
| Mensagem da mesma conversa | Correio eletrónico da mesma conversa |
| Referência cruzada | Um documento cita o outro pelo nome |
| Relacionado | Temas e excertos em comum |
| Terminologia comum | Apenas termos característicos em comum |
| Independentes com nomes iguais | Mesmo nome, conteúdo diferente: não são versões |

Os parágrafos repetidos em muitos documentos (avisos legais, cabeçalhos) não contam para as relações.

Nos comentários do Word, a conversa completa (respostas a respostas) aparece indentada por nível, e o texto
comentado inclui todos os parágrafos abrangidos pelo comentário.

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
erros, contributos institucionais GIN, formatos encontrados e data da última atualização. Por baixo, os
documentos da pasta selecionada, com estado e mensagem de erro.

Pastas sobrepostas são aceites (cada ficheiro é processado uma vez). Cópias idênticas em locais diferentes são
detetadas por hash e todas as localizações são preservadas. Ligações simbólicas e junções do Windows não são
seguidas, salvo indicação em Definições.

## 6. Contributos GIN

Lista os documentos autónomos de contributos por nível de confiança:

| Nível | Significado | Na pesquisa normal |
|---|---|---|
| Correspondência forte | Sigla e contexto de contributo nas zonas principais (nome, título, cabeçalho, início) | Sim |
| Correspondência provável | Sigla com contexto só no texto | Sim (validar) |
| Possível correspondência | Sigla sem contexto em documento extenso, contributo sem sigla, mensagens | Não (validar) |
| Correspondência não confirmada | Sigla isolada, sem contexto | Não |

Para cada documento é apresentada a evidência encontrada. **Confirmar** ou **Rejeitar** prevalece sobre a
classificação automática e mantém-se nas reindexações. **Abrir ficheiro de padrões** permite editar
`priority_document_patterns.yaml` (expressões, pesos e limiares); depois use **Aplicar padrões**.

## 6-A. Proveniência dos documentos

Cada documento tem uma proveniência, calculada a partir da autoria e da classificação. Não restringe a pesquisa;
serve para filtrar e para distinguir contributos individuais de posições institucionais.

| Proveniência | Quando |
|---|---|
| Documento produzido pela equipa | O autor do documento é um autor autorizado |
| Contributo individual | Comentários ou alterações de um único autor autorizado num documento de terceiros |
| Contributo coletivo | Contributos de vários autores autorizados (ou de um autor e do grupo) |
| Contributo institucional (GIN) | Documento identificado como contributo GIN |
| Contributo institucional (DGII-GIN) | Documento identificado como contributo DGII-GIN |
| Potencialmente relevante | Indícios de contributo por validar |
| Apenas menciona a equipa | O texto refere a equipa, sem contributo identificado |
| Sem evidência | Nenhum dos casos anteriores |

Um comentário assinado DGII-GIN é atribuído ao grupo e nunca a uma pessoa. Um contributo individual não
representa uma posição institucional aprovada.

## 7. Analisar documento novo

Escolha um documento sobre qualquer assunto (por exemplo, um texto recebido ou um rascunho). É lido apenas neste computador e não é
acrescentado à biblioteca. A página mostra temas, entidades, termos característicos e a classificação provável,
e lista os contributos históricos da equipa relacionados, com o mesmo detalhe da pesquisa. Mostra também os
documentos relacionados, os comentários de autores autorizados, a comparação, por tema, entre o texto novo e os
contributos históricos, e **possíveis divergências** (formulações com indícios de concordância ou discordância
diferentes). Estas são indícios a verificar, não conclusões. **Acrescentar à biblioteca e indexar** só indexa o
documento depois de confirmar.

## 7-A. Fichas temáticas

Para cada tema: definição, sinónimos e conceitos, temas relacionados, contributos históricos, documentos
associados, documentos GIN/DGII-GIN, autores autorizados, evolução anual, referências cruzadas e últimas
atualizações. **Exportar ficha (HTML)** gera um ficheiro local. A frequência não representa posição
institucional.

## 8. Documentos, Processamento e erros

**Documentos**: todos os ficheiros, com estado, autor dos metadados, classificação e notas. **Processamento e
erros**: histórico das indexações, erros por ficheiro, reprocessamento, exportação para CSV, verificação de
integridade, cópia de segurança e reindexação completa.

## 9. Gestão temática

Árvore de temas, subtemas e conceitos. Cada conceito é uma lista de termos equivalentes (PT-PT e inglês),
separados por ponto e vírgula. Botões: Novo tema, Novo subtema, Novo conceito, Editar (ou duplo clique), Remover
e Abrir ficheiro (`taxonomia.yaml`). O filtro por um tema inclui os seus subtemas.

A taxonomia é aberta: serve para alargar a pesquisa a sinónimos e para organizar os resultados, mas nunca a
restringe. Um documento sobre um assunto que não consta da taxonomia é encontrado por texto livre. À direita, os termos sugeridos a partir dos documentos e as variantes de designação de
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

## 11. Cópias de segurança e reposição

A aplicação cria uma cópia de segurança da base de dados e das configurações antes de cada indexação (mantém as 5
mais recentes, valor ajustável nas Definições). **Processamento e erros › Criar cópia de segurança** cria uma
cópia manual.

**Processamento e erros › Repor cópia de segurança…** abre a reposição guiada:

1. escolher uma cópia da lista (cada cópia é verificada: integridade da base de dados e do índice de texto);
2. indicar se as configurações (autores, padrões, taxonomia e definições) também são repostas;
3. confirmar: o estado atual é guardado primeiro como cópia «antes da reposição», que nunca é eliminada
   automaticamente;
4. a aplicação fecha; ao abrir de novo, usa a cópia reposta.

Se a base de dados estiver danificada ou não abrir no arranque, a aplicação propõe escolher uma cópia verificada
para repor.
Os documentos originais nunca são alterados. As cópias ficam em `backups` na pasta de dados, no mesmo computador:
uma cópia no mesmo disco não protege contra a perda do disco.

## 11-A. Autoteste

`start "" /wait KnowledgeHub.exe --autoteste --relatorio autoteste.json` (numa linha de comandos) executa, sem interface e numa pasta temporária, o ciclo
completo com dados fictícios: indexação, pesquisa, autoria, classificação, comentários, relações, análise de
documento novo, exportação, cópia e reposição, integridade, temporários, componentes opcionais e ausência de
comunicações de rede. Não altera a base de dados do utilizador. Código de saída 0 e `"aprovado": true` no relatório
quando todas as verificações obrigatórias passam. O relatório JSON não contém texto de documentos.

## 11-B. Definições

Confidencialidade (**Bloquear comunicações externas**, ativo por defeito), pastas (ligações, ficheiros ocultos),
tamanho máximo, processos em paralelo, OCR local, conversão de formatos antigos, anexos de e-mail, nomes com
apelidos intermédios, cópias de segurança, tamanho de letra e acesso à pasta de configuração.

## 12. Pastas sincronizadas (OneDrive, SharePoint, Dropbox, Google Drive)

A aplicação não comunica com a rede, mas um cliente de sincronização instalado no computador copia para a cloud
qualquer ficheiro gravado numa pasta sincronizada, independentemente da aplicação. A base de dados, as cópias de
segurança, os temporários e as exportações contêm excertos dos documentos.

Recomendações:

* manter a pasta de dados em `%LOCALAPPDATA%\KnowledgeHub` (não sincronizada por defeito) ou numa unidade cifrada
  não sincronizada; não usar `KNOWLEDGE_HUB_HOME` nem o modo portátil dentro de OneDrive, SharePoint, Dropbox,
  Google Drive, iCloud, Box ou semelhantes;
* gravar exportações (CSV, HTML) fora de pastas sincronizadas;
* em pastas de documentos sincronizadas com «ficheiros a pedido», a leitura pode obrigar a descarregar os
  ficheiros: a aplicação não envia nada, mas o cliente de sincronização comunica com o serviço;
* a redireção de pastas («Documentos», «Ambiente de trabalho») para o OneDrive pode tornar sincronizada uma pasta
  que parece local: confirmar o caminho completo.

A aplicação avisa quando deteta uma destas situações (painel, Definições, ao acrescentar pastas e ao exportar) e
o autoteste inclui a verificação. A deteção baseia-se nas variáveis de ambiente do OneDrive e nos nomes
habituais das pastas; não identifica todos os casos (por exemplo, unidades de rede mapeadas ou outros clientes).
