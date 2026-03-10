#!/usr/bin/env python3
"""
JMeter Result Comparator v2.0 — So sanh ket qua JMeter tu folder hoac files.

Mode 1 — Folder scan (MỚI):
  jmeter_compare.py /path/to/results/
  → Auto-detect tat ca .csv, .jtl trong folder
  → Auto-generate HTML report vao cung folder

Mode 2 — Explicit files:
  jmeter_compare.py file1.csv file2.csv [file3.csv ...]

Ho tro:
  - JMeter CSV output (.csv / .jtl CSV mode)
  - JMeter XML/JTL output (.jtl XML mode)
  - Tu dong detect format (CSV vs XML)
  - Tu dong skip file khong phai JMeter output (HTML report, dashboard, ...)

Requires: Python 3.8+ (no external dependencies)
Works on: Windows + Linux

Author: Quine (Javis Team)
Version: 2.0.0
"""

import csv
import sys
import os
import re
import argparse
import statistics
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

VERSION = "2.0.0"

# Fix Windows console encoding
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# Enable VT100 on Windows 10+
if sys.platform == "win32":
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)
    except Exception:
        pass

# ANSI colors
SUPPORTS_COLOR = (
    sys.platform != "win32"
    or "WT_SESSION" in os.environ
    or "TERM_PROGRAM" in os.environ
    or os.environ.get("ANSICON")
    or os.environ.get("VIRTUAL_ENV")
)


class C:
    """ANSI color codes."""
    RESET   = "\033[0m"  if SUPPORTS_COLOR else ""
    BOLD    = "\033[1m"  if SUPPORTS_COLOR else ""
    RED     = "\033[91m" if SUPPORTS_COLOR else ""
    GREEN   = "\033[92m" if SUPPORTS_COLOR else ""
    YELLOW  = "\033[93m" if SUPPORTS_COLOR else ""
    BLUE    = "\033[94m" if SUPPORTS_COLOR else ""
    CYAN    = "\033[96m" if SUPPORTS_COLOR else ""
    DIM     = "\033[2m"  if SUPPORTS_COLOR else ""


JMETER_CSV_REQUIRED_HEADERS = {"timestamp", "elapsed", "label", "success"}
JMETER_EXTENSIONS = {".csv", ".jtl"}


class SampleRow(NamedTuple):
    """Parsed row from JMeter output."""
    timestamp: int
    elapsed: int
    label: str
    success: bool
    bytes_recv: int
    bytes_sent: int
    latency: int
    connect: int


# ---------------------------------------------------------------------------
# File detection & scanning
# ---------------------------------------------------------------------------

def detect_format(filepath: str) -> str | None:
    """Detect: 'csv', 'xml', or None (not JMeter)."""
    try:
        with open(filepath, "r", encoding="utf-8-sig", errors="replace") as f:
            first_line = f.readline(1024).strip()
    except (OSError, PermissionError):
        return None

    if not first_line:
        return None

    # XML/JTL
    if first_line.startswith("<?xml") or first_line.startswith("<testResults"):
        return "xml"

    # CSV — verify has JMeter headers
    headers_lower = {h.strip().lower() for h in first_line.split(",")}
    if JMETER_CSV_REQUIRED_HEADERS.issubset(headers_lower):
        return "csv"

    return None


def is_jmeter_html_report(filepath: str) -> bool:
    """Check if file is a JMeter HTML dashboard (skip it)."""
    name = os.path.basename(filepath).lower()
    if name.endswith(".html") or name.endswith(".htm"):
        return True
    return False


def scan_folder(folder: str, recursive: bool = False) -> list[tuple[str, str]]:
    """
    Scan folder for JMeter result files.
    Returns list of (filepath, detected_format).
    Sorted by filename for consistent ordering.
    """
    found = []

    if recursive:
        walker = os.walk(folder)
    else:
        walker = [(folder, [], os.listdir(folder))]

    for dirpath, _, filenames in walker:
        for fname in sorted(filenames):
            fpath = os.path.join(dirpath, fname)
            if not os.path.isfile(fpath):
                continue

            ext = os.path.splitext(fname)[1].lower()
            if ext not in JMETER_EXTENSIONS:
                continue

            fmt = detect_format(fpath)
            if fmt is not None:
                found.append((fpath, fmt))

    return found


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------

