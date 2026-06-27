"""
core/exporter.py
Membuat file Excel dengan sheet Summary + sheet detail per node + grafik.
"""

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import (Font, PatternFill, Alignment, Border, Side)
from openpyxl.utils import get_column_letter


# ── Palette ───────────────────────────────────────────────────────────────────
C_NAVY   = 'FF1E3A5F'
C_BLUE   = 'FF2D6A9F'
C_TEAL   = 'FF117A65'
C_PURPLE = 'FF6E2F9A'
C_GREEN  = 'FF27AE60'
C_RED    = 'FFE74C3C'
C_GOLD   = 'FFF39C12'
C_LIGHT  = 'FFD6EAF8'
C_ALT    = 'FFF0F7FF'
C_LOST   = 'FFFDEBD0'
C_STAT   = 'FFEBF5E9'
C_WHITE  = 'FFFFFFFF'

TOPO_CLR = {
    'P2P' : C_NAVY,
    'Star': C_BLUE,
    'Mesh': C_TEAL,
    'Tree': C_PURPLE,
}

NODE_CLR = {
    'ED1': 'FFD6EAF8',
    'ED2': 'FFD5F5E3',
    'ED3': 'FFE8DAEF',
    'P2P': 'FFFEF9E7',
}

THIN   = Side(style='thin',   color='FFB0C4DE')
MEDIUM = Side(style='medium', color='FF2D6A9F')
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
BORDER_MED = Border(left=MEDIUM, right=MEDIUM, top=MEDIUM, bottom=MEDIUM)

CENTER = Alignment(horizontal='center', vertical='center', wrap_text=True)
LEFT   = Alignment(horizontal='left',   vertical='center', wrap_text=True)

FNT_TITLE  = Font(name='Arial', bold=True, size=12, color='FFFFFFFF')
FNT_HEADER = Font(name='Arial', bold=True, size=10, color='FFFFFFFF')
FNT_BOLD   = Font(name='Arial', bold=True, size=10)
FNT_BODY   = Font(name='Arial', size=10)
FNT_SMALL  = Font(name='Arial', size=9)


def _fill(color: str) -> PatternFill:
    return PatternFill('solid', start_color=color)


def _hdr(cell, text, bg=C_NAVY):
    cell.value, cell.font, cell.fill = text, FNT_HEADER, _fill(bg)
    cell.alignment, cell.border      = CENTER, BORDER


def _cell(ws, row, col, value, bg=C_WHITE, bold=False, align=CENTER):
    c = ws.cell(row=row, column=col, value=value)
    c.font      = Font(name='Arial', bold=bold, size=10)
    c.fill      = _fill(bg)
    c.alignment = align
    c.border    = BORDER
    return c


def _set_col_widths(ws, widths: list):
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w


# ── SUMMARY SHEET ─────────────────────────────────────────────────────────────
SUMMARY_COLS = [
    'Topologi', 'Jarak', 'Waktu', 'Node',
    'Paket Dikirim', 'Paket Diterima', 'Packet Loss (%)',
    'PDR (%)', 'Delay (ms)', 'Throughput (bps)', 'RSSI (dBm)',
    'Suhu (°C)', 'Kelembaban (%)', 'LDR',
]


