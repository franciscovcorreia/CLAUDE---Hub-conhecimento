"""Páginas de gestão: documentos, contributos institucionais, processamento, temas, autores e definições."""
from __future__ import annotations

import csv
import json
import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QFileDialog, QFormLayout, QHBoxLayout, QInputDialog, QLabel,
                               QLineEdit, QPushButton, QSpinBox, QSplitter, QTableWidgetItem, QTextBrowser,
                               QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from ..config import Settings
from ..core.authors import AuthorRegistry
from ..core.classify import CONFIDENCE_LABELS, DOC_KIND_LABELS, Classifier
from ..core.models import FAMILY_LABELS
from ..extractors import ocr
from ..extractors.legacy import find_soffice
from ..indexing.service import reapply_authors, set_classification_override
from ..storage import db
from ..services.sync_folders import warning_for_data, warning_for_export
from .common import AppContext, Page, ask, esc, fill_table, info, make_table, row_layout, selected_data, warn
from .icons import icon
from .osutils import open_path, reveal_in_folder


def _sync_note(path: str) -> str:
    w = warning_for_export(path)
    return f"\n\nAtenção: {w}" if w else ""

STATUS_PT = {"pendente": "Pendente", "indexado": "Indexado", "erro": "Erro", "ignorado": "Ignorado",
             "em_falta": "Em falta"}


# ---------------------------------------------------------------------------
class DocumentsPage(Page):
    def __init__(self, ctx: AppContext):
        super().__init__(ctx, "Documentos", "Todos os ficheiros encontrados nas pastas da biblioteca, com o estado "
                                            "de processamento. Faça duplo clique para abrir o documento original.")
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Filtrar por nome ou caminho…")
        self.filter.textChanged.connect(self.refresh)
        self.status = QComboBox()
        self.status.addItem("Todos os estados", None)
        for k, v in STATUS_PT.items():
            self.status.addItem(v, k)
        self.status.currentIndexChanged.connect(self.refresh)
        b_open = QPushButton(icon("open"), " Abrir")
        b_open.clicked.connect(self.open_selected)
        b_dir = QPushButton(icon("folder"), " Abrir pasta")
        b_dir.clicked.connect(self.reveal_selected)
        self.count = QLabel("")
        self.count.setObjectName("Muted")
        lay = row_layout(self.filter, self.status, b_open, b_dir, self.count)
        self.filter.setMinimumWidth(320)
        self.root.addLayout(lay)
        self.table = make_table(["Nome", "Tipo", "Estado", "Autor (metadados)", "Classificação", "Segmentos",
                                 "Notas / erro", "Caminho completo"])
        self.table.itemDoubleClicked.connect(lambda *_: self.open_selected())
        self.root.addWidget(self.table, 1)

    def refresh(self):
        q = ("SELECT f.path, f.name, f.ext, f.status, f.error, d.meta_author, d.labels, d.doc_kind, d.family, "
             "d.extraction_status, d.extraction_notes, (SELECT COUNT(*) FROM segments s WHERE s.document_id=d.id) n "
             "FROM files f LEFT JOIN documents d ON d.id=f.document_id WHERE 1=1")
        params = []
        if self.filter.text().strip():
            q += " AND f.path LIKE ?"
            params.append(f"%{self.filter.text().strip()}%")
        if self.status.currentData():
            q += " AND f.status=?"
            params.append(self.status.currentData())
        rows = self.ctx.conn.execute(q + " ORDER BY f.path LIMIT 20000", params).fetchall()
        out = []
        for r in rows:
            labels = "/".join(json.loads(r["labels"] or "[]"))
            kind = DOC_KIND_LABELS.get(r["doc_kind"] or "", "")
            cls = " · ".join(x for x in (labels, kind) if x)
            st = STATUS_PT.get(r["status"], r["status"])
            if r["extraction_status"] == "parcial":
                st += " (parcial)"
            note = r["error"] or (r["extraction_notes"] or "").replace("\n", " ")
            out.append([r["name"], FAMILY_LABELS.get(r["family"] or "", r["ext"]), st, r["meta_author"] or "", cls,
                        r["n"] or 0, note, r["path"]])
        fill_table(self.table, out, [r["path"] for r in rows])
        self.count.setText(f"{len(rows)} ficheiro(s)")

    def open_selected(self):
        p = selected_data(self.table)
        if p:
            try:
                open_path(p)
            except (OSError, FileNotFoundError) as e:
                warn(self, "Abrir", str(e))

    def reveal_selected(self):
        p = selected_data(self.table)
        if p:
            try:
                reveal_in_folder(p)
            except (OSError, FileNotFoundError) as e:
                warn(self, "Abrir pasta", str(e))


