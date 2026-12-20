"""(20/12/2026) Server con la catena dei certificati incompleta (gis3.rse-web.it dal server di EuGEnio): `impianti._apri`
completa la catena con l'intermedio indicato nel campo AIA del certificato, sempre con la verifica accesa."""
from __future__ import annotations

import datetime as dt
import functools
import http.server
import ssl
import threading
from pathlib import Path

import pytest

x509 = pytest.importorskip("cryptography.x509")
from cryptography.hazmat.primitives import hashes, serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import ec  # noqa: E402
from cryptography.x509.oid import AuthorityInformationAccessOID, NameOID  # noqa: E402

from idro import impianti as I  # noqa: E402


def _cert(nome, chiave, emittente, chiave_emittente, ca, aia=None, san=None):
    adesso = dt.datetime.now(dt.timezone.utc)
    b = (x509.CertificateBuilder().subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, nome)]))
         .issuer_name(emittente).public_key(chiave.public_key()).serial_number(x509.random_serial_number())
         .not_valid_before(adesso - dt.timedelta(days=1)).not_valid_after(adesso + dt.timedelta(days=10))
         .add_extension(x509.BasicConstraints(ca=ca, path_length=None), critical=True)
         .add_extension(x509.SubjectKeyIdentifier.from_public_key(chiave.public_key()), critical=False)
         .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(chiave_emittente.public_key()), critical=False))
    if ca:
        b = b.add_extension(x509.KeyUsage(digital_signature=True, content_commitment=False, key_encipherment=False,
                                          data_encipherment=False, key_agreement=False, key_cert_sign=True, crl_sign=True,
                                          encipher_only=False, decipher_only=False), critical=True)
    if aia:
        b = b.add_extension(x509.AuthorityInformationAccess(
            [x509.AccessDescription(AuthorityInformationAccessOID.CA_ISSUERS, x509.UniformResourceIdentifier(aia))]), critical=False)
    if san:
        b = b.add_extension(x509.SubjectAlternativeName([x509.DNSName(san)]), critical=False)
    return b.sign(chiave_emittente, hashes.SHA256())


class Muto(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def _avvia(srv):
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def test_catena_completata_dal_campo_aia(tmp_path, monkeypatch):
    k_root, k_int, k_foglia = (ec.generate_private_key(ec.SECP256R1()) for _ in range(3))
    root = _cert("Radice di prova", k_root, x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Radice di prova")]), k_root, True)
    inter = _cert("Intermedio di prova", k_int, root.subject, k_root, True)
    # cartella servita in http con l'intermedio in DER, come i caIssuers veri
    (tmp_path / "www").mkdir()
    (tmp_path / "www" / "int.der").write_bytes(inter.public_bytes(serialization.Encoding.DER))
    http_srv = _avvia(http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Muto, directory=str(tmp_path / "www"))))
    aia = f"http://127.0.0.1:{http_srv.server_address[1]}/int.der"
    foglia = _cert("localhost", k_foglia, inter.subject, k_int, False, aia=aia, san="localhost")
    # server https che manda SOLO la foglia (catena incompleta)
    (tmp_path / "foglia.pem").write_bytes(foglia.public_bytes(serialization.Encoding.PEM))
    (tmp_path / "chiave.pem").write_bytes(k_foglia.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                                                 serialization.NoEncryption()))
    (tmp_path / "www" / "dati.json").write_text('{"features": [1]}')
    ctx_srv = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx_srv.load_cert_chain(tmp_path / "foglia.pem", tmp_path / "chiave.pem")
    https_srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Muto, directory=str(tmp_path / "www")))
    https_srv.socket = ctx_srv.wrap_socket(https_srv.socket, server_side=True)
    _avvia(https_srv)
    # il «sistema» si fida solo della radice di prova
    (tmp_path / "radice.pem").write_bytes(root.public_bytes(serialization.Encoding.PEM))
    originale = ssl.create_default_context

    def contesto(*a, **k):
        c = originale(*a, **k)
        c.load_verify_locations(cafile=str(tmp_path / "radice.pem"))
        return c
    monkeypatch.setattr(ssl, "create_default_context", contesto)
    monkeypatch.setattr(ssl, "_create_default_https_context", contesto)
    monkeypatch.delenv("HTTPS_PROXY", raising=False)
    monkeypatch.delenv("https_proxy", raising=False)
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
    url = f"https://localhost:{https_srv.server_address[1]}/dati.json"
    assert I._apri(url) == b'{"features": [1]}'
    # senza il campo AIA l'errore resta (mai senza verifica)
    monkeypatch.setattr(I, "_intermedio_aia", lambda *a, **k: None)
    with pytest.raises(Exception):
        I._apri(url)
    https_srv.shutdown()
    http_srv.shutdown()