def _build_summary_rows(all_results: list[dict]) -> list[dict]:
    """
    Susun baris summary: untuk multi-node topo → per-ED + rata-rata topo.
    Untuk P2P → satu baris saja.
    Data sudah digabung Pagi+Siang (rata-rata).
    """
    import itertools

    rows = []
    # Group by Topologi, Jarak
    df_res = pd.DataFrame(all_results)

    # Map (Topologi, Jarak, Node) -> Jalur RSSI / Router / Jarak C-R, untuk dicantumkan di summary
    # PENTING: key harus menyertakan Jarak juga, karena Jarak C→R bisa berbeda
    # antar kondisi jarak uji (mis. Tree, Router tidak selalu di posisi yang sama).
    jalur_map = {}
    if 'Jalur RSSI' in df_res.columns:
        for _, rr in df_res.iterrows():
            jalur_map[(rr['Topologi'], rr['Jarak'], rr['Node'])] = (
                rr.get('Jalur RSSI', '-'), rr.get('Router', '') or '-',
                rr.get('Jarak C-R (m)', '-') if 'Jarak C-R (m)' in rr.index else '-',
            )

    for (topo, jarak), grp in df_res.groupby(['Topologi', 'Jarak'], sort=False):
        # Rata-rata Pagi & Siang per node
        numeric_cols = ['Paket Dikirim','Paket Diterima','Packet Loss (%)','PDR (%)',
                        'Delay (ms)','Throughput (bps)','RSSI (dBm)',
                        'Suhu (°C)','Kelembaban (%)','LDR']
        agg = grp.groupby('Node')[numeric_cols].mean().reset_index()

        for _, r in agg.iterrows():
            jalur, router, jarak_cr = jalur_map.get((topo, jarak, r['Node']), ('-', '-', '-'))
            rows.append({
                'Topologi'       : topo,
                'Jarak'          : jarak,
                'Waktu'          : 'Rata-rata',
                'Node'           : r['Node'],
                'Paket Dikirim'  : round(r['Paket Dikirim']),
                'Paket Diterima' : round(r['Paket Diterima']),
                'Packet Loss (%)': round(r['Packet Loss (%)'], 2),
                'PDR (%)'        : round(r['PDR (%)'], 2),
                'Delay (ms)'     : round(r['Delay (ms)'], 2),
                'Throughput (bps)': round(r['Throughput (bps)'], 2),
                'RSSI (dBm)'     : round(r['RSSI (dBm)'], 2) if not np.isnan(r['RSSI (dBm)']) else np.nan,
                'Suhu (°C)'      : round(r['Suhu (°C)'], 2) if not np.isnan(r['Suhu (°C)']) else np.nan,
                'Kelembaban (%)' : round(r['Kelembaban (%)'], 2) if not np.isnan(r['Kelembaban (%)']) else np.nan,
                'LDR'            : round(r['LDR'], 2) if not np.isnan(r['LDR']) else np.nan,
                'Jalur RSSI'     : jalur,
                'Router'         : router,
                'Jarak C-R (m)'  : jarak_cr,
                '_is_avg_topo'   : False,
            })

        # Rata-rata topologi (semua node)
        if topo in ('Star', 'Mesh', 'Tree') and len(agg) > 1:
            avg_row = {
                'Topologi'       : topo,
                'Jarak'          : jarak,
                'Waktu'          : 'Rata-rata',
                'Node'           : 'Rata-rata Topologi',
                'Paket Dikirim'  : round(agg['Paket Dikirim'].mean()),
                'Paket Diterima' : round(agg['Paket Diterima'].mean()),
                'Packet Loss (%)': round(agg['Packet Loss (%)'].mean(), 2),
                'PDR (%)'        : round(agg['PDR (%)'].mean(), 2),
                'Delay (ms)'     : round(agg['Delay (ms)'].mean(), 2),
                'Throughput (bps)': round(agg['Throughput (bps)'].mean(), 2),
                'RSSI (dBm)'     : round(agg['RSSI (dBm)'].mean(), 2) if agg['RSSI (dBm)'].notna().any() else np.nan,
                'Suhu (°C)'      : round(agg['Suhu (°C)'].mean(), 2) if agg['Suhu (°C)'].notna().any() else np.nan,
                'Kelembaban (%)' : round(agg['Kelembaban (%)'].mean(), 2) if agg['Kelembaban (%)'].notna().any() else np.nan,
                'LDR'            : round(agg['LDR'].mean(), 2) if agg['LDR'].notna().any() else np.nan,
                'Jalur RSSI'     : '-',
                'Router'         : '-',
                'Jarak C-R (m)'  : '-',
                '_is_avg_topo'   : True,
            }
            rows.append(avg_row)

    return rows


