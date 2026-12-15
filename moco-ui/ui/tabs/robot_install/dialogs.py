"""Dialogs used by the robot installation tab."""

from PyQt5.QtWidgets import QMessageBox

from core.robot_install.errors import BundleHashMismatchError, BundleHashMissingError


class RobotInstallDialogs:
    """Keep confirmation and alert presentation out of installation logic."""

    @staticmethod
    def warn_missing_wifi_credentials(parent) -> None:
        QMessageBox.warning(
            parent,
            "Red Wi-Fi",
            "Indica el ESSID y la contraseña.",
        )

    @staticmethod
    def confirm_wifi_removal(parent, ssid: str) -> bool:
        return RobotInstallDialogs._confirm(
            parent,
            "Eliminar red Wi-Fi",
            f"¿Quieres eliminar la red {ssid}?",
        )

    @staticmethod
    def warn_root_required(parent) -> None:
        QMessageBox.warning(
            parent,
            "ADB root requerido",
            "Comprueba el robot y prepara una sesión ADB root antes de modificar componentes.",
        )

    @staticmethod
    def warn_compatibility_acceptance_required(parent) -> None:
        QMessageBox.warning(
            parent,
            "Aceptar bloqueos de compatibilidad",
            "Revisa la evidencia y marca la casilla de aceptación para continuar.",
        )

    @staticmethod
    def confirm_component_action(parent, component: str, install: bool) -> bool:
        verb = "instalar" if install else "desinstalar"
        return RobotInstallDialogs._confirm(
            parent,
            f"{verb.capitalize()} {component}",
            f"¿Quieres {verb} {component} en el robot?",
        )

    @staticmethod
    def confirm_unverified_bundle(parent, error: Exception) -> bool:
        if isinstance(error, BundleHashMismatchError):
            title = "SHA-256 no coincidente"
            detail = str(error)
        elif isinstance(error, BundleHashMissingError):
            title = "SHA-256 no declarado"
            detail = (
                f"{error} No se podrá verificar la integridad del binario."
            )
        else:
            raise TypeError(f"Tipo de error de hash no admitido: {type(error)!r}")
        return RobotInstallDialogs._confirm(
            parent,
            title,
            detail + "\n\n¿Quieres continuar con la instalación?",
        )

    @staticmethod
    def show_operation_error(parent, message: str) -> None:
        QMessageBox.critical(parent, "Error de instalación", message)

    @staticmethod
    def _confirm(parent, title: str, message: str) -> bool:
        answer = QMessageBox.question(
            parent,
            title,
            message,
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        return answer == QMessageBox.Yes
