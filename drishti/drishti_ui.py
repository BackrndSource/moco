#!/usr/bin/env python3
"""Drishti UI for CRL-200S sensor visualization and controls."""

import sys
import argparse
import logging
from PyQt5.QtWidgets import QApplication

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


def run_sensor_mode(args):
    """Run Drishti with discovery and on-demand robot testing."""
    from ui.drishti_window import DrishtiWindow

    logger.info("Drishti - Sensor Mode")
    logger.info("Starting Drishti robot discovery")
    if args.log_raw_packets:
        logger.info("Raw packet logging ENABLED")

    app = QApplication(sys.argv)
    app.setOrganizationName("BackrndSource")
    app.setApplicationName("Drishti")
    app.setStyle("Fusion")

    try:
        window = DrishtiWindow(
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
    parser = argparse.ArgumentParser(
        description="Drishti - CRL-200S Robot Visualization"
    )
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

    run_sensor_mode(args)


if __name__ == "__main__":
    main()