def build_summary_sheet(ws, all_results: list[dict]):
    ws.sheet_view.showGridLines = False

    # ── Title ──
    ws.merge_cells('A1:Q1')
    t = ws['A1']
    t.value, t.font = 'RINGKASAN HASIL QoS ZigBee IEEE 802.15.4 — WSN', FNT_TITLE
    t.fill, t.alignment = _fill(C_NAVY), CENTER
    ws.row_dimensions[1].height = 30

    # ── Column headers ──
    labels = ['Topologi','Jarak','Waktu','Node','Paket Dikirim','Paket Diterima',
              'Packet Loss (%)','PDR (%)','Delay (ms)','Throughput (bps)','RSSI (dBm)',
              'Suhu (°C)','Kelembaban (%)','LDR','Jalur RSSI','Router','Jarak C-R (m)']
    for c, lbl in enumerate(labels, 1):
        _hdr(ws.cell(row=2, column=c), lbl, bg=C_BLUE)
    ws.row_dimensions[2].height = 24

    summary_rows = _build_summary_rows(all_results)
    row = 3
    for sr in summary_rows:
        is_avg = sr.get('_is_avg_topo', False)
        topo   = sr['Topologi']
        bg     = 'FFFEF0C4' if is_avg else NODE_CLR.get(sr['Node'], C_ALT)

        def _na(v):
            return 'N/A' if (isinstance(v, float) and np.isnan(v)) else v

        vals = [
            sr['Topologi'], sr['Jarak'], sr['Waktu'], sr['Node'],
            sr['Paket Dikirim'], sr['Paket Diterima'],
            sr['Packet Loss (%)'], sr['PDR (%)'],
            sr['Delay (ms)'], sr['Throughput (bps)'],
            _na(sr['RSSI (dBm)']), _na(sr['Suhu (°C)']),
            _na(sr['Kelembaban (%)']), _na(sr['LDR']),
            sr.get('Jalur RSSI', '-'), sr.get('Router', '-'), sr.get('Jarak C-R (m)', '-'),
        ]
        for c, v in enumerate(vals, 1):
            _cell(ws, row, c, v, bg=bg, bold=is_avg)
        ws.row_dimensions[row].height = 18
        row += 1

    _set_col_widths(ws, [10, 8, 10, 20, 14, 15, 15, 10, 12, 16, 12, 11, 14, 10, 16, 9, 14])


# ── RAW DATA SHEET (detail per kondisi) ───────────────────────────────────────
def build_raw_sheet(ws, all_results: list[dict]):
    ws.sheet_view.showGridLines = False

    ws.merge_cells('A1:R1')
    t = ws['A1']
    t.value, t.font = 'DATA MENTAH — 20 SAMPEL PER KONDISI', FNT_TITLE
    t.fill, t.alignment = _fill(C_TEAL), CENTER
    ws.row_dimensions[1].height = 26

    hdrs = ['Topologi','Jarak','Waktu','Node','Sample','Status',
            'Delay (ms)','Jitter (ms)','Throughput (bps)','PDR (%)','RSSI (dBm)',
            'Suhu (°C)','Kelembaban (%)','LDR','Keterangan','Jalur RSSI','Router','Jarak C-R (m)']
    for c, h in enumerate(hdrs, 1):
        _hdr(ws.cell(row=2, column=c), h, bg=C_TEAL)
    ws.row_dimensions[2].height = 22

    row = 3
    for res in all_results:
        topo, jarak, waktu, node = (
            res['Topologi'], res['Jarak'], res['Waktu'], res['Node']
        )
        jalur     = res.get('Jalur RSSI', '-')
        router    = res.get('Router', '') or '-'
        jarak_cr  = res.get('Jarak C-R (m)', '-')
        for s in res.get('_samples', []):
            lost = s['Status'] == 'Lost'
            bg   = C_LOST if lost else (C_ALT if s['Sample'] % 2 == 0 else C_WHITE)

            def _na(v):
                return 'N/A' if (isinstance(v, float) and np.isnan(v)) else v

            vals = [
                topo, jarak, waktu, node, s['Sample'], s['Status'],
                s['Delay(ms)'], round(s.get('Jitter(ms)', 0), 2),
                s['Throughput(bps)'], s['PDR(%)'],
                _na(s.get('RSSI(dBm)', np.nan)),
                _na(s.get('Temp', np.nan)),
                _na(s.get('Hum', np.nan)),
                _na(s.get('LDR', np.nan)),
                'Packet Lost' if lost else 'OK',
                jalur, router, jarak_cr,
            ]
            for c, v in enumerate(vals, 1):
                _cell(ws, row, c, v, bg=bg)
            ws.row_dimensions[row].height = 16
            row += 1

    _set_col_widths(ws, [10, 8, 8, 8, 8, 8, 12, 12, 16, 10, 12, 10, 13, 9, 12, 16, 9, 14])


