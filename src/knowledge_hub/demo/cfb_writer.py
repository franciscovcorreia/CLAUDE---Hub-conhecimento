"""Escritor mínimo de ficheiros Compound File Binary (OLE2), versão 3.

Usado apenas para gerar mensagens .MSG fictícias de demonstração e de teste
(o olefile só lê este formato). Implementa o essencial de [MS-CFB]: FAT,
mini FAT, mini stream e diretório em árvore.
"""
from __future__ import annotations

import struct

SECTOR = 512
MINI = 64
CUTOFF = 4096
FREESECT = 0xFFFFFFFF
ENDOFCHAIN = 0xFFFFFFFE
FATSECT = 0xFFFFFFFD
NOSTREAM = 0xFFFFFFFF


class _Node:
    def __init__(self, name: str, data: bytes | None = None):
        self.name = name
        self.data = data
        self.children: dict[str, "_Node"] = {}
        self.index = -1
        self.start = ENDOFCHAIN
        self.left = self.right = self.child = NOSTREAM

    @property
    def is_storage(self) -> bool:
        return self.data is None


def _sort_key(n: _Node):
    return (len(n.name), n.name.upper())


def build_cfb(streams: dict[str, bytes]) -> bytes:
    """streams: {"caminho/do/fluxo": dados}. Os armazenamentos intermédios são criados."""
    root = _Node("Root Entry")
    for path, data in streams.items():
        parts = path.split("/")
        node = root
        for p in parts[:-1]:
            node = node.children.setdefault(p, _Node(p))
        node.children[parts[-1]] = _Node(parts[-1], data)

    entries: list[_Node] = []

    def assign(n: _Node):
        n.index = len(entries)
        entries.append(n)
        for ch in sorted(n.children.values(), key=_sort_key):
            assign(ch)

    assign(root)

    def tree(nodes: list[_Node]) -> int:
        if not nodes:
            return NOSTREAM
        mid = len(nodes) // 2
        n = nodes[mid]
        n.left = tree(nodes[:mid])
        n.right = tree(nodes[mid + 1:])
        return n.index

    for n in entries:
        if n.is_storage:
            n.child = tree(sorted(n.children.values(), key=_sort_key))

    # mini stream
    mini_data = bytearray()
    minifat: list[int] = []
    big: list[_Node] = []
    for n in entries:
        if n.is_storage:
            continue
        if len(n.data) < CUTOFF:
            if not n.data:
                n.start = ENDOFCHAIN
                continue
            count = (len(n.data) + MINI - 1) // MINI
            n.start = len(minifat)
            for k in range(count):
                minifat.append(n.start + k + 1 if k < count - 1 else ENDOFCHAIN)
            mini_data += n.data + b"\x00" * (count * MINI - len(n.data))
        else:
            big.append(n)

    sectors: list[bytes] = []
    fat: list[int] = []

    def add_chain(data: bytes) -> int:
        if not data:
            return ENDOFCHAIN
        count = (len(data) + SECTOR - 1) // SECTOR
        start = len(sectors)
        for k in range(count):
            chunk = data[k * SECTOR:(k + 1) * SECTOR]
            sectors.append(chunk + b"\x00" * (SECTOR - len(chunk)))
            fat.append(start + k + 1 if k < count - 1 else ENDOFCHAIN)
        return start

    root.start = add_chain(bytes(mini_data))
    root_size = len(mini_data)
    for n in big:
        n.start = add_chain(n.data)
    minifat_bytes = b"".join(struct.pack("<I", x) for x in minifat)
    if minifat:
        pad = (-len(minifat)) % (SECTOR // 4)
        minifat_bytes += struct.pack("<I", FREESECT) * pad
    first_minifat = add_chain(minifat_bytes) if minifat else ENDOFCHAIN
    n_minifat = len(minifat_bytes) // SECTOR

    dir_bytes = bytearray()
    for n in entries:
        name = n.name.encode("utf-16-le") + b"\x00\x00"
        etype = 5 if n is root else (1 if n.is_storage else 2)
        size = root_size if n is root else (0 if n.is_storage else len(n.data))
        start = n.start if (n is root or not n.is_storage) else 0
        dir_bytes += (name.ljust(64, b"\x00") + struct.pack("<HBB", len(name), etype, 1) +
                      struct.pack("<III", n.left, n.right, n.child) + b"\x00" * 16 + b"\x00" * 4 +
                      b"\x00" * 16 + struct.pack("<II", start, size) + b"\x00" * 4)
    while len(dir_bytes) % SECTOR:
        dir_bytes += b"\x00" * 64 + struct.pack("<HBB", 0, 0, 0) + struct.pack("<III", NOSTREAM, NOSTREAM, NOSTREAM) + b"\x00" * 52
    first_dir = add_chain(bytes(dir_bytes))

    # setores da FAT (a própria FAT ocupa setores)
    n_fat = 1
    while True:
        total = len(sectors) + n_fat
        if total <= n_fat * (SECTOR // 4):
            break
        n_fat += 1
    if n_fat > 109:
        raise ValueError("Ficheiro demasiado grande para este escritor simplificado.")
    fat_start = len(sectors)
    fat_full = fat + [FATSECT] * n_fat
    fat_full += [FREESECT] * (n_fat * (SECTOR // 4) - len(fat_full))
    fat_bytes = b"".join(struct.pack("<I", x) for x in fat_full)
    for k in range(n_fat):
        sectors.append(fat_bytes[k * SECTOR:(k + 1) * SECTOR])

    difat = [fat_start + k for k in range(n_fat)] + [FREESECT] * (109 - n_fat)
    header = (b"\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1" + b"\x00" * 16 +
              struct.pack("<HHHHH", 0x003E, 0x0003, 0xFFFE, 9, 6) + b"\x00" * 6 +
              struct.pack("<IIIIIIIII", 0, n_fat, first_dir, 0, CUTOFF, first_minifat, n_minifat, ENDOFCHAIN, 0) +
              b"".join(struct.pack("<I", x) for x in difat))
    assert len(header) == SECTOR
    return header + b"".join(sectors)


def build_msg(*, subject: str, sender_name: str, sender_email: str, to: str, body: str,
              submit_filetime: int, attachments: list[tuple[str, bytes]] | None = None) -> bytes:
    """Mensagem Outlook .MSG mínima (MS-OXMSG) para demonstração."""
    def u(s: str) -> bytes:
        return s.encode("utf-16-le")

    streams: dict[str, bytes] = {
        "__substg1.0_0037001F": u(subject),
        "__substg1.0_0C1A001F": u(sender_name),
        "__substg1.0_5D01001F": u(sender_email),
        "__substg1.0_0E04001F": u(to),
        "__substg1.0_1000001F": u(body),
        "__substg1.0_001A001F": u("IPM.Note"),
    }
    props = bytearray(b"\x00" * 8 + struct.pack("<IIII", 0, 0, len(attachments or []), len(attachments or [])) + b"\x00" * 8)
    props += struct.pack("<II", (0x0039 << 16) | 0x0040, 6) + struct.pack("<Q", submit_filetime)
    streams["__properties_version1.0"] = bytes(props)
    streams["__nameid_version1.0/__substg1.0_00020102"] = b""
    streams["__nameid_version1.0/__substg1.0_00030102"] = b""
    streams["__nameid_version1.0/__substg1.0_00040102"] = b""
    for i, (name, data) in enumerate(attachments or []):
        base = f"__attach_version1.0_#{i:08X}"
        streams[f"{base}/__substg1.0_3707001F"] = u(name)
        streams[f"{base}/__substg1.0_37010102"] = data
        streams[f"{base}/__properties_version1.0"] = b"\x00" * 8
    return build_cfb(streams)
