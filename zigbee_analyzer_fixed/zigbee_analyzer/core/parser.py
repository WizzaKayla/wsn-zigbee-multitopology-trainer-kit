"""
core/parser.py
Membaca file CSV CoolTerm ZigBee dan mengekstrak 20 sampel per node.
"""

import pandas as pd
import numpy as np
from pathlib import Path

TARGET_SAMPLES = 20


def read_coolterm_csv(filepath: str) -> pd.DataFrame:
    """Baca file CSV CoolTerm dengan deteksi encoding otomatis."""
    for enc in ('utf-8-sig', 'latin1', 'cp1252'):
        try:
            df = pd.read_csv(filepath, encoding=enc)
            return df
        except UnicodeDecodeError:
            continue
    raise ValueError(f"Tidak dapat membaca file: {filepath}")


def extract_samples_from_df(df: pd.DataFrame, node: str) -> list[dict]:
    """
    Ekstrak tepat TARGET_SAMPLES sampel untuk satu node dari DataFrame.
    - Gunakan WAKE_UP/NODE_RESET sebagai pemisah siklus.
    - Jika siklus punya SEQ 28 → Valid.
    - Jika tidak → Lost.
    """
    col0 = df.columns[0]
    is_sep = df[col0].astype(str).str.contains(r'WAKE_UP|NODE_RESET', na=False)

    sep_df   = df[is_sep].copy()
    sep_df['_node'] = sep_df[col0].str.extract(r'(ED[123]|P2P|ED)', expand=False)

    node_sep_idx = sep_df[sep_df['_node'].str.contains(node, na=False)].index.tolist()

    if not node_sep_idx:
        # P2P: mungkin tidak ada label node khusus, cari semua separator
        node_sep_idx = sep_df.index.tolist()

    boundaries = node_sep_idx + [len(df)]
    samples    = []

    for i in range(len(boundaries) - 1):
        if len(samples) >= TARGET_SAMPLES:
            break
        start      = boundaries[i]
        end        = boundaries[i + 1]
        chunk      = df.iloc[start + 1: end]
        node_rows  = chunk[chunk['Node'].astype(str).str.strip() == node].copy()
        node_rows['_seq'] = pd.to_numeric(
            node_rows['SEQ'].astype(str).str.strip(), errors='coerce'
        )
        seq28 = node_rows[node_rows['_seq'] == 28]

        if len(seq28) > 0:
            r = seq28.iloc[0]
            samples.append({
                'Sample'         : len(samples) + 1,
                'Node'           : node,
                'Status'         : 'Valid',
                'Delay(ms)'      : float(r.get('Delay(ms)', 0) or 0),
                'PDR(%)'         : float(r.get('PDR(%)', 0)   or 0),
                'Throughput(bps)': float(r.get('Throughput(bps)', 0) or 0),
                'RSSI(dBm)'      : np.nan,
                'Temp'           : float(r.get('Temp', np.nan)),
                'Hum'            : float(r.get('Hum',  np.nan)),
                'LDR'            : float(r.get('LDR',  np.nan)),
            })
        else:
            samples.append({
                'Sample'         : len(samples) + 1,
                'Node'           : node,
                'Status'         : 'Lost',
                'Delay(ms)'      : 0.0,
                'PDR(%)'         : 0.0,
                'Throughput(bps)': 0.0,
                'RSSI(dBm)'      : np.nan,
                'Temp'           : np.nan,
                'Hum'            : np.nan,
                'LDR'            : np.nan,
            })

    # Pad jika kurang dari 20
    while len(samples) < TARGET_SAMPLES:
        samples.append({
            'Sample': len(samples) + 1, 'Node': node, 'Status': 'Lost',
            'Delay(ms)': 0.0, 'PDR(%)': 0.0, 'Throughput(bps)': 0.0,
            'RSSI(dBm)': np.nan, 'Temp': np.nan, 'Hum': np.nan, 'LDR': np.nan,
        })

    return samples[:TARGET_SAMPLES]


def compute_jitter(samples: list[dict]) -> list[dict]:
    """Hitung jitter antar sampel valid yang berurutan."""
    prev_delay = None
    for s in samples:
        if s['Status'] == 'Valid':
            if prev_delay is not None:
                s['Jitter(ms)'] = abs(s['Delay(ms)'] - prev_delay)
            else:
                s['Jitter(ms)'] = 0.0
            prev_delay = s['Delay(ms)']
        else:
            s['Jitter(ms)'] = 0.0
    return samples


