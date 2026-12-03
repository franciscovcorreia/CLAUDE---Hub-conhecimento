# Instalação e execução

Nenhuma das opções exige privilégios de administrador. A aplicação funciona offline depois de instalada.

## Onde obter a aplicação

Os ficheiros são produzidos pelo GitHub Actions no ramo de desenvolvimento e ficam no artefacto
**KnowledgeHub-Windows** de cada execução bem-sucedida (separador «Actions», execução mais recente, secção
«Artifacts»). O artefacto contém:

| Ficheiro | Para quê |
|---|---|
| `KnowledgeHub-Portatil-0.4.0.zip` | Versão portátil: extrair e executar, sem instalação |
| `KnowledgeHub-Instalador-0.4.0.exe` | Instalador por utilizador, sem administrador |

Os artefactos são temporários (30 dias). Não existe ainda uma versão publicada como «release».

## Opção 1: versão portátil

1. Extrair `KnowledgeHub-Portatil-<versão>.zip` para uma pasta pessoal não sincronizada, por exemplo
   `C:\Users\<utilizador>\Programas\KnowledgeHub`.
2. Abrir `KnowledgeHub.exe`.

Sem mais nada, os dados ficam em `%LOCALAPPDATA%\KnowledgeHub`, tal como na versão instalada. Para que os dados
fiquem junto ao programa (modo portátil propriamente dito, por exemplo numa pen cifrada), crie uma pasta vazia
chamada `dados` ao lado de `KnowledgeHub.exe` antes da primeira execução. O autoteste indica
`"modo_portatil": true` quando a pasta `dados` está a ser usada.

**Atualizar**: fechar a aplicação, substituir todos os ficheiros do programa pelos da nova versão e manter a
pasta `dados`. **Remover**: apagar a pasta do programa; se existir a pasta `dados`, copiá-la primeiro se quiser
manter os dados.

## Opção 2: instalador por utilizador

`KnowledgeHub-Instalador-<versão>.exe` instala em `%LOCALAPPDATA%\Programs\KnowledgeHub`, cria atalho no menu
Iniciar e não pede privilégios de administrador (`PrivilegesRequired=lowest`; o registo de desinstalação fica só em
`HKCU`). Instalação silenciosa: `KnowledgeHub-Instalador-0.4.0.exe /VERYSILENT /CURRENTUSER`.

**Atualizar**: executar o instalador da nova versão por cima da anterior; fecha a aplicação se estiver aberta e
mantém a pasta de instalação. A base de dados e as configurações em `%LOCALAPPDATA%\KnowledgeHub` não são
alteradas pelo instalador (no primeiro arranque, a aplicação atualiza o esquema e guarda as configurações
anteriores com a extensão `.anterior-0.3.yaml`). **Remover**: «Definições do Windows › Aplicações» ou
`unins000.exe` na pasta de instalação. A desinstalação remove o programa e **preserva os dados** em
`%LOCALAPPDATA%\KnowledgeHub`; para os eliminar, apague essa pasta manualmente, depois de guardar o que quiser
manter.

Testes automáticos no Windows do GitHub (job `instalacao-windows`, a cada envio): instalação silenciosa por
utilizador, registo apenas em `HKCU`, autoteste da versão instalada, primeiro arranque, reinstalação por cima
com verificação do hash da base de dados, desinstalação com preservação dos dados, versão portátil numa pasta
com espaços e acentos, e instalação e autoteste com uma conta local criada só no grupo «Utilizadores» (sem
privilégios de administrador; o relatório do autoteste indica `"administrador": false`). Este último passo não
bloqueia a execução se falhar, porque depende da configuração do executor do GitHub.

## Validar num posto de trabalho

Depois de instalar ou extrair, executar numa linha de comandos:

```bat
start "" /wait KnowledgeHub.exe --autoteste --relatorio "%USERPROFILE%\Desktop\autoteste.json"
echo %ERRORLEVEL%
```

