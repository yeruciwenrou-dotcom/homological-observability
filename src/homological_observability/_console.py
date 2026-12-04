"""Display Unicode reports on terminals and redirected text streams."""

import json
import re
import sys


def write_console(value: str, *, file=None):
    stream = sys.stdout if file is None else file
    try:
        stream.write(value)
    except UnicodeEncodeError:
        # JSON escapes preserve Unicode payloads, including surrogate pairs, on
        # legacy redirected streams. Archives always use their own UTF-8 writer.
        escaped = re.sub(
            r"[^\x00-\x7f]+",
            lambda match: json.dumps(match[0], ensure_ascii=True)[1:-1],
            value,
        )
        stream.write(escaped)