# ---------------------------------------------------------------------------
class InstitutionalPage(Page):
    SCOPES = [
        ("Contributos institucionais (correspondência forte ou provável)", "d.is_institutional=1"),
        ("A validar: correspondência provável", "d.class_confidence='provável'"),
        ("A validar: possível correspondência", "d.class_confidence='possível'"),
        ("Correspondência não confirmada (sigla sem contexto)", "d.class_confidence='não confirmada'"),
        ("Decisões manuais", "d.class_override IS NOT NULL"),
        ("Todos com alguma evidência", "d.class_confidence IS NOT NULL"),
    ]

    def __init__(self, ctx: AppContext):
        super().__init__(ctx, "Contributos institucionais GIN",
                         "Documentos identificados como contributos institucionais da equipa (GIN ou DGII-GIN) e documentos "
                         "potencialmente relevantes por validar. A identificação nunca é condição para pesquisar um "
                         "documento: todos os documentos indexados são pesquisáveis. A classificação "
                         "considera o nome do ficheiro, título, cabeçalhos, primeiras páginas, conteúdo e metadados, e "
                         "nunca apenas a sigla isolada. Valide os casos duvidosos com Confirmar ou Rejeitar.")
        self.scope = QComboBox()
        for label, where in self.SCOPES:
            self.scope.addItem(label, where)
        self.scope.currentIndexChanged.connect(self.refresh)
        b_ok = QPushButton(icon("check"), " Confirmar")
        b_ok.clicked.connect(lambda: self.decide("confirmado"))
        b_no = QPushButton(icon("x"), " Rejeitar")
        b_no.clicked.connect(lambda: self.decide("rejeitado"))
        b_auto = QPushButton("Repor decisão automática")
        b_auto.clicked.connect(lambda: self.decide(None))
        b_open = QPushButton(icon("open"), " Abrir documento")
        b_open.clicked.connect(self.open_doc)
        b_search = QPushButton(icon("search"), " Pesquisar contributos deste documento")
        b_search.clicked.connect(self.search_doc)
        self.root.addLayout(row_layout(self.scope, b_ok, b_no, b_auto, b_open, b_search))
        b_pat = QPushButton("Abrir ficheiro de padrões…")
        b_pat.setToolTip("priority_document_patterns.yaml: expressões e pesos usados na identificação.")
        b_pat.clicked.connect(self.open_patterns)
        b_reload = QPushButton(icon("refresh"), " Aplicar padrões (reindexar tudo)")
        b_reload.clicked.connect(self.reapply)
        self.count = QLabel("")
        self.count.setObjectName("Muted")
        self.root.addLayout(row_layout(b_pat, b_reload, self.count))
        split = QSplitter(Qt.Vertical)
        self.table = make_table(["Documento", "Classificação", "Tipo documental", "Confiança", "Pontuação",
                                 "Autoria", "Caminho completo"])
        self.table.itemSelectionChanged.connect(self.show_evidence)
        self.table.itemDoubleClicked.connect(lambda *_: self.open_doc())
        split.addWidget(self.table)
        self.evidence = QTextBrowser()
        split.addWidget(self.evidence)
        split.setSizes([360, 200])
        self.root.addWidget(split, 1)

    def refresh(self):
        where = self.scope.currentData()
        rows = self.ctx.conn.execute(
            "SELECT d.id, d.title, d.labels, d.doc_kind, d.class_confidence, d.class_score, d.meta_author, "
            "d.author_status, d.parent_id, d.attachment_name, "
            "(SELECT path FROM files f WHERE f.document_id=COALESCE(d.parent_id, d.id) LIMIT 1) AS path "
            f"FROM documents d WHERE {where} ORDER BY d.class_score DESC").fetchall()
        out = []
        for r in rows:
            name = r["attachment_name"] or os.path.basename(r["path"] or "")
            if r["author_status"] == "autorizado":
                author = r["meta_author"]
            elif r["author_status"] == "nao_autorizado":
                author = "Autor individual não autorizado (excluído da pesquisa normal)"
            else:
                author = "Autoria individual não identificada"
            out.append([name + (f" · {r['title']}" if r["title"] else ""), "/".join(json.loads(r["labels"] or "[]")),
                        DOC_KIND_LABELS.get(r["doc_kind"] or "", ""),
                        CONFIDENCE_LABELS.get(r["class_confidence"] or "", r["class_confidence"] or ""),
                        r["class_score"], author,
                        (r["path"] or "") + (f" » anexo {r['attachment_name']}" if r["attachment_name"] else "")])
        fill_table(self.table, out, [r["id"] for r in rows])
        self.count.setText(f"{len(rows)} documento(s)")
        self.evidence.setHtml("<p style='color:#56616F'>Selecione um documento para ver a evidência da classificação.</p>")

    def show_evidence(self):
        did = selected_data(self.table)
        if did is None:
            return
        r = self.ctx.conn.execute("SELECT class_evidence, class_override, class_explanation, class_categories "
                                  "FROM documents WHERE id=?", (did,)).fetchone()
        ev = json.loads(r["class_evidence"] or "[]")
        cats = ", ".join(json.loads(r["class_categories"] or "[]"))
        items = "".join(f"<li><b>{esc(e['zona'])}</b> · {esc(e['tipo'])}: {esc(e['valor'])}<br>"
                        f"<span style='color:#56616F'>{esc(e['excerto'])}</span></li>" for e in ev)
        ov = f"<p><b>Decisão manual:</b> {esc(r['class_override'])}</p>" if r["class_override"] else ""
        self.evidence.setHtml(f"{ov}<p><b>Explicação:</b> {esc(r['class_explanation'] or '')}</p>"
                              + (f"<p><b>Categorias documentais:</b> {esc(cats)}</p>" if cats else "")
                              + f"<p><b>Evidência encontrada</b></p><ul>{items or '<li>Sem evidência.</li>'}</ul>")

    def decide(self, decision):
        did = selected_data(self.table)
        if did is None:
            return
        set_classification_override(self.ctx.conn, did, decision)
        self.refresh()
        self.ctx.data_changed.emit()

    def _path(self, did):
        r = self.ctx.conn.execute("SELECT path FROM files WHERE document_id=(SELECT COALESCE(parent_id,id) FROM "
                                  "documents WHERE id=?) LIMIT 1", (did,)).fetchone()
        return r[0] if r else None

    def open_doc(self):
        did = selected_data(self.table)
        p = self._path(did) if did is not None else None
        if p:
            try:
                open_path(p)
            except (OSError, FileNotFoundError) as e:
                warn(self, "Abrir", str(e))

    def search_doc(self):
        did = selected_data(self.table)
        p = self._path(did) if did is not None else None
        if p:
            self.ctx.search_requested.emit({"text": "", "document": os.path.basename(p)})

    def open_patterns(self):
        path = self.ctx.config.ensure_user_file("priority_document_patterns.yaml")
        try:
            open_path(str(path))
        except OSError as e:
            warn(self, "Padrões", f"{e}\n\nFicheiro: {path}")

    def reapply(self):
        try:
            Classifier(self.ctx.config.load_patterns())
        except Exception as e:  # noqa: BLE001
            warn(self, "Padrões", f"O ficheiro de padrões tem um erro e não foi aplicado:\n{e}")
            return
        if ask(self, "Aplicar padrões", "Os documentos serão analisados de novo com os padrões atuais. "
                                        "As decisões manuais são mantidas. Continuar?"):
            self.ctx.service.force_reindex()
            self.ctx.navigate.emit("biblioteca:resume")


