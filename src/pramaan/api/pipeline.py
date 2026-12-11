"""In-process research pipeline used by the API."""

import sqlite3
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from hashlib import sha256
from threading import Lock
from time import perf_counter

from pramaan.agents.analysts import build_analyst_panel
from pramaan.agents.bundle import build_bundle
from pramaan.agents.judge import build_judge
from pramaan.api.schemas import (
    ClaimView,
    DiffView,
    FeedRequest,
    HealthView,
    ModelStatus,
    PassageView,
    RunRequest,
    RunStatus,
    SectionView,
    SentenceView,
    VerdictView,
)
from pramaan.config import Settings
from pramaan.data.ingest import IngestService
from pramaan.data.providers.base import Provider
from pramaan.data.providers.feeds import DEFAULT_FEEDS
from pramaan.data.providers.filings import FilingSnapshotProvider
from pramaan.data.providers.news import NewsRssProvider
from pramaan.data.providers.nse_mcp import NseMcpProvider
from pramaan.data.providers.registry import ProviderRegistry
from pramaan.data.providers.yfinance import YFinanceProvider
from pramaan.data.url import UrlFetchError, fetch_url_document
from pramaan.db.repo import (
    connect,
    create_run,
    get_claim,
    get_document,
    get_document_by_hash,
    init_db,
    list_claims,
    update_claim_verification,
    upsert_claim,
    upsert_document,
    upsert_passage,
)
from pramaan.domain.ids import document_id, new_run_id
from pramaan.domain.models import (
    Admission,
    AgentView,
    Document,
    RawItem,
    Refusal,
    RunContext,
    Symbol,
    TraceEvent,
    TrustTier,
    Verdict,
)
from pramaan.explain import build_verdict, flesch_kincaid_grade, verdict_text
from pramaan.extraction import extract_claims
from pramaan.extraction.narrative import NarrativeExtractor
from pramaan.forecast.forecast import build_forecaster
from pramaan.llm.client import build_chat_model
from pramaan.llm.prices import PriceBook
from pramaan.llm.registry import MODELS
from pramaan.observability.metered import MeteredChatModel
from pramaan.observability.usage import UsageLedger
from pramaan.policy import check_verdict, enforce_verdict
from pramaan.replay import ReplayStore
from pramaan.retrieval.chunk import chunk_document
from pramaan.security import scan
from pramaan.trust import admit
from pramaan.verify import LlmEntailment, apply_conflicts, verify_claims

DISCLOSURE = "Paper trading only. Research and education, not investment advice."


class _Trace:
    def __init__(
        self,
        on_event: Callable[[tuple[TraceEvent, ...]], None] | None = None,
    ) -> None:
        self.events: list[TraceEvent] = []
        self._on_event = on_event
        self._mark = perf_counter()

    def add(
        self,
        stage: str,
        *,
        cost_usd: float = 0.0,
        input_tokens: int = 0,
        output_tokens: int = 0,
        cache_read_tokens: int = 0,
    ) -> None:
        now = perf_counter()
        self.events.append(
            TraceEvent(
                seq=len(self.events),
                stage=stage,
                at=datetime.now(UTC),
                duration_ms=int((now - self._mark) * 1000),
                cost_usd=cost_usd,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cache_read_tokens=cache_read_tokens,
            )
        )
        self._mark = now
        if self._on_event is not None:
            self._on_event(tuple(self.events))


