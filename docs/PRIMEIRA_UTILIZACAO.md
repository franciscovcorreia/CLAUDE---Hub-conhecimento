# Primeira utilização (versão 0.4.0)

Procedimento para os primeiros testes locais num computador Windows. A primeira utilização deve ser feita
**apenas com documentos fictícios ou não confidenciais** (por exemplo, a biblioteca de demonstração). A utilização
de documentos reais depende da validação técnica no posto de trabalho e da autorização organizacional aplicável.

Os pormenores estão no [manual de instalação](INSTALACAO.md) e no [manual de utilização](MANUAL.md).

## Versão portátil ou versão instalada

| | Versão portátil (ZIP) | Versão instalada |
|---|---|---|
| Ficheiro | `KnowledgeHub-Portatil-0.4.0.zip` | `KnowledgeHub-Instalador-0.4.0.exe` |
| Administrador | Não | Não |
| Onde fica o programa | Onde extrair o ZIP | `%LOCALAPPDATA%\Programs\KnowledgeHub` |
| Atalho no menu Iniciar | Não | Sim |
| Onde ficam os dados | `%LOCALAPPDATA%\KnowledgeHub`, ou a pasta `dados` ao lado do programa, se existir | `%LOCALAPPDATA%\KnowledgeHub` |
| Atualizar | Substituir os ficheiros do programa, manter a pasta `dados` | Executar o novo instalador por cima |
| Remover | Apagar a pasta do programa (guardar antes a pasta `dados`, se existir) | «Aplicações» do Windows; os dados ficam |
| Indicada para | Postos onde não se pode instalar; pen cifrada | Utilização regular |

## 1. Onde descarregar a aplicação

No repositório GitHub, separador **Actions**, abrir a execução mais recente com êxito do ramo de desenvolvimento
`claude/dreamy-rubin-m7usrg` e descarregar, na secção **Artifacts**, o artefacto **KnowledgeHub-Windows** (um ZIP
com os dois ficheiros). Os artefactos ficam disponíveis durante 30 dias. Não existe ainda uma «release».

## 2. Qual o ficheiro a descarregar

Dentro do artefacto `KnowledgeHub-Windows.zip`:

* `KnowledgeHub-Instalador-0.4.0.exe` para a versão instalada (recomendada para uso regular);
* `KnowledgeHub-Portatil-0.4.0.zip` para a versão portátil.

O executável não está assinado digitalmente: o Windows pode mostrar um aviso do SmartScreen («Mais informações ›
Executar assim mesmo») ou bloqueá-lo se o posto tiver AppLocker ou WDAC (ver ponto 22 e INSTALACAO.md).

## 3. Como utilizar a versão portátil

1. Extrair `KnowledgeHub-Portatil-0.4.0.zip` para uma pasta pessoal **não sincronizada**, por exemplo
   `C:\Users\<utilizador>\Programas\KnowledgeHub` (não usar Ambiente de trabalho ou Documentos se estiverem
   redirecionados para o OneDrive).
2. Opcional: criar uma pasta vazia `dados` ao lado de `KnowledgeHub.exe` para guardar os dados junto ao programa
   (por exemplo, numa pen cifrada com BitLocker To Go).
3. Abrir `KnowledgeHub.exe`.

## 4. Como utilizar o instalador

1. Executar `KnowledgeHub-Instalador-0.4.0.exe` com a conta habitual. Não deve pedir credenciais de
   administrador.
2. Aceitar a pasta proposta (`%LOCALAPPDATA%\Programs\KnowledgeHub`).
3. No fim, pode abrir a aplicação de imediato.

## 5. Como iniciar a aplicação

* Versão instalada: menu Iniciar › **Knowledge Hub**.
* Versão portátil: `KnowledgeHub.exe` na pasta extraída.

O painel abre com a biblioteca vazia. Na barra lateral, em baixo, aparecem «Funcionamento local» e a versão
(0.4.0).

## 6. Onde são guardados os dados

Em `%LOCALAPPDATA%\KnowledgeHub` (ou na pasta `dados` da versão portátil). O caminho exato aparece em
**Definições › Pasta de dados local** e na barra de estado. Contém a base de dados (com excertos dos documentos),
as configurações (autores, padrões, taxonomia), as cópias de segurança, os temporários e os registos técnicos.
Os documentos originais nunca são copiados nem alterados.

Se esta pasta estiver numa pasta sincronizada (OneDrive, SharePoint, Dropbox, Google Drive), o painel mostra um
aviso: nesse caso, mude a localização antes de usar documentos reais.

## 7. Como confirmar o funcionamento offline

1. Em **Definições**, confirmar que «Bloquear comunicações externas durante a execução» está ativo (está por
   defeito).
2. Desligar a rede (Wi-Fi e cabo) e usar a aplicação: indexar a biblioteca de demonstração, pesquisar e abrir
   documentos. Tudo deve funcionar sem rede.
3. Executar o autoteste (ponto 23).

## 8. Como adicionar várias pastas

