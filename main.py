from database.db import initialize_database
from frontend.app import run_app


def main() -> None:
    initialize_database()
    run_app()


if __name__ == "__main__":
    main()
