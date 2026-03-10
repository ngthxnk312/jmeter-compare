#!/usr/bin/env python3
"""
JMeter Result Comparator — GUI Application v2.0

So sanh ket qua JMeter giua 2-5 folders. Giao dien do hoa.
Dong goi: .exe (Windows), .deb (Linux)

Author: Quine (Javis Team)
"""

import os
import sys
import queue
import threading
import webbrowser
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from datetime import datetime
from pathlib import Path

# Ensure import from same directory
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from jmeter_compare import (
    scan_folder,
    parse_file,
    compute_metrics,
    compare_value,
    evaluate_apdex,
    evaluate_error_rate,
    generate_html,
    generate_csv_summary,
    Metrics,
    VERSION,
)

APP_TITLE = f"JMeter Result Comparator v{VERSION}"
MIN_SLOTS = 2
MAX_SLOTS = 5
WINDOW_W = 1280
WINDOW_H = 820

# Colors
CLR_BG        = "#f0f2f5"
CLR_CARD      = "#ffffff"
CLR_PRIMARY   = "#1a73e8"
CLR_ACCENT    = "#1557b0"
CLR_BETTER    = "#28a745"
CLR_WORSE     = "#dc3545"
CLR_NEUTRAL   = "#888888"
CLR_WARN      = "#ffc107"
CLR_HEADER_BG = "#e8f0fe"
CLR_TOTAL_BG  = "#d4edda"
CLR_SLOT_OK   = "#d4edda"
CLR_SLOT_ERR  = "#f8d7da"


# -------------------------------------------------------------------------
# FolderSlot
# -------------------------------------------------------------------------

class FolderSlot(ttk.Frame):
    """One folder input row."""

    def __init__(self, parent, index: int, on_change=None):
        super().__init__(parent)
        self.index = index
        self.on_change = on_change
        self.file_count = 0
        self.sample_count = 0

        # Label
        self.lbl = ttk.Label(self, text=f"  Folder {index + 1}:", width=10, anchor="w")
        self.lbl.pack(side="left", padx=(0, 4))

        # Entry
        self.path_var = tk.StringVar()
        self.entry = ttk.Entry(self, textvariable=self.path_var, width=60)
        self.entry.pack(side="left", padx=2, fill="x", expand=True)

        # Browse
        self.btn_browse = ttk.Button(self, text="Browse", width=8, command=self._browse)
        self.btn_browse.pack(side="left", padx=2)

        # Clear
        self.btn_clear = ttk.Button(self, text="Clear", width=6, command=self._clear)
        self.btn_clear.pack(side="left", padx=2)

        # Status
        self.status_var = tk.StringVar(value="")
        self.status_lbl = ttk.Label(self, textvariable=self.status_var, width=24, anchor="w")
        self.status_lbl.pack(side="left", padx=(8, 0))

    def _browse(self):
        path = filedialog.askdirectory(title=f"Select JMeter results folder (Slot {self.index + 1})")
        if path:
            self.path_var.set(path)
            if self.on_change:
                self.on_change()

    def _clear(self):
        self.path_var.set("")
        self.status_var.set("")
        self.file_count = 0
        self.sample_count = 0
        if self.on_change:
            self.on_change()

    def get_path(self) -> str:
        return self.path_var.get().strip()

    def set_status(self, text: str, ok: bool = True):
        self.status_var.set(text)


# -------------------------------------------------------------------------
# ResultsTable
# -------------------------------------------------------------------------

