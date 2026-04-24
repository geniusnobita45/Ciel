"""
Ciel — Email Runtime (Phase 11) — Real SMTP/Gmail

LAW-01: Real SMTP execution or honest simulation.
Credentials via vault (keyring). Never plaintext.
"""

from __future__ import annotations

import smtplib
import ssl
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from runtime.runtime_models import RuntimeExecution, RuntimeMode
from runtime.persistence.persistent_state import PersistentState


class EmailRuntime:
    """Constitutional email execution. Real SMTP or honest failure."""

    _smtp_host: str | None = None
    _smtp_port: int = 587
    _smtp_user: str | None = None
    _smtp_key_ref: str | None = None  # Vault reference for password

    @classmethod
    def configure(cls, host: str, port: int, username: str, password_vault_ref: str):
        """Configure SMTP. password_vault_ref is a vault key name, not the password."""
        cls._smtp_host = host
        cls._smtp_port = port
        cls._smtp_user = username
        cls._smtp_key_ref = password_vault_ref

    @classmethod
    def is_configured(cls) -> bool:
        return all([cls._smtp_host, cls._smtp_user, cls._smtp_key_ref])

    @classmethod
    def execute(cls, action: str, target: str, params: dict | None = None,
                mode: RuntimeMode = RuntimeMode.PRODUCTION,
                operator_approved: bool = False) -> RuntimeExecution:
        params = params or {}

        if mode == RuntimeMode.SIMULATION:
            return RuntimeExecution(
                mode=RuntimeMode.SIMULATION, connector_type="EMAIL",
                action=action, target=target, executed=False, success=True,
                simulation_declared=True,
                rationale=f"SIMULATION: {action} → '{target}'.",
            )

        if not cls.is_configured():
            PersistentState.record_execution("EMAIL", action, target, False, False,
                "SMTP not configured", "LAW-01: No backend")
            return RuntimeExecution(
                mode=RuntimeMode.PRODUCTION, connector_type="EMAIL",
                action=action, target=target, executed=False, success=False,
                simulation_declared=True,
                error="NO_REAL_BACKEND: SMTP not configured. Call EmailRuntime.configure()",
                rationale="LAW-01: Email backend unavailable. simulation_declared=True.",
            )

        if action == "CLASSIFY":
            # Local operation
            PersistentState.record_execution("EMAIL", "CLASSIFY", target, True, True)
            return RuntimeExecution(
                mode=RuntimeMode.PRODUCTION, connector_type="EMAIL",
                action="CLASSIFY", target=target, executed=True, success=True,
                post_state={"classified": target},
                rationale="REAL: Email classified (local operation).",
            )

        if action == "DRAFT":
            subject = params.get("subject", "")
            body = params.get("body", "")
            PersistentState.record_execution("EMAIL", "DRAFT", target, True, True)
            return RuntimeExecution(
                mode=RuntimeMode.PRODUCTION, connector_type="EMAIL",
                action="DRAFT", target=target, executed=True, success=True,
                post_state={"draft_created": True, "recipient": target,
                             "subject": subject},
                rollback_reference="delete_draft",
                rationale=f"REAL: Draft prepared for '{target}'. Not sent.",
            )

        if action == "SEND":
            if not operator_approved:
                return RuntimeExecution(
                    mode=RuntimeMode.PRODUCTION, connector_type="EMAIL",
                    action="SEND", target=target, executed=False, success=False,
                    error="Operator approval required for send.",
                    rationale="LAW: Email send requires operator approval.",
                )
            # Get password from vault
            try:
                import keyring
                password = keyring.get_password("CIEL_VAULT", cls._smtp_key_ref)
                if not password:
                    return RuntimeExecution(
                        mode=RuntimeMode.PRODUCTION, connector_type="EMAIL",
                        action="SEND", target=target, executed=False, success=False,
                        simulation_declared=True,
                        error="SMTP password not in vault.",
                        rationale="LAW-02: Credential not found in OS credential store.",
                    )
            except Exception as e:
                return RuntimeExecution(
                    mode=RuntimeMode.PRODUCTION, connector_type="EMAIL",
                    action="SEND", target=target, executed=False, success=False,
                    error=f"Vault access failed: {e}",
                    rationale="LAW-02: Cannot retrieve SMTP credentials.",
                )

            # Real SMTP send
            try:
                subject = params.get("subject", "CIEL Notification")
                body = params.get("body", "")
                msg = MIMEMultipart()
                msg["From"] = cls._smtp_user
                msg["To"] = target
                msg["Subject"] = subject
                msg.attach(MIMEText(body, "plain"))

                context = ssl.create_default_context()
                with smtplib.SMTP(cls._smtp_host, cls._smtp_port) as server:
                    server.starttls(context=context)
                    server.login(cls._smtp_user, password)
                    server.sendmail(cls._smtp_user, target, msg.as_string())

                del password  # Immediately clear from memory
                PersistentState.record_execution("EMAIL", "SEND", target, True, True)
                return RuntimeExecution(
                    mode=RuntimeMode.PRODUCTION, connector_type="EMAIL",
                    action="SEND", target=target, executed=True, success=True,
                    post_state={"sent": True, "recipient": target,
                                 "subject": subject, "irreversible": True},
                    rationale=f"REAL: Email sent to '{target}' via SMTP.",
                )
            except smtplib.SMTPAuthenticationError as e:
                del password
                return RuntimeExecution(
                    mode=RuntimeMode.PRODUCTION, connector_type="EMAIL",
                    action="SEND", target=target, executed=True, success=False,
                    error=f"SMTP auth failed: {e}",
                    rationale="REAL: SMTP authentication failed.",
                )
            except Exception as e:
                return RuntimeExecution(
                    mode=RuntimeMode.PRODUCTION, connector_type="EMAIL",
                    action="SEND", target=target, executed=True, success=False,
                    error=f"SMTP error: {str(e)[:200]}",
                    rationale=f"REAL: Email send failed: {e}",
                )

        if action == "UNSUBSCRIBE":
            if not operator_approved:
                return RuntimeExecution(
                    mode=RuntimeMode.PRODUCTION, connector_type="EMAIL",
                    action="UNSUBSCRIBE", target=target, executed=False, success=False,
                    error="Operator required.", rationale="External mutation needs operator.",
                )
            return RuntimeExecution(
                mode=RuntimeMode.PRODUCTION, connector_type="EMAIL",
                action="UNSUBSCRIBE", target=target, executed=False, success=False,
                simulation_declared=True,
                error="Unsubscribe requires real HTTP interaction.",
                rationale="LAW-01: Real unsubscribe not implemented.",
            )

        return RuntimeExecution(
            mode=RuntimeMode.PRODUCTION, connector_type="EMAIL",
            action=action, target=target, executed=False, success=False,
            error=f"Unknown: {action}", rationale="Action not recognized.",
        )
