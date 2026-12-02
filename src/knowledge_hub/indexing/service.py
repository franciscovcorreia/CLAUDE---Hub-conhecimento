"""Serviço de indexação incremental, com retoma, deduplicação e registo de erros.

Fluxo:
1. Leitura das pastas (scanner): regista ficheiros novos ou alterados como
   "pendente". Ficheiros inalterados (tamanho e data) não são reprocessados.
2. Indexação dos pendentes: cálculo do SHA-256; se já existir um documento com
   o mesmo conteúdo, o ficheiro é apenas associado (deduplicação, mantendo
   todas as localizações); caso contrário, extração (em processos separados,
   para isolar ficheiros problemáticos), análise e gravação numa transação.
3. Se a indexação for interrompida, os ficheiros ainda "pendentes" são
   retomados na operação seguinte (botão «Retomar indexação»).
"""
from __future__ import annotations

import concurrent.futures as cf
import hashlib
import json
import logging
import os
import shutil
import sqlite3
import threading
import time
from dataclasses import asdict, dataclass, field
from typing import Callable

from ..config import Config
from ..core.authors import AuthorRegistry
from ..core.classify import CONFIRMADA, REJEITADA
from ..core.models import ExtractedDocument, ExtractionError, ExtractionUnavailable
from ..extractors import FAMILY, SUPPORTED_EXTENSIONS, ExtractContext, extract_file
from ..storage import db
from ..storage.db import now_iso, transaction
from .analysis import ANALYSIS_VERSION, Analyzer, apply_override, final_relevance, visibility
from .library import cleanup_orphans
from .scanner import ScanStats, long_path, scan_folders

log = logging.getLogger("knowledge_hub.indexing")

Progress = Callable[[str, int, int, str], None]


