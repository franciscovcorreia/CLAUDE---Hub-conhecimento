# Instalação e execução

Nenhuma das opções exige privilégios de administrador. A aplicação funciona offline depois de instalada.

## Opção 1: versão portátil (recomendada quando não se pode instalar software)

1. Obter `KnowledgeHub-Portatil-<versão>.zip` (artefacto «KnowledgeHub-Windows» do GitHub Actions).
2. Extrair para uma pasta pessoal, por exemplo `C:\Users\<utilizador>\Programas\KnowledgeHub`.
3. Abrir `KnowledgeHub.exe`.

Os dados ficam em `%LOCALAPPDATA%\KnowledgeHub`. Para que fiquem junto ao programa (por exemplo, numa pen
cifrada), crie uma pasta vazia chamada `dados` ao lado de `KnowledgeHub.exe`.

## Opção 2: instalador por utilizador

`KnowledgeHub-Instalador-<versão>.exe` instala em `%LOCALAPPDATA%\Programs\KnowledgeHub`, cria atalho no menu
Iniciar e não pede privilégios de administrador (`PrivilegesRequired=lowest`).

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
| AppLocker ou WDAC (lista de aplicações autorizadas) | Bloqueia executáveis não autorizados em pastas do utilizador, incluindo `python.exe` | Pedir à equipa de informática que autorize o executável ou o instale numa pasta autorizada |
| SmartScreen | Aviso para executáveis não assinados | «Mais informações › Executar assim mesmo», ou assinar com o certificado da organização |
| Antivírus | Executáveis PyInstaller podem originar falsos positivos | Pedir a validação do executável |

Recomendação: pedir à equipa de informática da ANACOM a assinatura digital do executável com o certificado
interno e a sua inclusão na lista de aplicações autorizadas. É o caminho mais robusto e não exige alterações à
aplicação.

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
| `config\priority_document_patterns.yaml` | Padrões de documentos GIM/GIN/DGII-GIN/CIG (editável) |
| `config\taxonomia.yaml` | Temas, conceitos e sinónimos (editável) |
| `definicoes.json` | Definições da aplicação |
| `backups\` | Cópias de segurança automáticas da base de dados |
| `logs\` | Registos técnicos (caminhos e erros; sem conteúdo dos documentos) |

Nenhum destes ficheiros deve ser colocado no GitHub (o `.gitignore` exclui-os). A base de dados contém excertos
dos documentos e deve ter a mesma proteção que os originais (disco cifrado com BitLocker).

## Componentes opcionais, todos locais

| Componente | Para quê | Como |
|---|---|---|
| Tesseract OCR | PDF digitalizados | Instalar o Tesseract para Windows (existe instalação por utilizador) com os idiomas `por` e `eng`; indicar a pasta `tessdata` nas Definições, se não for detetada |
| LibreOffice | Leitura completa de `.doc` e `.ppt` | Instalar o LibreOffice; é detetado automaticamente |
| Microsoft Office | Alternativa ao LibreOffice para `.doc`, `.ppt` | Usado automaticamente através de `pywin32` (incluído no executável) |
| libpff (`pypff`) | Arquivos `.pst`/`.ost` | Opcional e não testado; ver LIMITACOES.md |

Com o bloqueio de comunicações ativo, o LibreOffice é executado sem acesso à rede.
