"""
core/charts.py
Membuat grafik QoS resolusi 300 dpi dan menyimpan ke folder Grafik_Hasil/.
"""

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from pathlib import Path

# ── Desain visual ─────────────────────────────────────────────────────────────
TOPO_STYLE = {
    'P2P' : {'color': '#1E3A5F', 'marker': 'o', 'ls': '-',  'lw': 2.0},
    'Star': {'color': '#2980B9', 'marker': 's', 'ls': '--', 'lw': 2.0},
    'Mesh': {'color': '#117A65', 'marker': '^', 'ls': '-.',  'lw': 2.0},
    'Tree': {'color': '#6E2F9A', 'marker': 'D', 'ls': ':',  'lw': 2.0},
}

JARAK_ORDER = ['5 m', '10 m', '15 m']

CHART_META = {
    'Delay (ms)'       : {'title': 'Delay vs Jarak', 'ylabel': 'Delay (ms)',          'fname': 'delay_vs_jarak.png'},
    'Throughput (bps)' : {'title': 'Throughput vs Jarak', 'ylabel': 'Throughput (bps)', 'fname': 'throughput_vs_jarak.png'},
    'PDR (%)'          : {'title': 'PDR vs Jarak', 'ylabel': 'PDR (%)',               'fname': 'pdr_vs_jarak.png'},
    'RSSI (dBm)'       : {'title': 'RSSI vs Jarak', 'ylabel': 'RSSI (dBm)',           'fname': 'rssi_vs_jarak.png'},
}

WAKTU_ORDER  = ['Pagi', 'Siang']
WAKTU_COLOR  = {'Pagi': '#F39C12', 'Siang': '#E74C3C'}


def _setup_ax(ax, title: str, xlabel: str, ylabel: str):
    """Styling sumbu seragam."""
    ax.set_title(title, fontsize=13, fontweight='bold', pad=10, color='#1E3A5F')
    ax.set_xlabel(xlabel, fontsize=11, labelpad=6)
    ax.set_ylabel(ylabel, fontsize=11, labelpad=6)
    ax.tick_params(labelsize=10)
    ax.grid(True, linestyle='--', alpha=0.45, color='#B0C4DE')
    ax.set_facecolor('#F8FBFF')
    for spine in ax.spines.values():
        spine.set_edgecolor('#B0C4DE')
    ax.legend(fontsize=9, framealpha=0.9, edgecolor='#B0C4DE',
              loc='best', ncol=1)


def _prepare_chart_data(all_results: list[dict]) -> pd.DataFrame:
    """
    Buat DataFrame rata-rata per (Topologi, Jarak) dari seluruh kondisi.
    Rata-rata Pagi+Siang dan seluruh node (ambil 'Rata-rata Topologi' jika ada,
    jika tidak rata-rata semua node).
    """
    rows = []
    for r in all_results:
        rows.append({
            'Topologi'        : r['Topologi'],
            'Jarak'           : r['Jarak'],
            'Waktu'           : r['Waktu'],
            'Node'            : r['Node'],
            'Delay (ms)'      : r['Delay (ms)'],
            'Throughput (bps)': r['Throughput (bps)'],
            'PDR (%)'         : r['PDR (%)'],
            'RSSI (dBm)'      : r['RSSI (dBm)'],
            'Suhu (°C)'       : r.get('Suhu (°C)', np.nan),
            'LDR'             : r.get('LDR', np.nan),
        })
    df = pd.DataFrame(rows)

    # Rata-rata semua node & waktu per (Topologi, Jarak)
    numeric = ['Delay (ms)', 'Throughput (bps)', 'PDR (%)', 'RSSI (dBm)']
    agg = df.groupby(['Topologi', 'Jarak'])[numeric].mean().reset_index()
    return agg


