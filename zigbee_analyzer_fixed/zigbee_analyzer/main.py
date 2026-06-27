"""
main.py
Entry point utama ZigBee WSN QoS Analyzer.

Cara menjalankan:
    python main.py              → buka GUI
    python main.py --cli        → mode CLI batch (lihat argumen di bawah)
"""

import sys
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def run_gui():
    """Jalankan antarmuka GUI tkinter."""
    try:
        from gui.app import run
        run()
    except ImportError as e:
        print(f"[ERROR] Gagal memuat GUI: {e}")
        print("Pastikan tkinter tersedia. Gunakan --cli untuk mode tanpa GUI.")
        sys.exit(1)


def run_cli(args):
    """
    Mode CLI: proses satu file CSV tanpa GUI.
    Berguna untuk batch processing atau pengujian.
    """
    from core.parser   import process_file
    from core.exporter import export_excel
    from core.charts   import generate_charts
    from core.rssi_store import RSSIStore

    nodes = None  # auto-detect
    if args.topology == 'P2P':
        nodes = ['P2P']

    print(f"[INFO] Memproses: {args.file}")
    rows = process_file(args.file, args.topology, args.distance,
                        args.time, nodes)

    rssi_store = RSSIStore()
    rssi_store.apply_to_results(rows)

    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)

    xl_path = out_dir / f'Analisis_{args.topology}_{args.distance}_{args.time}.xlsx'
    export_excel(rows, str(xl_path))
    print(f"[OK] Excel disimpan: {xl_path}")

    chart_dir = out_dir / 'Grafik_Hasil'
    saved = generate_charts(rows, str(chart_dir))
    for p in saved:
        print(f"[OK] Grafik: {p}")

    print("\n=== RINGKASAN HASIL ===")
    for r in rows:
        print(f"\n  Node : {r['Node']}  |  {r['Topologi']} | {r['Jarak']} | {r['Waktu']}")
        print(f"  Valid: {r['Sampel Valid']}  Lost: {r['Sampel Lost']}")
        print(f"  PDR  : {r['PDR (%)']:.2f}%      Delay    : {r['Delay (ms)']:.2f} ms")
        print(f"  Thru : {r['Throughput (bps)']:.2f} bps  Jitter   : {r['Jitter (ms)']:.2f} ms")


def main():
    parser = argparse.ArgumentParser(
        description='ZigBee WSN QoS Analyzer — IEEE 802.15.4'
    )
    parser.add_argument('--cli',      action='store_true', help='Jalankan mode CLI')
    parser.add_argument('--file',     type=str, help='Path file CSV CoolTerm')
    parser.add_argument('--topology', type=str, choices=['P2P','Star','Mesh','Tree'],
                        default='Star')
    parser.add_argument('--distance', type=str, choices=['5 m','10 m','15 m'],
                        default='5 m')
    parser.add_argument('--time',     type=str, choices=['Pagi','Siang'],
                        default='Pagi')
    parser.add_argument('--output',   type=str, default='Hasil_Analisis',
                        help='Folder output')

    args = parser.parse_args()

    if args.cli:
        if not args.file:
            print("[ERROR] Mode CLI memerlukan --file <path_csv>")
            sys.exit(1)
        run_cli(args)
    else:
        run_gui()


if __name__ == '__main__':
    main()