class ResearchService:
    def __init__(
        self,
        db_path: str = "data/pramaan.db",
        snapshot: str = "data/snapshots/demo/filings.jsonl",
        replay_root: str = "data/replays",
    ) -> None:
        self._db = db_path
        self._snapshot = snapshot
        self._replay = ReplayStore(replay_root)
        try:
            self._prices = PriceBook.load()
        except (OSError, ValueError):
            self._prices = PriceBook.empty()
        self._status: dict[str, RunStatus] = {}
        self._claim_signatures: dict[str, dict[tuple[str, str, str, str], str]] = {}
        self._lock = Lock()
        self._executor = ThreadPoolExecutor(max_workers=2)

    def start(self, request: RunRequest) -> RunStatus:
        return self._launch(request, parent_run_id=None)

    def get(self, run_id: str) -> RunStatus | None:
        with self._lock:
            found = self._status.get(run_id)
        if found is not None:
            return found
        stored = self._replay.load(run_id)
        if stored is None:
            return None
        replayed = stored.model_copy(update={"replay": True})
        with self._lock:
            self._status[run_id] = replayed
        return replayed

    def runs(self) -> tuple[RunStatus, ...]:
        with self._lock:
            known = {str(status.id): status for status in self._status.values()}
        for stored in self._replay.all():
            known.setdefault(
                str(stored.id),
                stored.model_copy(update={"replay": True}),
            )
        return tuple(sorted(known.values(), key=lambda status: status.as_of))

    def feed(self, run_id: str, request: FeedRequest) -> RunStatus | None:
        parent = self.get(run_id)
        if parent is None:
            return None
        parent_verdict = parent.verdict
        base_rate = 0.5
        base_rate_n = 0
        horizon_days = 28
        if parent_verdict is not None:
            base_rate_n = parent_verdict.base_rate_n
            if parent_verdict.base_rate is not None and base_rate_n > 0:
                base_rate = parent_verdict.base_rate
            horizon_days = max(
                7,
                min(
                    365,
                    (parent_verdict.horizon_end - parent.as_of.date()).days,
                ),
            )
        child = RunRequest(
            symbol=parent.symbol,
            as_of=parent.as_of,
            item=request.item,
            tier=request.tier,
            source=request.source,
            base_rate=base_rate,
            base_rate_n=base_rate_n,
            horizon_days=horizon_days,
            provider_mode=parent.provider_mode,
            url=parent.url,
        )
        return self._launch(child, parent_run_id=str(parent.id))

    def diff(self, run_id: str) -> DiffView | None:
        child = self.get(run_id)
        if child is None or child.parent_run_id is None:
            return None
        parent = self.get(str(child.parent_run_id))
        if parent is None:
            return None
        before = parent.verdict.probability if parent.verdict else None
        after = child.verdict.probability if child.verdict else None
        parent_signatures = self._claim_signatures.get(str(parent.id), {})
        child_signatures = self._claim_signatures.get(run_id, {})
        added = tuple(
            child_signatures[signature]
            for signature in sorted(child_signatures.keys() - parent_signatures.keys())
        )
        removed = tuple(
            parent_signatures[signature]
            for signature in sorted(parent_signatures.keys() - child_signatures.keys())
        )
        return DiffView(
            parent_run_id=parent.id,
            child_run_id=child.id,
            added_claims=added,
            removed_claims=removed,
            probability_before=before,
            probability_after=after,
            quarantined=child.quarantined,
            suspicious=child.suspicious,
        )

    def latest_verdict(self, symbol: str) -> VerdictView | None:
        with self._lock:
            values = tuple(self._status.values())
        found = [
            status
            for status in values
            if str(status.symbol) == symbol and status.verdict is not None
        ]
        if found:
            latest = max(found, key=lambda status: status.as_of)
            if latest.replay and latest.verdict is not None:
                return latest.verdict.model_copy(update={"replay": True})
            return latest.verdict
        stored = self._replay.latest(symbol)
        if stored is None or stored.verdict is None:
            return None
        return stored.verdict.model_copy(update={"replay": True})

    def claim(self, claim_id: str) -> ClaimView | None:
        conn = connect(self._db)
        init_db(conn)
        claim = get_claim(conn, claim_id)
        if claim is None:
            return None
        document = get_document(conn, claim.passages[0].doc_id)
        passage = claim.passages[0]
        before = (
            document.text[max(0, passage.char_start - 200) : passage.char_start] if document else ""
        )
        after = document.text[passage.char_end : passage.char_end + 200] if document else ""
        return ClaimView(
            id=claim.id,
            subject=claim.subject,
            predicate=claim.predicate,
            value=str(claim.value),
            unit=claim.unit,
            as_of=claim.as_of,
            tier=claim.tier,
            status=claim.status,
            passages=tuple(
                PassageView(
                    doc_id=passage.doc_id,
                    char_start=passage.char_start,
                    char_end=passage.char_end,
                    text=passage.text,
                    page=passage.page,
                )
                for passage in claim.passages
            ),
            before=before,
            after=after,
            title=document.title if document else None,
            url=document.url if document else None,
            source=document.source if document else None,
            content_hash=document.content_hash if document else None,
            fetched_at=document.fetched_at if document else None,
        )

    def health(self) -> HealthView:
        registry = ProviderRegistry()
        registry.register(NseMcpProvider())
        registry.register(FilingSnapshotProvider(self._snapshot))
        registry.register(YFinanceProvider())
        providers = registry.health()
        settings = Settings()
        models = tuple(
            ModelStatus(
                role=role,
                model=settings.cheap_model if settings.cheap_mode else spec.model,
                endpoint=("chat/completions" if settings.cheap_mode else spec.endpoint),
                cheap_mode=settings.cheap_mode,
            )
            for role, spec in MODELS.items()
        )
        return HealthView(
            ok=all(provider.ok for provider in providers) and settings.api_key is not None,
            providers=providers,
            models=models,
        )

    def replay(self, run_id: str) -> RunStatus | None:
        stored = self._replay.load(run_id)
        if stored is None:
            return None
        return stored.model_copy(update={"replay": True})

    def _providers(self, mode: str) -> tuple[Provider, ...]:
        providers: list[Provider] = []
        if mode == "live":
            providers.extend(
                (
                    NseMcpProvider(),
                    YFinanceProvider(),
                    NewsRssProvider(DEFAULT_FEEDS),
                )
            )
        providers.append(FilingSnapshotProvider(self._snapshot))
        return tuple(providers)

    def _launch(self, request: RunRequest, parent_run_id: str | None) -> RunStatus:
        run_id = new_run_id()
        as_of = request.as_of or datetime.now(UTC)
        if as_of.tzinfo is None:
            as_of = as_of.replace(tzinfo=UTC)
        status = RunStatus(
            id=run_id,
            symbol=request.symbol,
            as_of=as_of,
            status="queued",
            parent_run_id=parent_run_id,
            provider_mode=request.provider_mode,
            url=request.url,
        )
        self._save(status)
        self._executor.submit(self._execute, run_id, request, as_of, parent_run_id)
        return status

    def _save(self, status: RunStatus) -> None:
        with self._lock:
            self._status[str(status.id)] = status
        self._replay.save(status)

    def _execute(
        self,
        run_id: str,
        request: RunRequest,
        as_of: datetime,
        parent_run_id: str | None,
    ) -> None:
        current = self.get(run_id)
        if current is not None:
            self._save(current.model_copy(update={"status": "running"}))
        try:
            result = self._run(run_id, request, as_of, parent_run_id)
        except Exception as exc:
            current = self.get(run_id)
            if current is not None:
                self._save(current.model_copy(update={"status": "failed", "error": str(exc)}))
            return
        self._save(result)

    def _run(
        self,
        run_id: str,
        request: RunRequest,
        as_of: datetime,
        parent_run_id: str | None,
    ) -> RunStatus:
        conn = connect(self._db)
        init_db(conn)
        create_run(
            conn,
            RunContext(
                id=run_id,
                symbol=request.symbol,
                as_of=as_of,
                mode="live",
                parent_run_id=parent_run_id,
            ),
        )

        def publish(events: tuple[TraceEvent, ...]) -> None:
            current = self.get(run_id)
            if current is not None:
                self._save(current.model_copy(update={"status": "running", "trace": events}))

        trace = _Trace(publish)
        settings = Settings()
        ledger = UsageLedger(self._prices)
        extractor_model = MeteredChatModel(
            build_chat_model("extractor", settings),
            stage="extract",
            model_name=(settings.cheap_model if settings.cheap_mode else MODELS["extractor"].model),
            ledger=ledger,
        )
        verifier_model = MeteredChatModel(
            build_chat_model("verifier", settings),
            stage="verify",
            model_name=(settings.cheap_model if settings.cheap_mode else MODELS["verifier"].model),
            ledger=ledger,
        )
        summary = IngestService(conn, self._providers(request.provider_mode)).ingest(
            request.symbol, as_of
        )
        trace.add("ingest")
        sources = list(summary.sources)
        documents: list[Document] = []
        for doc_id in summary.document_ids:
            document = get_document(conn, doc_id)
            if document is not None:
                documents.append(document)
        if request.item:
            documents.append(
                self._store_item(
                    conn,
                    request.symbol,
                    request.item,
                    request.tier,
                    request.source,
                    as_of,
                )
            )
        if request.url is not None:
            try:
                url_document = fetch_url_document(
                    str(request.url),
                    symbol=request.symbol,
                    tier=request.tier,
                    as_of=as_of,
                )
            except UrlFetchError as exc:
                raise UrlFetchError(f"URL fetch failed: {exc}") from exc
            upsert_document(conn, url_document)
            for passage in chunk_document(url_document):
                upsert_passage(conn, passage)
            documents.append(url_document)
            sources.append("url")
            trace.add("url")
        raw_items = tuple(
            RawItem.from_text(
                item_id=document.id,
                tier=document.tier,
                source=document.source,
                text=document.text,
                fetched_at=document.fetched_at,
                url=document.url,
            )
            for document in documents
        )
        admissions = tuple(admit(item, primary_items=raw_items) for item in raw_items)
        admission_by_id = {admission.item_id: admission for admission in admissions}
        trace.add("admit")
        kept: list[Document] = []
        quarantined: list[str] = []
        suspicious: list[str] = []
        for document in documents:
            admission = admission_by_id[document.id]
            if admission.decision != "admit":
                quarantined.append(document.id)
                continue
            if admission.tier != document.tier:
                document = document.model_copy(update={"tier": admission.tier})
            check = scan(document.text)
            if check.suspicious:
                quarantined.append(document.id)
                suspicious.extend(check.patterns)
                continue
            kept.append(document)
        trace.add("scan")
        narrative_extractor = NarrativeExtractor(extractor_model)
        narrative_documents = 0
        for document in kept:
            claims = list(extract_claims(document, run_id))
            if not claims and narrative_documents < 3:
                for passage in chunk_document(document)[:4]:
                    claims.extend(narrative_extractor.extract(document, passage, run_id))
                narrative_documents += 1
            for claim in claims:
                upsert_claim(conn, claim, run_id)
        raw = list_claims(conn, run_id)
        extract_usage = ledger.for_stage("extract")
        trace.add(
            "extract",
            cost_usd=extract_usage.cost_usd,
            input_tokens=extract_usage.input_tokens,
            output_tokens=extract_usage.output_tokens,
            cache_read_tokens=extract_usage.cache_read_tokens,
        )
        if not raw:
            return self._refusal(
                run_id,
                request,
                as_of,
                trace,
                quarantined,
                suspicious,
                "no extractable claims",
                sources=tuple(sources),
                stale=summary.stale,
                provider_errors=summary.errors,
                admissions=admissions,
            )
        verified, conflicts = apply_conflicts(
            verify_claims(raw, as_of.date(), LlmEntailment(verifier_model))
        )
        for claim in verified:
            update_claim_verification(conn, claim)
        self._claim_signatures[run_id] = {
            (
                str(claim.subject),
                claim.predicate,
                str(claim.value),
                claim.as_of.isoformat(),
            ): claim.id
            for claim in verified
        }
        verify_usage = ledger.for_stage("verify")
        trace.add(
            "verify",
            cost_usd=verify_usage.cost_usd,
            input_tokens=verify_usage.input_tokens,
            output_tokens=verify_usage.output_tokens,
            cache_read_tokens=verify_usage.cache_read_tokens,
        )
        supported = [claim for claim in verified if claim.status in ("supported", "contested")]
        if not supported:
            return self._refusal(
                run_id,
                request,
                as_of,
                trace,
                quarantined,
                suspicious,
                "no supported claims",
                sources=tuple(sources),
                stale=summary.stale,
                provider_errors=summary.errors,
                admissions=admissions,
            )
        bundle = build_bundle(supported, conflicts, symbol=request.symbol, as_of=as_of)
        views = build_analyst_panel(ledger).run(bundle)
        panel_usage = ledger.for_stages(("bull", "bear", "risk"))
        trace.add(
            "panel",
            cost_usd=panel_usage.cost_usd,
            input_tokens=panel_usage.input_tokens,
            output_tokens=panel_usage.output_tokens,
            cache_read_tokens=panel_usage.cache_read_tokens,
        )
        thesis = build_judge(ledger).run(bundle, views)
        judge_usage = ledger.for_stage("judge")
        trace.add(
            "judge",
            cost_usd=judge_usage.cost_usd,
            input_tokens=judge_usage.input_tokens,
            output_tokens=judge_usage.output_tokens,
            cache_read_tokens=judge_usage.cache_read_tokens,
        )
        result = build_forecaster(ledger).forecast(
            bundle,
            thesis,
            base_rate=request.base_rate,
            base_rate_n=request.base_rate_n,
            as_of=as_of,
            horizon_days=request.horizon_days,
        )
        forecast_usage = ledger.for_stage("forecaster")
        trace.add(
            "forecast",
            cost_usd=forecast_usage.cost_usd,
            input_tokens=forecast_usage.input_tokens,
            output_tokens=forecast_usage.output_tokens,
            cache_read_tokens=forecast_usage.cache_read_tokens,
        )
        if isinstance(result, Refusal):
            return RunStatus(
                id=run_id,
                symbol=request.symbol,
                as_of=as_of,
                status="done",
                parent_run_id=parent_run_id,
                refusal=result,
                trace=tuple(trace.events),
                cost_usd=ledger.totals().cost_usd,
                quarantined=tuple(quarantined),
                suspicious=tuple(suspicious),
                provider_mode=request.provider_mode,
                sources=tuple(sources),
                stale=summary.stale,
                provider_errors=summary.errors,
                admissions=admissions,
                url=request.url,
            )
        verdict = build_verdict(symbol=request.symbol, forecast=result, thesis=thesis)
        if not check_verdict(verdict).passed:
            verdict = enforce_verdict(verdict)
        trace.add("explain")
        return RunStatus(
            id=run_id,
            symbol=request.symbol,
            as_of=as_of,
            status="done",
            parent_run_id=parent_run_id,
            verdict=self._verdict_view(
                verdict,
                run_id=run_id,
                as_of=as_of,
                tier=request.tier,
                cost_usd=ledger.totals().cost_usd,
                panel=views,
            ),
            trace=tuple(trace.events),
            cost_usd=ledger.totals().cost_usd,
            quarantined=tuple(quarantined),
            suspicious=tuple(suspicious),
            provider_mode=request.provider_mode,
            sources=tuple(sources),
            stale=summary.stale,
            provider_errors=summary.errors,
            admissions=admissions,
            url=request.url,
        )

    def _store_item(
        self,
        conn: sqlite3.Connection,
        symbol: Symbol,
        text: str,
        tier: TrustTier,
        source: str,
        as_of: datetime,
    ) -> Document:
        content_hash = sha256(text.encode("utf-8")).hexdigest()
        existing = get_document_by_hash(conn, content_hash)
        if existing is not None:
            return existing
        document = Document(
            id=document_id(source, None, content_hash),
            tier=tier,
            source=source,
            url=None,
            title=source,
            symbols=(symbol,),
            published_at=as_of,
            fetched_at=as_of,
            content_hash=content_hash,
            mime="text/plain",
            text=text,
        )
        upsert_document(conn, document)
        for passage in chunk_document(document):
            upsert_passage(conn, passage)
        return document

    def _refusal(
        self,
        run_id: str,
        request: RunRequest,
        as_of: datetime,
        trace: _Trace,
        quarantined: list[str],
        suspicious: list[str],
        reason: str,
        *,
        sources: tuple[str, ...],
        stale: bool,
        provider_errors: tuple[str, ...],
        admissions: tuple[Admission, ...],
    ) -> RunStatus:
        return RunStatus(
            id=run_id,
            symbol=request.symbol,
            as_of=as_of,
            status="done",
            refusal=Refusal(
                symbol=request.symbol,
                reason=reason,
                missing=("supported filings",),
                admissions=admissions,
                disclosures=(DISCLOSURE,),
            ),
            trace=tuple(trace.events),
            quarantined=tuple(quarantined),
            suspicious=tuple(suspicious),
            provider_mode=request.provider_mode,
            sources=sources,
            stale=stale,
            provider_errors=provider_errors,
            admissions=admissions,
            url=request.url,
        )

    def _verdict_view(
        self,
        verdict: Verdict,
        *,
        run_id: str,
        as_of: datetime,
        tier: TrustTier,
        cost_usd: float,
        panel: tuple[AgentView, ...] = (),
    ) -> VerdictView:
        base_rate = (
            verdict.forecast.base_rate
            if verdict.forecast.base_rate_n and verdict.forecast.base_rate is not None
            else None
        )
        return VerdictView(
            symbol=verdict.symbol,
            probability=verdict.forecast.probability,
            base_rate=base_rate,
            base_rate_n=verdict.forecast.base_rate_n or 0,
            horizon_end=verdict.forecast.horizon_end,
            sections=tuple(
                SectionView(
                    title=section.title,
                    sentences=tuple(
                        SentenceView(
                            text=sentence.text,
                            kind=sentence.kind,
                            claim_ids=sentence.claim_ids,
                            risk_policy_ids=sentence.risk_policy_ids,
                        )
                        for sentence in section.sentences
                    ),
                )
                for section in verdict.sections
            ),
            disclosures=verdict.disclosures,
            grade=flesch_kincaid_grade(verdict_text(verdict)),
            policy_passed=check_verdict(verdict).passed,
            run_id=run_id,
            as_of=as_of,
            tier=tier,
            cost_usd=cost_usd,
            question=verdict.forecast.question,
            resolution_rule=verdict.forecast.resolution_rule,
            thesis=verdict.thesis,
            panel=panel,
        )