def _generate_environment_chart(all_results: list[dict], out_dir: Path) -> str | None:
    """
    Grafik sederhana (bar chart) rata-rata Suhu (°C) dan LDR
    berdasarkan WAKTU PENGUJIAN (Pagi vs Siang) — digabung dari
    SELURUH topologi & jarak yang sudah dimuat.
    Ini parameter pendukung kondisi lingkungan, bukan parameter QoS.
    """
    df = pd.DataFrame(all_results)
    if df.empty or 'Waktu' not in df.columns:
        return None
    if 'Suhu (°C)' not in df.columns or 'LDR' not in df.columns:
        return None

    agg = df.groupby('Waktu')[['Suhu (°C)', 'LDR']].mean()
    waktu_list = [w for w in WAKTU_ORDER if w in agg.index]
    if not waktu_list:
        waktu_list = sorted(agg.index.tolist())
    if not waktu_list:
        return None

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 5), dpi=300)
    colors = [WAKTU_COLOR.get(w, '#2D6A9F') for w in waktu_list]

    # ── Subplot 1: Suhu ──
    suhu_vals = [agg.loc[w, 'Suhu (°C)'] for w in waktu_list]
    bars1 = ax1.bar(waktu_list, suhu_vals, color=colors, width=0.5,
                     edgecolor='white', linewidth=1.2, zorder=3)
    for b, v in zip(bars1, suhu_vals):
        if not pd.isna(v):
            ax1.annotate(f'{v:.1f}°C', xy=(b.get_x() + b.get_width()/2, v),
                         xytext=(0, 6), textcoords='offset points',
                         ha='center', fontsize=10, fontweight='bold', color='#1E3A5F')
    _setup_ax_no_legend(ax1, 'Rata-rata Suhu (DHT22)', 'Waktu Pengujian', 'Suhu (°C)')

    # ── Subplot 2: LDR ──
    ldr_vals = [agg.loc[w, 'LDR'] for w in waktu_list]
    bars2 = ax2.bar(waktu_list, ldr_vals, color=colors, width=0.5,
                     edgecolor='white', linewidth=1.2, zorder=3)
    for b, v in zip(bars2, ldr_vals):
        if not pd.isna(v):
            ax2.annotate(f'{v:.0f}', xy=(b.get_x() + b.get_width()/2, v),
                         xytext=(0, 6), textcoords='offset points',
                         ha='center', fontsize=10, fontweight='bold', color='#1E3A5F')
    _setup_ax_no_legend(ax2, 'Rata-rata Intensitas Cahaya (LDR)', 'Waktu Pengujian', 'LDR (raw)')

    fig.suptitle('Kondisi Lingkungan Pengujian: Pagi vs Siang',
                  fontsize=13, fontweight='bold', color='#1E3A5F', y=1.02)
    fig.tight_layout(pad=1.5)
    out_path = out_dir / 'lingkungan_pagi_siang.png'
    fig.savefig(str(out_path), dpi=300, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    return str(out_path)


def _setup_ax_no_legend(ax, title: str, xlabel: str, ylabel: str):
    ax.set_title(title, fontsize=12, fontweight='bold', pad=10, color='#1E3A5F')
    ax.set_xlabel(xlabel, fontsize=10, labelpad=6)
    ax.set_ylabel(ylabel, fontsize=10, labelpad=6)
    ax.tick_params(labelsize=9)
    ax.grid(True, axis='y', linestyle='--', alpha=0.45, color='#B0C4DE')
    ax.set_facecolor('#F8FBFF')
    for spine in ax.spines.values():
        spine.set_edgecolor('#B0C4DE')


def generate_charts(all_results: list[dict], out_folder: str) -> list[str]:
    """
    Buat 4 grafik PNG 300 dpi dan simpan ke out_folder.
    Kembalikan list path file yang dibuat.
    """
    out_dir = Path(out_folder)
    out_dir.mkdir(parents=True, exist_ok=True)

    agg  = _prepare_chart_data(all_results)
    topos = agg['Topologi'].unique().tolist()

    # Urutkan jarak
    jarak_list = [j for j in JARAK_ORDER if j in agg['Jarak'].unique()]
    if not jarak_list:
        jarak_list = sorted(agg['Jarak'].unique())

    saved = []
    for metric, meta in CHART_META.items():
        fig, ax = plt.subplots(figsize=(8, 5), dpi=300)

        for topo in ['P2P', 'Star', 'Mesh', 'Tree']:
            if topo not in topos:
                continue
            grp = agg[agg['Topologi'] == topo].set_index('Jarak')
            y = []
            for j in jarak_list:
                if j in grp.index:
                    val = grp.loc[j, metric]
                    y.append(np.nan if pd.isna(val) else val)
                else:
                    y.append(np.nan)

            st = TOPO_STYLE[topo]
            ax.plot(
                jarak_list, y,
                color=st['color'], marker=st['marker'],
                linestyle=st['ls'], linewidth=st['lw'],
                markersize=8, label=topo,
                zorder=3
            )
            # Anotasi nilai
            for xi, (xv, yv) in enumerate(zip(jarak_list, y)):
                if not np.isnan(yv):
                    ax.annotate(
                        f'{yv:.1f}',
                        xy=(xv, yv), xytext=(0, 8),
                        textcoords='offset points',
                        ha='center', fontsize=8, color=st['color'],
                        fontweight='bold',
                    )

        _setup_ax(ax, meta['title'], 'Jarak Pengujian', meta['ylabel'])
        ax.set_xticks(range(len(jarak_list)))
        ax.set_xticklabels(jarak_list)

        fig.tight_layout(pad=1.5)
        out_path = out_dir / meta['fname']
        fig.savefig(str(out_path), dpi=300, bbox_inches='tight',
                    facecolor='white')
        plt.close(fig)
        saved.append(str(out_path))

    # ── Grafik kondisi lingkungan (Suhu & LDR, Pagi vs Siang) ──
    env_path = _generate_environment_chart(all_results, out_dir)
    if env_path:
        saved.append(env_path)

    return saved