**Biblioteca › Adicionar pasta** (ou **Adicionar pasta** no painel), escolher a pasta e repetir para cada pasta.
Cada pasta é lida com todas as subpastas. Para o primeiro teste, usar **Biblioteca › Biblioteca de
demonstração…**, que cria uma pasta `EXEMPLO_Biblioteca` com documentos fictícios e acrescenta três pastas.

## 9. Como configurar os autores

**Autores autorizados**: acrescentar nome, tipo (pessoa ou grupo), variantes, iniciais e e-mails, e **Guardar e
aplicar ao índice**. Só os contributos destes autores aparecem por defeito. A tabela inferior mostra nomes
encontrados que não constam da lista; nenhum é acrescentado automaticamente. As únicas designações de grupo
são GIN e DGII-GIN.

## 10. Como configurar novos temas

**Gestão temática › Novo tema** (ou **Novo subtema**, com um tema selecionado), e depois **Novo conceito** com os
termos equivalentes separados por `;` (por exemplo, `portabilidade de números; number portability`). Depois,
**Processamento e erros › Reindexar tudo**. Configurar temas é opcional: serve para sinónimos e organização, não
para tornar os documentos pesquisáveis.

## 11. Como iniciar a indexação

Ao acrescentar uma pasta, a aplicação pergunta se quer indexá-la. Também: **Biblioteca › Atualizar toda a
biblioteca** (só lê ficheiros novos ou alterados) ou **Atualizar pasta**. O progresso aparece na Biblioteca; pode
cancelar e depois **Retomar indexação**. Antes de cada indexação é criada uma cópia de segurança.

## 12. Como verificar os documentos processados

* **Biblioteca**: por pasta, documentos, processados, pendentes e erros; por baixo, cada ficheiro com estado.
* **Documentos**: todos os ficheiros, com autor, classificação e proveniência.
* **Processamento e erros**: histórico de indexações e erros por ficheiro (na demonstração existe um ficheiro
  propositadamente danificado).

## 13. Como pesquisar contributos GIN

* Página **Contributos GIN**: documentos identificados como contributos GIN ou DGII-GIN, com a evidência e os
  botões Confirmar e Rejeitar.
* Na **Pesquisa**: opção **Apenas contributos institucionais GIN**, ou filtro **Proveniência** = «Contributo
  institucional (GIN)» ou «Contributo institucional (DGII-GIN)».

## 14. Como pesquisar contributos individuais

Na **Pesquisa**, filtro **Proveniência** = «Contributo individual» (comentários ou alterações de um autor
autorizado em documentos de terceiros) ou «Contributo coletivo», ou filtro **Autor**. Os filtros funcionam sem
texto. Um contributo individual não é uma posição institucional aprovada.

## 15. Como pesquisar qualquer tema

Escrever os termos na caixa de pesquisa do painel ou da página Pesquisa e premir Enter. Aspas para expressões
exatas, `OU` para alternativas, hífen para excluir. O separador **Documentos** agrupa os resultados por documento.

## 16. Como pesquisar temas não configurados

Da mesma forma: a pesquisa por texto livre não depende da taxonomia. Na demonstração, experimente
`obrigações de cobertura`, que não corresponde a nenhum tema configurado na Gestão temática. O painel indica quantos contributos não têm
tema configurado; continuam pesquisáveis.

## 17. Como verificar as citações originais

Selecionar um resultado: o painel da direita mostra a citação original integral, o texto comentado, o autor, as
datas, o caminho completo, a página ou secção e a justificação da correspondência. **Abrir documento** abre o
original no programa associado; **Copiar citação e referência** copia a citação com a referência.

## 18. Como analisar um documento novo

**Analisar documento novo › Escolher documento…**. O documento é lido localmente e **não** é acrescentado à
biblioteca. São apresentados temas, contributos históricos relacionados, comentários anteriores, documentos
relacionados, autores e possíveis divergências (indícios a verificar, não conclusões). Só **Acrescentar à
biblioteca e indexar…**, com confirmação, o acrescenta.

## 19. Como criar cópias de segurança

Automáticas antes de cada indexação. Manual: **Processamento e erros › Criar cópia de segurança**. Ficam em
`backups` na pasta de dados (base de dados e configurações). Estão no mesmo disco: para proteger contra a perda do
computador, copiar periodicamente a pasta `backups` para um suporte cifrado autorizado.

## 20. Como restaurar cópias de segurança

**Processamento e erros › Repor cópia de segurança…**, escolher a cópia (só são aceites cópias verificadas),
indicar se repõe também as configurações e confirmar. O estado atual é guardado antes como cópia «antes da
reposição». A aplicação fecha; ao abrir de novo usa a cópia reposta. Se a base de dados estiver danificada no
arranque, a aplicação propõe a reposição.

## 21. Como atualizar a aplicação

* Versão instalada: fechar a aplicação e executar o instalador da nova versão. A base de dados e as
  configurações são mantidas.
* Versão portátil: fechar a aplicação, substituir os ficheiros do programa e manter a pasta `dados`.

Recomenda-se criar uma cópia de segurança antes (ponto 19).

## 22. Como reportar erros

