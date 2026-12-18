import logging


def configure_logging() -> None:
    """Set a console default while preserving handlers provided by the host."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
