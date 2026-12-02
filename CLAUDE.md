# Regras do projeto Knowledge Hub

Estas regras aplicam-se a todo o trabalho neste repositório e prevalecem sobre sugestões de conveniência.

## Confidencialidade (inegociável)

1. Não usar nenhuma API externa de inteligência artificial (Anthropic, OpenAI, Gemini, Copilot ou outra),
   embeddings externos, OCR cloud, indexação cloud ou armazenamento externo.
2. Toda a extração, indexação, pesquisa e armazenamento ocorre localmente. A aplicação funciona offline depois
   de instalada. Sem telemetria, carregamentos automáticos ou sincronização documental.
3. Não implementar IA local sem decisão expressa do utilizador.
4. Desenvolver e testar apenas com dados fictícios, gerados por `knowledge_hub.demo`. Nunca pedir documentos
   reais da ANACOM.

## Regras de arquitetura

1. O GitHub é usado exclusivamente para controlo de versões e armazenamento do código-fonte, não para
   processamento documental. O GitHub Actions só compila e testa com dados fictícios.
2. A aplicação executa integralmente no computador Windows, sem depender de GitHub Codespaces, servidores
   externos ou serviços cloud.
3. Documentos, comentários, bases de dados, índices, registos e cópias de segurança reais nunca são adicionados
   ao repositório. O teste `tests/test_repository_hygiene.py` falha se isso acontecer.
4. O `.gitignore` exclui documentos, bases de dados, configurações locais, ficheiros temporários e cópias de
   segurança. Exceções só para ficheiros de configuração por defeito em `src/knowledge_hub/resources/`.
5. A configuração `block_network` (Definições › Confidencialidade) bloqueia comunicações externas durante a
   execução; está ativa por defeito.
6. A aplicação deve poder ser instalada e usada sem privilégios de administrador (instalação por utilizador
   ou versão portátil).

## Práticas

- Código modular; nenhum ficheiro Python gigante.
- Não declarar uma funcionalidade concluída sem implementação e teste reais. Não inventar resultados de testes.
- Nunca inventar autores, datas, páginas, caminhos ou citações.
- Textos da interface e documentação em português de Portugal.
- Executar `python -m pytest` antes de cada commit.
- Não fazer push, merge ou publicação sem autorização explícita do utilizador. Manter uma versão de referência
  (etiqueta `vX.Y.Z` e ramo `referencia/vX.Y.Z`) antes de alterações de fundo.
- Medir a qualidade da pesquisa com `scripts/avaliar_pesquisa.py` (afinação e validação) antes e depois de
  alterar o motor; nunca apresentar métricas não medidas.