class ResultsTable(ttk.Frame):
    """Treeview table showing metrics comparison."""

    METRIC_DEFS = [
        ("Samples",          lambda m: m.total,              0, False),
        ("Errors",           lambda m: m.errors,             0, False),
        ("Error Rate (%)",   lambda m: m.error_rate,         2, True),
        ("Throughput (r/s)", lambda m: m.throughput,          2, False),
        ("Avg (ms)",         lambda m: m.avg,                1, True),
        ("Median (ms)",      lambda m: m.median,             1, True),
        ("P90 (ms)",         lambda m: m.p90,                1, True),
        ("P95 (ms)",         lambda m: m.p95,                1, True),
        ("P99 (ms)",         lambda m: m.p99,                1, True),
        ("Min (ms)",         lambda m: m.min,                0, True),
        ("Max (ms)",         lambda m: m.max,                0, True),
        ("StdDev (ms)",      lambda m: m.stdev,              1, True),
        ("Avg Latency (ms)", lambda m: m.avg_latency,        1, True),
        ("Recv (KB/s)",      lambda m: m.bandwidth_recv_kbs, 1, False),
        ("Sent (KB/s)",      lambda m: m.bandwidth_sent_kbs, 1, False),
        ("Apdex",            lambda m: m.apdex,              3, False),
    ]

    def __init__(self, parent):
        super().__init__(parent)
        self.tree = None
        self.scrollbar_y = None
        self.scrollbar_x = None

    def build(self, labels: list[str], all_metrics: list[dict[str, Metrics]], api_label: str):
        """Rebuild table for a specific API label."""
        # Clear previous
        for w in self.winfo_children():
            w.destroy()

        num = len(labels)

        # Build columns
        cols = ["metric"]
        col_names = {"metric": "Metric"}
        for i, lbl in enumerate(labels):
            val_id = f"v{i}"
            cols.append(val_id)
            col_names[val_id] = lbl
            if i > 0:
                chg_id = f"c{i}"
                cols.append(chg_id)
                col_names[chg_id] = f"vs {labels[0]}"

        # Treeview
        self.tree = ttk.Treeview(self, columns=cols, show="headings", selectmode="none")

        for col in cols:
            anchor = "w" if col == "metric" else "e"
            width = 180 if col == "metric" else 120
            self.tree.heading(col, text=col_names[col], anchor=anchor)
            self.tree.column(col, width=width, minwidth=80, anchor=anchor)

        # Tags
        self.tree.tag_configure("better", foreground=CLR_BETTER)
        self.tree.tag_configure("worse", foreground=CLR_WORSE)
        self.tree.tag_configure("neutral", foreground=CLR_NEUTRAL)
        self.tree.tag_configure("row_alt", background="#f8f9fa")
        self.tree.tag_configure("row_total", background=CLR_TOTAL_BG, font=("", 10, "bold"))
        self.tree.tag_configure("eval", font=("", 9, "italic"))

        # Populate rows
        is_total = api_label == "TOTAL"
        for row_idx, (name, extractor, decimals, lower_better) in enumerate(self.METRIC_DEFS):
            values = [name]
            tags = []
            base_val = None
            worst_tag = "neutral"

            for i in range(num):
                m = all_metrics[i].get(api_label)
                if m is None:
                    values.append("N/A")
                    if i > 0:
                        values.append("")
                    continue

                val = extractor(m)
                val_str = self._fmt(val, decimals)
                values.append(val_str)

                if i > 0 and base_val is not None:
                    change_pct, verdict = compare_value(val, base_val, lower_better)
                    if verdict == "BETTER":
                        chg_str = f"▼ {change_pct:+.1f}%" if lower_better else f"▲ {change_pct:+.1f}%"
                        if worst_tag != "worse":
                            worst_tag = "better"
                    elif verdict == "WORSE":
                        chg_str = f"▲ {change_pct:+.1f}%" if lower_better else f"▼ {change_pct:+.1f}%"
                        worst_tag = "worse"
                    else:
                        chg_str = "~"
                    values.append(chg_str)
                elif i > 0:
                    values.append("")

                if i == 0:
                    base_val = val

            row_tag = "row_total" if is_total else ("row_alt" if row_idx % 2 else "")
            self.tree.insert("", "end", values=values, tags=(row_tag,) if row_tag else ())

        # Evaluation row
        eval_values = ["Evaluation"]
        for i in range(num):
            m = all_metrics[i].get(api_label)
            if m:
                a = evaluate_apdex(m.apdex)
                e = evaluate_error_rate(m.error_rate)
                eval_values.append(f"Apdex: {a} | Err: {e}")
            else:
                eval_values.append("N/A")
            if i > 0:
                eval_values.append("")
        self.tree.insert("", "end", values=eval_values, tags=("eval",))

        # Scrollbars
        self.scrollbar_y = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.scrollbar_x = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=self.scrollbar_y.set, xscrollcommand=self.scrollbar_x.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        self.scrollbar_y.grid(row=0, column=1, sticky="ns")
        self.scrollbar_x.grid(row=1, column=0, sticky="ew")
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

    @staticmethod
    def _fmt(val: float, decimals: int) -> str:
        if val >= 10000:
            return f"{val:,.0f}"
        return f"{val:,.{decimals}f}"


