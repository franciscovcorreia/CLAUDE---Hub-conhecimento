# Manual de utilização

## 1. Primeiros passos

1. Abrir o Knowledge Hub.
2. Em **Biblioteca**, clicar em **+ Adicionar pasta** e escolher uma pasta. Repetir para cada pasta que se
   pretenda incluir (por exemplo, `C:\Documentos\Inovacao\5G`, `D:\Trabalho\Contributos\Inteligencia Artificial`).
3. Confirmar a indexação. O progresso aparece na barra da página; pode continuar a usar a aplicação.
4. Pesquisar em **Início** ou **Pesquisa**.

Para experimentar sem documentos reais: **Início › Criar biblioteca de demonstração (dados fictícios)**.

## 2. Biblioteca (pastas)

| Ação | Descrição |
|---|---|
| Adicionar pasta | Inclui a pasta e todas as subpastas, sem limite de profundidade |
| Remover pasta | Retira a pasta do índice; os ficheiros no disco não são alterados |
| Excluir subpasta… | Ignora uma subpasta da pasta selecionada (lista «Subpastas excluídas») |
| Atualizar pasta | Processa apenas a pasta selecionada |
| Atualizar toda a biblioteca | Processa todas as pastas; só lê ficheiros novos ou alterados |
| Retomar indexação | Continua uma indexação interrompida (o número indica os ficheiros pendentes) |
| Cancelar | Interrompe depois do ficheiro em curso; pode retomar mais tarde |

A tabela inferior mostra os documentos encontrados na pasta selecionada, o estado e a mensagem de erro, se
existir. Pastas sobrepostas são aceites: cada ficheiro é processado uma vez e fica associado a ambas.
Ligações simbólicas e junções do Windows não são seguidas (pode ativar-se em Definições).

Se uma pasta estiver indisponível (disco de rede desligado), os documentos já indexados são mantidos e a pasta
fica com o estado «indisponível».

## 3. Pesquisa

Escreva os termos e prima Enter.

| Sintaxe | Exemplo | Efeito |
|---|---|---|
| palavras | `cabos submarinos resiliência` | todas as palavras têm de ocorrer |
| aspas | `"partilha de espectro"` | frase exata |
| OU / OR | `5G OU 6G` | qualquer dos termos |
| hífen | `drones -U-space` | exclui o termo |
| asterisco | `licenc*` | prefixo |

A pesquisa ignora acentos e maiúsculas, reconhece formas flexionadas em português e inglês (rede, redes,
networks) e expande os conceitos da taxonomia (por exemplo, «centros de dados» também encontra «data centres»
e «data centers»).

**Filtros** (combináveis): tema, autor, tipo de documento, tipo de conteúdo (comentário, resposta, texto
acrescentado, eliminado, anotação PDF, nota de célula, mensagem…), classificação (GIM, GIN, DGII-GIN, CIG,
contributos institucionais, tipo documental), pasta, entidade (BEREC, CEPT, Comissão Europeia, referências
normativas…), relevância e intervalo de datas.

**O que aparece por defeito**

- Contributos individuais dos autores autorizados (comentários, respostas, alterações, anotações, mensagens e
  texto de documentos cujo autor nos metadados é autorizado).
- Texto de documentos institucionais GIM/GIN/DGII-GIN/CIG, com a indicação «Autoria individual não
  identificada».

Conteúdo de autores não autorizados ou sem autoria só aparece com a opção **Incluir conteúdo de autoria não
autorizada ou desconhecida**.

**Detalhe do resultado**: citação original, texto comentado ou realçado, autor e tipo de autoria (autor do
documento, autor do comentário, autor da alteração, remetente), datas (comentário/alteração, documento,
modificação, ficheiro), documento, localização interna (página, secção, diapositivo, folha e célula), caminho
completo de todas as cópias, classificação, temas, entidades, relevância e justificação, conversa do comentário
e contexto original.

Botões: **Abrir documento** (programa associado do Windows), **Abrir pasta** (Explorador com o ficheiro
selecionado) e **Copiar citação com referência**.

Citações idênticas em várias versões de um documento são agrupadas («Também presente em»).

## 4. Contributos institucionais

Lista dos documentos autónomos identificados como contributos GIM, GIN, DGII-GIN ou CIG, com a confiança e a
evidência (nome do ficheiro, título, cabeçalho, primeiras páginas, conteúdo, metadados). O menu permite ver
também os **candidatos a rever** (por exemplo, respostas a consultas sem identificação de grupo, ou menções a
«CIG» sem contexto de contributo). Cada documento pode ser **confirmado** ou **rejeitado**; a decisão manual
mantém-se nas reindexações.

## 5. Documentos, Processamento e erros

**Documentos**: todos os ficheiros com estado, autor dos metadados, classificação e notas (por exemplo,
leitura parcial). **Processamento e erros**: histórico das indexações, erros por ficheiro, reprocessamento,
exportação para CSV, verificação de integridade, cópia de segurança e reindexação completa.

## 6. Temas e termos

Mostra a taxonomia (conceitos equivalentes em PT-PT e inglês). A indexação propõe termos novos (acrónimos e
expressões recorrentes) e variantes de designação de contributos encontradas nos nomes de ficheiros. Nenhum
termo é aprovado automaticamente. Depois de aprovar termos, use **Processamento › Reindexar tudo**.

## 7. Autores autorizados

Tabela editável: nome, tipo (pessoa ou grupo), variantes (separadas por `;`), iniciais e e-mails. **Guardar e
aplicar ao índice** reavalia imediatamente todo o índice, sem reler os ficheiros. A tabela inferior lista nomes
encontrados que não constam da lista, para ajudar a identificar variantes; nenhum nome é associado
automaticamente.

Regras: comparação sem acentos, maiúsculas ou pontuação; «Apelido, Nome» é reconhecido; iniciais só quando o
campo de autor contém exatamente as iniciais configuradas; nomes genéricos («Utilizador», «Windows User»…)
são autoria desconhecida.

## 8. Definições

Pastas (ligações, ficheiros ocultos), tamanho máximo, processos em paralelo, OCR local, conversão de formatos
antigos (LibreOffice ou Microsoft Office), anexos de e-mail, nomes com apelidos intermédios, cópias de
segurança e tamanho de letra.
