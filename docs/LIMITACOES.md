# Limitações conhecidas

## Matriz de suporte de formatos

Estado verificado com ficheiros fictícios de demonstração e testes automáticos (ver RELATORIO_FASES.md).

| Formato | Texto | Comentários e autor | Respostas | Alterações (autor) | Localização | Testado |
|---|---|---|---|---|---|---|
| DOCX | Sim | Sim (com data e texto comentado) | Sim | Sim (inserções, eliminações, movimentos) | Secção, página aproximada, tabela | Sim |
| DOC | Sim | Sim, com LibreOffice ou Office | Sim, com conversor | Sim, com conversor | Como DOCX | Sim, com LibreOffice; leitura binária sem conversor também testada |
| PDF | Sim | Anotações (autor, data, texto realçado) | Sim (IRT) | n.a. | Página, secção (marcadores) | Sim |
| PDF digitalizado | Com Tesseract local | | | | Página | Sem OCR: testado (assinala parcial). Com OCR: não testado neste ambiente |
| XLSX | Sim, com fórmulas registadas | Notas e comentários em conversa | Sim | Não | Folha, célula, coluna | Sim |
| XLS | Sim | Notas com autor | Não | Não | Folha, célula | Sim (ficheiro gerado pelo LibreOffice) |
| PPTX | Sim, notas do orador | Clássicos e modernos | Sim | Não | Diapositivo | Sim |
| PPT | Com LibreOffice ou Office | Com conversor | | | Diapositivo | Sim, com LibreOffice |
| EML | Sim | n.a. | Texto citado separado; conversa por Message-ID/References | n.a. | Mensagem | Sim |
| MSG | Sim | n.a. | Texto citado separado | n.a. | Mensagem | Sim (ficheiro gerado pelo escritor OLE de teste) |
| PST/OST | Opcional | | | | Pasta do Outlook | **Não testado** |
| ODT/ODS/ODP | Sim | Sim | Não | Sim | Secção / diapositivo | Sim (ODT) |
| TXT, MD, CSV, HTML, RTF | Sim | RTF: não | | | Linha | Sim |

## Limitações

1. **Páginas em Word**: o DOCX não guarda paginação. A página indicada vem das quebras registadas pelo Word na
   última gravação e é apresentada como aproximada. Documentos gerados por outros programas podem não ter esta
   informação; nesse caso a página não é indicada (nunca é estimada).
2. **Datas dos comentários Word**: sem `commentsExtensible` (Word anterior a 365), a data é a registada pelo
   Word, cujo fuso horário não é garantido. A origem da data é indicada no registo do comentário.
3. **PST/OST**: depende do componente opcional libpff (`pypff`), sem pacote Windows oficial e não testado.
   Os ficheiros OST podem estar cifrados ou ligados ao perfil do Outlook. Alternativa testada: exportar as
   mensagens relevantes para `.msg` (arrastar do Outlook para uma pasta) ou `.eml`.
4. **Conversão via Microsoft Office (COM)**: implementada mas não testada neste ambiente de desenvolvimento
   (Linux). Recomenda-se validar num posto ANACOM. O LibreOffice foi testado.
5. **OCR**: requer o Tesseract instalado localmente; não foi possível testar com Tesseract neste ambiente.
   A qualidade depende da digitalização.
6. **Ficheiros protegidos por palavra-passe ou com IRM/rotulagem de sensibilidade cifrada**: não são lidos e
   ficam registados como erro.
7. **RTF**: comentários RTF não são extraídos individualmente (o documento fica marcado como parcial).
8. **Excel e PowerPoint**: o controlo de alterações (histórico partilhado) não é extraído.
9. **Caixas de texto e formas em Word**: o texto em caixas de texto desenhadas não é extraído nesta versão.
10. **Assinaturas de e-mail**: a remoção é heurística (delimitador `--`, fórmulas de despedida, avisos de
    confidencialidade conhecidos). Assinaturas atípicas podem ficar no texto.
11. **Classificação GIN/DGII-GIN**: baseada em regras e evidências, sem compreensão semântica. Deve ser afinada
    com documentos reais (aprovação de variantes na página Temas e termos e decisões manuais). As únicas
    designações reconhecidas são GIN e DGII-GIN; uma identificação de grupo nunca é atribuída a uma pessoa.
12. **Iniciais**: só são reconhecidas as configuradas. Para Mário Florentino, Laura Henriques e Margarida
    Mendonça não foram configuradas iniciais, por não constarem da especificação.
13. **Novos termos da taxonomia** aplicam-se após «Reindexar tudo».
14. **Executável**: não assinado digitalmente; pode ser bloqueado por AppLocker/WDAC mesmo sem exigir
    administrador (ver INSTALACAO.md). Construído e verificado (arranque e criação da base de dados) no
    GitHub Actions em Windows; a experiência de utilização não foi testada manualmente num posto Windows.
15. **Escala**: testado com a biblioteca de demonstração. Para dezenas de milhares de documentos o SQLite FTS5
    é adequado, mas a primeira indexação pode demorar horas, sobretudo com OCR e conversões.
16. **Fórmulas do Excel**: é indexado o valor calculado guardado no ficheiro; um livro gravado por um programa
    que não guarda valores calculados mostra a fórmula mas não o resultado.
17. **Conversas de correio em .msg**: a ligação entre mensagens usa os cabeçalhos de transporte, quando existem,
    ou o tópico da conversa; mensagens .msg de rascunho ou exportadas sem cabeçalhos podem não ficar ligadas.
18. **Análise de documentos novos**: os termos característicos são obtidos por regras (temas e frequência), sem
    compreensão semântica. As «possíveis divergências» baseiam-se em expressões de concordância ou discordância
    e produzem falsos alarmes; servem apenas para orientar a leitura.
19. **Expansão de pesquisa**: depende da qualidade da taxonomia (conceitos e `temas_relacionados`). Conceitos
    ausentes da taxonomia não são expandidos; sugestões de termos novos continuam a exigir aprovação.
20. **Métricas de qualidade**: medidas em bibliotecas sintéticas pequenas, escritas pelo autor do motor; não
    estimam o desempenho com documentos reais (ver AVALIACAO_PESQUISA.md).
21. **Relações entre documentos**: calculadas a pedido; em bibliotecas muito grandes podem demorar alguns
    segundos por documento.
22. **Sinais estruturais**: um documento real com estrutura de perguntas e respostas pode não ser um contributo
    (por exemplo, um questionário recebido). Fica como «possível correspondência» para validação.