# -------------------------------------------------------------------------
# App
# -------------------------------------------------------------------------

class JMeterCompareApp(tk.Tk):

    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry(f"{WINDOW_W}x{WINDOW_H}")
        self.minsize(900, 600)
        self.configure(bg=CLR_BG)

        # State
        self.slots: list[FolderSlot] = []
        self.all_metrics: list[dict[str, Metrics]] = []
        self.file_labels: list[str] = []
        self.api_labels: list[str] = []
        self.is_running = False
        self._msg_queue: queue.Queue = queue.Queue()

        # Style
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame", background=CLR_BG)
        style.configure("Card.TFrame", background=CLR_CARD, relief="flat")
        style.configure("TLabel", background=CLR_BG, font=("Segoe UI", 10))
        style.configure("Header.TLabel", background=CLR_BG, font=("Segoe UI", 14, "bold"), foreground=CLR_PRIMARY)
        style.configure("Status.TLabel", background=CLR_BG, font=("Segoe UI", 9))
        style.configure("Verdict.TLabel", font=("Segoe UI", 11, "bold"))
        style.configure("TButton", font=("Segoe UI", 10))
        style.configure("Primary.TButton", font=("Segoe UI", 11, "bold"))
        style.configure("Treeview", font=("Segoe UI", 10), rowheight=26)
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))

        self._build_ui()

    def _build_ui(self):
        # Main container
        main = ttk.Frame(self, padding=12)
        main.pack(fill="both", expand=True)

        # Header
        hdr = ttk.Label(main, text=APP_TITLE, style="Header.TLabel")
        hdr.pack(anchor="w", pady=(0, 8))

        # --- Folder slots card ---
        card_folders = ttk.LabelFrame(main, text="  Result Folders  ", padding=8)
        card_folders.pack(fill="x", pady=(0, 6))

        self.slots_frame = ttk.Frame(card_folders)
        self.slots_frame.pack(fill="x")

        for i in range(MIN_SLOTS):
            self._add_slot()

        # Add slot button + label entry
        btn_row = ttk.Frame(card_folders)
        btn_row.pack(fill="x", pady=(6, 0))

        self.btn_add = ttk.Button(btn_row, text="+ Add Folder", command=self._add_slot)
        self.btn_add.pack(side="left")

        ttk.Label(btn_row, text="   Labels (comma-separated):").pack(side="left", padx=(16, 4))
        self.labels_var = tk.StringVar()
        self.labels_entry = ttk.Entry(btn_row, textvariable=self.labels_var, width=40)
        self.labels_entry.pack(side="left", fill="x", expand=True)

        # --- Options card ---
        card_opts = ttk.LabelFrame(main, text="  Options  ", padding=8)
        card_opts.pack(fill="x", pady=(0, 6))

        opts = ttk.Frame(card_opts)
        opts.pack(fill="x")

        ttk.Label(opts, text="Apdex-T:").pack(side="left")
        self.apdex_var = tk.StringVar(value="500")
        ttk.Entry(opts, textvariable=self.apdex_var, width=6).pack(side="left", padx=(2, 12))
        ttk.Label(opts, text="ms").pack(side="left", padx=(0, 16))

        ttk.Label(opts, text="Filter labels:").pack(side="left")
        self.filter_var = tk.StringVar()
        ttk.Entry(opts, textvariable=self.filter_var, width=30).pack(side="left", padx=(2, 16))

        self.recursive_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(opts, text="Recursive scan", variable=self.recursive_var).pack(side="left", padx=(0, 16))

        ttk.Label(opts, text="Sort:").pack(side="left")
        self.sort_var = tk.StringVar(value="name")
        sort_cb = ttk.Combobox(opts, textvariable=self.sort_var, values=["name", "date", "size"],
                               state="readonly", width=6)
        sort_cb.pack(side="left", padx=2)

        # --- Action buttons ---
        btn_bar = ttk.Frame(main)
        btn_bar.pack(fill="x", pady=(0, 6))

        self.btn_compare = ttk.Button(btn_bar, text="  Compare  ", style="Primary.TButton",
                                      command=self._run_comparison)
        self.btn_compare.pack(side="left")

        self.btn_csv = ttk.Button(btn_bar, text="Export CSV", command=self._export_csv, state="disabled")
        self.btn_csv.pack(side="right", padx=4)

        self.btn_html = ttk.Button(btn_bar, text="Export HTML", command=self._export_html, state="disabled")
        self.btn_html.pack(side="right", padx=4)

        self.btn_open_html = ttk.Button(btn_bar, text="Open in Browser", command=self._open_html, state="disabled")
        self.btn_open_html.pack(side="right", padx=4)

        # --- Status ---
        self.status_var = tk.StringVar(value="Ready. Add 2-5 folders and click Compare.")
        status_lbl = ttk.Label(main, textvariable=self.status_var, style="Status.TLabel")
        status_lbl.pack(anchor="w", pady=(0, 4))

        # --- Progress ---
        self.progress = ttk.Progressbar(main, mode="indeterminate", length=200)

        # --- Results area ---
        results_frame = ttk.LabelFrame(main, text="  Results  ", padding=4)
        results_frame.pack(fill="both", expand=True, pady=(0, 4))

        # Label selector (instead of tabs — handles many labels)
        selector_row = ttk.Frame(results_frame)
        selector_row.pack(fill="x", pady=(0, 4))

        ttk.Label(selector_row, text="API:").pack(side="left")
        self.api_selector_var = tk.StringVar()
        self.api_selector = ttk.Combobox(selector_row, textvariable=self.api_selector_var,
                                         state="readonly", width=40)
        self.api_selector.pack(side="left", padx=4)
        self.api_selector.bind("<<ComboboxSelected>>", self._on_api_selected)

        # Results table
        self.results_table = ResultsTable(results_frame)
        self.results_table.pack(fill="both", expand=True)

        # --- Verdict ---
        self.verdict_var = tk.StringVar()
        self.verdict_lbl = ttk.Label(main, textvariable=self.verdict_var, style="Verdict.TLabel")
        self.verdict_lbl.pack(anchor="w", pady=(2, 0))

        # Last generated HTML path
        self._last_html_path = None

    # ------- Slot management -------

    def _add_slot(self):
        if len(self.slots) >= MAX_SLOTS:
            return
        idx = len(self.slots)
        slot = FolderSlot(self.slots_frame, idx, on_change=self._on_slot_change)
        slot.pack(fill="x", pady=2)
        self.slots.append(slot)
        if len(self.slots) >= MAX_SLOTS:
            self.btn_add.configure(state="disabled")

    def _on_slot_change(self):
        active = sum(1 for s in self.slots if s.get_path())
        self.status_var.set(f"{active} folder(s) selected.")

    # ------- Comparison -------

    def _run_comparison(self):
        if self.is_running:
            return

        # Collect paths
        paths = []
        for slot in self.slots:
            p = slot.get_path()
            if p:
                if not os.path.isdir(p):
                    messagebox.showerror("Error", f"Folder not found:\n{p}")
                    return
                paths.append((slot, p))

        if len(paths) < 2:
            messagebox.showwarning("Warning", "Please select at least 2 folders to compare.")
            return

        # Options
        try:
            apdex_t = int(self.apdex_var.get())
        except ValueError:
            apdex_t = 500

        filter_labels = None
        flt = self.filter_var.get().strip()
        if flt:
            filter_labels = [l.strip() for l in flt.split(",")]

        recursive = self.recursive_var.get()

        # Labels
        custom_labels = self.labels_var.get().strip()
        if custom_labels:
            labels = [l.strip() for l in custom_labels.split(",")]
            if len(labels) < len(paths):
                labels.extend([Path(p).name for _, p in paths[len(labels):]])
            labels = labels[:len(paths)]
        else:
            labels = [Path(p).name for _, p in paths]

        # Start
        self.is_running = True
        self.btn_compare.configure(state="disabled")
        self.btn_html.configure(state="disabled")
        self.btn_csv.configure(state="disabled")
        self.btn_open_html.configure(state="disabled")
        self.progress.pack(fill="x", pady=(0, 4), before=self.results_table.master)
        self.progress.start(15)
        self.status_var.set("Scanning folders...")
        self.verdict_var.set("")

        sort_mode = self.sort_var.get()

        def worker():
            try:
                all_metrics = []
                final_labels = []

                for i, (slot, path) in enumerate(paths):
                    self._q_status(f"Scanning folder {i+1}/{len(paths)}: {os.path.basename(path)}...")

                    found = scan_folder(path, recursive=recursive)

                    if sort_mode == "date":
                        found.sort(key=lambda x: os.path.getmtime(x[0]))
                    elif sort_mode == "size":
                        found.sort(key=lambda x: os.path.getsize(x[0]))

                    if not found:
                        self._q_msg("slot_status", (i, "No JMeter files"))
                        continue

                    all_samples = []
                    for fp, fmt in found:
                        self._q_status(f"Parsing {os.path.basename(fp)}...")
                        samples = parse_file(fp)
                        all_samples.extend(samples)

                    if not all_samples:
                        self._q_msg("slot_status", (i, "No data"))
                        continue

                    self._q_msg("slot_status", (i, f"{len(found)} files, {len(all_samples):,} samples"))

                    metrics = compute_metrics(all_samples, apdex_t=apdex_t, filter_labels=filter_labels)
                    all_metrics.append(metrics)
                    final_labels.append(labels[i])

                if len(all_metrics) < 2:
                    self._q_msg("error", "Need at least 2 folders with valid JMeter data.")
                    return

                self._q_msg("done", (final_labels, all_metrics))

            except Exception as e:
                self._q_msg("error", str(e))

        threading.Thread(target=worker, daemon=True).start()
        self._poll_queue()

    def _q_msg(self, kind: str, data=None):
        """Thread-safe: put message on queue."""
        self._msg_queue.put((kind, data))

    def _q_status(self, text: str):
        self._q_msg("status", text)

    def _poll_queue(self):
        """Process messages from worker thread (runs on main thread)."""
        try:
            while True:
                kind, data = self._msg_queue.get_nowait()
                if kind == "status":
                    self.status_var.set(data)
                elif kind == "slot_status":
                    idx, text = data
                    if idx < len(self.slots):
                        self.slots[idx].set_status(text)
                elif kind == "error":
                    self._finish_error(data)
                    return
                elif kind == "done":
                    labels_out, metrics_out = data
                    self._finish_ok(labels_out, metrics_out)
                    return
        except queue.Empty:
            pass

        if self.is_running:
            self.after(50, self._poll_queue)

    def _finish_error(self, msg: str):
        self.is_running = False
        self.progress.stop()
        self.progress.pack_forget()
        self.btn_compare.configure(state="normal")
        self.status_var.set(f"Error: {msg}")
        messagebox.showerror("Error", msg)

    def _finish_ok(self, labels: list[str], all_metrics: list[dict[str, Metrics]]):
        self.is_running = False
        self.progress.stop()
        self.progress.pack_forget()
        self.btn_compare.configure(state="normal")
        self.btn_html.configure(state="normal")
        self.btn_csv.configure(state="normal")

        self.file_labels = labels
        self.all_metrics = all_metrics

        # Collect API labels
        all_labels_set: set[str] = set()
        for metrics in all_metrics:
            all_labels_set.update(metrics.keys())
        self.api_labels = sorted(all_labels_set - {"TOTAL"}) + ["TOTAL"]

        # Populate selector
        self.api_selector.configure(values=self.api_labels)
        self.api_selector_var.set("TOTAL")
        self._show_api("TOTAL")

        # Verdict
        if len(all_metrics) >= 2:
            self._show_verdict()

        total_samples = sum(m.get("TOTAL", Metrics("", [], 500)).total for m in all_metrics)
        self.status_var.set(f"Done! Compared {len(labels)} folders, {total_samples:,} total samples, "
                            f"{len(self.api_labels)} API labels.")

    def _on_api_selected(self, event=None):
        api = self.api_selector_var.get()
        if api:
            self._show_api(api)

    def _show_api(self, api_label: str):
        self.results_table.build(self.file_labels, self.all_metrics, api_label)

    def _show_verdict(self):
        m0 = self.all_metrics[0].get("TOTAL")
        m1 = self.all_metrics[1].get("TOTAL")
        if not m0 or not m1:
            return

        checks = [
            ("Throughput",       m1.throughput,  m0.throughput,  False),
            ("Avg Response Time", m1.avg,        m0.avg,        True),
            ("P95 Response Time", m1.p95,        m0.p95,        True),
            ("Error Rate",        m1.error_rate, m0.error_rate, True),
            ("Apdex Score",       m1.apdex,      m0.apdex,      False),
        ]
        better = worse = 0
        for _, nv, ov, lb in checks:
            _, v = compare_value(nv, ov, lb)
            if v == "BETTER": better += 1
            elif v == "WORSE": worse += 1

        lbl0 = self.file_labels[0]
        lbl1 = self.file_labels[1]

        if better > worse:
            self.verdict_var.set(f">> {lbl1} is BETTER overall ({better}/5 metrics improved vs {lbl0})")
            self.verdict_lbl.configure(foreground=CLR_BETTER)
        elif worse > better:
            self.verdict_var.set(f">> {lbl1} is WORSE overall ({worse}/5 metrics degraded vs {lbl0})")
            self.verdict_lbl.configure(foreground=CLR_WORSE)
        else:
            self.verdict_var.set(f">> COMPARABLE -- no clear winner between {lbl0} and {lbl1}")
            self.verdict_lbl.configure(foreground=CLR_WARN)

    # ------- Export -------

    def _export_html(self):
        if not self.all_metrics:
            return
        path = filedialog.asksaveasfilename(
            title="Save HTML Report",
            defaultextension=".html",
            filetypes=[("HTML", "*.html"), ("All", "*.*")],
            initialfile=f"jmeter_compare_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html",
        )
        if path:
            generate_html(self.file_labels, self.all_metrics, path)
            self._last_html_path = path
            self.btn_open_html.configure(state="normal")
            self.status_var.set(f"HTML report saved: {path}")
            messagebox.showinfo("Saved", f"HTML report saved:\n{path}")

    def _export_csv(self):
        if not self.all_metrics:
            return
        path = filedialog.asksaveasfilename(
            title="Save CSV Summary",
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv"), ("All", "*.*")],
            initialfile=f"jmeter_compare_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
        )
        if path:
            generate_csv_summary(self.file_labels, self.all_metrics, path)
            self.status_var.set(f"CSV summary saved: {path}")
            messagebox.showinfo("Saved", f"CSV summary saved:\n{path}")

    def _open_html(self):
        if self._last_html_path and os.path.isfile(self._last_html_path):
            webbrowser.open(f"file://{os.path.abspath(self._last_html_path)}")


# -------------------------------------------------------------------------
# Main
# -------------------------------------------------------------------------

def main():
    app = JMeterCompareApp()
    app.mainloop()


if __name__ == "__main__":
    main()