@dataclass
class RunReport:
    run_id: int = 0
    status: str = ""
    scan: dict | None = None
    total_pending: int = 0
    indexed: int = 0
    reused: int = 0
    partial: int = 0
    errors: int = 0
    missing: int = 0
    skipped: int = 0
    attachments: int = 0
    cancelled: bool = False
    seconds: float = 0.0
    error_list: list[tuple[str, str]] = field(default_factory=list)


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(long_path(path), "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _extract_job(path: str, ext: str, ctx: ExtractContext):
    """Executado num processo de trabalho. Nunca levanta exceções."""
    try:
        return ("ok", extract_file(long_path(path), ext, ctx))
    except ExtractionUnavailable as e:
        return ("indisponivel", str(e))
    except ExtractionError as e:
        return ("erro", str(e))
    except MemoryError:
        return ("erro", "Memória insuficiente para ler o ficheiro.")
    except Exception as e:  # noqa: BLE001
        return ("erro", f"Falha inesperada na leitura ({type(e).__name__}: {e})")


class IndexService:
    def __init__(self, config: Config):
        self.config = config

    # utilitários -------------------------------------------------------------
    def _workers(self, total: int) -> int:
        w = self.config.settings.workers
        if w <= 0:
            w = max(1, min(4, (os.cpu_count() or 2) - 1))
        return 1 if total < 4 else w

    def connect(self) -> sqlite3.Connection:
        return db.connect(self.config.db_path)

    # operações públicas -------------------------------------------------------
    def run(self, folder_ids: list[int] | None = None, *, scan: bool = True, progress: Progress | None = None,
            cancel: threading.Event | None = None) -> RunReport:
        cancel = cancel or threading.Event()
        progress = progress or (lambda *a: None)
        t0 = time.time()
        conn = self.connect()
        report = RunReport()
        try:
            has_docs = conn.execute("SELECT 1 FROM documents LIMIT 1").fetchone() is not None
            if has_docs and self.config.settings.backup_before_indexing:
                progress("cópia de segurança", 0, 0, "A criar cópia de segurança da base de dados…")
                from ..services import backups
                backups.create(self.config, conn)
            cur = conn.execute("INSERT INTO runs(kind, started_at, status) VALUES (?,?, 'em curso')",
                               ("atualização" if scan else "retoma", now_iso()))
            report.run_id = cur.lastrowid
            if scan:
                progress("leitura", 0, 0, "A percorrer as pastas…")
                s: ScanStats = scan_folders(conn, folder_ids, extensions=SUPPORTED_EXTENSIONS,
                                            follow_links=self.config.settings.follow_links,
                                            skip_hidden=self.config.settings.skip_hidden,
                                            progress=progress, cancel=cancel, run_id=report.run_id)
                report.scan = asdict(s)
            if not cancel.is_set():
                self._index_pending(conn, report, progress, cancel, folder_ids if scan else None)
            report.cancelled = cancel.is_set()
            report.status = "cancelada" if report.cancelled else ("concluída com erros" if report.errors else "concluída")
        except Exception as e:
            report.status = "falhou"
            log.exception("Indexação falhou")
            conn.execute("INSERT INTO errors(run_id, path, stage, message, created_at) VALUES (?,?,?,?,?)",
                         (report.run_id, "", "indexação", f"{type(e).__name__}: {e}", now_iso()))
            raise
        finally:
            report.seconds = round(time.time() - t0, 1)
            stats = asdict(report)
            stats.pop("error_list", None)
            conn.execute("UPDATE runs SET finished_at=?, status=?, stats=? WHERE id=?",
                         (now_iso(), report.status or "falhou", json.dumps(stats, ensure_ascii=False), report.run_id))
            conn.close()
        return report

    def resume(self, progress: Progress | None = None, cancel: threading.Event | None = None) -> RunReport:
        return self.run(scan=False, progress=progress, cancel=cancel)

    def retry_errors(self) -> int:
        conn = self.connect()
        try:
            cur = conn.execute("UPDATE files SET status='pendente' WHERE status='erro'")
            return cur.rowcount
        finally:
            conn.close()

    def force_reindex(self) -> int:
        """Marca todos os ficheiros para nova extração e análise completas."""
        conn = self.connect()
        try:
            with transaction(conn):
                conn.execute("UPDATE documents SET analysis_version=0")
                cur = conn.execute("UPDATE files SET status='pendente'")
            return cur.rowcount
        finally:
            conn.close()

    # indexação ---------------------------------------------------------------
    def _index_pending(self, conn, report: RunReport, progress: Progress, cancel: threading.Event,
                       folder_ids: list[int] | None):
        q = "SELECT * FROM files WHERE status='pendente'"
        params: list = []
        if folder_ids:
            q += f" AND id IN (SELECT file_id FROM file_folders WHERE folder_id IN ({','.join('?' * len(folder_ids))}))"
            params = list(folder_ids)
        rows = conn.execute(q + " ORDER BY id", params).fetchall()
        report.total_pending = len(rows)
        if not rows:
            return
        analyzer = Analyzer.from_config(self.config)
        ctx = ExtractContext.from_settings(self.config.settings, self.config.tmp_dir)
        workers = self._workers(len(rows))
        executor = cf.ProcessPoolExecutor(max_workers=workers) if workers > 1 else None
        max_bytes = self.config.settings.max_file_mb * 1024 * 1024
        done = 0
        chunk_size = max(4, workers * 3)
        try:
            for start in range(0, len(rows), chunk_size):
                if cancel.is_set():
                    break
                chunk = rows[start:start + chunk_size]
                jobs = []
                for row in chunk:
                    path = row["path"]
                    try:
                        st = os.stat(long_path(path))
                    except OSError:
                        self._fail(conn, report, row, "em_falta", "Ficheiro não encontrado (movido ou apagado).")
                        report.missing += 1
                        continue
                    if st.st_size > max_bytes:
                        self._fail(conn, report, row, "ignorado",
                                   f"Excede o tamanho máximo configurado ({self.config.settings.max_file_mb} MB).")
                        report.skipped += 1
                        continue
                    try:
                        sha = sha256_file(path)
                    except OSError as e:
                        self._fail(conn, report, row, "erro", f"Não foi possível ler o ficheiro: {e.strerror or e}")
                        continue
                    existing = self._reusable_document(conn, sha)
                    if existing is not None:
                        self._link(conn, row, existing, sha, st)
                        report.reused += 1
                        done += 1
                        progress("indexação", done, len(rows), row["name"])
                        continue
                    jobs.append((row, sha, st))
                if not jobs:
                    continue
                if executor is not None:
                    futures = {executor.submit(_extract_job, j[0]["path"], j[0]["ext"], ctx): j for j in jobs}
                    results = []
                    for fut in cf.as_completed(futures):
                        try:
                            results.append((futures[fut], fut.result()))
                        except Exception as e:  # noqa: BLE001 - processo de trabalho terminou abruptamente
                            results.append((futures[fut], ("erro", f"O processo de leitura terminou de forma inesperada ({type(e).__name__}).")))
                            executor.shutdown(wait=False, cancel_futures=True)
                            executor = cf.ProcessPoolExecutor(max_workers=workers)
                else:
                    results = [(j, _extract_job(j[0]["path"], j[0]["ext"], ctx)) for j in jobs]
                for (row, sha, st), (status, payload) in results:
                    if status == "ok":
                        try:
                            self._store(conn, analyzer, ctx, row, sha, st, payload, report)
                            report.indexed += 1
                            if payload.partial:
                                report.partial += 1
                        except Exception as e:  # noqa: BLE001
                            log.exception("Erro ao gravar %s", row["path"])
                            self._fail(conn, report, row, "erro", f"Erro ao gravar no índice: {type(e).__name__}: {e}")
                    else:
                        self._fail(conn, report, row, "erro", payload)
                    done += 1
                    progress("indexação", done, len(rows), row["name"])
        finally:
            if executor is not None:
                executor.shutdown(wait=True, cancel_futures=True)

    def _fail(self, conn, report: RunReport, row, status: str, message: str):
        conn.execute("UPDATE files SET status=?, error=? WHERE id=?", (status, message, row["id"]))
        conn.execute("INSERT INTO errors(run_id, path, stage, message, created_at) VALUES (?,?,?,?,?)",
                     (report.run_id, row["path"], "extração" if status == "erro" else status, message, now_iso()))
        if status == "erro":
            report.errors += 1
        report.error_list.append((row["path"], message))
        log.warning("%s: %s", row["path"], message)

    @staticmethod
    def _reusable_document(conn, sha: str) -> int | None:
        r = conn.execute("SELECT id FROM documents WHERE sha256=? AND parent_id IS NULL AND analysis_version=? "
                         "AND extraction_status != 'erro' ORDER BY id LIMIT 1", (sha, ANALYSIS_VERSION)).fetchone()
        return r["id"] if r else None

    def _link(self, conn, row, doc_id: int, sha: str, st):
        with transaction(conn):
            old = row["document_id"]
            conn.execute("UPDATE files SET document_id=?, sha256=?, size=?, mtime=?, status='indexado', error=NULL, "
                         "indexed_at=? WHERE id=?", (doc_id, sha, st.st_size, st.st_mtime, now_iso(), row["id"]))
            if old and old != doc_id:
                self._drop_if_orphan(conn, old)

    @staticmethod
    def _drop_if_orphan(conn, doc_id: int):
        if conn.execute("SELECT 1 FROM files WHERE document_id=? LIMIT 1", (doc_id,)).fetchone() is None:
            conn.execute("DELETE FROM documents WHERE id=?", (doc_id,))

    def _store(self, conn, analyzer: Analyzer, ctx: ExtractContext, row, sha: str, st,
               ex: ExtractedDocument, report: RunReport):
        existing = self._reusable_document(conn, sha)
        if existing is not None:  # cópia idêntica processada no mesmo lote
            self._link(conn, row, existing, sha, st)
            return
        override =conn.execute("SELECT decision FROM classification_overrides WHERE sha256=?", (sha,)).fetchone()
        with transaction(conn):
            # documentos anteriores com o mesmo conteúdo mas análise desatualizada
            stale = [r["id"] for r in conn.execute(
                "SELECT id FROM documents WHERE sha256=? AND parent_id IS NULL", (sha,))]
            doc_id = insert_document(conn, analyzer, ex, row["name"], row["ext"], sha, st.st_size,
                                     override["decision"] if override else None)
            old = row["document_id"]
            conn.execute("UPDATE files SET document_id=?, sha256=?, size=?, mtime=?, status='indexado', error=NULL, "
                         "indexed_at=? WHERE id=?", (doc_id, sha, st.st_size, st.st_mtime, now_iso(), row["id"]))
            for sid in stale:
                conn.execute("UPDATE files SET document_id=? WHERE document_id=?", (doc_id, sid))
                conn.execute("DELETE FROM documents WHERE id=?", (sid,))
            if old and old != doc_id and old not in stale:
                self._drop_if_orphan(conn, old)
        if ex.attachments and self.config.settings.index_email_attachments:
            self._store_attachments(conn, analyzer, ctx, doc_id, ex, report)

    def _store_attachments(self, conn, analyzer, ctx, parent_id: int, ex: ExtractedDocument, report: RunReport):
        from ..tempfiles import make_dir
        tmpdir = make_dir("anexos_", self.config.tmp_dir)
        try:
            for i, (name, data) in enumerate(ex.attachments):
                ext = os.path.splitext(name)[1].lower()
                if ext not in SUPPORTED_EXTENSIONS or ext in (".pst", ".ost"):
                    continue
                p = os.path.join(tmpdir, f"anexo_{i}{ext}")
                with open(p, "wb") as fh:
                    fh.write(data)
                status, payload = _extract_job(p, ext, ctx)
                if status != "ok":
                    conn.execute("INSERT INTO errors(run_id, path, stage, message, created_at) VALUES (?,?,?,?,?)",
                                 (report.run_id, f"anexo «{name}»", "anexo de e-mail", payload, now_iso()))
                    continue
                payload.attachments = []  # sem anexos aninhados
                sha = hashlib.sha256(data).hexdigest()
                with transaction(conn):
                    insert_document(conn, analyzer, payload, name, ext, sha, len(data), None,
                                    parent_id=parent_id, attachment_name=name)
                report.attachments += 1
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)


