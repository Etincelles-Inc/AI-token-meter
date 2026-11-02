"""Bounded SSE/NDJSON framing for observation; forwarded bytes remain untouched."""
import re


class StreamRecords:
    def __init__(self, sse=False, limit=2_000_000):
        self.sse, self.limit = sse, limit
        self.line = bytearray()
        self.line_overflow = False
        self.skip_lf = False
        self.data = []
        self.event_bytes = 0
        self.event_overflow = False

    def _append(self, part):
        if self.line_overflow:
            return
        if len(self.line) + len(part) > self.limit:
            self.line.clear()
            self.line_overflow = True
        else:
            self.line.extend(part)

    def _dispatch(self):
        value = b"\n".join(self.data) if self.data and not self.event_overflow else None
        self.data.clear()
        self.event_bytes = 0
        self.event_overflow = False
        return [value] if value is not None else []

    def _end_line(self):
        line = bytes(self.line)
        overflow = self.line_overflow
        self.line.clear()
        self.line_overflow = False
        if not self.sse:
            return [line] if line and not overflow else []
        if not line and not overflow:
            return self._dispatch()
        self.event_bytes += len(line) + 1
        if overflow or self.event_bytes > self.limit:
            self.event_overflow = True
            self.data.clear()
        if not self.event_overflow and line.startswith(b"data:"):
            value = line[5:]
            self.data.append(value[1:] if value.startswith(b" ") else value)
        return []

    def feed(self, chunk):
        if self.skip_lf and chunk:
            if chunk.startswith(b"\n"):
                chunk = chunk[1:]
            self.skip_lf = False
        result, start = [], 0
        for match in re.finditer(rb"\r\n?|\n", chunk):
            self._append(chunk[start:match.start()])
            result.extend(self._end_line())
            start = match.end()
        self._append(chunk[start:])
        if chunk.endswith(b"\r"):
            self.skip_lf = True
        return result

    def finish(self):
        result = self._end_line() if self.line or self.line_overflow else []
        if self.sse:
            result.extend(self._dispatch())
        return result
