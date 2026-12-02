# Instalação e execução

## Opção 1: instalador Windows (recomendada)

1. Obter `KnowledgeHub-Instalador-<versão>.exe` (artefacto «KnowledgeHub-Windows» do GitHub Actions, ou
   gerado com `scripts\construir_executavel.bat`).
2. Executar o instalador. A instalação é feita na conta do utilizador
   (`%LOCALAPPDATA%\Programs\KnowledgeHub`) e não exige privilégios de administrador.
3. Abrir «Knowledge Hub» no menu Iniciar.

Alternativa sem instalação: copiar a pasta `dist\KnowledgeHub` e abrir `KnowledgeHub.exe`.

Nota: o executável não está assinado digitalmente. O Windows SmartScreen pode pedir confirmação. Para
distribuição interna, recomenda-se a assinatura com o certificado da organização.

## Opção 2: a partir do código-fonte

Requisitos: Python 3.10 ou superior (python.org), com a opção «Add python.exe to PATH».

```bat
git clone <repositório>
cd CLAUDE---Hub-conhecimento
scripts\instalar.bat
scripts\executar.bat
```

A instalação descarrega as bibliotecas Python a partir do PyPI. Depois de instalada, a aplicação funciona sem
Internet. Em redes sem acesso ao PyPI, as dependências podem ser instaladas a partir de uma pasta local de
pacotes (`pip download -r requirements.txt -d pacotes` num computador com acesso e
`pip install --no-index --find-links pacotes -e .` no destino).

## Onde ficam os dados

`%LOCALAPPDATA%\KnowledgeHub\` (pode ser alterado com a variável de ambiente `KNOWLEDGE_HUB_HOME`):

| Ficheiro / pasta | Conteúdo |
|---|---|
| `knowledge_hub.sqlite3` | Índice e metadados (contém excertos dos documentos) |
| `definicoes.json`, `autores.json`, `taxonomia_personalizada.json` | Configuração |
| `backups\` | Cópias de segurança automáticas da base de dados |
| `logs\` | Registos técnicos (caminhos e erros; sem conteúdo dos documentos) |

A base de dados contém excertos dos documentos indexados e deve ter a mesma proteção que os originais
(por exemplo, disco cifrado com BitLocker e perfil de utilizador protegido).

## Componentes opcionais, todos locais

| Componente | Para quê | Como |
|---|---|---|
| Tesseract OCR | PDF digitalizados (sem texto) | Instalar o Tesseract para Windows com os idiomas `por` e `eng`; indicar a pasta `tessdata` em Definições, se não for detetada |
| LibreOffice | Leitura completa de `.doc` e `.ppt` (comentários e alterações) | Instalar o LibreOffice; é detetado automaticamente |
| Microsoft Office | Alternativa ao LibreOffice para `.doc`, `.ppt` | Já instalado nos postos de trabalho; requer `pywin32` (incluído no executável) |
| libpff (`pypff`) | Arquivos `.pst`/`.ost` | Opcional e não testado; ver LIMITACOES.md |

Recomenda-se desativar a verificação automática de atualizações do LibreOffice em ambientes sem Internet.
