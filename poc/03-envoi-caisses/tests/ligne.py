"""Ligne internet du magasin : proxy TCP que l'on coupe, ferme ou ralentit."""
from __future__ import annotations

import socket
import threading
import time


class Ligne:
    def __init__(self, hote: str, port: int):
        self.cible = (hote, port)
        self.couper_apres: int | None = None   # octets montants avant la coupure, une seule fois
        self.debit: int | None = None          # octets montants par seconde
        self.montant = 0
        self.connexions = 0
        self._serveur: socket.socket | None = None
        self._prises: list[socket.socket] = []
        self.port = 0
        self.ouvrir()

    def ouvrir(self) -> None:
        self._serveur = socket.create_server(("127.0.0.1", self.port))
        self.port = self._serveur.getsockname()[1]
        threading.Thread(target=self._accepter, args=(self._serveur,), daemon=True).start()

    def fermer(self) -> None:
        """Le port ne répond plus, et les connexions en cours tombent."""
        if self._serveur:
            self._serveur.shutdown(socket.SHUT_RDWR)
            self._serveur.close()
            self._serveur = None
        self._raccrocher()

    def _raccrocher(self) -> None:
        for prise in self._prises:
            try:
                prise.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            prise.close()
        self._prises.clear()

    def _accepter(self, serveur: socket.socket) -> None:
        while True:
            try:
                client, _ = serveur.accept()
            except OSError:
                return
            self.connexions += 1
            amont = socket.create_connection(self.cible)
            self._prises += [client, amont]
            threading.Thread(target=self._monter, args=(client, amont), daemon=True).start()
            threading.Thread(target=self._descendre, args=(amont, client), daemon=True).start()

    def _monter(self, source: socket.socket, but: socket.socket) -> None:
        try:
            while bloc := source.recv(16384):
                if self.couper_apres is not None:
                    self.couper_apres -= len(bloc)
                    if self.couper_apres <= 0:
                        self.couper_apres = None
                        self._raccrocher()
                        return
                if self.debit:
                    time.sleep(len(bloc) / self.debit)
                but.sendall(bloc)
                self.montant += len(bloc)
            but.shutdown(socket.SHUT_WR)
        except OSError:
            pass

    def _descendre(self, source: socket.socket, but: socket.socket) -> None:
        try:
            while bloc := source.recv(16384):
                but.sendall(bloc)
            but.shutdown(socket.SHUT_WR)
        except OSError:
            pass