def compute_stats(samples: list[dict]) -> dict:
    """Hitung statistik QoS dari 20 sampel."""
    valid  = [s for s in samples if s['Status'] == 'Valid']
    lost   = [s for s in samples if s['Status'] == 'Lost']
    n      = len(samples)

    paket_kirim   = n * 28          # 1 siklus = 28 paket
    paket_terima  = len(valid) * 28
    packet_loss   = round(len(lost) / n * 100, 2) if n else 0
    pdr           = round(len(valid) / n * 100, 2) if n else 0

    delays    = [s['Delay(ms)']       for s in valid]
    thrus     = [s['Throughput(bps)'] for s in valid]
    jitters   = [s.get('Jitter(ms)', 0) for s in valid]
    rssis     = [s['RSSI(dBm)']       for s in valid if not np.isnan(s['RSSI(dBm)'])]
    temps     = [s['Temp']            for s in valid if not np.isnan(s.get('Temp', np.nan))]
    hums      = [s['Hum']             for s in valid if not np.isnan(s.get('Hum',  np.nan))]
    ldrs      = [s['LDR']             for s in valid if not np.isnan(s.get('LDR',  np.nan))]

    return {
        'Paket Dikirim'   : paket_kirim,
        'Paket Diterima'  : paket_terima,
        'Packet Loss (%)'  : packet_loss,
        'PDR (%)'          : pdr,
        'Delay (ms)'       : round(np.mean(delays)  if delays  else 0, 2),
        'Jitter (ms)'      : round(np.mean(jitters) if jitters else 0, 2),
        'Throughput (bps)' : round(np.mean(thrus)   if thrus   else 0, 2),
        'RSSI (dBm)'       : round(np.mean(rssis)   if rssis   else np.nan, 2),
        'Suhu (°C)'        : round(np.mean(temps)   if temps   else np.nan, 2),
        'Kelembaban (%)'   : round(np.mean(hums)    if hums    else np.nan, 2),
        'LDR'              : round(np.mean(ldrs)    if ldrs    else np.nan, 2),
        'Sampel Valid'     : len(valid),
        'Sampel Lost'      : len(lost),
    }


def detect_nodes(df: pd.DataFrame) -> list[str]:
    """Deteksi node yang ada dalam data (ED1/ED2/ED3 atau P2P).
    Hanya ambil nilai yang diawali huruf — abaikan angka, NaN, string kosong.
    """
    if 'Node' not in df.columns:
        return []
    nodes = df['Node'].dropna().unique().tolist()
    valid = []
    for n in nodes:
        s = str(n).strip()
        if s and s[0].isalpha() and len(s) >= 2:
            valid.append(s)
    return sorted(set(valid))


def process_file(filepath: str, topology: str, distance: str,
                 time_of_day: str, nodes: list[str] = None) -> list[dict]:
    """
    Proses satu file CSV dan kembalikan list baris hasil QoS.
    Setiap baris = satu node dalam kondisi ini.
    Node selalu di-detect dari CSV agar label seperti ED1 pada P2P terbaca.
    """
    df = read_coolterm_csv(filepath)

    # Selalu auto-detect dari CSV — abaikan nodes yang dikirim dari GUI
    # supaya P2P dengan label ED1 di CSV tetap terbaca dengan benar
    nodes_in_csv = detect_nodes(df)
    if nodes_in_csv:
        nodes = nodes_in_csv
    elif nodes is None:
        nodes = ['ED1']

    rows = []
    for node in nodes:
        samples = extract_samples_from_df(df, node)
        samples = compute_jitter(samples)
        stats   = compute_stats(samples)
        rows.append({
            'Topologi'        : topology,
            'Jarak'           : distance,
            'Waktu'           : time_of_day,
            'Node'            : node,
            **stats,
            'Jalur RSSI'      : '-',   # diisi otomatis saat "Terapkan RSSI ke Hasil" dijalankan
            'Router'          : '-',
            'Jarak C-R (m)'   : '-',
            '_samples'        : samples,   # simpan untuk sheet detail
        })
    return rows
