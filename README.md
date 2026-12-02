# Knowledge Hub

Inteligência documental e recuperação de conhecimento institucional, com execução 100 % local.

Aplicação de ambiente de trabalho para Windows que percorre várias pastas, lê documentos Word, PDF, Excel,
PowerPoint, mensagens de correio e outros formatos, extrai texto, comentários e alterações com o respetivo autor
e localização, identifica contributos de autores autorizados e documentos institucionais GIM, GIN, DGII-GIN e
CIG, e permite pesquisar esse conhecimento com citação original e referência rastreável.

## Confidencialidade

- Nenhuma API de inteligência artificial, de OCR, de indexação ou de armazenamento externo é usada.
- Toda a leitura, indexação, pesquisa e armazenamento ocorre neste computador.
- A aplicação bloqueia ligações de rede feitas pelo próprio processo e não inclui telemetria.
- Um teste automático garante que o código não importa módulos de rede.

## Início rápido (a partir do código-fonte)

Requisitos: Windows 10 ou 11 e Python 3.10 ou superior.

```bat
scripts\instalar.bat
scripts\executar.bat
```

Na aplicação: Início, «Criar biblioteca de demonstração (dados fictícios)», ou Biblioteca, «Adicionar pasta».

## Executável e instalador

O fluxo GitHub Actions `.github/workflows/ci.yml` corre os testes em Windows e Linux, constrói
`KnowledgeHub.exe` com o PyInstaller e o instalador `KnowledgeHub-Instalador-<versão>.exe` com o Inno Setup.
Os ficheiros ficam disponíveis como artefacto «KnowledgeHub-Windows» de cada execução. Localmente:
`scripts\construir_executavel.bat`.

## Documentação

| Documento | Conteúdo |
|---|---|
| [docs/INSTALACAO.md](docs/INSTALACAO.md) | Instalação, execução, componentes opcionais (OCR, LibreOffice) |
| [docs/MANUAL.md](docs/MANUAL.md) | Manual de utilização |
| [docs/ARQUITETURA.md](docs/ARQUITETURA.md) | Documentação técnica e decisões de arquitetura |
| [docs/LIMITACOES.md](docs/LIMITACOES.md) | Limitações conhecidas e matriz de suporte de formatos |
| [docs/RELATORIO_FASES.md](docs/RELATORIO_FASES.md) | Progresso, resultados dos testes e trabalho futuro |

## Testes

```bat
scripts\testar.bat
```

ou `python -m pytest`. Os testes usam apenas dados fictícios gerados automaticamente
(`python -m knowledge_hub.demo.generate <pasta>`).
