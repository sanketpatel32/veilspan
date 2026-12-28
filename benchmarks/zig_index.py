"""Benchmark adapter for the Zig matcher. Never imported by the package."""

import ctypes as ct
import struct
from pathlib import Path

_HIT = struct.Struct("@NN")


class ZigIndex:
    def __init__(self, terms, library):
        dll = ct.CDLL(str(Path(library).resolve(strict=True)))
        pointer, word, size = ct.c_void_p, ct.c_uint32, ct.c_size_t
        dll.node_size.restype = size
        dll.build_index.argtypes = [pointer, pointer, ct.c_char_p, word, pointer, word]
        dll.build_index.restype = word
        dll.scan.argtypes = [pointer, word, ct.c_char_p, size, pointer, size]
        dll.scan.restype = size
        encoded = [term.encode("utf-8", "surrogatepass") for term in terms]
        raw = b"".join(encoded)
        if len(raw) >= 2**32 - 1 or not all(encoded):
            raise ValueError("Unsupported dictionary size")
        widths = (word * len(encoded))(*map(len, encoded))
        queue = (word * (len(raw) + 1))()
        stride = dll.node_size()
        storage = ct.create_string_buffer(stride * (len(raw) + 1))
        self.used = dll.build_index(storage, queue, raw, len(raw), widths, len(encoded))
        if not self.used:
            raise ValueError("Could not construct the term index")
        self.nodes = storage[: self.used * stride]
        self.scan = dll.scan

    def iter(self, text):
        raw = text.encode("utf-8", "surrogatepass")
        capacity = 16
        while True:
            output = ct.create_string_buffer(capacity * _HIT.size)
            count = self.scan(self.nodes, self.used, raw, len(raw), output, capacity)
            if count <= capacity:
                return _HIT.iter_unpack(memoryview(output)[: count * _HIT.size])
            capacity = count
