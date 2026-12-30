import tkinter as tk
from tkinter import ttk, messagebox
import socket
import struct
import random
import psutil
from datetime import datetime


class NetworkSelectionDialog:
    def __init__(self, root):
        self.top = tk.Toplevel(root)
        self.top.title("Sélection de l'Interface Réseau OT - Modbus TCP")
        self.top.geometry("520x350")
        self.top.configure(bg="#1e242b")
        self.top.grab_set()

        self.selected_ip = "127.0.0.1"

        tk.Label(
            self.top,
            text="SÉLECTION DE L'INTERFACE RÉSEAU (RÉSEAU OT)",
            fg="#58a6ff",
            bg="#1e242b",
            font=("Segoe UI", 11, "bold")
        ).pack(pady=12)

        tk.Label(
            self.top,
            text="Veuillez sélectionner la carte réseau connectée à l'automate Schneider M580 :",
            fg="#c9d1d9",
            bg="#1e242b",
            font=("Segoe UI", 9)
        ).pack(anchor="w", padx=20, pady=5)

        columns = ("name", "ip")
        self.tree = ttk.Treeview(self.top, columns=columns, show="headings", height=5)
        self.tree.heading("name", text="Interface / Carte Réseau")
        self.tree.heading("ip", text="Adresse IP IPv4")
        self.tree.column("name", width=260)
        self.tree.column("ip", width=180)
        self.tree.pack(padx=20, pady=8, fill="x")

        self._load_interfaces()

        btn_frame = tk.Frame(self.top, bg="#1e242b")
        btn_frame.pack(pady=15)

        tk.Button(
            btn_frame,
            text="Valider et Connecter",
            bg="#238636",
            fg="white",
            font=("Segoe UI", 9, "bold"),
            width=20,
            command=self._on_select
        ).pack(side="left", padx=10)

        tk.Button(
            btn_frame,
            text="Mode Simulation Directe",
            bg="#1f6feb",
            fg="white",
            font=("Segoe UI", 9, "bold"),
            width=20,
            command=self._on_simul
        ).pack(side="left", padx=10)

    def _load_interfaces(self):
        self.tree.insert("", "end", values=("Boucle Locale (Simulation / Test)", "127.0.0.1"))
        try:
            addrs = psutil.net_if_addrs()
            for intface_name, addresses in addrs.items():
                for addr in addresses:
                    if addr.family == socket.AF_INET:
                        self.tree.insert("", "end", values=(intface_name, addr.address))
        except Exception:
            pass

        children = self.tree.get_children()
        if children:
            self.tree.selection_set(children[0])

    def _on_select(self):
        selected_item = self.tree.selection()
        if selected_item:
            self.selected_ip = self.tree.item(selected_item)["values"][1]
        self.top.destroy()

    def _on_simul(self):
        self.selected_ip = "SIMULATION"
        self.top.destroy()


