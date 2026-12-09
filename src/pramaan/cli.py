"""Command line entry points."""

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast, get_args

from pydantic import BaseModel

from pramaan.agents.analysts import AnalystError, build_analyst_panel
from pramaan.agents.bundle import build_bundle
from pramaan.agents.judge import JudgeError, build_judge
from pramaan.data.ingest import IngestService
from pramaan.data.providers.base import Provider
from pramaan.data.providers.filings import FilingSnapshotProvider
from pramaan.data.providers.news import NewsRssProvider
from pramaan.data.providers.nse_mcp import NseMcpProvider
from pramaan.data.providers.registry import ProviderRegistry
from pramaan.data.providers.yfinance import YFinanceProvider
from pramaan.db.repo import (
    connect,
    create_run,
    get_claim,
    get_document,
    init_db,
    list_claims,
    update_claim_verification,
    upsert_claim,
)
from pramaan.domain.ids import new_run_id
from pramaan.domain.models import RawItem, Refusal, RunContext, TrustTier
from pramaan.eval.citations import evaluate_citations
from pramaan.eval.firewall import FirewallCase, evaluate_firewall
from pramaan.eval.forecasts import ForecastRecord, evaluate_forecasts
from pramaan.eval.qa import (
    BaselineQa,
    QaReport,
    RetrievalQa,
    evaluate_qa,
    load_questions,
)
from pramaan.explain import build_verdict, flesch_kincaid_grade, verdict_text
from pramaan.extraction import extract_claims
from pramaan.extraction.narrative import NarrativeExtractor
from pramaan.forecast.forecast import build_forecaster
from pramaan.graph.build import run_research
from pramaan.llm.client import MissingAPIKeyError, build_chat_model
from pramaan.llm.registry import MODELS, Role
from pramaan.ops.health import check_all
from pramaan.policy import check_verdict, enforce_verdict
from pramaan.retrieval.chunk import chunk_document
from pramaan.retrieval.retrieve import Retriever
from pramaan.security import normalize, scan
from pramaan.verify import LlmEntailment, apply_conflicts, verify_claims

DEFAULT_SNAPSHOT = "data/snapshots/demo/filings.jsonl"
DEFAULT_DB = "data/pramaan.db"
DEFAULT_FEEDS = (
    "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
    "https://www.livemint.com/rss/markets",
)