# ---------------------------------------------------------------------------
class ProcessingPage(Page):
    def __init__(self, ctx: AppContext):
        super().__init__(ctx, "Processamento e erros",
                         "Histórico das indexações, ficheiros que não foram lidos e respetivos motivos.")
        b_retry = QPushButton(icon("refresh"), " Reprocessar ficheiros com erro")
        b_retry.clicked.connect(self.retry)
        b_export = QPushButton("Exportar erros (CSV)")
        b_export.clicked.connect(self.export)
        b_check = QPushButton("Verificar integridade da base de dados")
        b_check.clicked.connect(self.check)
        b_backup = QPushButton("Criar cópia de segurança")
        b_backup.clicked.connect(self.backup)
        b_restore = QPushButton("Repor cópia de segurança…")
        b_restore.setToolTip("Lista e verifica as cópias existentes e repõe a escolhida, guardando antes o estado atual.")
        b_restore.clicked.connect(self.restore)
        b_reindex = QPushButton("Reindexar tudo")
        b_reindex.setToolTip("Volta a ler e analisar todos os ficheiros (necessário após alterar a taxonomia).")
        b_reindex.clicked.connect(self.reindex)
        self.root.addLayout(row_layout(b_retry, b_export, b_check, b_backup, b_restore, b_reindex))
        split = QSplitter(Qt.Vertical)
        self.runs = make_table(["Início", "Fim", "Tipo", "Estado", "Resumo"])
        split.addWidget(self.runs)
        w = QWidget()
        wl = QVBoxLayout(w)
        wl.setContentsMargins(0, 0, 0, 0)
        lab = QLabel("Erros e avisos")
        lab.setObjectName("SectionTitle")
        wl.addWidget(lab)
        self.errors = make_table(["Data", "Fase", "Mensagem", "Caminho"])
        wl.addWidget(self.errors)
        split.addWidget(w)
        split.setSizes([200, 380])
        self.root.addWidget(split, 1)

    def refresh(self):
        rows = self.ctx.conn.execute("SELECT * FROM runs ORDER BY id DESC LIMIT 200").fetchall()
        out = []
        for r in rows:
            st = json.loads(r["stats"] or "{}")
            summary = (f"indexados {st.get('indexed', 0)}, reaproveitados {st.get('reused', 0)}, "
                       f"erros {st.get('errors', 0)}, parciais {st.get('partial', 0)}") if st else ""
            out.append([(r["started_at"] or "").replace("T", " "), (r["finished_at"] or "").replace("T", " "),
                        r["kind"], r["status"], summary])
        fill_table(self.runs, out)
        errs = self.ctx.conn.execute(
            "SELECT e.created_at, e.stage, e.message, e.path FROM errors e "
            "WHERE e.id IN (SELECT MAX(id) FROM errors GROUP BY path, stage) ORDER BY e.id DESC LIMIT 5000").fetchall()
        fill_table(self.errors, [[(e["created_at"] or "").replace("T", " "), e["stage"], e["message"], e["path"]]
                                 for e in errs], [e["path"] for e in errs])

    def retry(self):
        n = self.ctx.service.retry_errors()
        info(self, "Reprocessar", f"{n} ficheiro(s) marcados para nova leitura. Use «Retomar indexação» na Biblioteca.")
        self.ctx.navigate.emit("biblioteca:resume")

    def export(self):
        path, _ = QFileDialog.getSaveFileName(self, "Exportar erros", "erros_knowledge_hub.csv", "CSV (*.csv)")
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh, delimiter=";")
            w.writerow(["Data", "Fase", "Mensagem", "Caminho"])
            for e in self.ctx.conn.execute("SELECT created_at, stage, message, path FROM errors ORDER BY id"):
                w.writerow(list(e))
        info(self, "Exportar", f"Erros exportados para:\n{path}" + _sync_note(path))

    def check(self):
        problems = db.integrity_report(self.ctx.conn)
        if problems:
            if ask(self, "Integridade", "Foram encontrados problemas:\n" + "\n".join(problems) +
                   "\n\nPretende reconstruir o índice de texto?"):
                db.rebuild_fts(self.ctx.conn)
                info(self, "Integridade", "Índice reconstruído.")
        else:
            info(self, "Integridade", "A base de dados e o índice de texto estão íntegros.")

    def backup(self):
        from ..services import backups
        p = backups.create(self.ctx.config, self.ctx.conn)
        info(self, "Cópia de segurança", f"Cópia criada em:\n{p}\n\nInclui a base de dados e as configurações "
                                         "(autores, padrões, taxonomia e definições).")

    def restore(self):
        from .restore_dialog import RestoreDialog
        RestoreDialog(self.ctx.config, self.ctx.conn.close, self).exec()

    def reindex(self):
        if ask(self, "Reindexar tudo", "Todos os ficheiros serão lidos e analisados de novo. Pode demorar. Continuar?"):
            self.ctx.service.force_reindex()
            self.ctx.navigate.emit("biblioteca:resume")