# ── KONDISI LINGKUNGAN SHEET (Suhu & LDR: Pagi vs Siang) ──────────────────────
WAKTU_ORDER_EXP = ['Pagi', 'Siang']


def build_environment_sheet(ws, all_results: list[dict]):
    """
    Tabel rata-rata Suhu (DHT22) dan LDR per waktu pengujian (Pagi/Siang),
    digabung dari seluruh topologi & jarak yang dimuat.
    Parameter pendukung kondisi lingkungan — bukan parameter QoS utama.
    """
    ws.sheet_view.showGridLines = False

    ws.merge_cells('A1:D1')
    t = ws['A1']
    t.value = 'KONDISI LINGKUNGAN PENGUJIAN — SUHU (DHT22) & INTENSITAS CAHAYA (LDR)'
    t.font, t.fill, t.alignment = FNT_TITLE, _fill(C_GOLD), CENTER
    ws.row_dimensions[1].height = 30

    note = ws['A2']
    ws.merge_cells('A2:D2')
    note.value = ('Data suhu dan LDR merupakan parameter pendukung untuk menggambarkan kondisi '
                  'lingkungan selama pengujian, bukan parameter QoS utama.')
    note.font = Font(name='Arial', italic=True, size=9, color='FF555555')
    note.alignment = LEFT
    ws.row_dimensions[2].height = 28

    labels = ['Waktu Pengujian', 'Rata-rata Suhu (°C)', 'Rata-rata LDR', 'Jumlah Sampel Valid']
    for c, lbl in enumerate(labels, 1):
        _hdr(ws.cell(row=4, column=c), lbl, bg=C_GOLD)
    ws.row_dimensions[4].height = 22

    df = pd.DataFrame(all_results)
    row = 5
    if not df.empty and 'Waktu' in df.columns:
        agg = df.groupby('Waktu').agg(
            **{'Suhu (°C)': ('Suhu (°C)', 'mean'),
               'LDR': ('LDR', 'mean'),
               'Sampel Valid': ('Sampel Valid', 'sum')}
        )
        waktu_list = [w for w in WAKTU_ORDER_EXP if w in agg.index] or sorted(agg.index.tolist())
        for w in waktu_list:
            r = agg.loc[w]
            vals = [
                w,
                round(r['Suhu (°C)'], 2) if not np.isnan(r['Suhu (°C)']) else 'N/A',
                round(r['LDR'], 2) if not np.isnan(r['LDR']) else 'N/A',
                int(r['Sampel Valid']),
            ]
            for c, v in enumerate(vals, 1):
                _cell(ws, row, c, v, bg=C_LIGHT if w == 'Pagi' else 'FFFDEBD0')
            ws.row_dimensions[row].height = 18
            row += 1

    _set_col_widths(ws, [20, 20, 16, 18])


# ── MAIN EXPORT ───────────────────────────────────────────────────────────────
def export_excel(all_results: list[dict], out_path: str):
    """Ekspor semua hasil ke file Excel."""
    wb = Workbook()
    wb.remove(wb.active)

    ws_sum = wb.create_sheet('Summary')
    build_summary_sheet(ws_sum, all_results)

    ws_env = wb.create_sheet('Kondisi Lingkungan')
    build_environment_sheet(ws_env, all_results)

    ws_raw = wb.create_sheet('Data Mentah')
    build_raw_sheet(ws_raw, all_results)

    wb.save(out_path)
    return out_path
