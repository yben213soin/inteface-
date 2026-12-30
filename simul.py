import socket
import struct
import threading
import time
import tkinter as tk
from datetime import datetime


class M580CabinetSimulator:
    def __init__(self, root):
        self.root = root
        self.root.title("SIMULATEUR AUTOMATE SCHNEIDER M580 & TRAMES COMPOSANTS ARMOIRE")
        self.root.geometry("1024x768")
        self.root.configure(bg="#12161c")

        # Paramètres réseau (0.0.0.0 accepte à la fois 127.0.0.1 et localhost sous Windows)
        self.ip_listen = tk.StringVar(value="0.0.0.0")
        self.port_tcp = tk.IntVar(value=15025)
        self.server_active = False
        self.server_thread = None
        self.client_connections = 0

        # Modèle physique de l'armoire EDG
        self.genset_running = False
        self.rpm = 0
        self.power_kw = 0
        self.voltage = 0
        self.freq_hz = 0.0
        self.breaker_closed = False
        self.fire_alarm = False
        self.genset_fault = False

        # Consignes reçues des équipements
        self.target_voltage = 400
        self.target_freq = 50.0

        # Table des registres Modbus M580 (0 à 102)
        self.registers = [0] * 110

        self._build_ui()
        self.start_server()
        self._physics_loop()

    def _build_ui(self):
        # Bandeau supérieur réseau
        top = tk.Frame(self.root, bg="#1a2129", padx=15, pady=12)
        top.pack(fill="x")

        tk.Label(top, text="Écoute IP :", fg="white", bg="#1a2129", font=("Segoe UI", 10, "bold")).pack(side="left")
        tk.Entry(top, textvariable=self.ip_listen, width=14, font=("Consolas", 10)).pack(side="left", padx=5)

        tk.Label(top, text="Port TCP :", fg="white", bg="#1a2129", font=("Segoe UI", 10)).pack(side="left")
        tk.Entry(top, textvariable=self.port_tcp, width=7, font=("Consolas", 10)).pack(side="left", padx=5)

        tk.Button(
            top, text="Redémarrer Serveur", bg="#238636", fg="white",
            font=("Segoe UI", 9, "bold"), command=self.restart_server
        ).pack(side="left", padx=12)

        self.lbl_server_status = tk.Label(top, text="SERVEUR MODBUS ARRÊTÉ", fg="#ff3b30", bg="#1a2129", font=("Segoe UI", 10, "bold"))
        self.lbl_server_status.pack(side="right")

        # États des composants de l'armoire
        grid = tk.Frame(self.root, bg="#12161c", padx=15, pady=8)
        grid.pack(fill="x")

        self.lbl_plc = self._create_status_row(grid, "Schneider M580 (Rack 1 & 2) :", "EN ATTENTE DE CONNEXION", 0)
        self.lbl_woodward = self._create_status_row(grid, "Woodward easYgen-3400XT :", "ARRÊTÉ (0 RPM | 0 kW)", 1)
        self.lbl_avr = self._create_status_row(grid, "AVR Leroy Somer R222 :", "0 V | 0.0 Hz (Trame Bas-Niveau en attente)", 2)
        self.lbl_swb = self._create_status_row(grid, "Switchboard PLC :", "Disjoncteur OUVERT (0 kW)", 3)
        self.lbl_fg = self._create_status_row(grid, "Fire & Gas CM-80T5N (24V DC) :", "NORMAL (24V DC OK - Aucune détection)", 4)

        # Panneau d'injection d'événements terrain / trames bas-niveau
        f_events = tk.LabelFrame(
            self.root, text="Simulation de Trames & Événements Terrain (Bus Armoire)",
            fg="#ffffff", bg="#1a2129", font=("Segoe UI", 9, "bold"), padx=12, pady=8
        )
        f_events.pack(fill="x", padx=15, pady=5)

        btn_ev = tk.Frame(f_events, bg="#1a2129")
        btn_ev.pack(fill="x")

        tk.Button(
            btn_ev, text="Déclencher / Acquitter Alarme Feu-Gaz", bg="#dc3545", fg="white",
            font=("Segoe UI", 9, "bold"), command=self._toggle_fire_alarm
        ).pack(side="left", padx=5)

        tk.Button(
            btn_ev, text="Simuler Défaut Mécanique Woodward", bg="#e67e22", fg="white",
            font=("Segoe UI", 9, "bold"), command=self._toggle_woodward_fault
        ).pack(side="left", padx=5)

        tk.Button(
            btn_ev, text="Injecter Trame Brute Modbus RTU (AVR)", bg="#1f6feb", fg="white",
            font=("Segoe UI", 9, "bold"), command=self._simulate_raw_rtu_frame
        ).pack(side="left", padx=5)

        # NOUVELLE RUBRIQUE : Scénarios OT / Modbus TCP
        f_scen = tk.LabelFrame(
            self.root, text="Scénarios d'Ingénierie OT & Cas Concrets (Modbus TCP)",
            fg="#ffffff", bg="#1a2129", font=("Segoe UI", 9, "bold"), padx=12, pady=8
        )
        f_scen.pack(fill="x", padx=15, pady=5)

        btn_scen = tk.Frame(f_scen, bg="#1a2129")
        btn_scen.pack(fill="x")

        tk.Button(
            btn_scen, text="1. Scénario Démarrage & Consigne (Fn 0x06)", bg="#238636", fg="white",
            font=("Segoe UI", 8, "bold"), command=self._scen_start_and_setpoint
        ).pack(side="left", padx=3)

        tk.Button(
            btn_scen, text="2. Scénario Synchronisme & Couplage Disj.", bg="#9b59b6", fg="white",
            font=("Segoe UI", 8, "bold"), command=self._scen_coupling_sequence
        ).pack(side="left", padx=3)

        tk.Button(
            btn_scen, text="3. Scénario Alerte Critique F&G (Reg 100=5)", bg="#c0392b", fg="white",
            font=("Segoe UI", 8, "bold"), command=self._scen_fire_gas_alert
        ).pack(side="left", padx=3)

        tk.Button(
            btn_scen, text="4. Scénario Rafale de Lecture (Fn 0x03)", bg="#2980b9", fg="white",
            font=("Segoe UI", 8, "bold"), command=self._scen_burst_read
        ).pack(side="left", padx=3)

        # Journal des trames Modbus entrantes / sortantes
        log_frame = tk.Frame(self.root, bg="#12161c", padx=15, pady=8)
        log_frame.pack(fill="both", expand=True)

        tk.Label(log_frame, text="Trames Modbus TCP & Flux de Données des Composants Armoire :", fg="#8b949e", bg="#12161c", font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.log_box = tk.Text(log_frame, height=12, bg="#0a0d12", fg="#3fb950", font=("Consolas", 9), state="disabled")
        self.log_box.pack(fill="both", expand=True, pady=4)
        self._log("Simulateur M580 initialisé. Prêt à recevoir les trames Modbus TCP de l'IHM.")

    def _create_status_row(self, parent, label_text, val_text, row):
        tk.Label(parent, text=label_text, fg="#c9d1d9", bg="#12161c", font=("Segoe UI", 10, "bold"), anchor="w").grid(row=row, column=0, sticky="w", pady=4, padx=5)
        lbl_val = tk.Label(parent, text=val_text, fg="#58a6ff", bg="#12161c", font=("Segoe UI", 10, "bold"), anchor="w")
        lbl_val.grid(row=row, column=1, sticky="w", pady=4, padx=15)
        return lbl_val

    def _log(self, msg):
        ts = datetime.now().strftime("%H:%M:%S.iii")[:-3]
        self.log_box.configure(state="normal")
        self.log_box.insert("end", f"[{ts}] {msg}\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def start_server(self):
        if self.server_active:
            return
        self.server_active = True
        self.server_thread = threading.Thread(target=self._modbus_server_loop, daemon=True)
        self.server_thread.start()

    def stop_server(self):
        self.server_active = False

    def restart_server(self):
        self.stop_server()
        time.sleep(0.3)
        self.start_server()
        self._log("Serveur Modbus M580 redémarré avec succès.")

    def _modbus_server_loop(self):
        host = self.ip_listen.get()
        port = self.port_tcp.get()

        try:
            server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            server_socket.bind((host, port))
            server_socket.listen(5)
            self.lbl_server_status.config(text=f"SERVEUR MODBUS ACTIF ({host}:{port})", fg="#3fb950")
            self._log(f"Automate M580 en écoute Modbus TCP sur {host}:{port}")

            while self.server_active:
                server_socket.settimeout(1.0)
                try:
                    conn, addr = server_socket.accept()
                except socket.timeout:
                    continue

                threading.Thread(target=self._handle_client, args=(conn, addr), daemon=True).start()

        except Exception as e:
            self.lbl_server_status.config(text="ERREUR SERVEUR", fg="#ff3b30")
            self._log(f"Erreur liaison socket serveur : {e}")

    def _handle_client(self, conn, addr):
        self.client_connections += 1
        self._log(f"Connexion établie avec le pupitre IHM : {addr[0]}:{addr[1]}")

        try:
            # Passage en mode persistant : le serveur écoute tant que le client ne coupe pas le socket
            while self.server_active:
                header = conn.recv(7)
                if not header or len(header) < 7:
                    break

                trans_id, proto_id, length, unit_id = struct.unpack(">HHHB", header)
                pdu_len = length - 1
                data_pdu = conn.recv(pdu_len) if pdu_len > 0 else b""

                if len(data_pdu) >= 1:
                    func_code = data_pdu[0]

                    if func_code == 3:
                        if len(data_pdu) >= 5:
                            start_addr, count = struct.unpack(">HH", data_pdu[1:5])
                            values = [self.registers[start_addr + i] if (start_addr + i) < len(self.registers) else 0 for i in range(count)]
                            
                            self._log(f"[TRAME REÇUE] Fn 0x03 (Lecture) | Début: {start_addr}, Qté: {count} depuis {addr[0]}")

                            byte_count = count * 2
                            resp_pdu = struct.pack(">BB", func_code, byte_count) + b"".join([struct.pack(">H", v) for v in values])
                            resp_mbap = struct.pack(">HHHB", trans_id, proto_id, len(resp_pdu) + 1, unit_id)
                            conn.sendall(resp_mbap + resp_pdu)

                    elif func_code == 6:
                        if len(data_pdu) >= 5:
                            reg_addr, reg_val = struct.unpack(">HH", data_pdu[1:5])
                            self._log(f"[TRAME REÇUE] Fn 0x06 (Écriture) | Registre [{reg_addr}] = {reg_val} depuis {addr[0]}")

                            if reg_addr < len(self.registers):
                                self.registers[reg_addr] = reg_val

                            if reg_addr == 101:
                                self.target_voltage = reg_val
                                self._log(f"-> [CONSIGNE] Nouvelle tension cible AVR : {reg_val} V")
                            elif reg_addr == 102:
                                self.target_freq = reg_val / 10.0
                                self._log(f"-> [CONSIGNE] Nouvelle fréquence cible Woodward : {self.target_freq:.1f} Hz")
                            elif reg_addr == 100:
                                if reg_val == 1 and not self.fire_alarm and not self.genset_fault:
                                    self.genset_running = True
                                    self._log(f"-> [SÉCURITÉ] Démarrage groupe validé (Reg 100 = 1).")
                                elif reg_val == 2:
                                    self.genset_running = False
                                    self.breaker_closed = False
                                    self._log(f"-> [SÉCURITÉ] Arrêt groupe demandé (Reg 100 = 2).")
                                elif reg_val == 5:
                                    self.fire_alarm = not self.fire_alarm
                                    if self.fire_alarm:
                                        self.genset_running = False
                                        self.breaker_closed = False
                                        self._log(f"-> [SÉCURITÉ] Alarme Fire & Gas active : Arrêt d'urgence armoire !")

                            echo_msg = header + data_pdu
                            conn.sendall(echo_msg)

        except Exception as e:
            pass
        finally:
            conn.close()
            self._log(f"Déconnexion IHM : {addr[0]}")

    def _toggle_fire_alarm(self):
        self.fire_alarm = not self.fire_alarm
        if self.fire_alarm:
            self.genset_running = False
            self.breaker_closed = False
            self.registers[6] = 1
            self._log("[TERRAIN] Déclenchement manuel de la centrale Fire & Gas CM-80T5N (24V DC).")
        else:
            self.registers[6] = 0
            self._log("[TERRAIN] Centrale Fire & Gas revenue à l'état NORMAL.")

    def _toggle_woodward_fault(self):
        self.genset_fault = not self.genset_fault
        if self.genset_fault:
            self.genset_running = False
            self.breaker_closed = False
            self._log("[TERRAIN] Simulation d'un défaut mécanique critique sur le Woodward easYgen.")
        else:
            self._log("[TERRAIN] Défaut mécanique Woodward effacé.")

    def _simulate_raw_rtu_frame(self):
        raw_hex = "01 03 04 01 90 00 FA 7A C2"
        self._log(f"[BUS ARMOIRE RS485] Trame Modbus RTU brute injectée (AVR R222) -> {raw_hex}")

    # --- MÉTHODES DES SCÉNARIOS OT MODBUS TCP ---
    def _scen_start_and_setpoint(self):
        self._log("[SCÉNARIO 1] Exécution : Envoi de la trame d'écriture Modbus TCP (Fn 0x06) - START (Reg 100 = 1)")
        self.registers[100] = 1
        self.fire_alarm = False
        self.genset_running = True
        self.target_freq = 51.0
        self.registers[102] = 510
        self._log("[SCÉNARIO 1] Succès : Groupe démarré à 51.0 Hz via Modbus TCP.")

    def _scen_coupling_sequence(self):
        self._log("[SCÉNARIO 2] Exécution : Vérification des interlocks et fermeture disjoncteur (Reg 100 = 4)")
        if self.genset_running and self.voltage >= 380:
            self.breaker_closed = True
            self.registers[100] = 4
            self.registers[5] = 1
            self._log("[SCÉNARIO 2] Succès : Synchronisme validé, disjoncteur Switchboard FERMÉ (850 kW).")
        else:
            self._log("[SCÉNARIO 2] Échec interlock : Le groupe doit être en marche et stable (>380V) pour coupler.")

    def _scen_fire_gas_alert(self):
        self._log("[SCÉNARIO 3] Exécution : Simulation d'une alerte gaz/incendie critique (Reg 100 = 5)")
        self.fire_alarm = True
        self.genset_running = False
        self.breaker_closed = False
        self.registers[100] = 5
        self.registers[6] = 1
        self.registers[5] = 0
        self._log("[SCÉNARIO 3] Succès : Arrêt d'urgence Modbus TCP exécuté, disjoncteur ouvert, F&G en alarme.")

    def _scen_burst_read(self):
        self._log("[SCÉNARIO 4] Exécution : Rafale de requêtes de lecture Modbus TCP (Fn 0x03) sur les registres 0 à 7")
        data_summary = f"Reg[0-6] -> État:{self.registers[0]}, RPM:{self.registers[1]}, kW:{self.registers[2]}, V:{self.registers[3]}, Hz:{self.registers[4]/10.0}, Disj:{self.registers[5]}, F&G:{self.registers[6]}"
        self._log(f"[SCÉNARIO 4] Succès trames lues : {data_summary}")

    def _physics_loop(self):
        if self.fire_alarm:
            self.genset_running = False
            self.breaker_closed = False
            self.rpm = 0
            self.power_kw = 0
            self.voltage = 0
            self.freq_hz = 0.0
        elif self.genset_running:
            target_rpm = int((self.target_freq / 50.0) * 1500)
            if self.rpm < target_rpm:
                self.rpm += 25
            elif self.rpm > target_rpm:
                self.rpm -= 25

            self.freq_hz = (self.rpm / 1500.0) * 50.0
            self.power_kw = 850 if self.breaker_closed else 0

            if self.rpm >= 1300:
                self.voltage = self.target_voltage
            else:
                self.voltage = 0
        else:
            if self.rpm > 0:
                self.rpm -= 40
            else:
                self.rpm = 0
            self.freq_hz = 0.0
            self.power_kw = 0
            self.voltage = 0

        self.registers[0] = 1 if self.genset_running else 0
        self.registers[1] = self.rpm
        self.registers[2] = self.power_kw
        self.registers[3] = self.voltage
        self.registers[4] = int(round(self.freq_hz * 10))
        self.registers[5] = 1 if self.breaker_closed else 0
        self.registers[6] = 1 if self.fire_alarm else 0

        self.lbl_plc.config(text="EN LIGNE - Registres Modbus cycliques prêts", fg="#3fb950")
        
        if self.fire_alarm:
            self.lbl_woodward.config(text="ARRÊTÉ (Arrêt d'urgence F&G)", fg="#ff3b30")
            self.lbl_fg.config(text="ALARME CRITIQUE DÉTECTÉE (24V DC Coupé)", fg="#ff3b30")
        elif self.genset_running:
            self.lbl_woodward.config(text=f"EN MARCHE ({self.rpm} RPM | {self.power_kw} kW) | Consigne : {self.target_freq:.1f} Hz", fg="#3fb950")
            self.lbl_fg.config(text="NORMAL (24V DC OK - Aucune détection)", fg="#3fb950")
        else:
            self.lbl_woodward.config(text=f"ARRÊTÉ (0 RPM | 0 kW) | Consigne : {self.target_freq:.1f} Hz", fg="#ffcc00")
            self.lbl_fg.config(text="NORMAL (24V DC OK - Aucune détection)", fg="#3fb950")

        self.lbl_avr.config(text=f"{self.voltage} V | {self.freq_hz:.1f} Hz (Consigne : {self.target_voltage} V)")
        self.lbl_swb.config(
            text=f"Disjoncteur {'FERMÉ' if self.breaker_closed else 'OUVERT'} ({self.power_kw} kW)",
            fg="#3fb950" if self.breaker_closed else "#ffcc00"
        )

        self.root.after(200, self._physics_loop)


if __name__ == "__main__":
    root = tk.Tk()
    app = M580CabinetSimulator(root)
    root.mainloop()