import argparse
import sys
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAIError

from .document import load
from .llm import Client, LLMError
from .pipeline import extract


def main() -> int:
    parser = argparse.ArgumentParser(prog="co_extract")
    parser.add_argument("path", help="PDF or text file, a folder with --out, or - for stdin")
    parser.add_argument("--out", type=Path, help="write one JSON file per document to this folder")
    args = parser.parse_args()

    load_dotenv(".env")
    sys.stdout.reconfigure(encoding="utf-8")

    try:
        client = Client()
        if not args.out:
            print(run(args.path, client))
            return 0
        args.out.mkdir(exist_ok=True)
        for path in sorted(p for p in Path(args.path).iterdir() if not p.name.startswith(".")):
            target = args.out / f"{path.stem}.json"
            target.write_text(run(str(path), client) + "\n", encoding="utf-8")
    except (OSError, ValueError, LLMError, OpenAIError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


def run(path: str, client: Client) -> str:
    result, issues = extract(load(path), client)
    for issue in issues:
        print(f"review {path}: {issue.message}", file=sys.stderr)
    return result.model_dump_json(indent=2)


if __name__ == "__main__":
    sys.exit(main())
