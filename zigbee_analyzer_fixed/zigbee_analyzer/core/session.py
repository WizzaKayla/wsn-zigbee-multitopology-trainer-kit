"""
core/session.py
Mengelola sesi kerja: menyimpan hasil semua file yang sudah diproses.
"""

import json
import numpy as np
from pathlib import Path


class NpEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, (np.floating, float)) and np.isnan(obj):
            return None
        if isinstance(obj, np.floating):
            return float(obj)
        if isinstance(obj, np.integer):
            return int(obj)
        return super().default(obj)


class Session:
    def __init__(self):
        self.results: list[dict] = []   # list of result dicts from parser
        self.files: list[dict]   = []   # list of {path, topologi, jarak, waktu, nodes}

    def add_result(self, rows: list[dict], meta: dict):
        """Tambah hasil proses file."""
        self.files.append(meta)
        for r in rows:
            # Hindari duplikat (topologi+jarak+waktu+node)
            key = (r['Topologi'], r['Jarak'], r['Waktu'], r['Node'])
            self.results = [
                x for x in self.results
                if (x['Topologi'], x['Jarak'], x['Waktu'], x['Node']) != key
            ]
            self.results.append(r)

    def get_results(self) -> list[dict]:
        return self.results

    def clear(self):
        self.results.clear()
        self.files.clear()

    def is_empty(self) -> bool:
        return len(self.results) == 0

    def summary_text(self) -> str:
        if self.is_empty():
            return 'Belum ada data yang dimuat.'
        lines = [f'Total kondisi: {len(self.results)}']
        for r in self.results:
            lines.append(
                f"  • {r['Topologi']} | {r['Jarak']} | {r['Waktu']} | "
                f"{r['Node']}  →  Valid={r['Sampel Valid']}, Lost={r['Sampel Lost']}"
            )
        return '\n'.join(lines)

    def save_session(self, path: str):
        """Simpan session ke JSON (tanpa _samples untuk ukuran kecil)."""
        export = []
        for r in self.results:
            row = {k: v for k, v in r.items() if k != '_samples'}
            export.append(row)
        with open(path, 'w') as f:
            json.dump(export, f, cls=NpEncoder, indent=2)
