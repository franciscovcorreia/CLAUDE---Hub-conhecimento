# Knowledge Hub

Inteligência documental e recuperação de conhecimento institucional, com execução 100 % local.

Aplicação de ambiente de trabalho para Windows que percorre várias pastas, lê documentos Word, PDF, Excel,
PowerPoint, mensagens de correio e outros formatos, extrai texto, comentários e alterações com o respetivo autor
e localização, identifica contributos de autores autorizados e contributos institucionais GIN e DGII-GIN, e permite pesquisar esse conhecimento com citação original e referência rastreável.

## Confidencialidade

- Nenhuma API de inteligência artificial, de OCR, de indexação ou de armazenamento externo é usada.
- Toda a leitura, indexação, pesquisa e armazenamento ocorre neste computador.
- A aplicação bloqueia ligações de rede feitas pelo próprio processo e não inclui telemetria.
- Um teste automático garante que o código não importa módulos de rede.

## Sem privilégios de administrador

- **Versão portátil**: extrair `KnowledgeHub-Portatil-<versão>.zip` e abrir `KnowledgeHub.exe`.
- **Instalador por utilizador**: `KnowledgeHub-Instalador-<versão>.exe` instala em `%LOCALAPPDATA%`.

Ambos são gerados pelo GitHub Actions (artefacto «KnowledgeHub-Windows»). Ver [docs/INSTALACAO.md](docs/INSTALACAO.md),
incluindo a avaliação do Streamlit e as políticas AppLocker/WDAC.

## Regras do projeto

Ver [CLAUDE.md](CLAUDE.md): o GitHub serve apenas para o código; documentos, bases de dados, registos e cópias
de segurança nunca entram no repositório; execução integral no Windows; bloqueio de comunicações externas.

## Início rápido (a partir do código-fonte)

Requisitos: Windows 10 ou 11 e Python 3.10 ou superior.

```bat
scripts\instalar.bat
scripts\executar.bat
```

Na aplicação: Biblioteca › «Biblioteca de demonstração…» (dados fictícios) ou «Adicionar pasta».
Primeira utilização: [docs/PRIMEIRA_UTILIZACAO.md](docs/PRIMEIRA_UTILIZACAO.md). Autoteste sem interface:
`KnowledgeHub.exe --autoteste --relatorio autoteste.json`.

## Executável e instalador

O fluxo GitHub Actions `.github/workflows/ci.yml` corre os testes em Windows e Linux, constrói
`KnowledgeHub.exe` com o PyInstaller e o instalador `KnowledgeHub-Instalador-<versão>.exe` com o Inno Setup.
Os ficheiros ficam disponíveis como artefacto «KnowledgeHub-Windows» de cada execução. Localmente:
`scripts\construir_executavel.bat`.

## Documentação

| Documento | Conteúdo |
|---|---|
| [docs/PRIMEIRA_UTILIZACAO.md](docs/PRIMEIRA_UTILIZACAO.md) | Primeira utilização passo a passo e checklist de validação local |
| [docs/INSTALACAO.md](docs/INSTALACAO.md) | Instalação, atualização, remoção, políticas do posto, proteção da base de dados |
| [docs/MANUAL.md](docs/MANUAL.md) | Manual de utilização |
| [docs/ARQUITETURA.md](docs/ARQUITETURA.md) | Documentação técnica e decisões de arquitetura |
| [docs/LIMITACOES.md](docs/LIMITACOES.md) | Limitações conhecidas e matriz de suporte de formatos |
| [docs/AVALIACAO_PESQUISA.md](docs/AVALIACAO_PESQUISA.md) | Avaliação da pesquisa e validação final da 0.4.0 |
| [docs/RELATORIO_FASES.md](docs/RELATORIO_FASES.md) | Progresso, resultados dos testes e trabalho futuro |
| [docs/AUDITORIA_0.4.0.md](docs/AUDITORIA_0.4.0.md) | Relatório final da versão 0.4.0 e estado de aprovação |
| [docs/AUDITORIA_0.3.0.md](docs/AUDITORIA_0.3.0.md) | Auditoria da versão 0.3.0 |

## Testes

```bat
scripts\testar.bat
```

ou `python -m pytest`. Os testes usam apenas dados fictícios gerados automaticamente
(`python -m knowledge_hub.demo.generate <pasta>`).