def parse_csv(filepath: str) -> list[SampleRow]:
    """Parse JMeter CSV output."""
    rows = []
    with open(filepath, "r", encoding="utf-8-sig", errors="replace", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames:
            field_map = {fn.lower().strip(): fn for fn in reader.fieldnames}
        else:
            raise ValueError(f"Empty CSV or no header: {filepath}")

        def get(row, *keys):
            for k in keys:
                fn = field_map.get(k.lower())
                if fn and row.get(fn):
                    return row[fn].strip()
            return ""

        for row in reader:
            try:
                ts = int(get(row, "timeStamp", "timestamp") or 0)
                elapsed = int(get(row, "elapsed") or 0)
                label = get(row, "label") or "Unknown"
                success_str = get(row, "success").lower()
                success = success_str in ("true", "1", "yes")
                bytes_recv = int(get(row, "bytes") or 0)
                bytes_sent = int(get(row, "sentBytes", "sent_bytes") or 0)
                latency = int(get(row, "Latency", "latency") or 0)
                connect = int(get(row, "Connect", "connect") or 0)
                rows.append(SampleRow(ts, elapsed, label, success, bytes_recv, bytes_sent, latency, connect))
            except (ValueError, KeyError):
                continue
    return rows


def parse_xml(filepath: str) -> list[SampleRow]:
    """Parse JMeter XML/JTL output."""
    rows = []
    try:
        tree = ET.parse(filepath)
        root = tree.getroot()
        for sample in root.iter():
            if sample.tag in ("httpSample", "sample"):
                try:
                    rows.append(SampleRow(
                        timestamp=int(sample.get("ts", 0)),
                        elapsed=int(sample.get("t", 0)),
                        label=sample.get("lb", "Unknown"),
                        success=sample.get("s", "false").lower() in ("true", "1"),
                        bytes_recv=int(sample.get("by", 0)),
                        bytes_sent=int(sample.get("sby", 0)),
                        latency=int(sample.get("lt", 0)),
                        connect=int(sample.get("ct", 0)),
                    ))
                except (ValueError, TypeError):
                    continue
    except ET.ParseError:
        # Fallback: iterative parse for large/malformed files
        for event, elem in ET.iterparse(filepath, events=("end",)):
            if elem.tag in ("httpSample", "sample"):
                try:
                    rows.append(SampleRow(
                        timestamp=int(elem.get("ts", 0)),
                        elapsed=int(elem.get("t", 0)),
                        label=elem.get("lb", "Unknown"),
                        success=elem.get("s", "false").lower() in ("true", "1"),
                        bytes_recv=int(elem.get("by", 0)),
                        bytes_sent=int(elem.get("sby", 0)),
                        latency=int(elem.get("lt", 0)),
                        connect=int(elem.get("ct", 0)),
                    ))
                except (ValueError, TypeError):
                    continue
                elem.clear()
    return rows


def parse_file(filepath: str) -> list[SampleRow]:
    """Auto-detect format and parse."""
    fmt = detect_format(filepath)
    if fmt == "xml":
        return parse_xml(filepath)
    elif fmt == "csv":
        return parse_csv(filepath)
    return []


# ---------------------------------------------------------------------------
# Metrics calculation
# ---------------------------------------------------------------------------

class Metrics:
    """Calculated metrics for a set of samples."""

    def __init__(self, label: str, samples: list[SampleRow], apdex_t: int = 500):
        self.label = label
        self.total = len(samples)
        self.errors = sum(1 for s in samples if not s.success)
        self.error_rate = (self.errors / self.total * 100) if self.total > 0 else 0.0

        elapsed_list = [s.elapsed for s in samples]
        latency_list = [s.latency for s in samples]

        if elapsed_list:
            self.avg = statistics.mean(elapsed_list)
            self.median = statistics.median(elapsed_list)
            self.min = min(elapsed_list)
            self.max = max(elapsed_list)
            self.stdev = statistics.stdev(elapsed_list) if len(elapsed_list) > 1 else 0.0
            sorted_e = sorted(elapsed_list)
            self.p90 = self._percentile(sorted_e, 90)
            self.p95 = self._percentile(sorted_e, 95)
            self.p99 = self._percentile(sorted_e, 99)
            self.avg_latency = statistics.mean(latency_list) if latency_list else 0.0
        else:
            self.avg = self.median = self.min = self.max = self.stdev = 0.0
            self.p90 = self.p95 = self.p99 = self.avg_latency = 0.0

        # Throughput
        if samples and len(samples) > 1:
            ts_list = [s.timestamp for s in samples]
            duration_ms = max(ts_list) - min(ts_list)
            if duration_ms > 0:
                self.throughput = self.total / (duration_ms / 1000.0)
                self.duration_s = duration_ms / 1000.0
            else:
                self.throughput = float(self.total)
                self.duration_s = 0.0
        else:
            self.throughput = 0.0
            self.duration_s = 0.0

        # Bandwidth
        total_bytes_recv = sum(s.bytes_recv for s in samples)
        total_bytes_sent = sum(s.bytes_sent for s in samples)
        if self.duration_s > 0:
            self.bandwidth_recv_kbs = (total_bytes_recv / 1024.0) / self.duration_s
            self.bandwidth_sent_kbs = (total_bytes_sent / 1024.0) / self.duration_s
        else:
            self.bandwidth_recv_kbs = 0.0
            self.bandwidth_sent_kbs = 0.0

        # Apdex Score
        satisfied = sum(1 for e in elapsed_list if e <= apdex_t)
        tolerating = sum(1 for e in elapsed_list if apdex_t < e <= 4 * apdex_t)
        self.apdex = (satisfied + tolerating / 2.0) / self.total if self.total > 0 else 0.0
        self.apdex_t = apdex_t

    @staticmethod
    def _percentile(sorted_data: list, pct: float) -> float:
        n = len(sorted_data)
        if n == 0:
            return 0.0
        k = (n - 1) * pct / 100.0
        f = int(k)
        c = f + 1 if f + 1 < n else f
        d = k - f
        return sorted_data[f] + d * (sorted_data[c] - sorted_data[f])


def compute_metrics(
    samples: list[SampleRow],
    apdex_t: int = 500,
    filter_labels: list[str] | None = None,
) -> dict[str, Metrics]:
    """Group samples by label and compute metrics."""
    groups: dict[str, list[SampleRow]] = defaultdict(list)
    for s in samples:
        if filter_labels and s.label not in filter_labels:
            continue
        groups[s.label].append(s)

    all_samples = []
    for v in groups.values():
        all_samples.extend(v)

    result = {}
    for label, group_samples in sorted(groups.items()):
        result[label] = Metrics(label, group_samples, apdex_t)
    result["TOTAL"] = Metrics("TOTAL", all_samples, apdex_t)
    return result


# ---------------------------------------------------------------------------
# Comparison & Evaluation
# ---------------------------------------------------------------------------

def compare_value(val_new: float, val_old: float, lower_is_better: bool = True) -> tuple[float, str]:
    if val_old == 0:
        return (0.0, "~")
    change = ((val_new - val_old) / val_old) * 100
    if abs(change) < 1.0:
        return (change, "~")
    if lower_is_better:
        symbol = "BETTER" if change < 0 else "WORSE"
    else:
        symbol = "BETTER" if change > 0 else "WORSE"
    return (change, symbol)


def evaluate_apdex(score: float) -> str:
    if score >= 0.94:   return "Excellent"
    elif score >= 0.85: return "Good"
    elif score >= 0.70: return "Fair"
    elif score >= 0.50: return "Poor"
    else:               return "Unacceptable"


def evaluate_error_rate(rate: float) -> str:
    if rate == 0:       return "Perfect"
    elif rate < 0.1:    return "Excellent"
    elif rate < 1.0:    return "Acceptable"
    elif rate < 5.0:    return "Warning"
    else:               return "Critical"


# ---------------------------------------------------------------------------
# Console output
# ---------------------------------------------------------------------------

def fmt_num(val: float, decimals: int = 1) -> str:
    if val >= 10000:
        return f"{val:,.0f}"
    return f"{val:,.{decimals}f}"


def fmt_change(change_pct: float, verdict: str) -> str:
    if verdict == "~":
        return f"{C.DIM}  ~{C.RESET}"
    sign = "+" if change_pct > 0 else ""
    color = C.GREEN if verdict == "BETTER" else C.RED
    return f"{color}{sign}{change_pct:.1f}%{C.RESET}"


def print_separator(width: int = 120):
    print(C.DIM + "-" * width + C.RESET)


def print_console_report(
    file_labels: list[str],
    all_metrics: list[dict[str, Metrics]],
    show_comparison: bool = True,
):
    num_files = len(file_labels)

    all_labels_set: set[str] = set()
    for metrics in all_metrics:
        all_labels_set.update(metrics.keys())
    sorted_labels = sorted(all_labels_set - {"TOTAL"}) + ["TOTAL"]

    print()
    print(f"{C.BOLD}{C.CYAN}=== JMeter Result Comparator v{VERSION} ==={C.RESET}")
    print()

    print(f"{C.BOLD}Files:{C.RESET}")
    for i, label in enumerate(file_labels):
        m_total = all_metrics[i].get("TOTAL")
        total_req = m_total.total if m_total else 0
        duration = m_total.duration_s if m_total else 0
        print(f"  [{i+1}] {C.BLUE}{label}{C.RESET}  ({total_req:,} samples, {duration:.0f}s)")
    print()

    for api_label in sorted_labels:
        is_total = api_label == "TOTAL"
        header_color = C.BOLD + C.YELLOW if is_total else C.BOLD
        print(f"{header_color}{'=' * 100}{C.RESET}")
        print(f"{header_color}  {api_label}{C.RESET}")
        print(f"{header_color}{'=' * 100}{C.RESET}")

        col_w = 14
        header = f"  {'Metric':<22}"
        for i, fl in enumerate(file_labels):
            short = fl if len(fl) <= col_w else fl[:col_w-2] + ".."
            header += f"  {C.BLUE}{short:>{col_w}}{C.RESET}"
            if show_comparison and i > 0:
                header += f"  {'Change':>{col_w}}"
        print(header)
        print_separator(100)

        metric_defs = [
            ("Samples",         lambda m: m.total,              0,  False, False),
            ("Errors",          lambda m: m.errors,             0,  False, True),
            ("Error Rate (%)",  lambda m: m.error_rate,         2,  True,  True),
            ("Throughput (r/s)",lambda m: m.throughput,          2,  False, False),
            ("Avg (ms)",        lambda m: m.avg,                1,  True,  True),
            ("Median (ms)",     lambda m: m.median,             1,  True,  True),
            ("P90 (ms)",        lambda m: m.p90,                1,  True,  True),
            ("P95 (ms)",        lambda m: m.p95,                1,  True,  True),
            ("P99 (ms)",        lambda m: m.p99,                1,  True,  True),
            ("Min (ms)",        lambda m: m.min,                0,  True,  False),
            ("Max (ms)",        lambda m: m.max,                0,  True,  True),
            ("StdDev (ms)",     lambda m: m.stdev,              1,  True,  True),
            ("Avg Latency (ms)",lambda m: m.avg_latency,        1,  True,  True),
            ("Recv (KB/s)",     lambda m: m.bandwidth_recv_kbs, 1,  False, False),
            ("Sent (KB/s)",     lambda m: m.bandwidth_sent_kbs, 1,  False, False),
            ("Apdex",           lambda m: m.apdex,              3,  False, False),
        ]

        for name, extractor, decimals, lower_better, highlight_bad in metric_defs:
            row = f"  {name:<22}"
            base_val = None
            for i in range(num_files):
                m = all_metrics[i].get(api_label)
                if m is None:
                    row += f"  {'N/A':>{col_w}}"
                    if show_comparison and i > 0:
                        row += f"  {'':>{col_w}}"
                    continue

                val = extractor(m)
                val_str = fmt_num(val, decimals)

                if highlight_bad and name == "Error Rate (%)" and val >= 5.0:
                    val_str = f"{C.RED}{val_str}{C.RESET}"
                elif highlight_bad and name == "Error Rate (%)" and val >= 1.0:
                    val_str = f"{C.YELLOW}{val_str}{C.RESET}"

                row += f"  {val_str:>{col_w}}"

                if show_comparison and i > 0 and base_val is not None:
                    change_pct, verdict = compare_value(val, base_val, lower_better)
                    row += f"  {fmt_change(change_pct, verdict):>{col_w}}"
                elif show_comparison and i > 0:
                    row += f"  {'':>{col_w}}"

                if i == 0:
                    base_val = val

            print(row)

        print()
        for i in range(num_files):
            m = all_metrics[i].get(api_label)
            if m:
                apdex_eval = evaluate_apdex(m.apdex)
                err_eval = evaluate_error_rate(m.error_rate)
                apdex_color = C.GREEN if m.apdex >= 0.85 else (C.YELLOW if m.apdex >= 0.70 else C.RED)
                err_color = C.GREEN if m.error_rate < 1.0 else (C.YELLOW if m.error_rate < 5.0 else C.RED)
                short = file_labels[i] if len(file_labels[i]) <= 20 else file_labels[i][:18] + ".."
                print(f"  {C.DIM}[{short}]{C.RESET} Apdex: {apdex_color}{m.apdex:.3f} ({apdex_eval}){C.RESET} | "
                      f"Error: {err_color}{m.error_rate:.2f}% ({err_eval}){C.RESET} | "
                      f"T={m.apdex_t}ms")
        print()

    # Overall verdict
    if num_files >= 2 and show_comparison:
        print(f"{C.BOLD}{C.CYAN}{'=' * 100}{C.RESET}")
        print(f"{C.BOLD}{C.CYAN}  OVERALL VERDICT: {file_labels[0]} vs {file_labels[1]}{C.RESET}")
        print(f"{C.BOLD}{C.CYAN}{'=' * 100}{C.RESET}")

        m0 = all_metrics[0].get("TOTAL")
        m1 = all_metrics[1].get("TOTAL")
        if m0 and m1:
            verdicts = []
            verdicts.append(("Throughput",       *compare_value(m1.throughput, m0.throughput, False)))
            verdicts.append(("Avg Response Time", *compare_value(m1.avg, m0.avg, True)))
            verdicts.append(("P95 Response Time", *compare_value(m1.p95, m0.p95, True)))
            verdicts.append(("Error Rate",        *compare_value(m1.error_rate, m0.error_rate, True)))
            verdicts.append(("Apdex Score",       *compare_value(m1.apdex, m0.apdex, False)))

            better_count = sum(1 for _, _, v in verdicts if v == "BETTER")
            worse_count = sum(1 for _, _, v in verdicts if v == "WORSE")

            for name, change, verdict in verdicts:
                icon = "+" if verdict == "BETTER" else ("-" if verdict == "WORSE" else "=")
                color = C.GREEN if verdict == "BETTER" else (C.RED if verdict == "WORSE" else C.DIM)
                sign = "+" if change > 0 else ""
                print(f"  {color}[{icon}] {name}: {sign}{change:.1f}%{C.RESET}")

            print()
            if better_count > worse_count:
                print(f"  {C.GREEN}{C.BOLD}>> RESULT: {file_labels[1]} is BETTER overall ({better_count}/{len(verdicts)} metrics improved){C.RESET}")
            elif worse_count > better_count:
                print(f"  {C.RED}{C.BOLD}>> RESULT: {file_labels[1]} is WORSE overall ({worse_count}/{len(verdicts)} metrics degraded){C.RESET}")
            else:
                print(f"  {C.YELLOW}{C.BOLD}>> RESULT: COMPARABLE -- no clear winner{C.RESET}")
            print()


# ---------------------------------------------------------------------------
# HTML output
# ---------------------------------------------------------------------------

def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _eval_css(evaluation: str) -> str:
    return {
        "Excellent": "eval-excellent", "Perfect": "eval-excellent",
        "Good": "eval-good", "Acceptable": "eval-good",
        "Fair": "eval-fair",
        "Poor": "eval-poor", "Warning": "eval-poor",
        "Unacceptable": "eval-critical", "Critical": "eval-critical",
    }.get(evaluation, "")


def generate_html(
    file_labels: list[str],
    all_metrics: list[dict[str, Metrics]],
    output_path: str,
):
    all_labels_set: set[str] = set()
    for metrics in all_metrics:
        all_labels_set.update(metrics.keys())
    sorted_labels = sorted(all_labels_set - {"TOTAL"}) + ["TOTAL"]

    num_files = len(file_labels)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    h = []
    h.append(f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>JMeter Comparison Report</title>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #f5f5f5; color: #333; padding: 20px; }}
  .container {{ max-width: 1400px; margin: 0 auto; }}
  h1 {{ color: #1a73e8; margin-bottom: 5px; }}
  .subtitle {{ color: #666; margin-bottom: 20px; }}
  .file-info {{ background: #fff; border-radius: 8px; padding: 15px; margin-bottom: 20px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }}
  .label-tag {{ background: #e8f0fe; color: #1a73e8; padding: 2px 8px; border-radius: 4px; font-weight: 600; }}
  table {{ width: 100%; border-collapse: collapse; background: #fff; border-radius: 8px; overflow: hidden; box-shadow: 0 1px 3px rgba(0,0,0,0.1); margin-bottom: 25px; }}
  th {{ background: #1a73e8; color: #fff; padding: 10px 12px; text-align: right; font-weight: 600; }}
  th:first-child {{ text-align: left; }}
  td {{ padding: 8px 12px; text-align: right; border-bottom: 1px solid #eee; }}
  td:first-child {{ text-align: left; font-weight: 500; }}
  tr:hover {{ background: #f8f9fa; }}
  .section-title {{ font-size: 18px; font-weight: 700; margin: 20px 0 10px; padding: 8px 12px; background: #fff3cd; border-left: 4px solid #ffc107; border-radius: 4px; }}
  .section-title.total {{ background: #d4edda; border-left-color: #28a745; }}
  .better {{ color: #28a745; font-weight: 600; }}
  .worse {{ color: #dc3545; font-weight: 600; }}
  .neutral {{ color: #999; }}
  .eval {{ display: inline-block; padding: 2px 8px; border-radius: 4px; font-size: 12px; font-weight: 600; }}
  .eval-excellent {{ background: #d4edda; color: #155724; }}
  .eval-good {{ background: #d1ecf1; color: #0c5460; }}
  .eval-fair {{ background: #fff3cd; color: #856404; }}
  .eval-poor {{ background: #f8d7da; color: #721c24; }}
  .eval-critical {{ background: #dc3545; color: #fff; }}
  .verdict {{ background: #fff; border-radius: 8px; padding: 20px; margin-top: 20px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }}
  .verdict h2 {{ margin-bottom: 15px; }}
  .verdict-item {{ padding: 5px 0; }}
  .verdict-result {{ font-size: 18px; font-weight: 700; margin-top: 15px; padding: 10px; border-radius: 6px; }}
  .verdict-better {{ background: #d4edda; color: #155724; }}
  .verdict-worse {{ background: #f8d7da; color: #721c24; }}
  .verdict-neutral {{ background: #fff3cd; color: #856404; }}
  footer {{ margin-top: 30px; text-align: center; color: #999; font-size: 12px; }}
</style>
</head>
<body>
<div class="container">
<h1>JMeter Comparison Report</h1>
<p class="subtitle">Generated: {now} | Tool: jmeter_compare v{VERSION}</p>
<div class="file-info">""")

    for i, label in enumerate(file_labels):
        m_total = all_metrics[i].get("TOTAL")
        total_req = m_total.total if m_total else 0
        duration = m_total.duration_s if m_total else 0
        h.append(f'<div><span class="label-tag">[{i+1}]</span> {_esc(label)} ({total_req:,} samples, {duration:.0f}s)</div>')

    h.append("</div>")

    metric_defs = [
        ("Samples",          lambda m: m.total,              0,  False),
        ("Errors",           lambda m: m.errors,             0,  False),
        ("Error Rate (%)",   lambda m: m.error_rate,         2,  True),
        ("Throughput (r/s)", lambda m: m.throughput,          2,  False),
        ("Avg (ms)",         lambda m: m.avg,                1,  True),
        ("Median (ms)",      lambda m: m.median,             1,  True),
        ("P90 (ms)",         lambda m: m.p90,                1,  True),
        ("P95 (ms)",         lambda m: m.p95,                1,  True),
        ("P99 (ms)",         lambda m: m.p99,                1,  True),
        ("Min (ms)",         lambda m: m.min,                0,  True),
        ("Max (ms)",         lambda m: m.max,                0,  True),
        ("StdDev (ms)",      lambda m: m.stdev,              1,  True),
        ("Avg Latency (ms)", lambda m: m.avg_latency,        1,  True),
        ("Recv (KB/s)",      lambda m: m.bandwidth_recv_kbs, 1,  False),
        ("Sent (KB/s)",      lambda m: m.bandwidth_sent_kbs, 1,  False),
        ("Apdex",            lambda m: m.apdex,              3,  False),
    ]

    for api_label in sorted_labels:
        is_total = api_label == "TOTAL"
        css_class = "total" if is_total else ""
        h.append(f'<div class="section-title {css_class}">{_esc(api_label)}</div>')
        h.append("<table><thead><tr><th>Metric</th>")
        for i, fl in enumerate(file_labels):
            h.append(f"<th>{_esc(fl)}</th>")
            if i > 0:
                h.append("<th>Change</th>")
        h.append("</tr></thead><tbody>")

        for name, extractor, decimals, lower_better in metric_defs:
            h.append(f"<tr><td>{name}</td>")
            base_val = None
            for i in range(num_files):
                m = all_metrics[i].get(api_label)
                if m is None:
                    h.append("<td>N/A</td>")
                    if i > 0: h.append("<td></td>")
                    continue
                val = extractor(m)
                h.append(f"<td>{fmt_num(val, decimals)}</td>")
                if i > 0 and base_val is not None:
                    change_pct, verdict = compare_value(val, base_val, lower_better)
                    css = "better" if verdict == "BETTER" else ("worse" if verdict == "WORSE" else "neutral")
                    sign = "+" if change_pct > 0 else ""
                    txt = f"{sign}{change_pct:.1f}%" if verdict != "~" else "~"
                    h.append(f'<td class="{css}">{txt}</td>')
                elif i > 0:
                    h.append("<td></td>")
                if i == 0:
                    base_val = val
            h.append("</tr>")

        # Evaluation row
        h.append("<tr><td><strong>Evaluation</strong></td>")
        for i in range(num_files):
            m = all_metrics[i].get(api_label)
            if m:
                a_eval = evaluate_apdex(m.apdex)
                e_eval = evaluate_error_rate(m.error_rate)
                h.append(f'<td><span class="eval {_eval_css(a_eval)}">Apdex: {a_eval}</span> '
                          f'<span class="eval {_eval_css(e_eval)}">Err: {e_eval}</span></td>')
            else:
                h.append("<td>N/A</td>")
            if i > 0:
                h.append("<td></td>")
        h.append("</tr></tbody></table>")

    # Overall verdict
    if num_files >= 2:
        m0 = all_metrics[0].get("TOTAL")
        m1 = all_metrics[1].get("TOTAL")
        if m0 and m1:
            h.append('<div class="verdict"><h2>Overall Verdict</h2>')
            checks = [
                ("Throughput", m1.throughput, m0.throughput, False),
                ("Avg Response Time", m1.avg, m0.avg, True),
                ("P95 Response Time", m1.p95, m0.p95, True),
                ("Error Rate", m1.error_rate, m0.error_rate, True),
                ("Apdex Score", m1.apdex, m0.apdex, False),
            ]
            better_count = worse_count = 0
            for name, new_val, old_val, lower_better in checks:
                change_pct, verdict = compare_value(new_val, old_val, lower_better)
                if verdict == "BETTER": better_count += 1
                elif verdict == "WORSE": worse_count += 1
                css = "better" if verdict == "BETTER" else ("worse" if verdict == "WORSE" else "neutral")
                sign = "+" if change_pct > 0 else ""
                txt = f"{sign}{change_pct:.1f}%" if verdict != "~" else "~"
                icon = "+" if verdict == "BETTER" else ("-" if verdict == "WORSE" else "=")
                h.append(f'<div class="verdict-item"><span class="{css}">[{icon}] {name}: {txt}</span></div>')

            if better_count > worse_count:
                h.append(f'<div class="verdict-result verdict-better">{_esc(file_labels[1])} is BETTER overall ({better_count}/5 metrics improved)</div>')
            elif worse_count > better_count:
                h.append(f'<div class="verdict-result verdict-worse">{_esc(file_labels[1])} is WORSE overall ({worse_count}/5 metrics degraded)</div>')
            else:
                h.append('<div class="verdict-result verdict-neutral">COMPARABLE -- no clear winner</div>')
            h.append("</div>")

    h.append(f'<footer>Generated by jmeter_compare v{VERSION} | Javis Team</footer>')
    h.append("</div></body></html>")

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(h))
    print(f"{C.GREEN}[OK] HTML report: {output_path}{C.RESET}")


# ---------------------------------------------------------------------------
# CSV summary output
# ---------------------------------------------------------------------------

def generate_csv_summary(
    file_labels: list[str],
    all_metrics: list[dict[str, Metrics]],
    output_path: str,
):
    all_labels_set: set[str] = set()
    for metrics in all_metrics:
        all_labels_set.update(metrics.keys())
    sorted_labels = sorted(all_labels_set - {"TOTAL"}) + ["TOTAL"]

    with open(output_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "File", "Label", "Samples", "Errors", "Error Rate (%)",
            "Throughput (r/s)", "Avg (ms)", "Median (ms)",
            "P90 (ms)", "P95 (ms)", "P99 (ms)",
            "Min (ms)", "Max (ms)", "StdDev (ms)",
            "Avg Latency (ms)", "Recv (KB/s)", "Sent (KB/s)", "Apdex",
        ])
        for i, fl in enumerate(file_labels):
            for label in sorted_labels:
                m = all_metrics[i].get(label)
                if m:
                    writer.writerow([
                        fl, label, m.total, m.errors, f"{m.error_rate:.2f}",
                        f"{m.throughput:.2f}", f"{m.avg:.1f}", f"{m.median:.1f}",
                        f"{m.p90:.1f}", f"{m.p95:.1f}", f"{m.p99:.1f}",
                        m.min, m.max, f"{m.stdev:.1f}",
                        f"{m.avg_latency:.1f}", f"{m.bandwidth_recv_kbs:.1f}",
                        f"{m.bandwidth_sent_kbs:.1f}", f"{m.apdex:.3f}",
                    ])
    print(f"{C.GREEN}[OK] CSV summary: {output_path}{C.RESET}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Compare JMeter test results — from folder or explicit files.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"""
Mode 1 — Folder scan (auto-detect all JMeter files):
  %(prog)s /path/to/results/
  %(prog)s /path/to/results/ --recursive

Mode 2 — Explicit files:
  %(prog)s file1.csv file2.csv
  %(prog)s r1.csv r2.csv r3.csv --labels "Round 1,Round 2,Round 3"

Options:
  --html FILE     Output HTML report (default: auto in folder mode)
  --csv FILE      Output CSV summary
  --filter LIST   Comma-separated sampler labels to include
  --apdex-t MS    Apdex threshold (default: 500ms)
  --sort MODE     Sort files by: name (default), date, size
  --recursive     Scan subfolders (folder mode only)
  --no-color      Disable colored output
  --no-html       Disable auto HTML in folder mode

Version: {VERSION}
        """,
    )
    parser.add_argument("paths", nargs="+", help="Folder(s) or JMeter output file(s)")
    parser.add_argument("--labels", type=str, default=None,
                        help="Comma-separated labels for files (default: filenames)")
    parser.add_argument("--html", type=str, default=None,
                        help="Output HTML report path")
    parser.add_argument("--csv", type=str, default=None,
                        help="Output CSV summary path")
    parser.add_argument("--filter", type=str, default=None,
                        help="Comma-separated sampler labels to include")
    parser.add_argument("--apdex-t", type=int, default=500,
                        help="Apdex threshold T in ms (default: 500)")
    parser.add_argument("--sort", choices=["name", "date", "size"], default="name",
                        help="Sort files by: name (default), date, size")
    parser.add_argument("--recursive", action="store_true",
                        help="Scan subfolders (folder mode)")
    parser.add_argument("--no-color", action="store_true",
                        help="Disable colored output")
    parser.add_argument("--no-html", action="store_true",
                        help="Disable auto HTML generation in folder mode")
    parser.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")

    args = parser.parse_args()

    if args.no_color:
        C.RESET = C.BOLD = C.RED = C.GREEN = C.YELLOW = C.BLUE = C.CYAN = C.DIM = ""

    # -----------------------------------------------------------------------
    # Resolve input: folder mode vs file mode
    # -----------------------------------------------------------------------
    resolved_files: list[str] = []
    is_folder_mode = False
    folder_path = None

    if len(args.paths) == 1 and os.path.isdir(args.paths[0]):
        # === FOLDER MODE ===
        is_folder_mode = True
        folder_path = os.path.abspath(args.paths[0])
        print(f"{C.BOLD}Scanning folder: {folder_path}{C.RESET}")
        if args.recursive:
            print(f"{C.DIM}  (recursive mode){C.RESET}")

        found = scan_folder(folder_path, recursive=args.recursive)
        if not found:
            print(f"{C.RED}No JMeter result files found in: {folder_path}{C.RESET}")
            print(f"{C.DIM}  Looked for: .csv, .jtl files with valid JMeter headers{C.RESET}")
            sys.exit(1)

        print(f"{C.GREEN}Found {len(found)} JMeter result file(s):{C.RESET}")
        for fp, fmt in found:
            rel = os.path.relpath(fp, folder_path)
            print(f"  {C.DIM}[{fmt.upper()}]{C.RESET} {rel}")

        resolved_files = [fp for fp, _ in found]

    else:
        # === FILE MODE === (also handles multiple folders)
        for p in args.paths:
            if os.path.isdir(p):
                found = scan_folder(p, recursive=args.recursive)
                resolved_files.extend(fp for fp, _ in found)
            elif os.path.isfile(p):
                resolved_files.append(p)
            else:
                print(f"{C.RED}Error: Not found: {p}{C.RESET}", file=sys.stderr)
                sys.exit(1)

    # Sort
    if args.sort == "date":
        resolved_files.sort(key=lambda f: os.path.getmtime(f))
    elif args.sort == "size":
        resolved_files.sort(key=lambda f: os.path.getsize(f))
    else:
        resolved_files.sort(key=lambda f: os.path.basename(f).lower())

    if len(resolved_files) < 1:
        print(f"{C.RED}Error: No valid JMeter files found.{C.RESET}", file=sys.stderr)
        sys.exit(1)

    if len(resolved_files) < 2:
        print(f"{C.YELLOW}Warning: Only 1 file found. Need 2+ files for comparison.{C.RESET}")
        print(f"{C.YELLOW}Showing single file report (no comparison).{C.RESET}")
        print()

    # -----------------------------------------------------------------------
    # Labels
    # -----------------------------------------------------------------------
    if args.labels:
        file_labels = [l.strip() for l in args.labels.split(",")]
        if len(file_labels) != len(resolved_files):
            parser.error(f"Labels count ({len(file_labels)}) != files count ({len(resolved_files)})")
    else:
        file_labels = [Path(fp).stem for fp in resolved_files]

    # Filter
    filter_labels = None
    if args.filter:
        filter_labels = [l.strip() for l in args.filter.split(",")]

    # -----------------------------------------------------------------------
    # Parse files
    # -----------------------------------------------------------------------
    all_metrics = []
    for fp in resolved_files:
        print(f"{C.DIM}Parsing {os.path.basename(fp)}...{C.RESET}")
        try:
            samples = parse_file(fp)
        except Exception as e:
            print(f"{C.RED}Error parsing {fp}: {e}{C.RESET}", file=sys.stderr)
            sys.exit(1)
        if not samples:
            print(f"{C.YELLOW}Warning: No samples in {os.path.basename(fp)} — skipping{C.RESET}")
            continue
        metrics = compute_metrics(samples, apdex_t=args.apdex_t, filter_labels=filter_labels)
        all_metrics.append(metrics)

    if len(all_metrics) < 1:
        print(f"{C.RED}Error: No valid data found in any file.{C.RESET}", file=sys.stderr)
        sys.exit(1)

    # Re-sync labels (some files may have been skipped)
    if len(file_labels) > len(all_metrics):
        file_labels = file_labels[:len(all_metrics)]

    # -----------------------------------------------------------------------
    # Console report
    # -----------------------------------------------------------------------
    show_comparison = len(all_metrics) >= 2
    print_console_report(file_labels, all_metrics, show_comparison=show_comparison)

    # -----------------------------------------------------------------------
    # Auto HTML in folder mode
    # -----------------------------------------------------------------------
    html_path = args.html
    if html_path is None and is_folder_mode and not args.no_html:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        html_path = os.path.join(folder_path, f"jmeter_compare_{timestamp}.html")

    if html_path:
        generate_html(file_labels, all_metrics, html_path)

    # CSV summary
    csv_path = args.csv
    if csv_path is None and is_folder_mode:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        csv_path = os.path.join(folder_path, f"jmeter_compare_{timestamp}.csv")

    if csv_path:
        generate_csv_summary(file_labels, all_metrics, csv_path)

    print(f"\n{C.GREEN}{C.BOLD}Done!{C.RESET}")


if __name__ == "__main__":
    main()
