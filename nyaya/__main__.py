"""Command line: python -m nyaya path/to/notice.pdf --lang hi [--reply "my side"]"""

import argparse
import mimetypes
import sys
from pathlib import Path

import anthropic

from . import decoder
from .decoder import DecoderError, Document
from .prompts import LANGUAGES


def main() -> int:
    p = argparse.ArgumentParser(prog="nyaya", description="Explain a legal notice or agreement in plain language.")
    p.add_argument("file", help="PDF, image or .txt file (use - to read text from stdin)")
    p.add_argument("--lang", default="en", choices=sorted(LANGUAGES))
    p.add_argument("--reply", metavar="MY_SIDE", help="Also draft a reply, using this as your side of the story")
    p.add_argument("--json", action="store_true", help="Print the raw structured analysis as JSON")
    args = p.parse_args()

    try:
        if args.file == "-":
            doc = Document.from_text(sys.stdin.read())
        else:
            path = Path(args.file)
            doc = Document(mimetypes.guess_type(path.name)[0] or "application/octet-stream", path.read_bytes(), path.name)
        analysis = decoder.analyze(doc, args.lang)
        print(analysis.model_dump_json(indent=2) if args.json else decoder.analysis_to_markdown(analysis))
        if args.reply is not None:
            r = decoder.draft_reply(doc, analysis, args.reply, args.lang)
            print(f"\n---\n\nSubject: {r.subject}\n\n{r.body}\n")
            for n in r.notes_for_you:
                print(f"- {n}")
    except (DecoderError, FileNotFoundError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except anthropic.APIError as exc:
        print(f"Claude API error: {exc}", file=sys.stderr)
        return 1
    except TypeError as exc:
        if "auth" not in str(exc).lower():
            raise
        print("No Claude API credentials. Run `ant auth login` or set ANTHROPIC_API_KEY.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
