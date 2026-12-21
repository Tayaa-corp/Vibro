"""Relais TCP qui coupe la liaison après un nombre d'octets, pour simuler un magasin instable."""

import socket
import threading


class Relais:
    def __init__(self, hote: str = "sftpgo", port: int = 2022, couper_apres: int | None = None):
        self.cible, self.couper_apres = (hote, port), couper_apres
        self.ecoute = socket.create_server(("127.0.0.1", 0))
        self.port = self.ecoute.getsockname()[1]
        self.coupures = 0
        threading.Thread(target=self._accepter, daemon=True).start()

    def _accepter(self) -> None:
        while True:
            try:
                client, _ = self.ecoute.accept()
            except OSError:
                return
            serveur = socket.create_connection(self.cible)
            for a, b, monte in ((client, serveur, True), (serveur, client, False)):
                threading.Thread(target=self._copier, args=(a, b, monte), daemon=True).start()

    def _copier(self, a: socket.socket, b: socket.socket, monte: bool) -> None:
        total = 0
        try:
            while donnees := a.recv(65536):
                b.sendall(donnees)
                total += len(donnees)
                if monte and self.couper_apres is not None and total >= self.couper_apres:
                    self.coupures += 1
                    break
        except OSError:
            pass
        for s in (a, b):
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            s.close()

    def fermer(self) -> None:
        self.ecoute.close()
