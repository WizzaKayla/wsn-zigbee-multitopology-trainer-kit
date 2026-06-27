"""
core/rssi_store.py
Menyimpan dan memuat nilai RSSI yang diinput manual dari XCTU.
Format penyimpanan: JSON file rssi_data.json di folder kerja.

Mendukung jalur multi-hop (Mesh/Tree):
  - 'Langsung (C→ED)'   : RSSI diukur langsung Coordinator ke End Device
  - 'Via Router (C→R)'  : RSSI yang diinput adalah RSSI hop terakhir C→R
                           (router yang dilewati dicatat di field 'router',
                           jarak fisik C→R dalam meter dicatat di 'jarak_cr'
                           — opsional, berguna kalau posisi Router berubah-ubah
                           tiap kondisi uji, seperti pada topologi Tree)
File rssi_data.json lama (format angka polos, tanpa jalur/router/jarak_cr)
tetap otomatis terbaca sebagai jalur 'Langsung (C→ED)' demi kompatibilitas.
"""

import json
import numpy as np
from pathlib import Path

DEFAULT_PATH = Path('rssi_data.json')

JALUR_LANGSUNG = 'Langsung (C→ED)'
JALUR_VIA_ROUTER = 'Via Router (C→R)'


class RSSIStore:
    """
    Key: (topologi, jarak, waktu, node)  →  entri RSSI
    Entri tersimpan sebagai dict: {'rssi': float, 'jalur': str, 'router': str}
    (format lama berupa float polos masih didukung saat dibaca / _load)
    """

    def __init__(self, filepath=DEFAULT_PATH):
        self.filepath = Path(filepath)
        self._data: dict = {}
        self._load()

    # ── Internal ──────────────────────────────────────────────────────────────
    def _key(self, topologi, jarak, waktu, node) -> str:
        return f'{topologi}|{jarak}|{waktu}|{node}'

    def _load(self):
        if self.filepath.exists():
            try:
                with open(self.filepath, 'r') as f:
                    self._data = json.load(f)
            except Exception:
                self._data = {}

    def _save(self):
        with open(self.filepath, 'w') as f:
            json.dump(self._data, f, indent=2)

    def _normalize(self, entry) -> dict:
        """Pastikan entri selalu berbentuk dict {rssi, jalur, router, jarak_cr},
        baik dari data lama (float polos) maupun data baru (dict)."""
        if isinstance(entry, dict):
            return {
                'rssi': entry.get('rssi', float('nan')),
                'jalur': entry.get('jalur', JALUR_LANGSUNG),
                'router': entry.get('router', ''),
                'jarak_cr': entry.get('jarak_cr', None),
            }
        # Data lama: nilai RSSI polos (float/int)
        return {'rssi': entry, 'jalur': JALUR_LANGSUNG, 'router': '', 'jarak_cr': None}

    # ── Public API ────────────────────────────────────────────────────────────
    def set(self, topologi: str, jarak: str, waktu: str, node: str,
            rssi: float, jalur: str = JALUR_LANGSUNG, router: str = '',
            jarak_cr=None):
        """Simpan nilai RSSI beserta jalur pengukurannya.

        jalur: JALUR_LANGSUNG ('Langsung (C→ED)') atau
               JALUR_VIA_ROUTER ('Via Router (C→R)')
        router: nama router yang dilewati (mis. 'R1', 'R2'), hanya relevan
                kalau jalur = JALUR_VIA_ROUTER.
        jarak_cr: jarak fisik Coordinator→Router dalam meter (float, opsional).
                Berguna saat posisi Router tidak selalu di tengah / berubah-ubah
                tiap kondisi uji (misalnya pada topologi Tree).
        """
        self._data[self._key(topologi, jarak, waktu, node)] = {
            'rssi': rssi, 'jalur': jalur, 'router': router, 'jarak_cr': jarak_cr,
        }
        self._save()

    def get(self, topologi: str, jarak: str, waktu: str, node: str) -> float:
        """Ambil nilai RSSI saja (float); kembalikan NaN jika belum ada.
        Dipertahankan agar pemanggil lama (apply_to_results, dst) tetap jalan."""
        raw = self._data.get(self._key(topologi, jarak, waktu, node))
        if raw is None:
            return float('nan')
        val = self._normalize(raw)['rssi']
        return float(val) if val is not None else float('nan')

    def get_entry(self, topologi: str, jarak: str, waktu: str, node: str) -> dict:
        """Ambil entri lengkap (rssi, jalur, router, jarak_cr). Default jika belum ada."""
        raw = self._data.get(self._key(topologi, jarak, waktu, node))
        if raw is None:
            return {'rssi': float('nan'), 'jalur': JALUR_LANGSUNG, 'router': '', 'jarak_cr': None}
        return self._normalize(raw)

    def apply_to_results(self, all_results: list[dict]) -> list[dict]:
        """Isi kolom RSSI (dan metadata jalur/jarak) pada setiap baris hasil dari store."""
        for r in all_results:
            entry = self.get_entry(r['Topologi'], r['Jarak'], r['Waktu'], r['Node'])
            rssi = entry['rssi']
            r['RSSI (dBm)'] = rssi
            r['Jalur RSSI'] = entry['jalur']
            r['Router'] = entry['router']
            r['Jarak C-R (m)'] = entry['jarak_cr'] if entry['jarak_cr'] is not None else '-'
            # Juga update ke sampel individual
            for s in r.get('_samples', []):
                s['RSSI(dBm)'] = rssi if s['Status'] == 'Valid' else float('nan')
        return all_results

    def all_entries(self) -> list[dict]:
        """Kembalikan semua entri RSSI sebagai list dict."""
        entries = []
        for k, v in self._data.items():
            parts = k.split('|')
            if len(parts) == 4:
                norm = self._normalize(v)
                entries.append({
                    'Topologi': parts[0], 'Jarak': parts[1],
                    'Waktu': parts[2],    'Node': parts[3],
                    'RSSI (dBm)': norm['rssi'],
                    'Jalur': norm['jalur'],
                    'Router': norm['router'],
                    'Jarak C-R (m)': norm['jarak_cr'] if norm['jarak_cr'] is not None else '-',
                })
        return entries

    def delete(self, topologi: str, jarak: str, waktu: str, node: str):
        k = self._key(topologi, jarak, waktu, node)
        if k in self._data:
            del self._data[k]
            self._save()