O `start /wait` é necessário porque o executável não tem janela de consola. O código 0 e `"aprovado": true` no
relatório confirmam que, nesse posto e com essa conta, a aplicação consegue ler,
indexar, pesquisar, gravar, criar e repor cópias de segurança, sem comunicações de rede. O autoteste usa apenas
dados fictícios numa pasta temporária. `KnowledgeHub.exe --versao` mostra a versão.

## Opção 3: a partir do código-fonte

Requisitos: Python 3.10 ou superior. O instalador do python.org permite «Install for current user», que não
exige administrador.

```bat
scripts\instalar.bat
scripts\executar.bat
```

A instalação descarrega as bibliotecas do PyPI. Em redes sem acesso ao PyPI: `pip download -r requirements.txt
-d pacotes` num computador com acesso e `pip install --no-index --find-links pacotes -e .` no destino.

## Políticas de segurança do posto de trabalho

Mesmo sem administrador, a execução pode ser impedida por políticas da organização:

| Situação | Efeito | Solução |
|---|---|---|
| AppLocker ou WDAC (lista de aplicações autorizadas) | Bloqueia executáveis não autorizados em pastas do utilizador | Pedir à equipa de informática que autorize o executável (por hash, editor ou caminho) ou o instale numa pasta autorizada |
| SmartScreen | Aviso para executáveis não assinados | «Mais informações › Executar assim mesmo», ou assinar com o certificado da organização |
| Antivírus | Executáveis PyInstaller podem originar falsos positivos | Pedir a validação do executável |
| BitLocker | Nenhum efeito no funcionamento | Recomendado (ver «Proteção da base de dados») |

Recomendação: pedir à equipa de informática da ANACOM a assinatura digital do executável com o certificado
interno e a sua inclusão na lista de aplicações autorizadas. É o caminho mais robusto e não exige alterações à
aplicação.

### Procedimento de teste num posto da ANACOM

Estes testes não podem ser feitos no GitHub, porque dependem das políticas do posto. Usar só dados fictícios.

1. **Instalação sem administrador**: executar o instalador com a conta habitual (sem elevação). Confirmar que não
   aparece pedido de credenciais de administrador e que o atalho surge no menu Iniciar.
2. **AppLocker/WDAC**: abrir a aplicação. Se for bloqueada, registar a mensagem e o evento (Visualizador de
   Eventos › Registos de Aplicações e Serviços › Microsoft › Windows › AppLocker, ou CodeIntegrity › Operational
   para o WDAC) e enviar à equipa de informática com o hash SHA-256 do executável
   (`certutil -hashfile KnowledgeHub.exe SHA256`). A aplicação é distribuída como uma pasta (não extrai
   programas para pastas temporárias ao arrancar); as regras por caminho, editor ou hash têm de abranger também as
   DLL e os módulos da subpasta `_internal`.
3. **Autoteste**: executar `start "" /wait KnowledgeHub.exe --autoteste --relatorio autoteste.json` e guardar o
   relatório.
4. **Versão portátil**: repetir 2 e 3 com a versão ZIP extraída numa pasta pessoal e, se aplicável, numa pen
   cifrada com BitLocker To Go (com a pasta `dados`).
5. **BitLocker**: confirmar com a equipa de informática (ou `manage-bde -status C:`, se a conta o permitir) que o
   disco onde fica `%LOCALAPPDATA%` está cifrado.
6. **Pastas sincronizadas**: confirmar que `%LOCALAPPDATA%\KnowledgeHub` não está redirecionada para OneDrive ou
   SharePoint (o autoteste inclui esta verificação, como aviso).
7. **Rede**: com «Bloquear comunicações externas» ativo, o autoteste confirma a ausência de tentativas de ligação
   a partir da aplicação. Para uma confirmação independente, a equipa de informática pode observar o tráfego do
   processo (por exemplo, com o Monitor de Recursos › Rede) durante uma indexação.

## Interface desktop (PySide6) ou Streamlit?

