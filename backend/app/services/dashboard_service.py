from collections import defaultdict
from datetime import datetime
from typing import Any
from uuid import UUID

from app.db.analytics_repo import AnalyticsRepository
from app.schemas.dashboard import (
    AnalyticsResponse,
    CategoryDistributionItem,
    OverviewKPIs,
    RecentActivityItem,
    RepositoryComparisonItem,
    SeverityCountItem,
    VulnerabilityTrendItem,
    WeeklyActivityItem,
)

_SEVERITIES = ("Critical", "High", "Medium", "Low", "Info")


def _select_deduplicated_scan_ids(scans: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return latest completed/partial scan per PR (for github_pr) plus completed sandbox scans."""
    completed = [s for s in scans if s.get("scan_status") in ("completed", "partial")]
    latest_per_pr: dict[tuple[str, int], dict[str, Any]] = {}
    selected: list[dict[str, Any]] = []

    # Input is already sorted newest-first (created_at DESC)
    for scan in completed:
        if scan.get("scan_type") == "github_pr":
            repo_id = str(scan.get("repository_id") or "")
            pr_num = scan.get("pr_number")
            if repo_id and isinstance(pr_num, int):
                key = (repo_id, pr_num)
                if key not in latest_per_pr:
                    latest_per_pr[key] = scan
                    selected.append(scan)
                continue
        selected.append(scan)
    return selected


def _deduplicate_findings(
    scans_by_id: dict[str, dict[str, Any]],
    findings: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    seen_pr_fingerprints: set[tuple[str, int, str]] = set()
    deduped: list[dict[str, Any]] = []

    for f in findings:
        scan = scans_by_id.get(str(f["scan_id"]))
        if not scan:
            continue
        if (
            scan.get("scan_type") == "github_pr"
            and scan.get("repository_id")
            and scan.get("pr_number")
        ):
            key = (str(scan["repository_id"]), int(scan["pr_number"]), str(f["fingerprint"]))
            if key in seen_pr_fingerprints:
                continue
            seen_pr_fingerprints.add(key)
        deduped.append(f)
    return deduped


class DashboardService:
    """Computes tenant-isolated KPIs, charts, and activity while separating PR vs Sandbox."""

    def __init__(self, repo: AnalyticsRepository) -> None:
        self._repo = repo

    def get_overview(
        self,
        user_id: UUID,
        *,
        scan_type: str = "github_pr",
    ) -> OverviewKPIs:
        all_scans = self._repo.fetch_user_scans(user_id)
        gemini_ok, repos = self._repo.fetch_user_config_and_repos(user_id)

        completed_all = [s for s in all_scans if s.get("scan_status") in ("completed", "partial")]
        completed_pr = [s for s in completed_all if s.get("scan_type") == "github_pr"]
        completed_sandbox = [s for s in completed_all if s.get("scan_type") == "sandbox"]

        unique_prs = {
            (str(s["repository_id"]), int(s["pr_number"]))
            for s in completed_pr
            if s.get("repository_id") and isinstance(s.get("pr_number"), int)
        }

        target_scans = (
            completed_pr
            if scan_type == "github_pr"
            else completed_sandbox
            if scan_type == "sandbox"
            else completed_all
        )
        deduped_scans = _select_deduplicated_scan_ids(target_scans)
        scans_by_id = {str(s["id"]): s for s in deduped_scans}
        raw_findings = self._repo.fetch_user_findings_for_scans(user_id, list(scans_by_id.keys()))
        deduped_findings = _deduplicate_findings(scans_by_id, raw_findings)

        critical_count = sum(1 for f in deduped_findings if f.get("severity") == "Critical")
        latencies = [
            int(s["processing_duration_ms"])
            for s in target_scans
            if isinstance(s.get("processing_duration_ms"), int)
        ]
        avg_latency = round(sum(latencies) / len(latencies), 1) if latencies else None
        total_tokens_saved = sum(
            max(0, int(s["tokens_saved"]))
            for s in target_scans
            if isinstance(s.get("tokens_saved"), int)
        )
        monitored_repos = sum(1 for r in repos if r.get("monitoring_enabled"))

        return OverviewKPIs(
            total_prs_scanned=len(unique_prs),
            total_pr_scan_runs=len(completed_pr),
            total_sandbox_scans=len(completed_sandbox),
            total_vulnerabilities=len(deduped_findings),
            critical_vulnerabilities=critical_count,
            repositories_connected=monitored_repos,
            total_repositories=len(repos),
            avg_scan_latency_ms=avg_latency,
            total_tokens_saved=total_tokens_saved,
            gemini_configured=gemini_ok,
            github_connected=len(repos) > 0,
        )

    def get_analytics(
        self,
        user_id: UUID,
        *,
        scan_type: str = "all",
        repository_id: UUID | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> AnalyticsResponse:
        scans = self._repo.fetch_user_scans(
            user_id,
            scan_type=scan_type,
            repository_id=repository_id,
            date_from=date_from,
            date_to=date_to,
        )
        completed = [s for s in scans if s.get("scan_status") in ("completed", "partial")]
        deduped_scans = _select_deduplicated_scan_ids(completed)
        scans_by_id = {str(s["id"]): s for s in deduped_scans}
        raw_findings = self._repo.fetch_user_findings_for_scans(user_id, list(scans_by_id.keys()))
        findings = _deduplicate_findings(scans_by_id, raw_findings)

        sev_counts: dict[str, int] = dict.fromkeys(_SEVERITIES, 0)
        cat_counts: dict[str, int] = defaultdict(int)
        trend_by_day: dict[str, dict[str, int]] = defaultdict(
            lambda: {"critical": 0, "high": 0, "medium": 0, "low": 0, "info": 0}
        )
        findings_per_repo: dict[str, dict[str, int]] = defaultdict(
            lambda: {"total_findings": 0, "critical_count": 0}
        )

        for f in findings:
            sev = str(f.get("severity", "Info"))
            if sev in sev_counts:
                sev_counts[sev] += 1
            cat_counts[str(f.get("category", "Other"))] += 1

            created = str(f.get("created_at", ""))[:10]
            if created:
                sev_key = sev.lower()
                if sev_key in trend_by_day[created]:
                    trend_by_day[created][sev_key] += 1

            scan = scans_by_id.get(str(f["scan_id"]))
            if scan and scan.get("repository_id"):
                rid = str(scan["repository_id"])
                findings_per_repo[rid]["total_findings"] += 1
                if sev == "Critical":
                    findings_per_repo[rid]["critical_count"] += 1

        weekly: dict[str, dict[str, int]] = defaultdict(lambda: {"pr_scans": 0, "sandbox_scans": 0})
        repo_scans: dict[str, tuple[str, int]] = {}
        for scan in completed:
            dt = datetime.fromisoformat(str(scan["created_at"]).replace("Z", "+00:00"))
            week_start = (
                dt.date().fromisocalendar(dt.isocalendar()[0], dt.isocalendar()[1], 1).isoformat()
            )
            if scan.get("scan_type") == "github_pr":
                weekly[week_start]["pr_scans"] += 1
            else:
                weekly[week_start]["sandbox_scans"] += 1

            raw_rid = scan.get("repository_id")
            if raw_rid:
                rid_str = str(raw_rid)
                rname = str(scan.get("repository_name") or "Repository")
                prev_count = repo_scans.get(rid_str, (rname, 0))[1]
                repo_scans[rid_str] = (rname, prev_count + 1)

        return AnalyticsResponse(
            severity_distribution=[
                SeverityCountItem(severity=sev, count=sev_counts[sev]) for sev in _SEVERITIES
            ],
            weekly_activity=[
                WeeklyActivityItem(
                    week_start=wk,
                    pr_scans=vals["pr_scans"],
                    sandbox_scans=vals["sandbox_scans"],
                )
                for wk, vals in sorted(weekly.items())
            ],
            vulnerabilities_over_time=[
                VulnerabilityTrendItem(date=day, **vals)
                for day, vals in sorted(trend_by_day.items())
            ],
            repository_comparison=[
                RepositoryComparisonItem(
                    repository_id=UUID(rid),
                    repository_name=rname,
                    total_scans=scan_cnt,
                    total_findings=findings_per_repo[rid]["total_findings"],
                    critical_count=findings_per_repo[rid]["critical_count"],
                )
                for rid, (rname, scan_cnt) in repo_scans.items()
            ],
            category_distribution=[
                CategoryDistributionItem(category=cat, count=cnt)
                for cat, cnt in sorted(cat_counts.items(), key=lambda x: x[1], reverse=True)
            ],
        )

    def get_recent_activity(self, user_id: UUID, *, limit: int = 10) -> list[RecentActivityItem]:
        scans = self._repo.fetch_user_scans(user_id)[:limit]
        return [
            RecentActivityItem(
                scan_id=UUID(str(s["id"])),
                scan_type=str(s["scan_type"]),
                repository_name=s.get("repository_name"),
                language=s.get("language"),
                pr_number=s.get("pr_number"),
                scan_status=str(s["scan_status"]),
                total_findings=int(s.get("total_findings") or 0),
                tokens_saved=max(0, int(s.get("tokens_saved") or 0)),
                processing_duration_ms=(
                    int(s["processing_duration_ms"])
                    if isinstance(s.get("processing_duration_ms"), int)
                    else None
                ),
                highest_severity=s.get("highest_severity"),
                review_url=s.get("review_url"),
                created_at=s["created_at"],
            )
            for s in scans
        ]
