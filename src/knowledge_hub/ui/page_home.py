"""Dashboard principal: estado da biblioteca, indicadores, gráficos e acesso rápido à pesquisa."""
from __future__ import annotations

from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout

from ..services.sync_folders import warning_for_data
from .charts import BarChart
from .common import AppContext, Card, Page, fmt_date
from .icons import icon

PRIORITY_VISIBLE_SQL = ("SELECT COUNT(*) FROM documents d WHERE d.is_institutional=1 AND EXISTS (SELECT 1 FROM "
                        "segments s WHERE s.document_id=d.id AND s.visibility IN ('autorizado','institucional'))")
COMMENT_KINDS_SQL = "('comentario','resposta','anotacao_pdf','nota_celula')"
CONTRIB_KINDS_SQL = "('comentario','resposta','anotacao_pdf','nota_celula','insercao','eliminacao','email_corpo')"


def _panel(title: str, widget) -> QFrame:
    f = QFrame()
    f.setObjectName("Card")
    lay = QVBoxLayout(f)
    lay.setContentsMargins(14, 10, 14, 10)
    t = QLabel(title)
    t.setObjectName("SectionTitle")
    lay.addWidget(t)
    lay.addWidget(widget, 1)
    return f


class HomePage(Page):
    def __init__(self, ctx: AppContext):
        super().__init__(ctx, "Painel",
                         "Inteligência documental e recuperação de conhecimento institucional. "
                         "Todo o processamento é feito neste computador, sem ligação à Internet.")
        row = QHBoxLayout()
        self.box = QLineEdit()
        self.box.setObjectName("SearchBox")
        self.box.setPlaceholderText("O que procura? Ex.: cabos submarinos, sandboxes de IA, faixa dos 26 GHz")
        self.box.returnPressed.connect(self.search)
        go = QPushButton(icon("search", "white"), "  Pesquisar")
        go.setObjectName("Primary")
        go.clicked.connect(self.search)
        add = QPushButton(icon("plus", "white"), "  Adicionar pasta")
        add.setObjectName("Primary")
        add.clicked.connect(lambda: ctx.navigate.emit("biblioteca:add"))
        row.addWidget(self.box, 1)
        row.addWidget(go)
        row.addSpacing(12)
        row.addWidget(add)
        self.root.addLayout(row)

        self.state = QLabel("")
        self.state.setWordWrap(True)
        self.root.addWidget(self.state)

        grid = QGridLayout()
        grid.setSpacing(10)
        self.c_found = Card("0", "Documentos identificados", "Ficheiros de formatos suportados encontrados nas pastas.")
        self.c_done = Card("0", "Documentos processados", "Ficheiros lidos e indexados com sucesso.")
        self.c_contrib = Card("0", "Contributos identificados",
                              "Comentários, respostas, alterações, anotações e mensagens de autores autorizados.")
        self.c_comments = Card("0", "Comentários extraídos", "Todos os comentários, respostas, anotações e notas, "
                                                             "de qualquer autor.")
        self.c_themes = Card("0", "Temas indexados", "Temas da taxonomia com conteúdo indexado.")
        self.c_inst = Card("0", "Contributos institucionais GIN",
                           "Contributos institucionais com correspondência forte ou provável.")
        self.c_last = Card("—", "Última atualização")
        cards = [self.c_found, self.c_done, self.c_contrib, self.c_comments, self.c_themes, self.c_inst, self.c_last]
        for i, cd in enumerate(cards):
            grid.addWidget(cd, 0, i)
        self.c_inst.mousePressEvent = lambda _e: ctx.navigate.emit("institucionais")
        self.root.addLayout(grid)

        charts = QHBoxLayout()
        self.ch_themes = BarChart(horizontal=True, empty_text="Ainda sem contributos indexados")
        self.ch_themes.clicked.connect(lambda tid: ctx.search_requested.emit({"text": "", "theme": tid}))
        self.ch_years = BarChart(horizontal=False, empty_text="Ainda sem contributos datados")
        self.ch_years.clicked.connect(self._year)
        charts.addWidget(_panel("Temas com maior número de contributos", self.ch_themes), 3)
        charts.addWidget(_panel("Evolução dos contributos por ano", self.ch_years), 2)
        self.ch_prov = BarChart(horizontal=True, empty_text="Ainda sem documentos indexados")
        self.ch_prov.clicked.connect(lambda p: ctx.search_requested.emit({"text": "", "provenance": p}))
        charts.addWidget(_panel("Documentos por proveniência", self.ch_prov), 3)
        self.root.addLayout(charts, 1)
        self.unthemed = QLabel("")
        self.unthemed.setObjectName("Muted")
        self.unthemed.setWordWrap(True)
        self.root.addWidget(self.unthemed)
        hint = QLabel("Clique numa barra para ver os contributos correspondentes.")
        hint.setObjectName("Muted")
        self.root.addWidget(hint)

    def search(self):
        self.ctx.search_requested.emit({"text": self.box.text()})

    def _year(self, year):
        self.ctx.navigate.emit("pesquisa")
        page = self.window().pages["pesquisa"] if hasattr(self.window(), "pages") else None
        if page is not None:
            page.clear_filters()
            page.f_from.setText(f"{year}-01-01")
            page.f_to.setText(f"{year}-12-31")
            page.run()

    def refresh(self):
        c = self.ctx.conn
        one = lambda q: c.execute(q).fetchone()[0]  # noqa: E731
        found = one("SELECT COUNT(*) FROM files")
        done = one("SELECT COUNT(*) FROM files WHERE status='indexado'")
        pend = one("SELECT COUNT(*) FROM files WHERE status='pendente'")
        errs = one("SELECT COUNT(*) FROM files WHERE status='erro'")
        contrib = one(f"SELECT COUNT(*) FROM segments WHERE visibility='autorizado' AND kind IN {CONTRIB_KINDS_SQL}")
        comments = one(f"SELECT COUNT(*) FROM segments WHERE kind IN {COMMENT_KINDS_SQL}")
        themes = one("SELECT COUNT(DISTINCT theme_id) FROM segment_themes")
        inst = one(PRIORITY_VISIBLE_SQL)
        last = c.execute("SELECT finished_at, status FROM runs WHERE finished_at IS NOT NULL ORDER BY id DESC LIMIT 1").fetchone()
        fmt = lambda n: f"{n:,}".replace(",", " ")  # noqa: E731
        for card, v in ((self.c_found, found), (self.c_done, done), (self.c_contrib, contrib),
                        (self.c_comments, comments), (self.c_themes, themes), (self.c_inst, inst)):
            card.value.setText(fmt(v))
        self.c_last.value.setText(fmt_date(last[0])[:16] if last else "—")
        self.c_last.value.setStyleSheet("font-size: 13pt;")
        folders = self.ctx.library.folders()
        unavailable = [f for f in folders if f.last_status == "indisponível"]
        if not folders:
            text, color = "Biblioteca vazia. Comece por adicionar uma ou mais pastas.", "#56616F"
        elif pend or (last and last[1] in ("interrompida", "cancelada")):
            text, color = (f"Indexação incompleta: {pend} ficheiro(s) por processar. Use «Retomar indexação» na "
                           "Biblioteca."), "#8A4B00"
        elif unavailable:
            text, color = f"{len(unavailable)} pasta(s) indisponível(eis). Os documentos já indexados foram mantidos.", "#8A4B00"
        elif errs:
            text, color = (f"Biblioteca atualizada, com {errs} ficheiro(s) que não foi possível ler "
                           "(ver Processamento e erros)."), "#8A4B00"
        else:
            text, color = f"Biblioteca atualizada: {len(folders)} pasta(s), {fmt(done)} documento(s) indexado(s).", "#2E6B30"
        sync = warning_for_data(self.ctx.config.home)
        self.state.setText(f"<b>Estado geral:</b> <span style='color:{color}'>{text}</span>"
                           + (f"<br><span style='color:#8A4B00'>{sync}</span>" if sync else ""))

        rows = c.execute(
            f"SELECT st.theme_id, COUNT(*) n FROM segment_themes st JOIN segments s ON s.id=st.segment_id "
            f"WHERE s.visibility!='oculto' AND s.kind IN {CONTRIB_KINDS_SQL} GROUP BY st.theme_id "
            f"ORDER BY n DESC LIMIT 10").fetchall()
        if not rows:  # sem comentários: usar todo o conteúdo visível
            rows = c.execute("SELECT st.theme_id, COUNT(*) n FROM segment_themes st JOIN segments s ON "
                             "s.id=st.segment_id WHERE s.visibility!='oculto' GROUP BY st.theme_id "
                             "ORDER BY n DESC LIMIT 10").fetchall()
        self.ch_themes.set_data([(self.ctx.taxonomy.label(r[0]), r[1], r[0]) for r in rows])
        years = c.execute(
            f"SELECT substr(COALESCE(NULLIF(s.date,''), NULLIF(d.created_at,''), d.modified_at),1,4) y, COUNT(*) "
            f"FROM segments s JOIN documents d ON d.id=s.document_id WHERE s.visibility!='oculto' "
            f"AND s.kind IN {CONTRIB_KINDS_SQL} AND y GLOB '[12][0-9][0-9][0-9]' GROUP BY y ORDER BY y").fetchall()
        self.ch_years.set_data([(r[0], r[1], r[0]) for r in years[-12:]])
        prov = c.execute("SELECT provenance, COUNT(*) FROM documents WHERE COALESCE(provenance,'')!='' "
                         "GROUP BY provenance ORDER BY COUNT(*) DESC").fetchall()
        short = {"Documento produzido pela equipa": "Produzido pela equipa",
                 "Contributo institucional (GIN)": "Institucional GIN",
                 "Contributo institucional (DGII-GIN)": "Institucional DGII-GIN",
                 "Apenas menciona a equipa": "Só menciona a equipa"}
        self.ch_prov.set_data([(short.get(r[0], r[0]), r[1], r[0]) for r in prov])
        unthemed = one(f"SELECT COUNT(*) FROM segments s WHERE s.visibility!='oculto' AND s.kind IN {CONTRIB_KINDS_SQL} "
                       "AND NOT EXISTS (SELECT 1 FROM segment_themes st WHERE st.segment_id=s.id)")
        self.unthemed.setText(
            f"{fmt(unthemed)} contributo(s) visível(eis) sem tema configurado na taxonomia. Continuam pesquisáveis "
            "por texto livre; a taxonomia serve para expandir a pesquisa e nunca a restringe." if unthemed else "")
