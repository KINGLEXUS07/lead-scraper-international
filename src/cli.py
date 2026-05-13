import argparse
import asyncio
import os

from src.human_behavior import should_stop_for_daily_limit
from src.google_maps import (
    crawl_google_maps_query,
    discover_google_maps_candidates,
    google_maps_queries_from_config,
    google_maps_query_meta,
)
from src.session_runner import check_sessions
from src.settings import load_settings
from src.storage import LeadStore


def format_session_results(results: list[dict]) -> str:
    lines = []
    for result in results:
        line = f"{result['platform']}: {result['state']} {result['url']}"
        if result.get("error"):
            line = f"{line} | {result['error']}"
        lines.append(line)
    return "\n".join(lines)


def format_discovery_result(result: dict, label: str = "facebook_search") -> str:
    line = (
        f"{label}: found={result['found']} "
        f"saved={result['saved']} query={result['query']}"
    )
    if result.get("error"):
        line = f"{line} | {result['error']}"
    return line


def format_discovery_results(
    results: list[dict],
    label: str = "facebook_search_batch",
) -> str:
    found = sum(result.get("found", 0) for result in results)
    saved = sum(result.get("saved", 0) for result in results)
    return f"{label}: queries={len(results)} found={found} saved={saved}"


def format_enrichment_results(results: list[dict], label: str = "facebook_enrich") -> str:
    enriched = sum(1 for result in results if result.get("status") == "enriched")
    saved = sum(1 for result in results if result.get("saved"))
    return f"{label}: total={len(results)} enriched={enriched} saved={saved}"


def format_export_result(rows: int, path: str) -> str:
    return f"export_csv: rows={rows} path={path}"


def should_stop_for_action_limit(actions_today: int, policy) -> bool:
    return should_stop_for_daily_limit(actions_today, policy.daily_action_limit)


def run(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="bot-scraper")
    parser.add_argument(
        "command",
        nargs="?",
        choices=(
            "status",
            "check-sessions",
            "discover-maps",
            "discover-maps-batch",
            "crawl-maps",
            "crawl-maps-batch",
            "export-csv",
            "export-maps-csv",
        ),
        default="status",
    )
    parser.add_argument("--query", default="restaurant Cocody")
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--db", default="data/leads.sqlite")
    parser.add_argument("--no-proxy", action="store_true")
    args = parser.parse_args(argv)

    if args.no_proxy:
        os.environ["DISABLE_BRIGHTDATA_PROXY"] = "1"

    settings = load_settings(args.config)

    if args.command == "check-sessions":
        results = asyncio.run(check_sessions(settings))
        print(format_session_results(results))
        return 0

    store = LeadStore(args.db)
    if args.command.startswith(("discover-", "enrich-")):
        if should_stop_for_action_limit(store.count_actions_today(), settings_to_policy(settings)):
            print("stopped: daily_action_limit reached")
            return 0

    if args.command == "discover-maps":
        result = asyncio.run(
            discover_google_maps_candidates(
                settings=settings,
                store=store,
                query=args.query,
                limit=args.limit,
            )
        )
        print(format_discovery_result(result, label="google_maps"))
        return 0

    if args.command == "discover-maps-batch":
        queries = google_maps_queries_from_config(settings.config)
        results = []
        for query in queries:
            results.append(
                asyncio.run(
                    discover_google_maps_candidates(
                        settings=settings,
                        store=store,
                        query=query,
                        limit=args.limit,
                    )
                )
            )
        print(format_discovery_results(results, label="google_maps_batch"))
        return 0

    if args.command == "crawl-maps":
        result = asyncio.run(
            crawl_google_maps_query(
                settings=settings,
                store=store,
                query=args.query,
                limit=args.limit,
            )
        )
        print(format_discovery_result(result, label="google_maps_crawl"))
        print(f"maps_businesses: {store.count_maps_businesses()}")
        return 0

    if args.command == "crawl-maps-batch":
        queries = google_maps_queries_from_config(settings.config)
        results = []
        for query in queries:
            meta = google_maps_query_meta(query, settings.config)
            print(f"crawl_maps: query={query} sector={meta.get('sector')} zone={meta.get('zone')}")
            results.append(
                asyncio.run(
                    crawl_google_maps_query(
                        settings=settings,
                        store=store,
                        query=query,
                        limit=args.limit,
                    )
                )
            )
        print(format_discovery_results(results, label="google_maps_crawl_batch"))
        print(f"maps_businesses: {store.count_maps_businesses()}")
        return 0

    if args.command == "export-csv":
        output_path = "data/exports/leads.csv"
        rows = store.export_csv(output_path)
        print(format_export_result(rows, output_path))
        return 0

    if args.command == "export-maps-csv":
        output_path = "data/exports/maps_businesses.csv"
        rows = store.export_maps_businesses_csv(output_path)
        print(format_export_result(rows, output_path))
        return 0

    print(f"Country: {settings.country}")
    print(f"Bright Data proxy configured: {settings.brightdata is not None}")
    print(f"Legacy social leads: {store.count_leads()}")
    print(f"Maps businesses: {store.count_maps_businesses()}")
    print(f"Pending maps candidates: {len(store.next_candidates(source='google_maps', limit=100))}")
    return 0


def settings_to_policy(settings):
    from src.human_behavior import HumanBehaviorPolicy

    config = settings.config.get("human_behavior", {})
    return HumanBehaviorPolicy(
        action_delay_sec=tuple(config.get("action_delay_sec", (2, 6))),
        profile_delay_sec=tuple(config.get("profile_delay_sec", (15, 35))),
        scroll_steps=tuple(config.get("scroll_steps", (2, 5))),
        scroll_px=tuple(config.get("scroll_px", (250, 900))),
        daily_action_limit=int(config.get("daily_action_limit", 120)),
        work_start_hour=int(config.get("work_start_hour", 8)),
        work_end_hour=int(config.get("work_end_hour", 21)),
    )
