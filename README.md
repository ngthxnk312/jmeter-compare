# JMeter Result Comparator v2.0

So sanh ket qua chay JMeter giua 2-5 folders. Ho tro GUI (giao dien) va CLI (dong lenh).

## Quick Start

### GUI — Double-click chay luon

| Platform | File | Cach chay |
|----------|------|-----------|
| Windows | `JMeter Compare.exe` | Double-click, khong can Python |
| Linux | `jmeter-compare-gui` | `./jmeter-compare-gui` hoac install `.deb` |
| macOS | `JMeter Compare.app` | Double-click hoac `open 'JMeter Compare.app'` |
| Python | `jmeter_compare_gui.py` | `python jmeter_compare_gui.py` |

GUI cho phep:
- Chon 2-5 folders chua ket qua JMeter
- Tu dong scan `.csv`, `.jtl` — skip HTML dashboard, file khong hop le
- Hien thi bang so sanh, danh gia, verdict
- Export HTML report va CSV summary

### CLI — Dong lenh (headless / CI/CD)

```bash
# Windows
run.bat C:\jmeter-results\

# Linux
./run.sh /opt/jmeter-results/

# Hoac chay truc tiep
python jmeter_compare.py /path/to/results/
python jmeter_compare.py folder1/ folder2/ folder3/
```

## Build

### Windows .exe (GUI)

```batch
build_gui.bat
:: Output: JMeter Compare.exe (~11MB, standalone, no Python needed)
```

### Linux binary + .deb (GUI)

```bash
# Cach 1: Build truc tiep tren Linux
chmod +x build_gui.sh
./build_gui.sh

# Cach 2: Build bang Docker (chay tren Windows/macOS/Linux)
chmod +x build_linux_docker.sh
./build_linux_docker.sh
# Output trong output/:
#   jmeter-compare-gui              (standalone binary, ~11MB)
#   jmeter-compare-gui_2.0.0_amd64.deb  (.deb package)

# Install .deb:
sudo dpkg -i jmeter-compare-gui_2.0.0_amd64.deb
jmeter-compare-gui   # chay tu app menu hoac terminal
```

### macOS .app (GUI)

```bash
chmod +x build_gui_macos.sh
./build_gui_macos.sh
# Output:
#   JMeter Compare.app     (.app bundle, double-click to run)
#   JMeter-Compare-2.0.0.dmg  (.dmg, neu co create-dmg)
#
# Yeu cau: pip3 install pyinstaller
# Optional: brew install create-dmg  (de tao .dmg)
```

### CLI only (.exe / binary)

```bash
# Windows
build.bat      # Output: jmeter_compare.exe

# Linux
./build.sh     # Output: jmeter_compare
```

## GUI Layout

```
+================================================================+
|  JMeter Result Comparator v2.0                                  |
+================================================================+
|  Result Folders                                                  |
|    Folder 1: [C:\round1\         ] [Browse] [Clear]  3 files    |
|    Folder 2: [C:\round2\         ] [Browse] [Clear]  4 files    |
|    Folder 3: [                   ] [Browse] [Clear]             |
|    [+ Add Folder]   Labels: [Baseline, After Fix]               |
|                                                                  |
|  Options                                                         |
|    Apdex-T: [500] ms   Filter: [       ]   [x] Recursive       |
|                                                                  |
|  [ Compare ]              [Export HTML] [Export CSV] [Open HTML] |
|                                                                  |
|  API: [TOTAL v]                                                  |
|  +------------------+-----------+-----------+---------+          |
|  | Metric           | Round 1   | Round 2   | Change  |          |
|  +------------------+-----------+-----------+---------+          |
|  | Samples          |    10,000 |    10,000 |    ~    |          |
|  | Error Rate (%)   |     2.30  |     0.10  | -95.7%  |          |
|  | Avg (ms)         |       450 |       280 | -37.8%  |          |
|  | P95 (ms)         |     1,200 |       650 | -45.8%  |          |
|  | Throughput (r/s) |      85.2 |     120.4 | +41.3%  |          |
|  | Apdex            |     0.720 |     0.910 | +26.4%  |          |
|  +------------------+-----------+-----------+---------+          |
|                                                                  |
|  >> Round 2 is BETTER overall (5/5 metrics improved)             |
+================================================================+
```

