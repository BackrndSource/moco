#!/usr/bin/env python3
"""UI application for CRL-200S motion control."""

import sys
import argparse
import logging
from PyQt5.QtWidgets import QApplication
from ui.theme import apply_theme

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


def run():
    """Run application."""
    from ui.windows.main import MainWindow

    app = QApplication(sys.argv)
    app.setOrganizationName("BackrndSource")
    app.setApplicationName("CRL-200S Robot Motion Control")
    app.setStyle("Fusion")
    apply_theme(app)

    try:
        window = MainWindow()
        window.show()
        logger.info("Sensor mode started")
        sys.exit(app.exec_())

    except KeyboardInterrupt:
        logger.info("Interrupted by user")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="CRL-200S Robot Motion Control")
    parser.add_argument(
        "--verbose", "-v", action="store_true", help="Enable verbose logging"
    )
    args = parser.parse_args()
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    run()


if __name__ == "__main__":
    main()