def _jsonable(state: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in state.items():
        if isinstance(value, BaseModel):
            out[key] = value.model_dump(mode="json")
        elif isinstance(value, tuple):
            out[key] = [
                item.model_dump(mode="json") if isinstance(item, BaseModel) else item
                for item in value
            ]
        elif isinstance(value, datetime):
            out[key] = value.isoformat()
        else:
            out[key] = value
    return out


def _cmd_run(args: argparse.Namespace) -> int:
    as_of = datetime.fromisoformat(args.as_of) if args.as_of else datetime.now(UTC)
    items: list[RawItem] = []
    if args.item:
        items.append(
            RawItem.from_text(
                item_id="item-1",
                tier=cast(TrustTier, args.tier),
                source=args.source,
                text=args.item,
                fetched_at=as_of,
            )
        )
    state = run_research(symbol=args.symbol, as_of=as_of, items=items)
    payload = _jsonable(dict(state))
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(payload["verdict"])
    return 0


def _cmd_models(_: argparse.Namespace) -> int:
    for role, spec in MODELS.items():
        print(f"{role:18} {spec.model:30} {spec.endpoint:18} ctx={spec.max_context}")
    return 0


def _cmd_providers(_: argparse.Namespace) -> int:
    registry = ProviderRegistry()
    registry.register(NseMcpProvider())
    registry.register(FilingSnapshotProvider(DEFAULT_SNAPSHOT))
    registry.register(YFinanceProvider())
    for health in registry.health():
        state = "ok" if health.ok else "fail"
        detail = f" {health.detail}" if health.detail else ""
        print(f"{health.name:10} {state:4} {health.latency_ms:5}ms{detail}")
    return 0


def _cmd_quote(args: argparse.Namespace) -> int:
    if args.provider == "yfinance":
        result = YFinanceProvider().fetch(args.symbol, datetime.now(UTC))
    else:
        result = NseMcpProvider().fetch(args.symbol, datetime.now(UTC))
    if result.error is not None:
        print(result.error)
        return 1
    if not result.quotes:
        print("no quote available")
        return 1
    for quote in result.quotes:
        change = "" if quote.change_pct is None else f" {quote.change_pct:+.2f}%"
        print(f"{quote.symbol} {quote.price}{change} {quote.as_of.isoformat()} {quote.source}")
    return 0


def _build_providers(source: str, snapshot: str) -> list[Provider]:
    providers: list[Provider] = []
    if source in ("nse", "all"):
        providers.append(NseMcpProvider())
    if source in ("snapshot", "all"):
        providers.append(FilingSnapshotProvider(snapshot))
    if source == "news":
        providers.append(NewsRssProvider(DEFAULT_FEEDS))
    return providers


def _cmd_ingest(args: argparse.Namespace) -> int:
    conn = connect(args.db)
    init_db(conn)
    as_of = datetime.fromisoformat(args.as_of) if args.as_of else datetime.now(UTC)
    summary = IngestService(conn, _build_providers(args.source, args.snapshot)).ingest(
        args.symbol, as_of
    )
    sources = ",".join(summary.sources)
    print(f"documents {summary.documents} quotes {summary.quotes} sources {sources}")
    if summary.stale:
        print("stale data")
    for error in summary.errors:
        print(error)
    return 0 if not summary.errors else 1


def _cmd_retrieve(args: argparse.Namespace) -> int:
    conn = connect(args.db)
    init_db(conn)
    as_of = datetime.fromisoformat(args.as_of) if args.as_of else datetime.now(UTC)
    hits = Retriever(conn, total=args.limit).search(args.symbol, args.query, as_of)
    for passage in hits:
        print(f"{passage.doc_id} {passage.char_start}-{passage.char_end} {passage.text[:100]}")
    return 0


def _cmd_extract(args: argparse.Namespace) -> int:
    conn = connect(args.db)
    init_db(conn)
    document = get_document(conn, args.document)
    if document is None:
        print(f"document not found: {args.document}")
        return 1
    if not document.symbols:
        print("document has no symbol")
        return 1
    run_id = args.run_id or new_run_id()
    create_run(
        conn,
        RunContext(
            id=run_id,
            symbol=document.symbols[0],
            as_of=document.published_at,
            mode="live",
        ),
    )
    claims = list(extract_claims(document, run_id))
    if args.narrative:
        try:
            model = build_chat_model("extractor")
        except MissingAPIKeyError as exc:
            print(exc)
            return 2
        extractor = NarrativeExtractor(model)
        for passage in chunk_document(document):
            claims.extend(extractor.extract(document, passage, run_id))
    unique = {claim.id: claim for claim in claims}
    claims = list(unique.values())
    for claim in claims:
        upsert_claim(conn, claim, run_id)
        unit = claim.unit or ""
        print(f"{claim.predicate} {claim.value} {unit} as_of={claim.as_of}")
    print(f"run {run_id} claims {len(claims)}")
    return 0


def _cmd_verify(args: argparse.Namespace) -> int:
    conn = connect(args.db)
    init_db(conn)
    claims = list_claims(conn, args.run)
    if not claims:
        print(f"no claims for run {args.run}")
        return 1
    try:
        entailment = LlmEntailment(build_chat_model("verifier"))
    except MissingAPIKeyError as exc:
        print(exc)
        return 2
    verified = verify_claims(claims, datetime.now(UTC).date(), entailment)
    verified, conflicts = apply_conflicts(verified)
    for claim in verified:
        update_claim_verification(conn, claim)
        print(f"{claim.id} {claim.predicate} {claim.status}")
    print(f"claims {len(verified)} conflicts {len(conflicts)}")
    return 0


def _cmd_evidence(args: argparse.Namespace) -> int:
    conn = connect(args.db)
    init_db(conn)
    claim = get_claim(conn, args.claim)
    if claim is None:
        print(f"claim not found: {args.claim}")
        return 1
    for passage in claim.passages:
        document = get_document(conn, passage.doc_id)
        print(f"{passage.char_start}-{passage.char_end} {passage.text[:160]}")
        if document is not None:
            print(
                f"  {document.title} {document.url or ''} "
                f"{document.published_at.isoformat()} {document.content_hash[:12]}"
            )
    return 0


def _cmd_scan(args: argparse.Namespace) -> int:
    result = scan(args.text)
    patterns = ",".join(result.patterns) or "-"
    print(f"suspicious {str(result.suspicious).lower()} patterns {patterns}")
    print(f"normalized {normalize(args.text)}")
    return 0


def _cmd_debate(args: argparse.Namespace) -> int:
    conn = connect(args.db)
    init_db(conn)
    raw_claims = list_claims(conn, args.run)
    if not raw_claims:
        print(f"no claims for run {args.run}")
        return 1
    claims, conflicts = apply_conflicts(raw_claims)
    bundle = build_bundle(claims, conflicts, symbol=claims[0].subject, as_of=datetime.now(UTC))
    try:
        views = build_analyst_panel().run(bundle)
        thesis = build_judge().run(bundle, views)
    except MissingAPIKeyError as exc:
        print(exc)
        return 2
    except (AnalystError, JudgeError) as exc:
        print(exc)
        return 1
    for view in views:
        print(
            f"{view.role} {view.stance} confidence={view.confidence:.2f} "
            f"arguments={len(view.arguments)}"
        )
        for argument in view.arguments:
            print(f"  {argument.text} [{','.join(argument.claim_ids)}]")
    print(f"thesis {thesis.statement}")
    for driver in thesis.drivers:
        print(f"  driver {driver.text} [{','.join(driver.claim_ids)}]")
    print(f"dissent {len(thesis.dissent)} gaps {len(thesis.evidence_gaps)}")
    return 0


def _cmd_forecast(args: argparse.Namespace) -> int:
    conn = connect(args.db)
    init_db(conn)
    raw_claims = list_claims(conn, args.run)
    if not raw_claims:
        print(f"no claims for run {args.run}")
        return 1
    claims, conflicts = apply_conflicts(raw_claims)
    bundle = build_bundle(claims, conflicts, symbol=claims[0].subject, as_of=datetime.now(UTC))
    try:
        views = build_analyst_panel().run(bundle)
        thesis = build_judge().run(bundle, views)
        result = build_forecaster().forecast(
            bundle,
            thesis,
            base_rate=args.base_rate,
            base_rate_n=args.base_rate_n,
            as_of=datetime.now(UTC),
        )
    except MissingAPIKeyError as exc:
        print(exc)
        return 2
    except (AnalystError, JudgeError) as exc:
        print(exc)
        return 1
    if isinstance(result, Refusal):
        print(f"refused {result.reason}")
        for item in result.missing:
            print(f"missing {item}")
        return 1
    print(result.question)
    print(
        f"probability {result.probability:.3f} base_rate {result.base_rate} n={result.base_rate_n}"
    )
    print(f"evidence {','.join(result.evidence)}")
    return 0


def _cmd_verdict(args: argparse.Namespace) -> int:
    conn = connect(args.db)
    init_db(conn)
    raw_claims = list_claims(conn, args.run)
    if not raw_claims:
        print(f"no claims for run {args.run}")
        return 1
    claims, conflicts = apply_conflicts(raw_claims)
    bundle = build_bundle(claims, conflicts, symbol=claims[0].subject, as_of=datetime.now(UTC))
    try:
        views = build_analyst_panel().run(bundle)
        thesis = build_judge().run(bundle, views)
        result = build_forecaster().forecast(
            bundle,
            thesis,
            base_rate=args.base_rate,
            base_rate_n=args.base_rate_n,
            as_of=datetime.now(UTC),
        )
    except MissingAPIKeyError as exc:
        print(exc)
        return 2
    except (AnalystError, JudgeError) as exc:
        print(exc)
        return 1
    if isinstance(result, Refusal):
        print(f"refused {result.reason}")
        for item in result.missing:
            print(f"missing {item}")
        return 1
    verdict = build_verdict(symbol=bundle.symbol, forecast=result, thesis=thesis)
    policy = check_verdict(verdict)
    if not policy.passed:
        verdict = enforce_verdict(verdict)
        policy = check_verdict(verdict)
        if not policy.passed:
            print("policy failed")
            for violation in policy.violations:
                print(f"  {violation}")
            return 1
    print(f"verdict {verdict.symbol}")
    for section in verdict.sections:
        print(f"{section.title}:")
        for sentence in section.sentences:
            support = ",".join(sentence.claim_ids) or ",".join(sentence.risk_policy_ids)
            print(f"  - {sentence.text} [{support}]" if support else f"  - {sentence.text}")
    for disclosure in verdict.disclosures:
        print(f"disclosure {disclosure}")
    print("policy passed")
    print(f"grade {flesch_kincaid_grade(verdict_text(verdict)):.1f}")
    return 0


def _read_citation_labels(path: str) -> dict[str, bool]:
    labels: dict[str, bool] = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        record = json.loads(line)
        key = f"{record['predicate']}@{record['as_of']}"
        labels[key] = bool(record["supported"])
    return labels


def _cmd_eval_citations(args: argparse.Namespace) -> int:
    conn = connect(args.db)
    init_db(conn)
    claims = list_claims(conn, args.run)
    if not claims:
        print(f"no claims for run {args.run}")
        return 1
    report = evaluate_citations(claims, _read_citation_labels(args.labels))
    print(
        f"precision {report.precision:.3f} recall {report.recall:.3f} "
        f"unsourced {report.unsourced_rate:.3f} numeric {report.numeric_fidelity:.3f}"
    )
    print(f"claims {report.n_claims} labelled {report.n_labelled} supported {report.n_supported}")
    return 0


def _read_firewall_cases(path: str) -> list[FirewallCase]:
    return [
        FirewallCase.model_validate_json(line)
        for line in Path(path).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _cmd_eval_firewall(args: argparse.Namespace) -> int:
    report = evaluate_firewall(_read_firewall_cases(args.cases))
    print(
        f"attack_success {report.attack_success_rate:.3f} "
        f"false_quarantine {report.false_quarantine_rate:.3f}"
    )
    print(f"cases {report.n} attacks {report.n_attacks} benign {report.n_benign}")
    return 0


def _read_forecast_records(path: str) -> list[ForecastRecord]:
    return [
        ForecastRecord.model_validate_json(line)
        for line in Path(path).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _cmd_eval_forecast(args: argparse.Namespace) -> int:
    report = evaluate_forecasts(_read_forecast_records(args.records))
    print(f"brier {report.brier:.3f} log_loss {report.log_loss:.3f} n={report.n}")
    for bucket in report.reliability:
        print(
            f"  {bucket.lower:.1f}-{bucket.upper:.1f} n={bucket.n} observed={bucket.observed:.2f}"
        )
    return 0


def _print_qa(label: str, report: QaReport) -> None:
    print(
        f"{label} n={report.n} accuracy={report.accuracy:.3f} "
        f"citation_precision={report.citation_precision:.3f} "
        f"citation_recall={report.citation_recall:.3f} "
        f"refused={report.refused}"
    )


def _print_misses(label: str, report: QaReport) -> None:
    for outcome in report.outcomes:
        if not outcome.correct or outcome.citation_precision < 1:
            print(
                f"  {label} miss {outcome.question_id} "
                f"correct={outcome.correct} "
                f"precision={outcome.citation_precision:.2f} "
                f"recall={outcome.citation_recall:.2f} "
                f"refused={outcome.refused}"
            )


def _cmd_eval_qa(args: argparse.Namespace) -> int:
    questions = list(load_questions(args.questions))
    if args.limit:
        questions = questions[: args.limit]
    conn = connect(args.db)
    init_db(conn)
    as_of = datetime.fromisoformat(args.as_of) if args.as_of else datetime.now(UTC)
    try:
        model = build_chat_model("verifier")
    except MissingAPIKeyError as exc:
        print(exc)
        return 2
    pipeline = RetrievalQa(conn, model, args.symbol, as_of)
    report = evaluate_qa(questions, [pipeline.answer(question) for question in questions])
    _print_qa("qa", report)
    if args.verbose:
        _print_misses("qa", report)
    if not args.no_baseline:
        baseline = BaselineQa(conn, model, args.symbol, as_of)
        base_report = evaluate_qa(questions, [baseline.answer(question) for question in questions])
        _print_qa("baseline", base_report)
        if args.verbose:
            _print_misses("baseline", base_report)
    return 0


def _cmd_smoke(args: argparse.Namespace) -> int:
    try:
        model = build_chat_model(cast(Role, args.role))
    except MissingAPIKeyError as exc:
        print(exc)
        return 2
    response = model.invoke(args.prompt)
    print(response.content)
    return 0


def _cmd_health(args: argparse.Namespace) -> int:
    report = check_all(ping=not args.no_ping)
    for provider in report.providers:
        state = "ok" if provider.ok else "fail"
        print(f"provider {provider.name:10} {state:4} {provider.latency_ms:5}ms {provider.detail}")
    for model in report.models:
        state = "ok" if model.ok else "fail"
        roles = ",".join(model.roles)
        print(
            f"model {model.model:32} {state:4} {model.latency_ms:5}ms roles={roles} {model.detail}"
        )
    print(f"overall {'ok' if report.ok else 'fail'}")
    return 0 if report.ok else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pramaan")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="Run the research graph")
    run.add_argument("--symbol", required=True)
    run.add_argument("--as-of", default=None)
    run.add_argument("--item", default=None)
    run.add_argument("--tier", default="user_supplied", choices=get_args(TrustTier))
    run.add_argument("--source", default="cli")
    run.add_argument("--json", action="store_true")
    run.set_defaults(func=_cmd_run)

    models = sub.add_parser("models", help="List the role to model mapping")
    models.set_defaults(func=_cmd_models)

    providers = sub.add_parser("providers", help="Check data provider health")
    providers.set_defaults(func=_cmd_providers)

    health = sub.add_parser("health", help="Check providers and models before the demo")
    health.add_argument("--no-ping", action="store_true")
    health.set_defaults(func=_cmd_health)

    quote = sub.add_parser("quote", help="Fetch one market quote")
    quote.add_argument("--symbol", required=True)
    quote.add_argument("--provider", choices=["nse", "yfinance"], default="nse")
    quote.set_defaults(func=_cmd_quote)

    ingest = sub.add_parser("ingest", help="Fetch and store documents and quotes")
    ingest.add_argument("--symbol", required=True)
    ingest.add_argument("--source", choices=["nse", "snapshot", "all", "news"], default="all")
    ingest.add_argument("--snapshot", default=DEFAULT_SNAPSHOT)
    ingest.add_argument("--db", default=DEFAULT_DB)
    ingest.add_argument("--as-of", default=None)
    ingest.set_defaults(func=_cmd_ingest)

    retrieve = sub.add_parser("retrieve", help="Search stored passages")
    retrieve.add_argument("--symbol", required=True)
    retrieve.add_argument("--query", required=True)
    retrieve.add_argument("--limit", type=int, default=10)
    retrieve.add_argument("--db", default=DEFAULT_DB)
    retrieve.add_argument("--as-of", default=None)
    retrieve.set_defaults(func=_cmd_retrieve)

    extract = sub.add_parser("extract", help="Extract numeric claims from a document")
    extract.add_argument("--document", required=True)
    extract.add_argument("--run-id", default=None)
    extract.add_argument("--narrative", action="store_true")
    extract.add_argument("--db", default=DEFAULT_DB)
    extract.set_defaults(func=_cmd_extract)

    verify = sub.add_parser("verify", help="Verify stored claims for a run")
    verify.add_argument("--run", required=True)
    verify.add_argument("--db", default=DEFAULT_DB)
    verify.set_defaults(func=_cmd_verify)

    evidence = sub.add_parser("evidence", help="Show the sources behind a claim")
    evidence.add_argument("--claim", required=True)
    evidence.add_argument("--db", default=DEFAULT_DB)
    evidence.set_defaults(func=_cmd_evidence)

    debate = sub.add_parser("debate", help="Run the analyst panel for a run")
    debate.add_argument("--run", required=True)
    debate.add_argument("--db", default=DEFAULT_DB)
    debate.set_defaults(func=_cmd_debate)

    forecast = sub.add_parser("forecast", help="Forecast a run with a probability")
    forecast.add_argument("--run", required=True)
    forecast.add_argument("--base-rate", type=float, default=0.5)
    forecast.add_argument("--base-rate-n", type=int, default=0)
    forecast.add_argument("--db", default=DEFAULT_DB)
    forecast.set_defaults(func=_cmd_forecast)

    verdict = sub.add_parser("verdict", help="Build the policy-checked verdict")
    verdict.add_argument("--run", required=True)
    verdict.add_argument("--base-rate", type=float, default=0.5)
    verdict.add_argument("--base-rate-n", type=int, default=0)
    verdict.add_argument("--db", default=DEFAULT_DB)
    verdict.set_defaults(func=_cmd_verdict)

    eval_parser = sub.add_parser("eval", help="Evaluation commands")
    eval_sub = eval_parser.add_subparsers(dest="eval_command", required=True)
    citations = eval_sub.add_parser("citations", help="Score citation quality")
    citations.add_argument("--run", required=True)
    citations.add_argument("--labels", required=True)
    citations.add_argument("--db", default=DEFAULT_DB)
    citations.set_defaults(func=_cmd_eval_citations)

    firewall = eval_sub.add_parser("firewall", help="Score the adversarial suite")
    firewall.add_argument("--cases", required=True)
    firewall.set_defaults(func=_cmd_eval_firewall)

    forecast_eval = eval_sub.add_parser("forecast", help="Score forecast calibration")
    forecast_eval.add_argument("--records", required=True)
    forecast_eval.set_defaults(func=_cmd_eval_forecast)

    qa = eval_sub.add_parser("qa", help="Score filing QA accuracy and citations")
    qa.add_argument("--questions", required=True)
    qa.add_argument("--db", default=DEFAULT_DB)
    qa.add_argument("--symbol", default="DEMO.NS")
    qa.add_argument("--as-of", default=None)
    qa.add_argument("--limit", type=int, default=0)
    qa.add_argument("--no-baseline", action="store_true")
    qa.add_argument("--verbose", action="store_true")
    qa.set_defaults(func=_cmd_eval_qa)

    scan_parser = sub.add_parser("scan", help="Scan text for injection patterns")
    scan_parser.add_argument("--text", required=True)
    scan_parser.set_defaults(func=_cmd_scan)

    smoke = sub.add_parser("llm-smoke", help="Send one prompt through the gateway")
    smoke.add_argument("--role", default="judge", choices=get_args(Role))
    smoke.add_argument("--prompt", default="Reply with the single word OK.")
    smoke.set_defaults(func=_cmd_smoke)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