## CLI Usage

```
jmeter_compare [paths...] [options]

Positional:
  paths               Folder(s) hoac file(s) JMeter output

Options:
  --labels LIST       Ten hien thi (comma-separated)
  --html FILE         Output HTML report
  --csv FILE          Output CSV summary
  --filter LIST       Loc sampler labels cu the
  --apdex-t MS        Apdex threshold (default: 500ms)
  --sort MODE         Sort: name (default), date, size
  --recursive         Scan subfolders
  --no-color          Tat mau console
  --no-html           Tat auto HTML
```

## Supported Formats

| Format | Extension | Detection |
|--------|-----------|-----------|
| JMeter CSV | `.csv` | Kiem tra header: timestamp, elapsed, label, success |
| JMeter JTL (CSV mode) | `.jtl` | Tuong tu CSV |
| JMeter JTL (XML mode) | `.jtl` | Detect `<?xml` hoac `<testResults` |

File khong phai JMeter (HTML dashboard, aggregate report, random CSV) tu dong bi skip.

## Metrics

| Metric | Mo ta |
|--------|-------|
| Samples | Tong so request |
| Errors / Error Rate | So loi va ty le loi (%) |
| Throughput | Request/second |
| Avg / Median | Response time trung binh va trung vi (ms) |
| P90 / P95 / P99 | Percentile response time (ms) |
| Min / Max | Response time nho nhat va lon nhat (ms) |
| StdDev | Do lech chuan response time |
| Avg Latency | Thoi gian cho response dau tien (ms) |
| Bandwidth | Recv + Sent (KB/s) |
| Apdex | Application Performance Index (T configurable) |

## Evaluation

### Apdex Score
| Score | Rating |
|-------|--------|
| >= 0.94 | Excellent |
| >= 0.85 | Good |
| >= 0.70 | Fair |
| >= 0.50 | Poor |
| < 0.50 | Unacceptable |

### Error Rate
| Rate | Rating |
|------|--------|
| 0% | Perfect |
| < 0.1% | Excellent |
| < 1% | Acceptable |
| < 5% | Warning |
| >= 5% | Critical |

### Overall Verdict
So sanh 5 metrics giua folder dau tien (baseline) va folder thu hai:
Throughput, Avg Response Time, P95, Error Rate, Apdex.
BETTER/WORSE khi thay doi > 1%.

## File Structure

```
tools/jmeter-compare/
  jmeter_compare.py          # Core engine (CLI, Python 3.8+, zero deps)
  jmeter_compare_gui.py      # GUI application (tkinter)
  run.bat / run.sh            # CLI launcher (Windows / Linux)
  build.bat / build.sh        # Build CLI standalone
  build_gui.bat               # Build GUI .exe (Windows)
  build_gui.sh                # Build GUI binary + .deb (Linux native)
  build_gui_macos.sh          # Build GUI .app + .dmg (macOS)
  build_linux_docker.sh       # Build Linux binary via Docker (cross-platform)
  Dockerfile.build-linux      # Docker build config for Linux
  JMeter Compare.exe          # Pre-built Windows GUI
  output/
    jmeter-compare-gui        # Pre-built Linux binary
    jmeter-compare-gui_2.0.0_amd64.deb  # Pre-built .deb package
  README.md
```

## Requirements

| Mode | Requirement |
|------|-------------|
| Pre-built .exe / .deb / .app | Khong can gi — standalone |
| Python GUI | Python 3.8+ with tkinter (built-in) |
| Python CLI | Python 3.8+ (zero dependencies) |
| Build Windows/Linux/macOS | Python 3.8+ + `pip install pyinstaller` |
| Build .deb (native) | Linux + `dpkg-deb` (co san tren Debian/Ubuntu) |
| Build .deb (Docker) | Docker (chay tren bat ky OS nao) |
| Build .dmg (macOS) | `brew install create-dmg` (optional) |
