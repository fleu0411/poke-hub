"""Apply an IPS32 to a decompressed copy of exefs/main and disassemble every patched byte with Capstone."""
from .constants import NSO_HEADER
from .exefs import parse_ips32, CAVE, ENC_SET, ENC_SET_RARE

def disassemble_patches(text: bytes, ips: bytes):
    from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    patched = bytearray(text)
    out = {}
    for off, data in parse_ips32(ips).items():
        rva = off - NSO_HEADER
        patched[rva:rva + len(data)] = data
    for off, data in parse_ips32(ips).items():
        rva = off - NSO_HEADER
        code_len = len(data)
        if rva == CAVE:
            code_len = 34 * 4          # instructions; the rest is the LCG constant + species bitmask
        ins = list(md.disasm(bytes(patched[rva:rva + code_len]), rva))
        if len(ins) * 4 != code_len:
            raise AssertionError(f"undecodable bytes in patch at {rva:#x}")
        out[rva] = [(i.address, i.mnemonic, i.op_str) for i in ins]
    return patched, out

def check_wild_cave(listing):
    """Structural checks of the true-random wild cave (branch targets, registers, return paths)."""
    cave = listing[CAVE]
    m = [f"{mn} {op}".strip() for _, mn, op in cave]
    assert m[0] == "mov w0, #1" and m[1] == "ret"
    assert m[2].startswith("adr x17") and m[4].startswith("adr x17")
    assert m[6] == m[8] == "str x23, [sp, #-0x40]!"
    assert m[7] == f"b #{ENC_SET + 4:#x}" and m[9] == f"b #{ENC_SET_RARE + 4:#x}"
    assert m[10] == "mrs x9, cntpct_el0"
    assert listing[ENC_SET][0][1:] == ("b", f"#{CAVE + 8:#x}")
    assert listing[ENC_SET_RARE][0][1:] == ("b", f"#{CAVE + 16:#x}")
    regs_written = set()
    for _, mn, op in cave[10:]:
        if mn in ("br",):
            assert op == "x17"; continue
        if mn.startswith("b") or mn in ("tbnz", "ret"):
            continue
        dst = op.split(",")[0].strip()
        regs_written.add(dst)
    allowed = {"w0", "x9", "x10", "x11", "x12", "x13", "x14", "x15", "w9", "w10", "w11", "w12", "w13", "w14", "w15"}
    assert regs_written <= allowed, regs_written - allowed
    return True
