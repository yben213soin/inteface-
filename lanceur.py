import multiprocessing
import time
import tkinter as tk
import simul
import ih


def start_simulator():
    """Démarre l'interface et le serveur automate M580 dans un processus isolé."""
    root = tk.Tk()
    simul.M580CabinetSimulator(root)
    root.mainloop()


def start_hmi():
    """Démarre le pupitre opérateur IHM après initialisation du serveur."""
    time.sleep(1.5)
    root = tk.Tk()
    ih.ScadaEDGApp(root)
    root.mainloop()


if __name__ == "__main__":
    # Indispensable sous Windows pour les exécutables PyInstaller utilisant multiprocessing
    multiprocessing.freeze_support()
    
    p_sim = multiprocessing.Process(target=start_simulator)
    p_sim.start()
    
    start_hmi()
    
    if p_sim.is_alive():
        p_sim.terminate()