def insert_document(conn, analyzer: Analyzer, ex: ExtractedDocument, filename: str, ext: str, sha: str,
                    size: int, override: str | None, parent_id: int | None = None,
                    attachment_name: str | None = None) -> int:
    family = FAMILY.get(ext, "texto")
    a = analyzer.analyze(ex, filename, family, override)
    c = a.classification
    cur = conn.execute(
        """INSERT INTO documents(sha256, parent_id, attachment_name, size, ext, family, title, meta_author,
           meta_last_modified_by, meta_company, meta_subject, meta_keywords, created_at, modified_at, language,
           page_count, word_count, extractor, extraction_status, extraction_notes, author_id, author_status,
           author_method, labels, doc_kind, class_score, class_confidence, class_evidence, is_institutional,
           class_override, indexed_at, analysis_version)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (sha, parent_id, attachment_name, size, ext, family, ex.title, ex.author, ex.last_modified_by, ex.company,
         ex.subject, ex.keywords, ex.created, ex.modified, a.language, ex.page_count, a.word_count, ex.extractor,
         "parcial" if ex.partial else "ok", "\n".join(ex.notes), a.doc_match.author_id, a.doc_match.status,
         a.doc_match.method, json.dumps(c.labels), c.doc_kind, c.score, c.confidence,
         json.dumps(c.evidence, ensure_ascii=False), 1 if c.is_institutional else 0, override, now_iso(),
         ANALYSIS_VERSION))
    doc_id = cur.lastrowid
    conn.execute("UPDATE documents SET class_explanation=?, class_categories=?, provenance=? WHERE id=?",
                 (c.explanation, json.dumps(c.categories, ensure_ascii=False), a.provenance, doc_id))
    conn.execute("INSERT OR IGNORE INTO document_labels(document_id, label) VALUES (?,?)", (doc_id, "prov:" + a.provenance))
    for cat in c.categories:
        conn.execute("INSERT OR IGNORE INTO document_labels(document_id, label) VALUES (?,?)", (doc_id, "cat:" + cat))
    if ex.extra.get("conversa") or ex.extra.get("message_id"):
        conn.execute("UPDATE documents SET thread_key=?, message_id=? WHERE id=?",
                     (ex.extra.get("conversa") or None, ex.extra.get("message_id") or None, doc_id))
    for label in c.labels:
        conn.execute("INSERT OR IGNORE INTO document_labels(document_id, label) VALUES (?,?)", (doc_id, label))
    if c.doc_kind:
        conn.execute("INSERT OR IGNORE INTO document_labels(document_id, label) VALUES (?,?)", (doc_id, "tipo:" + c.doc_kind))
    if c.is_institutional:
        conn.execute("INSERT OR IGNORE INTO document_labels(document_id, label) VALUES (?,?)", (doc_id, "institucional"))
    ref_to_id: dict[str, int] = {}
    pending_parent: list[tuple[int, str]] = []
    for s in a.segments:
        m = s.match
        cur = conn.execute(
            """INSERT INTO segments(document_id, ordinal, kind, text, anchor_text, heading, stems, text_hash,
               author_raw, author_role, author_id, author_status, author_method, date, page, page_approx, slide,
               sheet, cell, location, ref, base_relevance, relevance, visibility, extra, author_kind)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (doc_id, s.ordinal, s.kind, s.text, s.anchor_text, s.heading, s.stems, s.text_hash, s.author_raw,
             s.author_role, m.author_id, m.status, m.method, s.date, s.page, 1 if s.page_approx else 0, s.slide,
             s.sheet, s.cell, s.location, s.ref, s.base_relevance, s.relevance, s.visibility,
             json.dumps(s.extra, ensure_ascii=False, default=str) if s.extra else None, m.kind))
        sid = cur.lastrowid
        if s.ref:
            ref_to_id[s.ref] = sid
        if s.parent_ref:
            pending_parent.append((sid, s.parent_ref))
        if s.themes:
            conn.executemany("INSERT OR IGNORE INTO segment_themes(segment_id, theme_id, score, terms) VALUES (?,?,?,?)",
                             [(sid, t, sc, json.dumps(terms, ensure_ascii=False)) for t, sc, terms in s.themes])
        if s.entities:
            conn.executemany("INSERT OR IGNORE INTO segment_entities(segment_id, entity) VALUES (?,?)",
                             [(sid, e) for e in s.entities])
    for sid, pref in pending_parent:
        if pref in ref_to_id:
            conn.execute("UPDATE segments SET parent_id=? WHERE id=?", (ref_to_id[pref], sid))
    ts = now_iso()
    for key, (term, count, category, example) in a.suggestions.items():
        conn.execute(
            """INSERT INTO term_suggestions(term, term_key, category, count, doc_count, example, updated_at)
               VALUES (?,?,?,?,1,?,?)
               ON CONFLICT(term_key) DO UPDATE SET count=count+excluded.count, doc_count=doc_count+1,
               updated_at=excluded.updated_at""", (term, key, category, count, example, ts))
    return doc_id


