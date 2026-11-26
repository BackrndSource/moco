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


def run(args):
    """Run application."""
    from ui.windows.main import MainWindow

    if args.log_raw_packets:
        logger.info("Raw packet logging ENABLED")

    app = QApplication(sys.argv)
    app.setOrganizationName("BackrndSource")
    app.setApplicationName("CRL-200S Robot Motion Control")
    app.setStyle("Fusion")
    apply_theme(app)

    try:
        window = MainWindow(
            port=args.port,
            log_raw_packets=args.log_raw_packets,
        )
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
    parser.add_argument(
        "--port", type=int, default=5555, help="SangamIO TCP port (default: 5555)"
    )
    parser.add_argument(
        "--log-raw-packets",
        action="store_true",
        help="Log raw GD32 status packets to file for debugging",
    )

    args = parser.parse_args()
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    run(args)


if __name__ == "__main__":
    main()
