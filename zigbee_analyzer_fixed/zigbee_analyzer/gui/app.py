"""
gui/app.py
Aplikasi GUI tkinter untuk ZigBee WSN QoS Analyzer.
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import threading
import os
import sys
from pathlib import Path

# Pastikan path root bisa diimport
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.parser   import process_file, detect_nodes
from core.exporter import export_excel
from core.charts   import generate_charts
from core.rssi_store import RSSIStore, JALUR_LANGSUNG, JALUR_VIA_ROUTER
from core.session  import Session

# ── Konstanta pilihan ─────────────────────────────────────────────────────────
TOPOLOGIES   = ['P2P', 'Star', 'Mesh', 'Tree']
DISTANCES    = ['5 m', '10 m', '15 m']
TIMES        = ['Pagi', 'Siang']
NODES_MULTI  = ['ED1', 'ED2', 'ED3']
NODES_P2P    = ['P2P']
JALUR_OPTIONS = [JALUR_LANGSUNG, JALUR_VIA_ROUTER]
ROUTERS      = ['R1', 'R2']


# ══════════════════════════════════════════════════════════════════════════════
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('ZigBee WSN QoS Analyzer  —  IEEE 802.15.4')
        self.geometry('900x680')
        self.resizable(True, True)
        self.configure(bg='#F0F4F8')

        self.session    = Session()
        self.rssi_store = RSSIStore('rssi_data.json')

        self._build_styles()
        self._build_ui()
        self._refresh_log('Selamat datang! Muat file CSV untuk memulai analisis.')

    # ── Styles ───────────────────────────────────────────────────────────────
    def _build_styles(self):
        style = ttk.Style(self)
        style.theme_use('clam')
        style.configure('TFrame',       background='#F0F4F8')
        style.configure('Card.TFrame',  background='#FFFFFF', relief='flat')
        style.configure('TLabel',       background='#F0F4F8', font=('Arial', 10))
        style.configure('Title.TLabel', background='#1E3A5F', foreground='white',
                        font=('Arial', 13, 'bold'), padding=10)
        style.configure('Section.TLabel', background='#2D6A9F', foreground='white',
                        font=('Arial', 10, 'bold'), padding=6)
        style.configure('TButton', font=('Arial', 10), padding=6)
        style.configure('Primary.TButton', background='#1E3A5F', foreground='white',
                        font=('Arial', 10, 'bold'))
        style.map('Primary.TButton',
                  background=[('active', '#2D6A9F'), ('pressed', '#152B47')])
        style.configure('Success.TButton', background='#117A65', foreground='white',
                        font=('Arial', 10, 'bold'))
        style.map('Success.TButton',
                  background=[('active', '#0E6655'), ('pressed', '#0A5244')])
        style.configure('Danger.TButton', background='#922B21', foreground='white',
                        font=('Arial', 10, 'bold'))
        style.configure('TCombobox', font=('Arial', 10))
        style.configure('TNotebook', background='#F0F4F8')
        style.configure('TNotebook.Tab', font=('Arial', 10, 'bold'), padding=[10, 5])

    # ── UI utama ──────────────────────────────────────────────────────────────
    def _build_ui(self):
        # Header
        hdr = tk.Frame(self, bg='#1E3A5F', height=50)
        hdr.pack(fill='x')
        tk.Label(hdr, text='⚡  ZigBee WSN QoS Analyzer  —  IEEE 802.15.4',
                 bg='#1E3A5F', fg='white',
                 font=('Arial', 14, 'bold')).pack(side='left', padx=16, pady=10)

        # Notebook tabs
        nb = ttk.Notebook(self)
        nb.pack(fill='both', expand=True, padx=10, pady=8)

        self._tab_load   = ttk.Frame(nb)
        self._tab_rssi   = ttk.Frame(nb)
        self._tab_export = ttk.Frame(nb)

        nb.add(self._tab_load,   text='  📂  Muat Data CSV  ')
        nb.add(self._tab_rssi,   text='  📡  Input RSSI  ')
        nb.add(self._tab_export, text='  💾  Ekspor & Grafik  ')

        self._build_tab_load()
        self._build_tab_rssi()
        self._build_tab_export()

        # Log bawah
        log_frame = tk.LabelFrame(self, text=' Log Aktivitas ',
                                   bg='#F0F4F8', font=('Arial', 9, 'bold'),
                                   fg='#1E3A5F')
        log_frame.pack(fill='x', padx=10, pady=(0, 8))
        self.log_box = scrolledtext.ScrolledText(
            log_frame, height=6, font=('Consolas', 9),
            bg='#1A1A2E', fg='#A8D8EA', insertbackground='white',
            relief='flat', state='disabled'
        )
        self.log_box.pack(fill='x', padx=4, pady=4)

    # ── Tab 1: Muat Data ──────────────────────────────────────────────────────
    def _build_tab_load(self):
        f = self._tab_load
        f.configure(style='TFrame')

        # Panel kiri: form metadata
        left = ttk.LabelFrame(f, text=' Metadata File CSV ', padding=10)
        left.pack(side='left', fill='y', padx=8, pady=8)

        def lbl(text, row):
            ttk.Label(left, text=text).grid(row=row, column=0, sticky='w', pady=3)

        lbl('Topologi:', 0);   self.v_topo  = tk.StringVar(value='Star')
        lbl('Jarak:',   1);   self.v_jarak = tk.StringVar(value='5 m')
        lbl('Waktu:',   2);   self.v_waktu = tk.StringVar(value='Pagi')

        cb_topo  = ttk.Combobox(left, textvariable=self.v_topo,  values=TOPOLOGIES, width=10, state='readonly')
        cb_jarak = ttk.Combobox(left, textvariable=self.v_jarak, values=DISTANCES,  width=10, state='readonly')
        cb_waktu = ttk.Combobox(left, textvariable=self.v_waktu, values=TIMES,      width=10, state='readonly')

        cb_topo.grid (row=0, column=1, padx=6, pady=3, sticky='w')
        cb_jarak.grid(row=1, column=1, padx=6, pady=3, sticky='w')
        cb_waktu.grid(row=2, column=1, padx=6, pady=3, sticky='w')

        cb_topo.bind('<<ComboboxSelected>>', self._on_topo_change)

        ttk.Separator(left, orient='horizontal').grid(
            row=3, column=0, columnspan=2, sticky='ew', pady=8)

        ttk.Label(left, text='Node (otomatis dari CSV):',
                  font=('Arial', 9, 'italic')).grid(
            row=4, column=0, columnspan=2, sticky='w')

        self._node_info_lbl = ttk.Label(left, text='—', foreground='#2D6A9F',
                                         font=('Arial', 9, 'bold'))
        self._node_info_lbl.grid(row=5, column=0, columnspan=2, sticky='w', pady=2)

        ttk.Button(left, text='📂  Pilih & Proses File CSV',
                   style='Primary.TButton',
                   command=self._load_file).grid(
            row=6, column=0, columnspan=2, sticky='ew', pady=10)

        ttk.Button(left, text='🗑️  Reset Semua Data',
                   style='Danger.TButton',
                   command=self._reset_session).grid(
            row=7, column=0, columnspan=2, sticky='ew', pady=2)

        # Panel kanan: tabel session
        right = ttk.LabelFrame(f, text=' Data yang Sudah Dimuat ', padding=8)
        right.pack(side='left', fill='both', expand=True, padx=(0, 8), pady=8)

        cols = ('Topologi', 'Jarak', 'Waktu', 'Node', 'Valid', 'Lost')
        self.tree_session = ttk.Treeview(right, columns=cols, show='headings', height=14)
        for c in cols:
            self.tree_session.heading(c, text=c)
            self.tree_session.column(c, width=90, anchor='center')
        vsb = ttk.Scrollbar(right, orient='vertical', command=self.tree_session.yview)
        self.tree_session.configure(yscrollcommand=vsb.set)
        self.tree_session.pack(side='left', fill='both', expand=True)
        vsb.pack(side='right', fill='y')

    def _on_topo_change(self, event=None):
        topo = self.v_topo.get()
        self._node_info_lbl.config(
            text='ED1, ED2, ED3' if topo != 'P2P' else 'P2P (1 End Device)'
        )

    def _load_file(self):
        path = filedialog.askopenfilename(
            title='Pilih file CSV CoolTerm',
            filetypes=[('CSV files', '*.csv'), ('All files', '*.*')]
        )
        if not path:
            return

        topo  = self.v_topo.get()
        jarak = self.v_jarak.get()
        waktu = self.v_waktu.get()
        nodes = NODES_P2P if topo == 'P2P' else NODES_MULTI

        self._refresh_log(f'Memproses: {Path(path).name}  [{topo} | {jarak} | {waktu}]')

        def run():
            try:
                rows = process_file(path, topo, jarak, waktu, nodes)
                self.rssi_store.apply_to_results(rows)
                meta = {'path': path, 'topo': topo, 'jarak': jarak,
                        'waktu': waktu, 'nodes': nodes}
                self.session.add_result(rows, meta)
                self.after(0, self._refresh_session_table)
                self.after(0, self._refresh_rv_combo_options)
                self.after(0, lambda: self._refresh_log(
                    f'✅ Berhasil: {len(rows)} node diproses dari {Path(path).name}'
                ))
            except Exception as e:
                self.after(0, lambda: messagebox.showerror('Error', str(e)))
                self.after(0, lambda: self._refresh_log(f'❌ Error: {e}'))

        threading.Thread(target=run, daemon=True).start()

    def _reset_session(self):
        if messagebox.askyesno('Konfirmasi', 'Reset semua data yang sudah dimuat?'):
            self.session.clear()
            self._refresh_session_table()
            self._refresh_log('🗑️  Session direset.')

    def _refresh_session_table(self):
        for item in self.tree_session.get_children():
            self.tree_session.delete(item)
        for r in self.session.get_results():
            self.tree_session.insert('', 'end', values=(
                r['Topologi'], r['Jarak'], r['Waktu'], r['Node'],
                r['Sampel Valid'], r['Sampel Lost']
            ))

    # ── Tab 2: Input RSSI ────────────────────────────────────────────────────
    def _build_tab_rssi(self):
        f = self._tab_rssi

        form = ttk.LabelFrame(f, text=' Input RSSI Manual (dari XCTU) ', padding=12)
        form.pack(side='left', fill='y', padx=10, pady=10)

        def lbl(text, row):
            ttk.Label(form, text=text).grid(row=row, column=0, sticky='w', pady=4)

        lbl('Pilih Data Termuat:', 0)
        self.rv_combo_key = tk.StringVar()
        self.cb_rv_combo = ttk.Combobox(form, textvariable=self.rv_combo_key,
                                         values=[], width=34, state='readonly')
        self.cb_rv_combo.grid(row=0, column=1, padx=6, pady=4, sticky='w')
        self.cb_rv_combo.bind('<<ComboboxSelected>>', self._on_rv_combo_change)

        ttk.Button(form, text='🔃  Sinkron dari Data Termuat',
                   command=self._refresh_rv_combo_options).grid(
            row=1, column=0, columnspan=2, sticky='ew', pady=(0, 8))

        # Tampilan read-only hasil pilihan (supaya kelihatan jelas, anti salah)
        lbl('Topologi:', 2);  self.rv_topo  = tk.StringVar(value='-')
        lbl('Jarak:',   3);  self.rv_jarak = tk.StringVar(value='-')
        lbl('Waktu:',   4);  self.rv_waktu = tk.StringVar(value='-')
        lbl('Node:',    5);  self.rv_node  = tk.StringVar(value='-')

        ttk.Label(form, textvariable=self.rv_topo,  foreground='#1E3A5F', font=('Arial', 10, 'bold')).grid(row=2, column=1, padx=6, pady=4, sticky='w')
        ttk.Label(form, textvariable=self.rv_jarak, foreground='#1E3A5F', font=('Arial', 10, 'bold')).grid(row=3, column=1, padx=6, pady=4, sticky='w')
        ttk.Label(form, textvariable=self.rv_waktu, foreground='#1E3A5F', font=('Arial', 10, 'bold')).grid(row=4, column=1, padx=6, pady=4, sticky='w')
        ttk.Label(form, textvariable=self.rv_node,  foreground='#1E3A5F', font=('Arial', 10, 'bold')).grid(row=5, column=1, padx=6, pady=4, sticky='w')

        ttk.Separator(form, orient='horizontal').grid(
            row=6, column=0, columnspan=2, sticky='ew', pady=8)

        # Jalur pengukuran: Langsung (C→ED) atau Via Router (C→R) — untuk Mesh/Tree
        lbl('Jalur RSSI:', 7)
        self.rv_jalur = tk.StringVar(value=JALUR_LANGSUNG)
        self.cb_rv_jalur = ttk.Combobox(form, textvariable=self.rv_jalur,
                                         values=JALUR_OPTIONS, width=20, state='readonly')
        self.cb_rv_jalur.grid(row=7, column=1, padx=6, pady=4, sticky='w')
        self.cb_rv_jalur.bind('<<ComboboxSelected>>', self._on_rv_jalur_change)

        self.rv_router_lbl = ttk.Label(form, text='Router yang dilewati:')
        self.rv_router_lbl.grid(row=8, column=0, sticky='w', pady=4)
        self.rv_router = tk.StringVar(value=ROUTERS[0])
        self.cb_rv_router = ttk.Combobox(form, textvariable=self.rv_router,
                                          values=ROUTERS, width=20, state='readonly')
        self.cb_rv_router.grid(row=8, column=1, padx=6, pady=4, sticky='w')

        # Jarak fisik C→R (opsional) — berguna kalau posisi Router berubah-ubah
        # tiap kondisi uji (misalnya Tree, Router tidak selalu di tengah)
        self.rv_jarak_cr_lbl = ttk.Label(form, text='Jarak C→R (m):')
        self.rv_jarak_cr_lbl.grid(row=9, column=0, sticky='w', pady=4)
        self.rv_jarak_cr = tk.StringVar()
        self.ent_rv_jarak_cr = ttk.Entry(form, textvariable=self.rv_jarak_cr, width=12)
        self.ent_rv_jarak_cr.grid(row=9, column=1, padx=6, pady=4, sticky='w')

        # Disembunyikan default karena jalur default = Langsung (tidak butuh router)
        self.rv_router_lbl.grid_remove()
        self.cb_rv_router.grid_remove()
        self.rv_jarak_cr_lbl.grid_remove()
        self.ent_rv_jarak_cr.grid_remove()

        ttk.Label(form, text='Keterangan:  C = Coordinator, R = Router, ED = End Device.\n'
                              'Pilih "Via Router" kalau ED ini terhubung lewat Router\n'
                              '(RSSI yang diinput = RSSI hop C→R, bukan C→ED).\n'
                              'Jarak C→R opsional — isi kalau posisi Router berubah-ubah\n'
                              'tiap kondisi uji (kosongkan jika selalu di tengah / tetap).',
                  font=('Arial', 8, 'italic'), foreground='#5A6B7A',
                  justify='left').grid(row=10, column=0, columnspan=2, sticky='w', pady=(0, 6))

        lbl('RSSI (dBm):', 11); self.rv_rssi = tk.StringVar()
        ttk.Entry(form, textvariable=self.rv_rssi, width=12).grid(row=11, column=1, padx=6, pady=4, sticky='w')

        ttk.Button(form, text='💾  Simpan RSSI',
                   style='Primary.TButton',
                   command=self._save_rssi).grid(row=12, column=0, columnspan=2, sticky='ew', pady=8)

        ttk.Button(form, text='🔄  Terapkan RSSI ke Hasil',
                   style='Success.TButton',
                   command=self._apply_rssi).grid(row=13, column=0, columnspan=2, sticky='ew', pady=2)

        # Tabel RSSI tersimpan
        right = ttk.LabelFrame(f, text=' RSSI Tersimpan ', padding=8)
        right.pack(side='left', fill='both', expand=True, padx=(0, 10), pady=10)

        cols = ('Topologi', 'Jarak', 'Waktu', 'Node', 'RSSI (dBm)', 'Jalur', 'Router', 'Jarak C-R (m)')
        self.tree_rssi = ttk.Treeview(right, columns=cols, show='headings', height=14)
        for c in cols:
            self.tree_rssi.heading(c, text=c)
            self.tree_rssi.column(c, width=100, anchor='center')
        vsb2 = ttk.Scrollbar(right, orient='vertical', command=self.tree_rssi.yview)
        self.tree_rssi.configure(yscrollcommand=vsb2.set)
        self.tree_rssi.pack(side='left', fill='both', expand=True)
        vsb2.pack(side='right', fill='y')

        ttk.Button(right, text='🗑️  Hapus Entri Terpilih',
                   command=self._delete_rssi_entry).pack(pady=4)

        self._refresh_rssi_table()
        self._refresh_rv_combo_options()

    def _refresh_rv_combo_options(self):
        """Isi dropdown dari kombinasi (Topologi|Jarak|Waktu|Node) yang sudah dimuat di session."""
        options = []
        for r in self.session.get_results():
            key = f"{r['Topologi']} | {r['Jarak']} | {r['Waktu']} | {r['Node']}"
            if key not in options:
                options.append(key)
        self.cb_rv_combo['values'] = options
        if options and self.rv_combo_key.get() not in options:
            self.rv_combo_key.set(options[0])
            self._on_rv_combo_change()
        elif not options:
            self.rv_combo_key.set('')
            self.rv_topo.set('-'); self.rv_jarak.set('-')
            self.rv_waktu.set('-'); self.rv_node.set('-')

    def _on_rv_combo_change(self, event=None):
        key = self.rv_combo_key.get()
        if not key:
            return
        topo, jarak, waktu, node = [p.strip() for p in key.split('|')]
        self.rv_topo.set(topo); self.rv_jarak.set(jarak)
        self.rv_waktu.set(waktu); self.rv_node.set(node)
        # Muat entri RSSI yang sudah ada (jika ada) supaya jalur/router/jarak ikut ter-restore
        entry = self.rssi_store.get_entry(topo, jarak, waktu, node)
        if not (entry['rssi'] != entry['rssi']):  # bukan NaN
            self.rv_rssi.set(str(entry['rssi']))
        else:
            self.rv_rssi.set('')
        self.rv_jalur.set(entry['jalur'] or JALUR_LANGSUNG)
        if entry['router']:
            self.rv_router.set(entry['router'])
        self.rv_jarak_cr.set(str(entry['jarak_cr']) if entry['jarak_cr'] is not None else '')
        self._on_rv_jalur_change()

    def _on_rv_jalur_change(self, event=None):
        """Tampilkan dropdown Router & field Jarak C-R hanya kalau jalur = Via Router (C→R)."""
        if self.rv_jalur.get() == JALUR_VIA_ROUTER:
            self.rv_router_lbl.grid()
            self.cb_rv_router.grid()
            self.rv_jarak_cr_lbl.grid()
            self.ent_rv_jarak_cr.grid()
        else:
            self.rv_router_lbl.grid_remove()
            self.cb_rv_router.grid_remove()
            self.rv_jarak_cr_lbl.grid_remove()
            self.ent_rv_jarak_cr.grid_remove()

    def _save_rssi(self):
        if self.rv_topo.get() == '-' or not self.rv_combo_key.get():
            messagebox.showwarning(
                'Peringatan',
                'Pilih dulu data yang sudah dimuat dari dropdown "Pilih Data Termuat".\n'
                'Klik "🔃 Sinkron dari Data Termuat" kalau dropdown masih kosong.'
            )
            return
        try:
            rssi_val = float(self.rv_rssi.get())
        except ValueError:
            messagebox.showerror('Error', 'Nilai RSSI harus berupa angka (contoh: -65.3)')
            return

        jalur = self.rv_jalur.get()
        router = self.rv_router.get() if jalur == JALUR_VIA_ROUTER else ''
        if jalur == JALUR_VIA_ROUTER and not router:
            messagebox.showerror('Error', 'Pilih Router yang dilewati (R1/R2) untuk jalur "Via Router".')
            return

        # Jarak C→R bersifat opsional — boleh dikosongkan (misal Router selalu di tengah)
        jarak_cr = None
        jarak_cr_str = self.rv_jarak_cr.get().strip()
        if jalur == JALUR_VIA_ROUTER and jarak_cr_str:
            try:
                jarak_cr = float(jarak_cr_str)
            except ValueError:
                messagebox.showerror('Error', 'Jarak C→R harus berupa angka (contoh: 4 atau 4.5), atau kosongkan saja.')
                return

        self.rssi_store.set(
            self.rv_topo.get(), self.rv_jarak.get(),
            self.rv_waktu.get(), self.rv_node.get(), rssi_val,
            jalur=jalur, router=router, jarak_cr=jarak_cr,
        )
        self._refresh_rssi_table()
        ket_jalur = f'{jalur} [{router}]' if router else jalur
        ket_jarak = f', Jarak C→R={jarak_cr} m' if jarak_cr is not None else ''
        self._refresh_log(
            f'📡 RSSI disimpan: {self.rv_topo.get()} | {self.rv_jarak.get()} | '
            f'{self.rv_waktu.get()} | {self.rv_node.get()} = {rssi_val} dBm  '
            f'({ket_jalur}{ket_jarak})'
        )

    def _apply_rssi(self):
        if self.session.is_empty():
            messagebox.showwarning('Peringatan', 'Belum ada data yang dimuat.')
            return
        self.rssi_store.apply_to_results(self.session.results)
        self._refresh_log('✅ RSSI berhasil diterapkan ke semua hasil.')

    def _refresh_rssi_table(self):
        for item in self.tree_rssi.get_children():
            self.tree_rssi.delete(item)
        for e in self.rssi_store.all_entries():
            self.tree_rssi.insert('', 'end', values=(
                e['Topologi'], e['Jarak'], e['Waktu'], e['Node'],
                e['RSSI (dBm)'], e['Jalur'], e['Router'], e['Jarak C-R (m)']
            ))

    def _delete_rssi_entry(self):
        sel = self.tree_rssi.selection()
        if not sel:
            return
        for item in sel:
            vals = self.tree_rssi.item(item, 'values')
            self.rssi_store.delete(vals[0], vals[1], vals[2], vals[3])
        self._refresh_rssi_table()
        self._refresh_log('🗑️  Entri RSSI dihapus.')

    # ── Tab 3: Ekspor ─────────────────────────────────────────────────────────
    def _build_tab_export(self):
        f = self._tab_export

        card = ttk.LabelFrame(f, text=' Ekspor Hasil Analisis ', padding=14)
        card.pack(fill='both', expand=True, padx=14, pady=14)

        ttk.Label(card, text='Folder output:', font=('Arial', 10, 'bold')).grid(
            row=0, column=0, sticky='w', pady=6)
        self.v_outdir = tk.StringVar(value=str(Path.cwd() / 'Hasil_Analisis'))
        ttk.Entry(card, textvariable=self.v_outdir, width=50).grid(
            row=0, column=1, padx=8)
        ttk.Button(card, text='📁', command=self._pick_outdir).grid(
            row=0, column=2)

        ttk.Separator(card, orient='horizontal').grid(
            row=1, column=0, columnspan=3, sticky='ew', pady=10)

        ttk.Label(card, text='Pilih output yang ingin dibuat:',
                  font=('Arial', 10, 'bold')).grid(
            row=2, column=0, columnspan=3, sticky='w')

        self.v_do_excel  = tk.BooleanVar(value=True)
        self.v_do_charts = tk.BooleanVar(value=True)

        ttk.Checkbutton(card, text='📊  File Excel (.xlsx) — Summary + Data Mentah',
                        variable=self.v_do_excel).grid(
            row=3, column=0, columnspan=3, sticky='w', pady=4)
        ttk.Checkbutton(card, text='📈  Grafik PNG 300 dpi — Delay, Throughput, PDR, RSSI vs Jarak',
                        variable=self.v_do_charts).grid(
            row=4, column=0, columnspan=3, sticky='w', pady=4)

        ttk.Separator(card, orient='horizontal').grid(
            row=5, column=0, columnspan=3, sticky='ew', pady=10)

        ttk.Button(card, text='🚀  Ekspor Sekarang',
                   style='Success.TButton',
                   command=self._do_export).grid(
            row=6, column=0, columnspan=3, sticky='ew', ipady=6)

        # Progress
        self.progress = ttk.Progressbar(card, mode='indeterminate')
        self.progress.grid(row=7, column=0, columnspan=3, sticky='ew', pady=8)

        # Preview ringkasan
        preview_frame = ttk.LabelFrame(card, text=' Pratinjau Ringkasan Session ',
                                        padding=8)
        preview_frame.grid(row=8, column=0, columnspan=3, sticky='nsew', pady=4)
        card.rowconfigure(8, weight=1)
        card.columnconfigure(1, weight=1)

        self.preview_txt = scrolledtext.ScrolledText(
            preview_frame, height=10, font=('Consolas', 9),
            bg='#F8FBFF', fg='#1E3A5F', state='disabled', relief='flat'
        )
        self.preview_txt.pack(fill='both', expand=True)

        ttk.Button(card, text='🔍  Refresh Pratinjau',
                   command=self._refresh_preview).grid(
            row=9, column=0, columnspan=3, pady=4)

    def _pick_outdir(self):
        d = filedialog.askdirectory(title='Pilih Folder Output')
        if d:
            self.v_outdir.set(d)

    def _refresh_preview(self):
        txt = self.session.summary_text()
        self.preview_txt.config(state='normal')
        self.preview_txt.delete('1.0', 'end')
        self.preview_txt.insert('end', txt)
        self.preview_txt.config(state='disabled')

    def _do_export(self):
        if self.session.is_empty():
            messagebox.showwarning('Peringatan', 'Belum ada data yang dimuat.')
            return

        out_dir = Path(self.v_outdir.get())
        out_dir.mkdir(parents=True, exist_ok=True)
        results = self.session.get_results()

        self.progress.start(10)
        self._refresh_log('⏳ Memulai ekspor...')

        def run():
            msgs = []
            try:
                if self.v_do_excel.get():
                    xl_path = out_dir / 'Analisis_QoS_ZigBee.xlsx'
                    export_excel(results, str(xl_path))
                    msgs.append(f'✅ Excel: {xl_path}')

                if self.v_do_charts.get():
                    chart_dir = out_dir / 'Grafik_Hasil'
                    saved = generate_charts(results, str(chart_dir))
                    for p in saved:
                        msgs.append(f'📈 Grafik: {p}')

                self.session.save_session(str(out_dir / 'session.json'))
                msgs.append(f'💾 Session JSON: {out_dir / "session.json"}')

            except Exception as e:
                self.after(0, lambda: messagebox.showerror('Error Ekspor', str(e)))
                self.after(0, lambda: self._refresh_log(f'❌ Error: {e}'))
            finally:
                self.after(0, self.progress.stop)

            for m in msgs:
                self.after(0, lambda msg=m: self._refresh_log(msg))

            self.after(0, lambda: messagebox.showinfo(
                'Selesai', f'Ekspor selesai!\nOutput: {out_dir}'
            ))

        threading.Thread(target=run, daemon=True).start()

    # ── Log ───────────────────────────────────────────────────────────────────
    def _refresh_log(self, msg: str):
        self.log_box.config(state='normal')
        self.log_box.insert('end', msg + '\n')
        self.log_box.see('end')
        self.log_box.config(state='disabled')


# ── Entry point ───────────────────────────────────────────────────────────────
def run():
    app = App()
    app.mainloop()


if __name__ == '__main__':
    run()