_BODY_KINDS_SQL = "('corpo','titulo','tabela','cabecalho','nota_rodape','pagina_ocr','celula','diapositivo','notas_orador')"


def recompute_visibility(conn, document_id: int | None = None) -> None:
    where = "WHERE document_id=?" if document_id else ""
    params = (document_id,) if document_id else ()
    conn.execute(f"""
        UPDATE segments SET visibility = CASE
            WHEN kind='email_citado' THEN 'oculto'
            WHEN author_status='autorizado' AND COALESCE(author_kind,'pessoa')='grupo' THEN 'institucional'
            WHEN author_status='autorizado' THEN 'autorizado'
            WHEN author_status='nao_autorizado' THEN 'oculto'
            WHEN kind IN {_BODY_KINDS_SQL} AND
                 (SELECT is_institutional FROM documents d WHERE d.id=segments.document_id)=1 THEN 'institucional'
            ELSE 'oculto' END {where}""", params)
    conn.execute(f"""
        UPDATE segments SET relevance = MAX(0, MIN(100, base_relevance
            + CASE WHEN author_status='autorizado' THEN 20 ELSE 0 END
            + CASE WHEN visibility='institucional' THEN 20 ELSE 0 END)) {where}""", params)


def reapply_authors(conn, registry: AuthorRegistry) -> int:
    """Reaplica a lista de autores ao índice existente, sem reler os ficheiros."""
    raws = [r[0] for r in conn.execute("SELECT DISTINCT author_raw FROM segments WHERE author_raw IS NOT NULL")]
    with transaction(conn):
        for raw in raws:
            m = registry.match(raw)
            conn.execute("UPDATE segments SET author_id=?, author_status=?, author_method=?, author_kind=? "
                         "WHERE author_raw=?", (m.author_id, m.status, m.method, m.kind, raw))
        for r in conn.execute("SELECT DISTINCT meta_author FROM documents").fetchall():
            m = registry.match(r[0])
            conn.execute("UPDATE documents SET author_id=?, author_status=?, author_method=? WHERE meta_author IS ?",
                         (m.author_id, m.status, m.method, r[0]))
        recompute_visibility(conn)
    return len(raws)