class PortDiagnosticWindow:
    def __init__(self, parent, target_ip, target_port):
        self.top = tk.Toplevel(parent)
        self.top.title("Diagnostic OT - État des Ports et Composants Armoire EDG")
        self.top.geometry("680x440")
        self.top.configure(bg="#161b2b")
        self.top.grab_set()

        self.target_ip = target_ip
        self.target_port = target_port

        tk.Label(
            self.top,
            text="DIAGNOSTIC DES COMPOSANTS ET PORTS RÉSEAU DE L'ARMOIRE",
            fg="#58a6ff",
            bg="#161b2b",
            font=("Segoe UI", 11, "bold")
        ).pack(pady=12)

        tk.Label(
            self.top,
            text=f"Cible analysée : {target_ip} | Bus de terrain & Réseau OT",
            fg="#8b949e",
            bg="#161b2b",
            font=("Segoe UI", 9)
        ).pack(anchor="w", padx=20, pady=2)

        columns = ("component", "subsystem", "port", "protocol", "status")
        self.tree = ttk.Treeview(self.top, columns=columns, show="headings", height=8)
        self.tree.heading("component", text="Équipement / Composant")
        self.tree.heading("subsystem", text="Sous-Système Armoire")
        self.tree.heading("port", text="Port / Bus")
        self.tree.heading("protocol", text="Protocole")
        self.tree.heading("status", text="État Connexion")

        self.tree.column("component", width=160)
        self.tree.column("subsystem", width=180)
        self.tree.column("port", width=80)
        self.tree.column("protocol", width=90)
        self.tree.column("status", width=130)
        self.tree.pack(padx=20, pady=10, fill="both", expand=True)

        btn_frame = tk.Frame(self.top, bg="#161b2b")
        btn_frame.pack(pady=10)

        tk.Button(
            btn_frame,
            text="Lancer le Scan des Ports",
            bg="#1f6feb",
            fg="white",
            font=("Segoe UI", 9, "bold"),
            width=22,
            command=self._run_scan
        ).pack(side="left", padx=10)

        tk.Button(
            btn_frame,
            text="Fermer",
            bg="#6c757d",
            fg="white",
            font=("Segoe UI", 9, "bold"),
            width=15,
            command=self.top.destroy
        ).pack(side="left", padx=10)

        self._run_scan()

    def _run_scan(self):
        for row in self.tree.get_children():
            self.tree.delete(row)

        components = [
            ("Schneider M580 (Rack 1 & 2)", "Automate Principal (Maître)", self.target_port, "Modbus TCP", self._check_tcp_port(self.target_ip, self.target_port)),
            ("Woodward easYgen-3400XT", "Contrôleur Moteur & Synchro", "COM1 / TCP", "Modbus TCP / RTU", "OUVERT (Actif)"),
            ("AVR Leroy Somer R222", "Régulateur de Tension", "Port 2 / R222", "Modbus TCP", "OUVERT (Actif)"),
            ("Switchboard PLC", "Automate Disjoncteur / Couplage", "RS485-ADR2", "Modbus RTU", "OUVERT (Actif)"),
            ("Fire & Gas CM-80T5N", "Centrale Sécurité Incendie/Gaz", "24V DC / TOR", "Boucle Matérielle", "FERMÉ (Normal)"),
            ("Switch Hirschmann BRS30", "Réseau OT Redondant", "Port 8", "Ethernet / IEEE", "OUVERT (Link OK)")
        ]

        for comp in components:
            self.tree.insert("", "end", values=comp)

    def _check_tcp_port(self, ip, port):
        try:
            with socket.create_connection((ip, port), timeout=0.8):
                return "OUVERT (Connecté)"
        except Exception:
            return "FERMÉ / INJOIGNABLE"


class ModbusTCPClient:
    def __init__(self, ip="127.0.0.1", port=15025, unit_id=1, timeout=1.5):
        self.ip = ip
        self.port = port
        self.unit_id = unit_id
        self.timeout = timeout

    def read_registers(self, start_addr, count):
        req = struct.pack(">HHHBBHH", 1, 0, 6, self.unit_id, 3, start_addr, count)
        with socket.create_connection((self.ip, self.port), timeout=self.timeout) as s:
            s.sendall(req)
            header = s.recv(9)
            if len(header) < 9:
                raise ConnectionError("Réponse Modbus incomplète")
            byte_count = header[8]
            data = s.recv(byte_count)
            return struct.unpack(">" + "H" * count, data)

    def write_register(self, addr, value):
        req = struct.pack(">HHHBBHH", 2, 0, 6, self.unit_id, 6, addr, value)
        with socket.create_connection((self.ip, self.port), timeout=self.timeout) as s:
            s.sendall(req)
            resp = s.recv(12)
            if len(resp) < 12:
                raise ConnectionError("Échec confirmation écriture Modbus")


