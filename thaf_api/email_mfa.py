import os
import smtplib
import ssl
from email.message import EmailMessage


def send_login_code(recipient: str, code: str) -> None:
    host = os.getenv("SMTP_HOST", "").strip()
    sender = os.getenv("SMTP_FROM", "").strip()
    if not host or not sender:
        raise RuntimeError("SMTP_HOST e SMTP_FROM são necessários para MFA por e-mail.")

    port = int(os.getenv("SMTP_PORT", "587"))
    username = os.getenv("SMTP_USERNAME", "").strip()
    password = os.getenv("SMTP_PASSWORD", "")
    if username and not password:
        raise RuntimeError("SMTP_PASSWORD é necessária quando SMTP_USERNAME está definido.")

    message = EmailMessage()
    message["Subject"] = "Código de acesso THAF"
    message["From"] = sender
    message["To"] = recipient
    message.set_content(
        f"Seu código de verificação THAF é {code}. "
        "Ele expira em 10 minutos e só pode ser usado uma vez."
    )

    context = ssl.create_default_context()
    with smtplib.SMTP(host, port, timeout=10) as server:
        server.starttls(context=context)
        if username:
            server.login(username, password)
        server.send_message(message)