def set_classification_override(conn, document_id: int, decision: str | None, note: str = "") -> None:
    """Confirma ou rejeita manualmente a classificação de um documento como contributo institucional."""
    row = conn.execute("SELECT sha256, labels, class_evidence FROM documents WHERE id=?", (document_id,)).fetchone()
    if row is None:
        raise ValueError("Documento inexistente.")
    with transaction(conn):
        if decision is None:
            conn.execute("DELETE FROM classification_overrides WHERE sha256=?", (row["sha256"],))
        else:
            conn.execute("INSERT INTO classification_overrides(sha256, decision, note, updated_at) VALUES (?,?,?,?) "
                         "ON CONFLICT(sha256) DO UPDATE SET decision=excluded.decision, note=excluded.note, "
                         "updated_at=excluded.updated_at", (row["sha256"], decision, note, now_iso()))
        for d in conn.execute("SELECT id, class_score, class_confidence, is_institutional FROM documents WHERE sha256=?",
                              (row["sha256"],)).fetchall():
            if decision == "confirmado":
                inst, conf = 1, CONFIRMADA
            elif decision == "rejeitado":
                inst, conf = 0, REJEITADA
            else:
                inst, conf = None, None
            if inst is None:
                # sem decisão manual: será recalculado na próxima reindexação; manter o estado atual
                conn.execute("UPDATE documents SET class_override=NULL WHERE id=?", (d["id"],))
            else:
                conn.execute("UPDATE documents SET class_override=?, is_institutional=?, class_confidence=? WHERE id=?",
                             (decision, inst, conf, d["id"]))
                if inst:
                    conn.execute("INSERT OR IGNORE INTO document_labels(document_id, label) VALUES (?, 'institucional')", (d["id"],))
                else:
                    conn.execute("DELETE FROM document_labels WHERE document_id=? AND label='institucional'", (d["id"],))
            recompute_visibility(conn, d["id"])


__all__ = ["IndexService", "RunReport", "insert_document", "reapply_authors", "recompute_visibility",
           "set_classification_override", "sha256_file", "cleanup_orphans", "apply_override",
           "final_relevance", "visibility"]