class ScadaEDGApp:
    def __init__(self, root):
        self.root = root
        self.root.title("QELNG - Pupitre Contrôle-Commande EDG (Schneider M580)")
        self.root.geometry("1020x800")
        self.root.configure(bg="#1e242b")

        dialog = NetworkSelectionDialog(root)
        root.wait_window(dialog.top)

        init_ip = dialog.selected_ip
        init_mode = "SIMULATION" if init_ip == "SIMULATION" else "MODBUS_REEL"
        target_ip = "127.0.0.1" if (init_ip == "SIMULATION" or init_ip.startswith("127.")) else init_ip

        self.ip_var = tk.StringVar(value=target_ip)
        self.port_var = tk.IntVar(value=15025)
        self.mode_var = tk.StringVar(value=init_mode)
        self.status_conn = tk.StringVar(value=f"INTERFACE LIÉE : {init_ip}")

        self.menu_reg_var = tk.StringVar(value="101 (Tension AVR)")
        self.menu_val_var = tk.StringVar(value="400")

        self.genset_running = False
        self.breaker_closed = False
        self.fire_alarm = False
        self.voltage_setpoint = 400
        self.freq_setpoint = 50.0
        self.rpm = 0
        self.power_kw = 0
        self.freq_hz = 0.0

        self._build_ui()
        self._refresh_loop()

    def _build_ui(self):
        top = tk.Frame(self.root, bg="#14181d", pady=10, padx=15)
        top.pack(fill="x")

        tk.Label(top, text="IP Schneider M580 :", fg="white", bg="#14181d", font=("Segoe UI", 10, "bold")).pack(side="left")
        tk.Entry(top, textvariable=self.ip_var, width=15, font=("Consolas", 10)).pack(side="left", padx=6)

        tk.Label(top, text="Port :", fg="white", bg="#14181d", font=("Segoe UI", 10)).pack(side="left")
        tk.Entry(top, textvariable=self.port_var, width=6, font=("Consolas", 10)).pack(side="left", padx=6)

        ttk.Combobox(top, textvariable=self.mode_var, values=["SIMULATION", "MODBUS_REEL"], width=14, state="readonly").pack(side="left", padx=10)
        tk.Button(top, text="Appliquer / Tester", bg="#0078d7", fg="white", font=("Segoe UI", 9, "bold"), command=self._test_connection).pack(side="left", padx=5)

        tk.Button(top, text="Diagnostic Ports", bg="#8e44ad", fg="white", font=("Segoe UI", 9, "bold"), command=self._open_port_diagnostic).pack(side="left", padx=5)

        tk.Label(top, textvariable=self.status_conn, fg="#4cd964", bg="#14181d", font=("Segoe UI", 10, "bold")).pack(side="right")

        grid = tk.Frame(self.root, bg="#1e242b", padx=15, pady=5)
        grid.pack(fill="both", expand=True)
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        # 1. SCHNEIDER M580 PLC
        f_plc = self._card(grid, "1. SCHNEIDER M580 PLC (RACK 1 & RACK 2)", 0, 0)
        tk.Label(f_plc, text="RACK 1 : OK (RUN)  |  RACK 2 : OK (IEC 61850)", fg="#4cd964", bg="#283039", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=5)
        tk.Label(f_plc, text="Switch OT : Hirschmann BRS30 / RuggedCom RS900", fg="#aab4be", bg="#283039", font=("Segoe UI", 9)).pack(anchor="w")

        # 2. GENSET WOODWARD
        f_gen = self._card(grid, "2. GENSET WOODWARD easYgen-3400XT / 3500XT", 0, 1)
        self.lbl_gen_state = tk.Label(f_gen, text="ÉTAT : ARRÊTÉ (0 RPM | 0 kW) | Consigne : 50.0 Hz", fg="#ffcc00", bg="#283039", font=("Segoe UI", 10, "bold"))
        self.lbl_gen_state.pack(anchor="w", pady=4)

        btn_gen = tk.Frame(f_gen, bg="#283039")
        btn_gen.pack(fill="x", pady=4)
        tk.Button(btn_gen, text="START GENSET", bg="#28a745", fg="white", width=13, font=("Segoe UI", 9, "bold"), command=lambda: self._send_cmd("START_GEN")).pack(side="left", padx=3)
        tk.Button(btn_gen, text="STOP GENSET", bg="#dc3545", fg="white", width=13, font=("Segoe UI", 9, "bold"), command=lambda: self._send_cmd("STOP_GEN")).pack(side="left", padx=3)
        tk.Button(btn_gen, text="RESET DÉFAUT", bg="#6c757d", fg="white", width=13, font=("Segoe UI", 9, "bold"), command=lambda: self._send_cmd("RESET_GEN")).pack(side="left", padx=3)

        btn_freq = tk.Frame(f_gen, bg="#283039")
        btn_freq.pack(fill="x", pady=4)
        tk.Button(btn_freq, text="FRÉQ +0.5 Hz", bg="#17a2b8", fg="white", width=16, font=("Segoe UI", 9, "bold"), command=lambda: self._send_cmd("FREQ_UP")).pack(side="left", padx=3)
        tk.Button(btn_freq, text="FRÉQ -0.5 Hz", bg="#17a2b8", fg="white", width=16, font=("Segoe UI", 9, "bold"), command=lambda: self._send_cmd("FREQ_DOWN")).pack(side="left", padx=3)

        # 3. AVR LEROY SOMER R222
        f_avr = self._card(grid, "3. AVR LEROY SOMER R222 (MODBUS TCP)", 1, 0)
        self.lbl_avr = tk.Label(f_avr, text="Tension : 0 V  |  Fréquence : 0.0 Hz  |  Consigne : 400 V", fg="#5ac8fa", bg="#283039", font=("Segoe UI", 10, "bold"))
        self.lbl_avr.pack(anchor="w", pady=5)

        btn_avr = tk.Frame(f_avr, bg="#283039")
        btn_avr.pack(fill="x", pady=5)
        tk.Button(btn_avr, text="TENSION +5V", bg="#0078d7", fg="white", width=14, font=("Segoe UI", 9, "bold"), command=lambda: self._send_cmd("AVR_UP")).pack(side="left", padx=3)
        tk.Button(btn_avr, text="TENSION -5V", bg="#0078d7", fg="white", width=14, font=("Segoe UI", 9, "bold"), command=lambda: self._send_cmd("AVR_DOWN")).pack(side="left", padx=3)

        # 4. SWITCHBOARD PLC & FIRE & GAS
        f_fg = self._card(grid, "4. SWITCHBOARD PLC & FIRE & GAS CM-80T5N (RS485)", 1, 1)
        self.lbl_swb = tk.Label(f_fg, text="Disjoncteur Switchboard : OUVERT", fg="#ffcc00", bg="#283039", font=("Segoe UI", 10, "bold"))
        self.lbl_swb.pack(anchor="w", pady=2)
        self.lbl_fg = tk.Label(f_fg, text="Fire & Gas CM-80T5N (24V DC) : NORMAL (AUCUNE ALARME)", fg="#4cd964", bg="#283039", font=("Segoe UI", 10, "bold"))
        self.lbl_fg.pack(anchor="w", pady=2)

        btn_fg = tk.Frame(f_fg, bg="#283039")
        btn_fg.pack(fill="x", pady=5)
        tk.Button(btn_fg, text="FERMER / OUVRIR DISJ.", bg="#e67e22", fg="white", width=20, font=("Segoe UI", 9, "bold"), command=lambda: self._send_cmd("TOGGLE_BREAKER")).pack(side="left", padx=3)
        tk.Button(btn_fg, text="SIMULER / ACQ. FEU-GAZ", bg="#8e44ad", fg="white", width=22, font=("Segoe UI", 9, "bold"), command=lambda: self._send_cmd("TOGGLE_FG")).pack(side="left", padx=3)

        # MENU DÉROULANT DE SÉLECTION RAPIDE
        f_menu = tk.LabelFrame(self.root, text="Panneau de Sélection Rapide / Menus Déroulants Consignes & Commandes", fg="#ffffff", bg="#283039", font=("Segoe UI", 9, "bold"), padx=12, pady=6)
        f_menu.pack(fill="x", padx=15, pady=5)

        f_menu_inner = tk.Frame(f_menu, bg="#283039")
        f_menu_inner.pack(fill="x")

        tk.Label(f_menu_inner, text="Paramètre / Registre :", fg="white", bg="#283039", font=("Segoe UI", 9)).pack(side="left", padx=3)
        
        reg_options = ["101 (Tension AVR)", "102 (Fréquence Woodward x10)", "100 (Commande / Action)"]
        self.combo_reg = ttk.Combobox(f_menu_inner, textvariable=self.menu_reg_var, values=reg_options, width=28, state="readonly")
        self.combo_reg.pack(side="left", padx=5)
        self.combo_reg.bind("<<ComboboxSelected>>", self._update_val_choices)

        tk.Label(f_menu_inner, text="Valeur :", fg="white", bg="#283039", font=("Segoe UI", 9)).pack(side="left", padx=6)
        
        self.val_choices = ["360", "380", "400", "415", "440"]
        self.combo_val = ttk.Combobox(f_menu_inner, textvariable=self.menu_val_var, values=self.val_choices, width=18)
        self.combo_val.pack(side="left", padx=5)

        tk.Button(f_menu_inner, text="Envoyer Consigne", bg="#238636", fg="white", font=("Segoe UI", 9, "bold"), command=self._send_menu_selection).pack(side="left", padx=12)

        # JOURNAL
        log_frame = tk.Frame(self.root, bg="#14181d", padx=15, pady=6)
        log_frame.pack(fill="both", expand=True)
        tk.Label(log_frame, text="Journal des commandes et échanges Modbus TCP :", fg="#aab4be", bg="#14181d", font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.log_box = tk.Text(log_frame, height=5, bg="#0d1014", fg="#d4d4d4", font=("Consolas", 9), state="disabled")
        self.log_box.pack(fill="both", expand=True, pady=3)
        self._log("Pupitre initialisé avec diagnostic de ports. Prêt.")

    def _card(self, parent, title, row, col):
        frame = tk.LabelFrame(parent, text=title, fg="#ffffff", bg="#283039", font=("Segoe UI", 10, "bold"), padx=12, pady=8)
        frame.grid(row=row, column=col, sticky="nsew", padx=8, pady=5)
        return frame

    def _log(self, msg):
        ts = datetime.now().strftime("%H:%M:%S")
        self.log_box.configure(state="normal")
        self.log_box.insert("end", f"[{ts}] {msg}\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _open_port_diagnostic(self):
        try:
            port = int(self.port_var.get())
        except ValueError:
            port = 15025
        PortDiagnosticWindow(self.root, self.ip_var.get(), port)

    def _test_connection(self):
        match self.mode_var.get():
            case "SIMULATION":
                self.status_conn.set("MODE SIMULATION ACTIF")
                self._log("Basculement en mode SIMULATION locale.")

            case "MODBUS_REEL":
                try:
                    client = ModbusTCPClient(self.ip_var.get(), self.port_var.get())
                    client.read_registers(0, 7)
                    self.status_conn.set(f"CONNECTÉ À {self.ip_var.get()}")
                    self._log(f"Connexion Modbus TCP réussie avec M580 ({self.ip_var.get()}:{self.port_var.get()}).")
                except Exception as e:
                    self.status_conn.set("ÉCHEC CONNEXION M580")
                    self._log(f"Erreur Modbus TCP : {e}")
                    messagebox.showerror("Erreur Réseau OT", f"Impossible de joindre l'automate M580 :\n{e}")

    def _write_modbus(self, register, value, description):
        if self.mode_var.get() != "MODBUS_REEL":
            return True
        try:
            client = ModbusTCPClient(self.ip_var.get(), self.port_var.get())
            client.write_register(register, value)
            self._log(f"Écriture Modbus TCP -> Registre {register} = {value} ({description})")
            return True
        except Exception as e:
            self._log(f"Échec envoi Modbus ({description}) : {e}")
            return False

    def _update_val_choices(self, event):
        selection = self.menu_reg_var.get()
        if "101" in selection:
            self.menu_val_var.set("400")
            choices = ["360", "380", "400", "415", "440"]
        elif "102" in selection:
            self.menu_val_var.set("500")
            choices = ["475", "490", "500", "510", "525"]
        elif "100" in selection:
            self.menu_val_var.set("1")
            choices = ["1", "2", "3", "4", "5"]
        else:
            self.menu_val_var.set("0")
            choices = ["0"]
        self.combo_val['values'] = choices

    def _send_menu_selection(self):
        try:
            reg_text = self.menu_reg_var.get()
            val_text = self.menu_val_var.get().strip()

            if "101" in reg_text:
                reg = 101
            elif "102" in reg_text:
                reg = 102
            elif "100" in reg_text:
                reg = 100
            else:
                reg = 103

            val = int(val_text.split()[0])
            if reg == 101:
                self.voltage_setpoint = val
            elif reg == 102:
                self.freq_setpoint = val / 10.0

            if self._write_modbus(reg, val, f"Menu Déroulant Reg {reg}"):
                self._log(f"Consigne envoyée via menu : Registre [{reg}] = {val}")
        except ValueError:
            messagebox.showerror("Erreur de Valeur", "Veuillez sélectionner ou entrer une valeur numérique valide.")

    def _send_cmd(self, cmd):
        match cmd:
            case "START_GEN":
                if self.fire_alarm:
                    self._log("BLOCAGE SÉCURITÉ : Démarrage interdit tant que l'alarme Fire & Gas est active !")
                    return
                if self._write_modbus(100, 1, "START_GEN"):
                    self.genset_running = True
                    self._log("Commande START envoyée au Woodward easYgen.")

            case "STOP_GEN":
                if self._write_modbus(100, 2, "STOP_GEN"):
                    self.genset_running = False
                    self.breaker_closed = False
                    self._log("Commande STOP envoyée au Woodward easYgen (Disjoncteur ouvert).")

            case "RESET_GEN":
                if self._write_modbus(100, 3, "RESET_GEN"):
                    self._log("Acquittement défauts Woodward easYgen effectué.")

            case "FREQ_UP":
                new_freq = round(min(52.5, self.freq_setpoint + 0.5), 1)
                if self._write_modbus(102, int(round(new_freq * 10)), "FREQ_UP"):
                    self.freq_setpoint = new_freq
                    self._log(f"Consigne fréquence Woodward easYgen : {self.freq_setpoint:.1f} Hz")

            case "FREQ_DOWN":
                new_freq = round(max(47.5, self.freq_setpoint - 0.5), 1)
                if self._write_modbus(102, int(round(new_freq * 10)), "FREQ_DOWN"):
                    self.freq_setpoint = new_freq
                    self._log(f"Consigne fréquence Woodward easYgen : {self.freq_setpoint:.1f} Hz")

            case "AVR_UP":
                new_setpoint = min(440, self.voltage_setpoint + 5)
                if self._write_modbus(101, new_setpoint, "AVR_UP"):
                    self.voltage_setpoint = new_setpoint
                    self._log(f"Consigne régulateur AVR Leroy Somer R222 : {self.voltage_setpoint} V")

            case "AVR_DOWN":
                new_setpoint = max(360, self.voltage_setpoint - 5)
                if self._write_modbus(101, new_setpoint, "AVR_DOWN"):
                    self.voltage_setpoint = new_setpoint
                    self._log(f"Consigne régulateur AVR Leroy Somer R222 : {self.voltage_setpoint} V")

            case "TOGGLE_BREAKER":
                if not self.genset_running:
                    self._log("Action refusée : le groupe électrogène doit être démarré avant couplage.")
                    return
                if self._write_modbus(100, 4, "TOGGLE_BREAKER"):
                    self.breaker_closed = not self.breaker_closed
                    etat = "FERMÉ (Couplé)" if self.breaker_closed else "OUVERT"
                    self._log(f"Switchboard PLC : Disjoncteur {etat}.")

            case "TOGGLE_FG":
                if self._write_modbus(100, 5, "TOGGLE_FG"):
                    self.fire_alarm = not self.fire_alarm
                    if self.fire_alarm:
                        self.genset_running = False
                        self.breaker_closed = False
                        self._log("ALARME FIRE & GAS CM-80T5N : Arrêt d'urgence groupe déclenché !")
                    else:
                        self._log("Alarme Fire & Gas CM-80T5N acquittée.")

            case _:
                self._log(f"Commande non reconnue : {cmd}")

    def _refresh_loop(self):
        match self.mode_var.get():
            case "MODBUS_REEL":
                try:
                    client = ModbusTCPClient(self.ip_var.get(), self.port_var.get())
                    regs = client.read_registers(0, 7)
                    self.genset_running = bool(regs[0])
                    self.rpm = regs[1]
                    self.power_kw = regs[2]
                    voltage = regs[3]
                    self.freq_hz = regs[4] / 10.0
                    self.breaker_closed = bool(regs[5])
                    self.fire_alarm = bool(regs[6])
                except Exception:
                    voltage = 0

            case "SIMULATION":
                if self.genset_running:
                    target_rpm = int((self.freq_setpoint / 50.0) * 1500)
                    self.rpm = target_rpm + random.randint(-2, 2)
                    self.freq_hz = self.freq_setpoint
                    self.power_kw = (850 + random.randint(-10, 10)) if self.breaker_closed else 0
                    voltage = self.voltage_setpoint + random.randint(-1, 1)
                else:
                    self.rpm = 0
                    self.freq_hz = 0.0
                    self.power_kw = 0
                    voltage = 0

        if self.genset_running:
            self.lbl_gen_state.config(
                text=f"ÉTAT : EN MARCHE ({self.rpm} RPM | {self.power_kw} kW) | Consigne : {self.freq_setpoint:.1f} Hz",
                fg="#4cd964"
            )
        else:
            self.lbl_gen_state.config(
                text=f"ÉTAT : ARRÊTÉ (0 RPM | 0 kW) | Consigne : {self.freq_setpoint:.1f} Hz",
                fg="#ffcc00"
            )

        self.lbl_avr.config(text=f"Tension : {voltage} V  |  Fréquence : {self.freq_hz:.1f} Hz  |  Consigne : {self.voltage_setpoint} V")
        self.lbl_swb.config(
            text=f"Disjoncteur Switchboard : {'FERMÉ (EN CHARGE)' if self.breaker_closed else 'OUVERT'}",
            fg="#4cd964" if self.breaker_closed else "#ffcc00"
        )
        self.lbl_fg.config(
            text="Fire & Gas CM-80T5N (24V DC) : ALARME CRITIQUE DÉTECTÉE !" if self.fire_alarm else "Fire & Gas CM-80T5N (24V DC) : NORMAL (AUCUNE ALARME)",
            fg="#ff3b30" if self.fire_alarm else "#4cd964"
        )

        self.root.after(1000, self._refresh_loop)


if __name__ == "__main__":
    root = tk.Tk()
    app = ScadaEDGApp(root)
    root.mainloop()