1. **Processamento e erros › Exportar erros (CSV)** para erros de leitura de ficheiros.
2. Executar o autoteste (ponto 23) e guardar o relatório JSON.
3. Se necessário, os registos técnicos em `logs` na pasta de dados.

Antes de enviar, rever o conteúdo: os relatórios e registos não contêm texto dos documentos, mas contêm nomes e
caminhos de ficheiros, que podem ser sensíveis. Descrever o problema com dados fictícios sempre que possível.
Para bloqueios de AppLocker ou WDAC, enviar à equipa de informática a mensagem, o evento e o hash do executável
(`certutil -hashfile KnowledgeHub.exe SHA256`).

## 23. Como confirmar que não existem comunicações externas

Numa linha de comandos, na pasta do programa:

```bat
start "" /wait KnowledgeHub.exe --autoteste --relatorio "%USERPROFILE%\Desktop\autoteste.json"
echo %ERRORLEVEL%
```

Código 0 e `"aprovado": true` no relatório. A verificação «Sem comunicações de rede» regista qualquer tentativa de
ligação feita pela aplicação durante o ciclo completo (indexação, pesquisa, exportação, cópia e reposição). Para
uma confirmação independente, a equipa de informática pode observar o tráfego do processo `KnowledgeHub.exe` no
Monitor de Recursos (separador Rede) durante uma indexação. Clientes de sincronização instalados no computador
(OneDrive e outros) comunicam por si próprios e não são controlados pela aplicação.

## 24. Como remover a aplicação sem perder inadvertidamente os dados

* Versão instalada: «Definições do Windows › Aplicações › Knowledge Hub › Desinstalar». O programa é removido e a
  pasta `%LOCALAPPDATA%\KnowledgeHub` (base de dados, configurações, cópias) **fica intacta**. Para eliminar
  também os dados, apagar essa pasta manualmente, depois de guardar o que quiser manter.
* Versão portátil: antes de apagar a pasta do programa, copiar a pasta `dados`, se existir. Se não existir, os
  dados estão em `%LOCALAPPDATA%\KnowledgeHub` e não são afetados.

## Checklist de validação local

Registar, para cada linha, «sim», «não» ou observações. Usar apenas a biblioteca de demonstração ou documentos
não confidenciais.

| # | Verificação | Resultado |
|---|---|---|
| 1 | O instalador executa sem pedir credenciais de administrador | |
| 2 | A aplicação abre (sem bloqueio de AppLocker, WDAC ou antivírus) | |
| 3 | A versão portátil abre a partir de uma pasta pessoal | |
| 4 | O autoteste termina com código 0 e `"aprovado": true` | |
| 5 | A pasta de dados está em `%LOCALAPPDATA%\KnowledgeHub` e não está sincronizada (sem aviso no painel) | |
| 6 | O disco está cifrado com BitLocker (confirmado pela equipa de informática) | |
| 7 | «Bloquear comunicações externas» está ativo | |
| 8 | Com a rede desligada, a indexação e a pesquisa funcionam | |
| 9 | A biblioteca de demonstração é criada e indexada; o único erro é o ficheiro danificado | |
| 10 | Foram acrescentadas pelo menos duas pastas e ambas aparecem na Biblioteca com subpastas | |
| 11 | A pesquisa `cabos submarinos` devolve resultados com autor, data, caminho e citação | |
| 12 | A pesquisa de um termo não configurado (`obrigações de cobertura`) devolve resultados | |
| 13 | Os contributos de autores não autorizados ou desconhecidos não aparecem por defeito | |
| 14 | O filtro Proveniência = «Contributo individual» devolve comentários de autores autorizados | |
| 15 | A página Contributos GIN só usa as designações GIN e DGII-GIN | |
| 16 | Um comentário assinado DGII-GIN não é atribuído a uma pessoa | |
| 17 | **Abrir documento** e **Abrir pasta** abrem o original e a pasta corretos | |
| 18 | Novo autor configurado em Autores autorizados passa a aparecer depois de «Guardar e aplicar» | |
| 19 | Novo tema criado na Gestão temática aparece no filtro Tema depois de reindexar | |
| 20 | A análise de um documento novo mostra contributos relacionados e não o acrescenta à biblioteca | |
| 21 | A exportação CSV e a ficha temática HTML são criadas localmente | |
| 22 | A cópia de segurança manual é criada e a reposição guiada funciona | |
| 23 | Ficheiros antigos (.doc, .xls, .ppt) são lidos, se o LibreOffice ou o Office estiver instalado | |
| 24 | Digitalizações são lidas por OCR, se o Tesseract estiver instalado | |
| 25 | A reinstalação mantém a base de dados e as configurações | |
| 26 | A desinstalação mantém a pasta `%LOCALAPPDATA%\KnowledgeHub` | |
| 27 | O desempenho é aceitável para o volume de documentos previsto (registar tempo de indexação) | |

Depois desta checklist, e antes de usar documentos reais: obter a autorização organizacional aplicável e
repetir a avaliação da pesquisa com uma amostra real anotada pela equipa, localmente
(`AVALIACAO_PESQUISA.md`, secção 3).
