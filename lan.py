"""HTTPS listener limited to one private IPv4 subnet."""
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from ipaddress import IPv4Interface, IPv4Network
from cryptography import x509
from cryptography.hazmat.primitives import serialization as ser, hashes
from cryptography.hazmat.primitives.asymmetric import rsa
from cheroot.wsgi import Server
from cheroot.ssl.builtin import BuiltinSSLAdapter


def interface(value):
    address = IPv4Interface(value)
    if address.network.prefixlen < 16 or not any(
        address.network.subnet_of(IPv4Network(n))
        for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
    ):
        raise ValueError("Choose a private LAN with a /16 or narrower subnet.")
    return address


def certificates(ip):
    folder = Path(os.environ["LOCALAPPDATA"])/"SoftroniicsOffline"/"tls"/str(ip)
    folder.mkdir(parents=True,exist_ok=True,mode=0o700)
    ca,cert,key = [folder/n for n in ("Portal-CA.cer","server.pem","server.key")]
    now = datetime.now(timezone.utc)
    if all(p.exists() for p in (ca,cert,key)):
        if x509.load_pem_x509_certificate(cert.read_bytes()).not_valid_after_utc > now:
            return ca,cert,key
    def name(label):
        return x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME,label+" "+str(ip))])
    root = name("Softroniics LAN CA")
    signing = rsa.generate_private_key(65537,2048)
    private = rsa.generate_private_key(65537,2048)
    def issue(is_ca):
        public = (signing if is_ca else private).public_key()
        builder = (x509.CertificateBuilder().issuer_name(root)
            .subject_name(root if is_ca else name("Portal")).public_key(public)
            .serial_number(x509.random_serial_number()).not_valid_before(now-timedelta(minutes=5))
            .not_valid_after(now+timedelta(days=365 if is_ca else 360))
            .add_extension(x509.BasicConstraints(is_ca,0 if is_ca else None),True)
            .add_extension(x509.KeyUsage(True,False,not is_ca,False,False,is_ca,is_ca,None,None),True)
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(public),False)
            .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(signing.public_key()),False))
        if not is_ca:
            builder = (builder.add_extension(x509.SubjectAlternativeName([x509.IPAddress(ip)]),False)
                .add_extension(x509.ExtendedKeyUsage([x509.ExtendedKeyUsageOID.SERVER_AUTH]),False))
        return builder.sign(signing,hashes.SHA256()).public_bytes(ser.Encoding.PEM)
    # The CA signing key is never written to disk.
    key.write_bytes(private.private_bytes(ser.Encoding.PEM,ser.PrivateFormat.PKCS8,ser.NoEncryption()))
    ca.write_bytes(issue(True))
    cert.write_bytes(issue(False))
    return ca,cert,key


def listener(address,app):
    ca,cert,key = certificates(address.ip)
    server = Server((str(address.ip),8443),app,numthreads=10)
    server.ssl_adapter = BuiltinSSLAdapter(str(cert),str(key))
    server.max_request_body_size = 5*1024*1024
    server.max_request_header_size = 32768
    print("Share only this public certificate with students:",ca)
    print("File SHA256:",__import__('hashlib').sha256(ca.read_bytes()).hexdigest())
    return server