# ---------------------------------------------------------------------------
class ThemesPage(Page):
    def __init__(self, ctx: AppContext):
        super().__init__(ctx, "Gestão temática",
                         "Temas, conceitos e sinónimos em português e inglês. Cada linha de um tema é um conceito com "
                         "termos equivalentes, usados como sinónimos na pesquisa. Os termos sugeridos a partir dos "
                         "documentos só são usados depois de aprovados. Após alterar, use «Reindexar tudo». A taxonomia "
                         "é aberta e serve para alargar e organizar a pesquisa: documentos sobre temas não "
                         "configurados continuam pesquisáveis por texto livre.")
        split = QSplitter(Qt.Horizontal)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Tema / conceito (termos equivalentes separados por ;)"])
        self.tree.itemDoubleClicked.connect(lambda *_: self.edit_item())
        ll.addWidget(self.tree, 1)
        b_t = QPushButton(icon("plus"), " Novo tema")
        b_t.clicked.connect(self.new_theme)
        b_s = QPushButton(icon("plus"), " Novo subtema")
        b_s.setToolTip("Cria um subtema do tema selecionado.")
        b_s.clicked.connect(self.new_subtheme)
        b_c = QPushButton(icon("plus"), " Novo conceito")
        b_c.clicked.connect(self.new_concept)
        b_e = QPushButton("Editar")
        b_e.clicked.connect(self.edit_item)
        b_r = QPushButton(icon("x"), " Remover")
        b_r.setObjectName("Danger")
        b_r.clicked.connect(self.remove_item)
        b_f = QPushButton("Abrir ficheiro…")
        b_f.setToolTip("taxonomia.yaml na pasta de dados")
        b_f.clicked.connect(lambda: self._open_file("taxonomia.yaml"))
        ll.addLayout(row_layout(b_t, b_s, b_c, b_e, b_r, b_f))
        split.addWidget(left)
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        lab = QLabel("Termos sugeridos (por aprovar)")
        lab.setObjectName("SectionTitle")
        rl.addWidget(lab)
        self.cat = QComboBox()
        self.cat.addItem("Termos temáticos", "tema")
        self.cat.addItem("Variantes de designação de contributos", "classificacao")
        self.cat.currentIndexChanged.connect(self.refresh)
        rl.addWidget(self.cat)
        self.sugg = make_table(["Termo", "Ocorrências", "Documentos", "Exemplo"])
        rl.addWidget(self.sugg, 1)
        b_ok = QPushButton(icon("check"), " Aprovar…")
        b_ok.clicked.connect(self.approve)
        b_no = QPushButton(icon("x"), " Rejeitar")
        b_no.clicked.connect(self.reject)
        rl.addLayout(row_layout(b_ok, b_no))
        split.addWidget(right)
        split.setSizes([560, 560])
        self.root.addWidget(split, 1)

    # taxonomia -----------------------------------------------------------
    def _tax(self) -> dict:
        return self.ctx.config.load_taxonomy()

    def _save(self, tax: dict):
        self.ctx.config.save_taxonomy(tax)
        self.ctx.reload()
        self.refresh()

    def refresh(self):
        expanded = set()
        stack = [self.tree.topLevelItem(i) for i in range(self.tree.topLevelItemCount())]
        while stack:
            it = stack.pop()
            if it.isExpanded():
                expanded.add(it.data(0, Qt.UserRole))
            stack.extend(it.child(k) for k in range(it.childCount()))
        self.tree.clear()
        themes = self._tax()["themes"]
        ids = {t["id"] for t in themes}
        items = {}
        for t in themes:
            it = QTreeWidgetItem([f"{t['label']}  ({len(t['concepts'])})"])
            it.setData(0, Qt.UserRole, t["id"])
            if t.get("definition"):
                it.setToolTip(0, t["definition"])
            for i, c in enumerate(t["concepts"]):
                ch = QTreeWidgetItem(it, ["; ".join(c)])
                ch.setData(0, Qt.UserRole, (t["id"], i))
            items[t["id"]] = it
        for t in themes:
            parent = t.get("parent")
            if parent and parent in ids and parent != t["id"]:
                items[parent].addChild(items[t["id"]])
            else:
                self.tree.addTopLevelItem(items[t["id"]])
        for tid, it in items.items():
            it.setExpanded(tid in expanded)
        rows = self.ctx.conn.execute(
            "SELECT id, term, count, doc_count, example FROM term_suggestions WHERE status='pendente' AND category=? "
            "AND (doc_count >= 2 OR count >= 5 OR category='classificacao') ORDER BY doc_count DESC, count DESC LIMIT 500",
            (self.cat.currentData(),)).fetchall()
        fill_table(self.sugg, [[r["term"], r["count"], r["doc_count"], (r["example"] or "")[:160]] for r in rows],
                   [r["id"] for r in rows])

    def _selected(self):
        it = self.tree.currentItem()
        return it.data(0, Qt.UserRole) if it else None

    def _theme_of_selection(self, tax):
        sel = self._selected()
        tid = sel[0] if isinstance(sel, tuple) else sel
        return next((t for t in tax["themes"] if t["id"] == tid), None)

    def new_theme(self):
        name, ok = QInputDialog.getText(self, "Novo tema", "Nome do tema:")
        if not ok or not name.strip():
            return
        tax = self._tax()
        from ..config import _slug
        tid = _slug(name)
        while any(t["id"] == tid for t in tax["themes"]):
            tid += "_"
        terms, ok = QInputDialog.getText(self, "Novo tema", "Termos equivalentes (separados por ;):", text=name.strip())
        tax["themes"].append({"id": tid, "label": name.strip(),
                              "concepts": [[x.strip() for x in terms.split(";") if x.strip()]] if ok and terms.strip() else []})
        self._save(tax)

    def new_subtheme(self):
        tax = self._tax()
        parent = self._theme_of_selection(tax)
        if parent is None:
            warn(self, "Novo subtema", "Selecione primeiro o tema principal.")
            return
        name, ok = QInputDialog.getText(self, "Novo subtema", f"Nome do subtema de «{parent['label']}»:")
        if not ok or not name.strip():
            return
        from ..config import _slug
        tid = _slug(name)
        while any(t["id"] == tid for t in tax["themes"]):
            tid += "_"
        terms, ok = QInputDialog.getText(self, "Novo subtema", "Termos equivalentes (separados por ;):", text=name.strip())
        tax["themes"].append({"id": tid, "label": name.strip(), "parent": parent["id"], "definition": "",
                              "related": [], "concepts": [[x.strip() for x in terms.split(";") if x.strip()]]
                              if ok and terms.strip() else []})
        self._save(tax)

    def new_concept(self):
        tax = self._tax()
        theme = self._theme_of_selection(tax)
        if theme is None:
            warn(self, "Novo conceito", "Selecione primeiro o tema.")
            return
        text, ok = QInputDialog.getText(self, f"Novo conceito em «{theme['label']}»",
                                        "Termos equivalentes, separados por ponto e vírgula\n"
                                        "(ex.: centros de dados; data centres; data centers):")
        if ok and text.strip():
            theme["concepts"].append([x.strip() for x in text.split(";") if x.strip()])
            self._save(tax)

    def edit_item(self):
        tax = self._tax()
        sel = self._selected()
        if sel is None:
            return
        if isinstance(sel, tuple):
            theme = next(t for t in tax["themes"] if t["id"] == sel[0])
            text, ok = QInputDialog.getText(self, "Editar conceito", "Termos equivalentes (separados por ;):",
                                            text="; ".join(theme["concepts"][sel[1]]))
            if ok:
                terms = [x.strip() for x in text.split(";") if x.strip()]
                if terms:
                    theme["concepts"][sel[1]] = terms
                else:
                    theme["concepts"].pop(sel[1])
                self._save(tax)
        else:
            theme = next(t for t in tax["themes"] if t["id"] == sel)
            name, ok = QInputDialog.getText(self, "Editar tema", "Nome do tema:", text=theme["label"])
            if ok and name.strip():
                theme["label"] = name.strip()
                self._save(tax)

    def remove_item(self):
        tax = self._tax()
        sel = self._selected()
        if sel is None:
            return
        if isinstance(sel, tuple):
            theme = next(t for t in tax["themes"] if t["id"] == sel[0])
            if ask(self, "Remover conceito", f"Remover «{'; '.join(theme['concepts'][sel[1]])}»?"):
                theme["concepts"].pop(sel[1])
                self._save(tax)
        else:
            theme = next(t for t in tax["themes"] if t["id"] == sel)
            if ask(self, "Remover tema", f"Remover o tema «{theme['label']}» e todos os seus conceitos?\n"
                                         "Os subtemas, se existirem, passam para o nível superior. Os documentos "
                                         "continuam pesquisáveis por texto livre."):
                for t in tax["themes"]:
                    if t.get("parent") == sel:
                        t["parent"] = theme.get("parent", "")
                tax["themes"] = [t for t in tax["themes"] if t["id"] != sel]
                self._save(tax)

    def _open_file(self, name):
        path = self.ctx.config.ensure_user_file(name)
        try:
            open_path(str(path))
        except OSError as e:
            warn(self, "Abrir ficheiro", f"{e}\n\nFicheiro: {path}")

    # sugestões ------------------------------------------------------------
    def approve(self):
        sid = selected_data(self.sugg)
        if sid is None:
            return
        term = self.ctx.conn.execute("SELECT term, category FROM term_suggestions WHERE id=?", (sid,)).fetchone()
        if term["category"] == "classificacao":
            kinds = list(DOC_KIND_LABELS.items())
            choice, ok = QInputDialog.getItem(self, "Aprovar variante", f"Tipo documental para «{term['term']}»:",
                                              [v for _, v in kinds], 0, False)
            if not ok:
                return
            kind = next(k for k, v in kinds if v == choice)
            self.ctx.config.add_classification_phrase(term["term"], kind)
            self.ctx.conn.execute("UPDATE term_suggestions SET status='aprovado', theme_id=? WHERE id=?", (kind, sid))
        else:
            tax = self._tax()
            labels = [t["label"] for t in tax["themes"]]
            choice, ok = QInputDialog.getItem(self, "Aprovar termo", f"Tema para «{term['term']}»:", labels, 0, False)
            if not ok:
                return
            theme = next(t for t in tax["themes"] if t["label"] == choice)
            theme["concepts"].append([term["term"]])
            self.ctx.config.save_taxonomy(tax)
            self.ctx.conn.execute("UPDATE term_suggestions SET status='aprovado', theme_id=? WHERE id=?",
                                  (theme["id"], sid))
        self.ctx.reload()
        self.refresh()

    def reject(self):
        sid = selected_data(self.sugg)
        if sid is not None:
            self.ctx.conn.execute("UPDATE term_suggestions SET status='rejeitado' WHERE id=?", (sid,))
            self.refresh()