Avaliei o Streamlit como alternativa para uso sem administrador. Conclusão: manter a aplicação desktop.

| Critério | PySide6 (atual) | Streamlit |
|---|---|---|
| Necessita de administrador | Não | Não |
| Bloqueado por AppLocker/WDAC | Sim, se o .exe não estiver autorizado | Também: depende de `python.exe` e de pacotes no perfil do utilizador |
| Rede | Nenhuma porta aberta | Abre um servidor HTTP local (porta 8501); exige cuidado para não ficar acessível a outros computadores |
| Telemetria | Nenhuma | Envia estatísticas de utilização por defeito (`browser.gatherUsageStats`), que teria de ser desativado |
| Escolher pastas e abrir documentos | Diálogo nativo do Windows, abertura direta | O navegador não fornece caminhos absolutos; seria preciso escrever o caminho à mão |
| Indexação em segundo plano | Sim, com progresso e cancelamento | O modelo de reexecução do Streamlit complica tarefas longas |
| Distribuição | Um .exe ou ZIP | Python, dependências e um navegador |

Nota: a recolha de estatísticas e o endereço do servidor do Streamlit configuram-se em `.streamlit/config.toml`
(`[browser] gatherUsageStats = false` e `[server] address = "127.0.0.1"`). Isto não substitui uma auditoria
de todas as comunicações. Decisão atual: manter o PySide6 e não mudar de tecnologia a meio do desenvolvimento,
sem excluir uma versão Streamlit no futuro.

O Streamlit não resolve o problema da autorização: se o posto bloqueia executáveis não autorizados, também
bloqueia o `python.exe` necessário ao Streamlit. Acrescenta ainda uma porta de rede e telemetria, contrárias aos
requisitos de confidencialidade. Se no futuro for necessário acesso pelo navegador (por exemplo, num servidor
interno partilhado pela equipa), o motor de pesquisa já está separado da interface (`knowledge_hub.search`) e
pode ser reutilizado, ligado apenas a 127.0.0.1 e com a telemetria desativada.

## Onde ficam os dados

