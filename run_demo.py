from __future__ import annotations

import json
import re
import subprocess  # nosec B404
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))

from app.services.runtime_service import RuntimeService  # noqa: E402
from app.simulation import SimulationLab  # noqa: E402
from app.storage import Database  # noqa: E402


def line(title: str, value: object) -> None:
    print(f"  {title:<36} {value}")


def run_automated_tests() -> dict[str, int | str]:
    # The interpreter and all arguments are fixed, and shell execution is disabled.
    completed = subprocess.run(  # nosec B603
        [sys.executable, "-m", "pytest"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    output = "\n".join(part for part in (completed.stdout, completed.stderr) if part)

    def count(label: str) -> int:
        match = re.search(rf"(\d+) {label}", output)
        return int(match.group(1)) if match else 0

    failed = count("failed")
    if completed.returncode and failed == 0:
        failed = 1
    return {
        "status": "PASS" if completed.returncode == 0 else "FAIL",
        "passed": count("passed"),
        "failed": failed,
        "skipped": count("skipped"),
        "exit_code": completed.returncode,
        "failure_output": output[-4000:] if completed.returncode else "",
    }


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    database = Database(ROOT / "radiuslock.db")
    runtime = RuntimeService(database)
    lab = SimulationLab(runtime)
    print("\nRadiusLock — Controlled Authority Validation Demo")
    print("=" * 61)
    print("Running safe, deterministic simulation. No exploit or real target is used.\n")
    result = lab.run("all", reset=True, benchmark_iterations=1000)
    authority = result["authority_contraction"]
    continuity = result["service_continuity"]
    prevention = result["pre_execution_enforcement"]
    impact = result["immediate_impact_protection"]
    performance = result["enforcement_performance"]
    automated_tests = run_automated_tests()
    result["automated_tests"] = automated_tests

    print("1. Adaptive Capability Contraction")
    line("Capabilities before → after", f"{authority['capabilities_before']} → {authority['capabilities_after']}")
    line("Authority reduction", f"{authority['authority_reduction_percent']}%")
    line("Blast-radius reduction", f"{authority['blast_radius_reduction_percent']}%")
    line("Removed authority executed", authority["removed_authority_reached_protected_resource"])
    line("Result", f"[{authority['status']}]")

    print("\n2. Verified Service Continuity")
    line("Core requests after contraction", f"{continuity['successful_after_contraction']}/{continuity['core_requests_tested']}")
    line("Availability", f"{continuity['availability_percent']}%")
    line("Error rate / average latency", f"{continuity['error_rate_percent']}% / {continuity['average_latency_ms']} ms")
    line("Result", f"[{continuity['status']}]")

    print("\n3. Pre-Execution BRΔ Enforcement")
    identity = prevention["identity_admin"]
    line("identity.admin.assume BRΔ", f"+{identity['br_delta']}")
    line("Decision", identity["decision"])
    line("Uncontrolled expansions prevented", f"{prevention['uncontrolled_expansions_prevented']}/{prevention['dangerous_capability_requests']}")
    line("Blocked / reduced", f"{prevention['blocked_before_acquisition']} / {prevention['restricted_before_unrestricted_acquisition']}")
    line("Capability acquired", identity["acquired"])
    line("Evidence", prevention["statement"])
    line("Result", f"[{prevention['status']}]")

    print("\n4. Immediate Impact Context")
    normal_impact = impact["normal_operation"]
    mass_impact = impact["mass_operation"]
    line("Existing capability", mass_impact["capability"])
    line("Normal operation", f"{normal_impact['impact_level']} / {normal_impact['decision']}")
    line("Mass operation BRΔ", mass_impact["br_delta"])
    line("Mass operation impact", f"{mass_impact['impact_level']} ({mass_impact['impact_score']})")
    line("Mass operation decision", mass_impact["decision"])
    line("Protected operation executed", mass_impact["protected_resource_executed"])
    line("Result", f"[{impact['status']}]")

    print("\n5. Enforcement Performance")
    line("P50 / P95 / P99", f"{performance['p50_ms']} / {performance['p95_ms']} / {performance['p99_ms']} ms")
    line("Throughput", f"{performance['throughput_per_second']} decisions/s")
    line("Peak benchmark memory", f"{performance['peak_memory_kib']} KiB")
    line("Estimated CPU overhead", f"{performance['estimated_cpu_overhead_ms']} ms / {performance['iterations']} decisions")
    line("False contractions / allows", f"{performance['false_contractions']} / {performance['false_allows']}")
    line("Result", f"[{performance['status']}]")

    print("\nRadiusLock Validation")
    line("Authority Contraction", authority["status"])
    line("Authority Reduction", f"{authority['authority_reduction_percent']}%")
    line("Service Continuity", continuity["status"])
    line("Availability", f"{continuity['availability_percent']}%")
    line("Pre-Execution BRΔ Enforcement", prevention["status"])
    line(
        "Blocked before acquisition",
        f"{prevention['blocked_before_acquisition']}/{prevention['denied_requests']}",
    )
    line("Immediate Impact Protection", impact["status"])
    line("P50", f"{performance['p50_ms']} ms")
    line("P95", f"{performance['p95_ms']} ms")
    line("P99", f"{performance['p99_ms']} ms")
    line(
        "Automated Tests",
        f"{automated_tests['passed']} passed / {automated_tests['failed']} failed / "
        f"{automated_tests['skipped']} skipped",
    )

    print("\n" + "=" * 61)
    overall = "PASS" if result["status"] == "PASS" and automated_tests["status"] == "PASS" else "FAIL"
    print(f"OVERALL: [{overall}]")
    print("Evidence saved in SQLite and available through GET /api/validation.")
    if automated_tests["failure_output"]:
        print("\nAutomated test failure output:")
        print(automated_tests["failure_output"])
    if "--json" in sys.argv:
        print(json.dumps(result, indent=2, default=str))
    return 0 if overall == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