# ---------------------------------------------------------------------------
class AuthorsPage(Page):
    COLS = ["Nome", "Tipo", "Variantes do nome", "Iniciais", "Endereços de e-mail"]

    def __init__(self, ctx: AppContext):
        super().__init__(ctx, "Autores autorizados",
                         "Só os contributos individuais destes autores aparecem na pesquisa normal. Separe variantes, "
                         "iniciais e e-mails com ponto e vírgula. As iniciais só são reconhecidas quando o campo de "
                         "autor contém exatamente essas iniciais.")
        self.table = make_table(self.COLS, stretch=2)
        self.table.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed | QAbstractItemView.AnyKeyPressed)
        self.root.addWidget(self.table, 2)
        b_add = QPushButton(icon("plus"), " Acrescentar autor")
        b_add.clicked.connect(self.add_row)
        b_rm = QPushButton(icon("x"), " Remover autor")
        b_rm.clicked.connect(lambda: self.table.removeRow(self.table.currentRow()) if self.table.currentRow() >= 0 else None)
        b_save = QPushButton(icon("check", "white"), " Guardar e aplicar ao índice")
        b_save.setObjectName("Primary")
        b_save.clicked.connect(self.save)
        b_file = QPushButton("Abrir author_allowlist.yaml…")
        b_file.setToolTip("A lista também pode ser editada diretamente no ficheiro, sem alterar o código.")
        b_file.clicked.connect(self.open_file)
        b_reload = QPushButton(icon("refresh"), " Recarregar do ficheiro")
        b_reload.clicked.connect(self.reload_file)
        self.root.addLayout(row_layout(b_add, b_rm, b_save, b_file, b_reload))
        lab = QLabel("Nomes encontrados nos documentos que não constam da lista")
        lab.setObjectName("SectionTitle")
        self.root.addWidget(lab)
        hint = QLabel("Úteis para identificar variantes de nomes de autores autorizados (por exemplo, nomes completos "
                      "ou formatos «Apelido, Nome»). Nenhum nome é associado automaticamente.")
        hint.setObjectName("Muted")
        hint.setWordWrap(True)
        self.root.addWidget(hint)
        self.unknown = make_table(["Nome registado", "Ocorrências"])
        self.root.addWidget(self.unknown, 1)

    def refresh(self):
        authors = self.ctx.config.load_authors()
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(authors))
        for r, a in enumerate(authors):
            vals = [a["name"], a.get("kind", "pessoa"), "; ".join(a.get("aliases", [])),
                    "; ".join(a.get("initials", [])), "; ".join(a.get("emails", []))]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if c == 0:
                    it.setData(Qt.UserRole, a["id"])
                self.table.setItem(r, c, it)
        self.table.resizeColumnsToContents()
        rows = self.ctx.conn.execute(
            "SELECT author_raw, COUNT(*) n FROM segments WHERE author_status='nao_autorizado' AND author_raw!='' "
            "GROUP BY author_raw ORDER BY n DESC LIMIT 500").fetchall()
        fill_table(self.unknown, [[r[0], r[1]] for r in rows])

    def open_file(self):
        path = self.ctx.config.ensure_user_file("author_allowlist.yaml")
        try:
            open_path(str(path))
        except OSError as e:
            warn(self, "Autores", f"{e}\n\nFicheiro: {path}")

    def reload_file(self):
        try:
            authors = self.ctx.config.load_authors()
        except Exception as e:  # noqa: BLE001
            warn(self, "Autores", f"O ficheiro tem um erro e não foi aplicado:\n{e}")
            return
        s = self.ctx.config.settings
        n = reapply_authors(self.ctx.conn, AuthorRegistry(authors, s.generic_author_names, s.allow_middle_names))
        self.ctx.reload()
        self.refresh()
        self.ctx.data_changed.emit()
        info(self, "Autores", f"Lista recarregada do ficheiro e aplicada ao índice ({n} nomes reavaliados).")

    def add_row(self):
        r = self.table.rowCount()
        self.table.insertRow(r)
        for c, v in enumerate(["", "pessoa", "", "", ""]):
            self.table.setItem(r, c, QTableWidgetItem(v))
        self.table.editItem(self.table.item(r, 0))

    def save(self):
        authors = []
        ids = set()
        for r in range(self.table.rowCount()):
            def cell(c):
                it = self.table.item(r, c)
                return it.text().strip() if it else ""
            name = cell(0)
            if not name:
                continue
            aid = (self.table.item(r, 0).data(Qt.UserRole) if self.table.item(r, 0) else None) or \
                "".join(ch if ch.isalnum() else "_" for ch in name.lower())
            while aid in ids:
                aid += "_"
            ids.add(aid)
            split = lambda s: [x.strip() for x in s.split(";") if x.strip()]  # noqa: E731
            authors.append({"id": aid, "name": name, "kind": cell(1) or "pessoa", "aliases": split(cell(2)),
                            "initials": split(cell(3)), "emails": split(cell(4))})
        self.ctx.config.save_authors(authors)
        s = self.ctx.config.settings
        n = reapply_authors(self.ctx.conn, AuthorRegistry(authors, s.generic_author_names, s.allow_middle_names))
        self.ctx.reload()
        self.refresh()
        self.ctx.data_changed.emit()
        info(self, "Autores", f"Lista guardada e aplicada ao índice ({n} nomes reavaliados).")


