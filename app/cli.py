import argparse

from app.core.settings import Settings


def main():
    parser = argparse.ArgumentParser(description="Mini-Agent")
    parser.add_argument("--user", required=True)
    parser.add_argument("--session", required=True)
    parser.add_argument("--mode", choices=["demo", "live"], default="demo")
    args = parser.parse_args()
    try:
        Settings.load(args.mode)
    except ValueError as exc:
        parser.error(str(exc))
    print("配置检查完成")


if __name__ == "__main__":
    main()
