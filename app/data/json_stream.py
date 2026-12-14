import json
from collections.abc import Callable
from typing import TextIO, TypeVar

Item = TypeVar("Item")


def read_array_page(
    stream: TextIO,
    *,
    array_field: str,
    retained_fields: set[str],
    offset: int,
    limit: int,
    parse_item: Callable[[object], Item],
    matches: Callable[[Item], bool] | None = None,
) -> tuple[dict[str, object], list[Item], int]:
    reader = _JsonStreamReader(stream)
    reader.expect("{")

    fields: dict[str, object] = {}
    items: list[Item] = []
    total = 0
    found_array = False

    if reader.consume_if("}"):
        reader.ensure_end()
        reader.fail("The root JSON object is missing required fields.")

    while True:
        key = reader.read_value()
        if not isinstance(key, str):
            reader.fail("Object keys must be strings.")
        reader.expect(":")

        if key == array_field:
            items, total = reader.read_array_page(offset, limit, parse_item, matches)
            found_array = True
        elif key in retained_fields:
            fields[key] = reader.read_value()
        else:
            reader.skip_value()

        if reader.consume_if("}"):
            break
        reader.expect(",")

    reader.ensure_end()
    if not found_array:
        reader.fail(f"Missing array field {array_field!r}.")
    missing_fields = retained_fields - fields.keys()
    if missing_fields:
        reader.fail(f"Missing required field {sorted(missing_fields)[0]!r}.")
    return fields, items, total


class _JsonStreamReader:
    def __init__(self, stream: TextIO) -> None:
        self._stream = stream
        self._decoder = json.JSONDecoder()
        self._buffer = ""
        self._position = 0
        self._at_eof = False

    def read_value(self) -> object:
        while True:
            self._skip_whitespace()
            if self._position == len(self._buffer):
                if self._at_eof:
                    self.fail("Unexpected end of JSON input.")
                self._read_chunk()
                continue

            try:
                value, end = self._decoder.raw_decode(
                    self._buffer,
                    self._position,
                )
            except json.JSONDecodeError:
                if self._at_eof:
                    raise
                self._read_chunk()
                continue

            if end == len(self._buffer) and not self._at_eof:
                self._read_chunk()
                continue
            self._position = end
            return value

    def read_array_page(
        self,
        offset: int,
        limit: int,
        parse_item: Callable[[object], Item],
        matches: Callable[[Item], bool] | None,
    ) -> tuple[list[Item], int]:
        self.expect("[")
        items: list[Item] = []
        total = 0

        if self.consume_if("]"):
            return items, total

        while True:
            item = parse_item(self.read_value())
            if matches is None or matches(item):
                if offset <= total < offset + limit:
                    items.append(item)
                total += 1

            if self.consume_if("]"):
                return items, total
            self.expect(",")

    def skip_value(self) -> None:
        next_character = self.peek()
        if next_character == "[":
            self.expect("[")
            if self.consume_if("]"):
                return
            while True:
                self.skip_value()
                if self.consume_if("]"):
                    return
                self.expect(",")
        elif next_character == "{":
            self.expect("{")
            if self.consume_if("}"):
                return
            while True:
                key = self.read_value()
                if not isinstance(key, str):
                    self.fail("Object keys must be strings.")
                self.expect(":")
                self.skip_value()
                if self.consume_if("}"):
                    return
                self.expect(",")
        else:
            self.read_value()

    def expect(self, character: str) -> None:
        if self.peek() != character:
            self.fail(f"Expected {character!r}.")
        self._position += 1

    def consume_if(self, character: str) -> bool:
        if self.peek() != character:
            return False
        self._position += 1
        return True

    def peek(self) -> str | None:
        self._skip_whitespace()
        if self._position == len(self._buffer):
            return None
        return self._buffer[self._position]

    def ensure_end(self) -> None:
        if self.peek() is not None:
            self.fail("Unexpected content after the root JSON object.")

    def fail(self, message: str) -> None:
        raise json.JSONDecodeError(message, self._buffer, self._position)

    def _skip_whitespace(self) -> None:
        while True:
            if self._position == len(self._buffer):
                if self._at_eof:
                    return
                self._read_chunk()
                continue
            if self._buffer[self._position] not in " \t\r\n":
                return
            self._position += 1

    def _read_chunk(self) -> None:
        if self._position:
            self._buffer = self._buffer[self._position :]
            self._position = 0
        chunk = self._stream.read(64 * 1024)
        if chunk:
            self._buffer += chunk
        else:
            self._at_eof = True