# ---------------------------------------------------------------------------
class SettingsPage(Page):
    def __init__(self, ctx: AppContext):
        super().__init__(ctx, "Definições", "Todas as definições e dados ficam guardados localmente.")
        s = ctx.config.settings
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)
        self.data_dir = QLabel(str(ctx.config.home))
        self.data_dir.setTextInteractionFlags(Qt.TextSelectableByMouse)
        b_data = QPushButton("Abrir pasta de dados")
        b_data.clicked.connect(lambda: open_path(str(ctx.config.home)))
        h = QHBoxLayout()
        h.addWidget(self.data_dir, 1)
        h.addWidget(b_data)
        form.addRow("Pasta de dados local:", h)
        sync = warning_for_data(ctx.config.home)
        if sync:
            w = QLabel(sync)
            w.setWordWrap(True)
            w.setStyleSheet("color:#8A4B00;")
            form.addRow("", w)
        self.follow = QCheckBox("Seguir ligações simbólicas e junções do Windows (pode criar ciclos; desligado por defeito)")
        self.follow.setChecked(s.follow_links)
        form.addRow("Pastas:", self.follow)
        self.hidden = QCheckBox("Ignorar ficheiros e pastas ocultos ou de sistema")
        self.hidden.setChecked(s.skip_hidden)
        form.addRow("", self.hidden)
        self.maxmb = QSpinBox()
        self.maxmb.setRange(1, 5000)
        self.maxmb.setValue(s.max_file_mb)
        self.maxmb.setSuffix(" MB")
        form.addRow("Tamanho máximo por ficheiro:", self.maxmb)
        self.workers = QSpinBox()
        self.workers.setRange(0, 16)
        self.workers.setValue(s.workers)
        self.workers.setSpecialValueText("Automático")
        form.addRow("Processos de leitura em paralelo:", self.workers)
        self.ocr = QCheckBox("Aplicar OCR local a páginas digitalizadas (requer Tesseract OCR instalado)")
        self.ocr.setChecked(s.ocr_enabled)
        form.addRow("OCR:", self.ocr)
        self.tess = QLineEdit(s.tessdata_dir)
        self.tess.setPlaceholderText(r"Ex.: C:\Program Files\Tesseract-OCR\tessdata (vazio = deteção automática)")
        form.addRow("Pasta tessdata:", self.tess)
        self.ocr_status = QLabel(ocr.status(s))
        self.ocr_status.setObjectName("Muted")
        self.ocr_status.setWordWrap(True)
        form.addRow("", self.ocr_status)
        self.legacy = QCheckBox("Converter localmente .doc e .ppt para leitura completa (comentários e alterações)")
        self.legacy.setChecked(s.legacy_conversion)
        form.addRow("Formatos antigos:", self.legacy)
        self.lo = QLineEdit(s.libreoffice_path)
        self.lo.setPlaceholderText("Caminho para soffice.exe (vazio = deteção automática)")
        form.addRow("LibreOffice:", self.lo)
        self.com = QCheckBox("Usar o Microsoft Office instalado neste computador (Windows) quando não houver LibreOffice")
        self.com.setChecked(s.use_office_com)
        form.addRow("", self.com)
        found = find_soffice(s)
        self.lo_status = QLabel(f"LibreOffice detetado: {found}" if found else "LibreOffice não detetado.")
        self.lo_status.setObjectName("Muted")
        form.addRow("", self.lo_status)
        self.attach = QCheckBox("Indexar anexos de mensagens de correio")
        self.attach.setChecked(s.index_email_attachments)
        form.addRow("E-mail:", self.attach)
        self.middle = QCheckBox("Aceitar nomes com apelidos intermédios (ex.: «Nome X Apelido» para «Nome Apelido»). "
                                "Não recomendado: pode atribuir contributos a homónimos")
        self.middle.setChecked(s.allow_middle_names)
        form.addRow("Autores:", self.middle)
        self.backup = QCheckBox("Criar cópia de segurança antes de cada indexação")
        self.backup.setChecked(s.backup_before_indexing)
        form.addRow("Cópias de segurança:", self.backup)
        self.keep = QSpinBox()
        self.keep.setRange(1, 50)
        self.keep.setValue(s.backups_to_keep)
        form.addRow("Cópias a manter:", self.keep)
        self.font = QSpinBox()
        self.font.setRange(9, 18)
        self.font.setValue(s.font_point_size)
        self.font.setSuffix(" pt")
        form.addRow("Tamanho da letra:", self.font)
        self.net = QCheckBox("Bloquear comunicações externas durante a execução (recomendado)")
        self.net.setChecked(s.block_network)
        self.net.setToolTip("Recusa qualquer ligação de rede a endereços que não sejam deste computador. "
                            "A aplicação não precisa de rede para funcionar.")
        form.addRow("Confidencialidade:", self.net)
        from .. import security
        net_state = QLabel("Estado atual: comunicações externas bloqueadas." if security.is_installed()
                           else "Estado atual: bloqueio inativo nesta sessão.")
        net_state.setObjectName("Muted")
        form.addRow("", net_state)
        self.history = QCheckBox("Guardar o histórico de pesquisas neste computador (desligado por defeito)")
        self.history.setChecked(s.record_search_history)
        self.history.setToolTip("Quando ligado, o texto de cada pesquisa e a estratégia usada ficam na base de dados "
                                "local, para auditoria. Nunca é enviado para fora do computador.")
        b_hist = QPushButton("Eliminar histórico de pesquisas")
        b_hist.clicked.connect(self.clear_history)
        hh = QHBoxLayout()
        hh.addWidget(self.history)
        hh.addWidget(b_hist)
        hh.addStretch(1)
        form.addRow("Histórico:", hh)
        b_cfg = QPushButton("Abrir pasta de configuração (ficheiros YAML)")
        b_cfg.clicked.connect(lambda: open_path(str(ctx.config.config_dir)))
        form.addRow("Configuração:", b_cfg)
        self.root.addLayout(form)
        b = QPushButton(icon("check", "white"), " Guardar definições")
        b.setObjectName("Primary")
        b.clicked.connect(self.save)
        self.root.addLayout(row_layout(b))
        self.root.addStretch(1)

    def clear_history(self):
        from ..search.engine import clear_search_history
        if ask(self, "Histórico de pesquisas", "Eliminar todo o histórico de pesquisas guardado neste computador?"):
            n = clear_search_history(self.ctx.conn)
            info(self, "Histórico de pesquisas", f"{n} registo(s) eliminado(s).")

    def save(self):
        s: Settings = self.ctx.config.settings
        s.follow_links = self.follow.isChecked()
        s.skip_hidden = self.hidden.isChecked()
        s.max_file_mb = self.maxmb.value()
        s.workers = self.workers.value()
        s.ocr_enabled = self.ocr.isChecked()
        s.tessdata_dir = self.tess.text().strip()
        s.legacy_conversion = self.legacy.isChecked()
        s.libreoffice_path = self.lo.text().strip()
        s.use_office_com = self.com.isChecked()
        s.index_email_attachments = self.attach.isChecked()
        s.allow_middle_names = self.middle.isChecked()
        s.backup_before_indexing = self.backup.isChecked()
        s.backups_to_keep = self.keep.value()
        s.record_search_history = self.history.isChecked()
        self.ctx.engine.record_history = s.record_search_history
        changed_net = s.block_network != self.net.isChecked()
        s.block_network = self.net.isChecked()
        if changed_net and not s.block_network and not ask(
                self, "Confidencialidade", "Desativar o bloqueio de comunicações externas? A aplicação não precisa de "
                                           "rede; recomenda-se manter o bloqueio ativo."):
            s.block_network = True
            self.net.setChecked(True)
            changed_net = False
        changed_font = s.font_point_size != self.font.value()
        s.font_point_size = self.font.value()
        self.ctx.config.save_settings()
        self.ocr_status.setText(ocr.status(s))
        found = find_soffice(s)
        self.lo_status.setText(f"LibreOffice detetado: {found}" if found else "LibreOffice não detetado.")
        restart = changed_font or changed_net
        info(self, "Definições", "Definições guardadas." + (" Algumas alterações aplicam-se ao reiniciar a aplicação."
                                                            if restart else ""))