`%LOCALAPPDATA%\KnowledgeHub\` (ou a pasta `dados` no modo portátil, ou a variável de ambiente
`KNOWLEDGE_HUB_HOME`):

| Ficheiro / pasta | Conteúdo |
|---|---|
| `knowledge_hub.sqlite3` | Índice e metadados (contém excertos dos documentos) |
| `config\author_allowlist.yaml` | Autores autorizados (editável) |
| `config\priority_document_patterns.yaml` | Padrões de documentos GIN/DGII-GIN (editável) |
| `config\taxonomia.yaml` | Temas, subtemas, conceitos e sinónimos (editável) |
| `definicoes.json` | Definições da aplicação |
| `backups\` | Cópias de segurança da base de dados e das configurações (`.sqlite3` e `.config.zip`) |
| `tmp\` | Ficheiros temporários da aplicação (conversões, anexos), eliminados no fim de cada operação |
| `logs\` | Registos técnicos (caminhos e erros; sem conteúdo dos documentos) |

Nenhum destes ficheiros deve ser colocado no GitHub (o `.gitignore` exclui-os). A base de dados, as cópias e os
temporários contêm excertos dos documentos e devem ter a mesma proteção que os originais. Não colocar esta pasta
numa pasta sincronizada (OneDrive, SharePoint, Dropbox, Google Drive): ver o manual de utilização, secção 12.

## Proteção da base de dados (avaliação da cifragem)

O SQLite guarda o texto extraído sem cifragem própria. Avaliei as opções disponíveis:

| Opção | Protege contra | Não protege contra | Custo e impacto |
|---|---|---|---|
| BitLocker (disco do sistema) | Perda ou furto do computador desligado ou em hibernação; leitura do disco noutro computador | Acesso com a sessão Windows desbloqueada; software malicioso na sessão; administradores do posto; cópias feitas para fora do disco (pen não cifrada, pasta sincronizada) | Nenhum na aplicação; normalmente gerido pela organização |
| BitLocker To Go (pen ou disco externo) | Perda ou furto da pen | Acesso enquanto a pen está desbloqueada no computador | Nenhum na aplicação; modo portátil com a pasta `dados` na pen. Pode exigir autorização da organização para unidades amovíveis |
| Permissões do Windows (`%LOCALAPPDATA%`) | Outros utilizadores sem privilégios no mesmo computador (a pasta só é acessível ao utilizador, ao sistema e aos administradores) | Administradores; acesso ao disco fora do Windows (sem BitLocker) | Nenhum; é o comportamento por defeito |
| EFS (cifragem de ficheiros do Windows) | Outros utilizadores, incluindo acesso ao disco fora do Windows | A própria sessão do utilizador; perda do certificado sem agente de recuperação torna os dados ilegíveis | Nenhum na aplicação; depende da política da organização e de um agente de recuperação |
| SQLCipher (cifragem dentro da base de dados) | Cópias da base de dados ou das cópias de segurança feitas para fora do disco cifrado | A sessão em execução (a chave tem de estar em memória para pesquisar) | Alteração estrutural: substituir o módulo `sqlite3` por uma biblioteca SQLCipher compilada para Windows, gestão da chave (pedida em cada arranque ou guardada com DPAPI, o que equivale a proteger pela sessão Windows), migração das bases existentes, cópias de segurança com `sqlcipher_export`, recuperação impossível sem a chave. O FTS5 funciona dentro da base cifrada, com custo de desempenho não medido neste projeto |
| VeraCrypt ou contentores cifrados | Semelhante ao BitLocker To Go | Acesso com o contentor montado | Exige instalação de um controlador com privilégios de administrador |

**Decisão para esta fase**: não implementar SQLCipher. A proteção acrescentada face ao BitLocker limita-se a
cópias da base de dados feitas para fora do disco, e o custo (dependência binária adicional, gestão de chaves,
risco de perda irreversível dos dados se a chave se perder, migração) não se justifica antes da primeira
utilização controlada. A decisão deve ser revista se a organização exigir cifragem ao nível da aplicação.

**Nenhuma destas opções protege os dados enquanto a sessão Windows está desbloqueada**: qualquer programa
executado com a conta do utilizador pode ler a base de dados.

**Configuração recomendada para a primeira utilização controlada**:

1. Computador da ANACOM com BitLocker ativo no disco do sistema (confirmar com a equipa de informática).
2. Versão instalada, com os dados em `%LOCALAPPDATA%\KnowledgeHub` (não sincronizada, só acessível ao
   utilizador).
3. «Bloquear comunicações externas» ativo (por defeito) e histórico de pesquisas desativado (por defeito).
4. Bloquear a sessão ao deixar o computador (Windows+L).
5. Exportações gravadas fora de pastas sincronizadas e eliminadas quando deixarem de ser necessárias.
6. Se for necessário transportar o índice: modo portátil numa pen cifrada com BitLocker To Go, nunca numa pen
   sem cifragem.
7. Primeiros testes com documentos fictícios ou não confidenciais; documentos reais só após validação técnica e
   autorização organizacional.

## Componentes opcionais, todos locais

| Componente | Para quê | Como |
|---|---|---|
| Tesseract OCR | PDF digitalizados | Instalar o Tesseract para Windows (existe instalação por utilizador) com os idiomas `por` e `eng`; indicar a pasta `tessdata` nas Definições, se não for detetada |
| LibreOffice | Leitura completa de `.doc` e `.ppt` | Instalar o LibreOffice; é detetado automaticamente |
| Microsoft Office | Alternativa ao LibreOffice para `.doc`, `.ppt` | Usado automaticamente através de `pywin32` (incluído no executável) |
| libpff (`pypff`) | Arquivos `.pst`/`.ost` | Opcional e não testado; ver LIMITACOES.md |

Com o bloqueio de comunicações ativo, o LibreOffice é executado sem acesso à rede.
