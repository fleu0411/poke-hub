"""ExeFS (exefs/main NSO) reading, verified BDSP 1.0.0 patch sites and IPS32 writer.

Every address below is an RVA in the decompressed .text (text memory offset is 0) and was
checked by disassembly of the Brilliant Diamond 1.0.0 main (build id F87FC6075104EC4D9642A4AA6BB22216).
IPS offsets are RVA + 0x100 (Ryujinx ApplyNsoPatches / Atmosphere NSO patch convention).
Before any patch is emitted the original instruction bytes are compared with the user's own
exefs/main, so a different game version is refused instead of corrupted.
"""
import struct
from .constants import BUILD_ID, NSO_HEADER, MAX_SPECIES

# ---- verified sites -------------------------------------------------------------------------
FPS_SITE = 0x1A662B8            # Sequencer.Awake: mov w0,#30 ; bl Application.set_targetFrameRate
FPS_ORIG = bytes.fromhex("c0038052")
# vSyncCount: BDSP never calls QualitySettings.set_vSyncCount (stripped); the quality level's
# vSyncCount (2) is read by the NVN device code that calls nvnWindowSetPresentInterval.
# Same approach as the community BDSP 60 FPS ExeFS patch: replace the load of vSyncCount with a constant 1.
VSYNC_INIT_SITE = 0x6033EC       # NVN window/device setup: ldr w8,[x8,#0x68] ; cmp w8,#1 ; csinc w8,w8,wzr,gt ; str w8,[present interval]
VSYNC_INIT_ORIG = bytes.fromhex("086940b9")
VSYNC_APPLY_SITE = 0x5F40C8      # NVN device update (re-applies when quality settings change): ldr w9,[x8,#0x68] ; cmp w9,#1 ; csinc ...
VSYNC_APPLY_ORIG = bytes.fromhex("096940b9")
VSYNC_GET_SITE = 0xDC627C        # QualitySettings.get_vSyncCount (only callers: UIManager.Fps -> 60/vSyncCount, used by model viewers)
VSYNC_GET_ORIG = bytes.fromhex("006940b9")
SHINY_SITE = 0x26A8DB8          # CalcTool.IsRareColor: cmp w8,#0x10 ; cset w0,lo
SHINY_ORIG = bytes.fromhex("1f410071")
SHINY_CHOICES = {"vanilla": 16, "1/1024": 64, "1/512": 128, "1/256": 256, "1/100": 655}
AFFECTION_SITE = 0x239AC70      # MainModule.IsFriendshipActive (callers: GetPokeFriendship, Kawaigari.Check1stReadyMessage)
AFFECTION_ORIG = bytes.fromhex("f50f1df8f44f01a9")
ENC_SET = 0x1E82840             # FieldEncount.EncountParamSet(w0=MonsNo, w1=lv, w2=client, x3=spa, x4=param, x5=ref result)
ENC_SET_RARE = 0x1E85DB0        # FieldEncount.EncountParamSetRare(same args)
ENC_ORIG = bytes.fromhex("f70f1cf8")   # str x23,[sp,#-0x40]!  (identical first insn in both)
CAVE = 0x1AFC140                # EvDataManager.EvCmdBoardMake (1360 bytes; opcode _BOARD_MAKE=86 is used by 0 scripts, 0 direct branches)
CAVE_SIZE = 1360
CAVE_ORIG_HEAD = None           # checked via function prologue below
CAVE_PROLOGUE = bytes.fromhex("ff8301d1fa6701a9f85f02a9f65703a9")  # sub sp,#0x60; stp... (BD 1.0.0)
# starter MonsNo immediates (movz wN,#387/390/393) in PlayerWork.get_defaultPokeNo / get_rivalPokeNo /
# get_supportPokeNo and Demo_Gosanke.<Enter>d__12.MoveNext (the briefcase models)
# Game Speed: Unity TimeManager multiplies the frame delta by m_TimeScale (+0xfc) when it computes
# the scaled deltaTime / fixed-step advance. Every read of m_TimeScale inside TimeManager::Update /
# FixedUpdate is redirected to a stub that loads it and multiplies it by the chosen speed.
# BDSP never calls Time.set_timeScale (the managed setter is stripped), so m_TimeScale stays at the
# value TimeManager.Reset writes (1.0) and a 0.0 pause would still stay 0.0 (0 * speed == 0).
# Wwise audio is clocked by the audio device, not by Unity's deltaTime, so music keeps its normal speed/pitch.
TIMESCALE_SITES = [            # (rva, original bytes, destination s-reg, base x-reg)
    (0x5E36D4, bytes.fromhex("63fe40bd"), 3, 19),   # TimeManager::Update (dynamic frame): ldr s3,[x19,#0xfc]
    (0x5E37B4, bytes.fromhex("62fe40bd"), 2, 19),   # TimeManager::Update, captureDeltaTime path: ldr s2,[x19,#0xfc]
    (0x5E37E8, bytes.fromhex("62fe40bd"), 2, 19),   # TimeManager::Update, clamped path: ldr s2,[x19,#0xfc]
    (0x5E3800, bytes.fromhex("64fe40bd"), 4, 19),   # TimeManager::Update, clamped path: ldr s4,[x19,#0xfc]
    (0x5E38D4, bytes.fromhex("02fc40bd"), 2, 0),    # TimeManager::DoFixedUpdate: ldr s2,[x0,#0xfc]
]
SPEED_CAVE = CAVE + 0x2C0       # 0x1AFC400, inside the unused EvCmdBoardMake, after the wild cave (ends CAVE+208)
SPEED_STUB_SIZE = 24
GAME_SPEEDS = {"1x": 1.0, "1.5x": 1.5, "2x": 2.0, "3x": 3.0}
STARTER_SITES = {
    387: [0x1BBBC78, 0x1BBC088, 0x1BBC23C, 0x1FF51D4],
    390: [0x1BBBD04, 0x1BBBFF8, 0x1BBC1F8, 0x1FF51F4],
    393: [0x1BBBD08, 0x1BBC084, 0x1BBC238, 0x1FF5228],
}

# ---- NSO -----------------------------------------------------------------------------------
class Nso:
    def __init__(self, data: bytes):
        if data[:4] != b"NSO0":
            raise ValueError("exefs/main is not an NSO0 file")
        self.flags = struct.unpack_from("<I", data, 0xC)[0]
        self.segs = [struct.unpack_from("<III", data, o) for o in (0x10, 0x20, 0x30)]
        self.csizes = struct.unpack_from("<III", data, 0x60)
        self.build_id = data[0x40:0x60].hex().upper()
        fo, mo, sz = self.segs[0]
        raw = data[fo:fo + self.csizes[0]]
        if self.flags & 1:
            import lz4.block
            raw = lz4.block.decompress(raw, uncompressed_size=sz)
        self.text = bytearray(raw)

    @classmethod
    def load(cls, path):
        with open(path, "rb") as f:
            return cls(f.read())

    def read(self, rva, n):
        return bytes(self.text[rva:rva + n])

# ---- tiny AArch64 encoder (each encoding is checked with Capstone in tests) -----------------
def _s(v, bits):
    if not -(1 << (bits - 1)) <= v < (1 << (bits - 1)):
        raise ValueError("branch/literal out of range")
    return v & ((1 << bits) - 1)
def b(src, dst): return 0x14000000 | _s((dst - src) >> 2, 26)
def adr(rd, src, dst):
    off = _s(dst - src, 21); return 0x10000000 | ((off & 3) << 29) | ((off >> 2) << 5) | rd
def ldr_lit(rt, src, dst): return 0x58000000 | (_s((dst - src) >> 2, 19) << 5) | rt
def movz_w(rd, imm): assert 0 <= imm < 65536; return 0x52800000 | (imm << 5) | rd
def mov_w(rd, rm): return 0x2A0003E0 | (rm << 16) | rd
def mrs_cntpct(rd): return 0xD53BE020 | rd
def eor_lsr_x(rd, rn, rm, sh): return 0xCA400000 | (rm << 16) | (sh << 10) | (rn << 5) | rd
def mul_x(rd, rn, rm): return 0x9B007C00 | (rm << 16) | (rn << 5) | rd
def add_x_imm(rd, rn, imm): return 0x91000000 | (imm << 10) | (rn << 5) | rd
def add_w_imm(rd, rn, imm): return 0x11000000 | (imm << 10) | (rn << 5) | rd
def subs_w_imm(rd, rn, imm): return 0x71000000 | (imm << 10) | (rn << 5) | rd
def lsr_x_imm(rd, rn, sh): return 0xD340FC00 | (sh << 16) | (rn << 5) | rd
def lsr_w_imm(rd, rn, sh): return 0x53007C00 | (sh << 16) | (rn << 5) | rd
def ubfx_w(rd, rn, lsb, width): return 0x53000000 | (lsb << 16) | ((lsb + width - 1) << 10) | (rn << 5) | rd
def udiv_w(rd, rn, rm): return 0x1AC00800 | (rm << 16) | (rn << 5) | rd
def msub_w(rd, rn, rm, ra): return 0x1B008000 | (rm << 16) | (ra << 10) | (rn << 5) | rd
def lsrv_w(rd, rn, rm): return 0x1AC02400 | (rm << 16) | (rn << 5) | rd
def ldrb_uxtw(rt, rn, rm): return 0x38604800 | (rm << 16) | (rn << 5) | rt
def tbnz(rt, bit, src, dst): return 0x37000000 | (bit << 19) | (_s((dst - src) >> 2, 14) << 5) | rt
def b_ne(src, dst): return 0x54000000 | (_s((dst - src) >> 2, 19) << 5) | 1
def br(rn): return 0xD61F0000 | (rn << 5)
RET = 0xD65F03C0
def movk_w_hi(rd, imm16): assert 0 <= imm16 < 65536; return 0x72A00000 | (imm16 << 5) | rd
def fmov_s_w(sd, wn): return 0x1E270000 | (wn << 5) | sd
def fmul_s(rd, rn, rm): return 0x1E200800 | (rm << 16) | (rn << 5) | rd
def ldr_s_fc(rt, rn): return 0xBD400000 | ((0xFC // 4) << 10) | (rn << 5) | rt
def cmp_w_imm(rn, imm): assert 0 <= imm < 4096; return 0x7100001F | (imm << 10) | (rn << 5)
def w(*ins): return b"".join(struct.pack("<I", i) for i in ins)

LCG_MUL = 0x5851F42D4C957F2D

def build_wild_cave(allowed):
    """Return {rva: bytes} for universal true-random wild encounters.

    allowed: set of national dex numbers (1..493) a wild encounter may roll.
    Code-cave layout (inside EvCmdBoardMake, never dispatched by any script):
      +0   mov w0,#1 ; ret            -> the opcode handler still 'succeeds' if ever called
      +8   stubA: adr x17,retA ; b pick
      +16  stubB: adr x17,retB ; b pick
      +24  retA: str x23,[sp,#-0x40]! ; b EncountParamSet+4
      +32  retB: str x23,[sp,#-0x40]! ; b EncountParamSetRare+4
      +40  pick: seed x9 from CNTPCT_EL0, 64-bit LCG, rejection-sample species 1..N against the
           allowed bitmask (max 64 tries, then keeps the game's own species). Uses only the
           caller-saved scratch registers w0 (result), x9-x15 and x17 (IP1).
    """
    allowed = sorted(s for s in allowed if 1 <= s <= MAX_SPECIES)
    if not allowed:
        raise ValueError("wild pool is empty")
    n = max(allowed)
    mask = bytearray(64)
    for s in allowed:
        mask[s >> 3] |= 1 << (s & 7)
    C = CAVE
    stubA, stubB, retA, retB, pick = C + 8, C + 16, C + 24, C + 32, C + 40
    loop = pick + 20
    ok = pick + 22 * 4
    K = pick + 24 * 4
    MASK = K + 8
    assert K % 8 == 0
    code = [
        movz_w(0, 1), RET,
        adr(17, stubA, retA), b(stubA + 4, pick),
        adr(17, stubB, retB), b(stubB + 4, pick),
        struct.unpack("<I", ENC_ORIG)[0], b(retA + 4, ENC_SET + 4),
        struct.unpack("<I", ENC_ORIG)[0], b(retB + 4, ENC_SET_RARE + 4),
        # pick
        mrs_cntpct(9),                 # 0
        eor_lsr_x(9, 9, 9, 17),        # 1
        ldr_lit(10, pick + 8, K),      # 2
        mov_w(13, 0),                  # 3 keep original species
        movz_w(12, 64),                # 4 tries
        mul_x(9, 9, 10),               # 5 loop:
        add_x_imm(9, 9, 1),            # 6
        lsr_x_imm(11, 9, 32),          # 7
        movz_w(14, n),                 # 8
        udiv_w(15, 11, 14),            # 9
        msub_w(11, 15, 14, 11),        # 10 w11 = rnd % n
        add_w_imm(11, 11, 1),          # 11 species 1..n
        adr(14, pick + 48, MASK),      # 12
        lsr_w_imm(15, 11, 3),          # 13
        ldrb_uxtw(15, 14, 15),         # 14
        ubfx_w(14, 11, 0, 3),          # 15
        lsrv_w(15, 15, 14),            # 16
        tbnz(15, 0, pick + 68, ok),    # 17
        subs_w_imm(12, 12, 1),         # 18
        b_ne(pick + 76, loop),         # 19
        mov_w(0, 13),                  # 20
        br(17),                        # 21
        mov_w(0, 11),                  # 22 ok:
        br(17),                        # 23
    ]
    assert len(code) == 10 + 24
    blob = w(*code) + struct.pack("<Q", LCG_MUL) + bytes(mask)
    assert C + len(blob) == MASK + 64 and len(blob) <= CAVE_SIZE
    return {C: blob, ENC_SET: w(b(ENC_SET, stubA)), ENC_SET_RARE: w(b(ENC_SET_RARE, stubB))}

class PatchSet:
    def __init__(self, nso: Nso):
        self.nso = nso
        self.patches = {}      # rva -> bytes
        self.notes = []
        if nso.build_id[:32] != BUILD_ID:
            raise ValueError(f"exefs/main build id {nso.build_id[:32]} is not Brilliant Diamond 1.0.0 ({BUILD_ID})")

    def _expect(self, rva, orig, what):
        got = self.nso.read(rva, len(orig))
        if got != orig:
            raise ValueError(f"{what}: bytes at {rva:#x} are {got.hex()} not {orig.hex()} (wrong game version?)")

    def add(self, rva, data, what):
        for r, d in self.patches.items():
            if r < rva + len(data) and rva < r + len(d):
                raise ValueError(f"{what}: overlaps another patch at {r:#x}")
        self.patches[rva] = bytes(data)
        self.notes.append(what)

    def fps60(self):
        self._expect(FPS_SITE, FPS_ORIG, "60 FPS")
        self.add(FPS_SITE, w(movz_w(0, 60)), "60 FPS unlock (Application.targetFrameRate 30 -> 60)")
        for site, orig, rd, what in (
            (VSYNC_INIT_SITE, VSYNC_INIT_ORIG, 8, "NVN present-interval setup"),
            (VSYNC_APPLY_SITE, VSYNC_APPLY_ORIG, 9, "NVN present-interval re-apply"),
            (VSYNC_GET_SITE, VSYNC_GET_ORIG, 0, "QualitySettings.vSyncCount read by UIManager.Fps"),
        ):
            self._expect(site, orig, "60 FPS vSyncCount")
            self.add(site, w(movz_w(rd, 1)), f"60 FPS unlock ({what}: vSyncCount 2 -> 1)")

    def shiny(self, choice):
        thr = SHINY_CHOICES[choice]
        if thr == 16:
            return
        self._expect(SHINY_SITE, SHINY_ORIG, "shiny odds")
        self.add(SHINY_SITE, w(cmp_w_imm(8, thr)), f"Shiny odds {choice} (IsRareColor threshold 16 -> {thr} of 65536)")

    def no_affection(self):
        self._expect(AFFECTION_SITE, AFFECTION_ORIG, "affection")
        self.add(AFFECTION_SITE, w(movz_w(0, 0), RET),
                 "Affection battle effects off (MainModule.IsFriendshipActive returns false)")

    def starters(self, new3):
        for old, new in zip((387, 390, 393), new3):
            for rva in STARTER_SITES[old]:
                ins = struct.unpack("<I", self.nso.read(rva, 4))[0]
                if ins & 0xFFFFFFE0 != movz_w(0, old):
                    raise ValueError(f"starter site {rva:#x} is not movz #{old}")
                self.add(rva, w(movz_w(ins & 31, new)), f"starter {old}->{new} @ {rva:#x}")
        self.notes = [n for n in self.notes if not n.startswith("starter ")] + [f"Starters set to {list(new3)}"]

    def wilds(self, allowed):
        self._expect(ENC_SET, ENC_ORIG, "EncountParamSet")
        self._expect(ENC_SET_RARE, ENC_ORIG, "EncountParamSetRare")
        self._expect(CAVE, CAVE_PROLOGUE, "code cave (EvCmdBoardMake)")
        for rva, data in build_wild_cave(allowed).items():
            self.add(rva, data, "")
        self.notes = [n for n in self.notes if n] + [
            f"Universal true-random wilds ({len(allowed)} species, rolled at every field encounter)"]

    def game_speed(self, choice):
        mult = GAME_SPEEDS[choice]
        if mult == 1.0:
            return
        bits = struct.unpack("<I", struct.pack("<f", mult))[0]
        self._expect(CAVE, CAVE_PROLOGUE, "code cave (EvCmdBoardMake)")
        for k, (site, orig, sd, xn) in enumerate(TIMESCALE_SITES):
            self._expect(site, orig, "Game Speed (TimeManager timeScale read)")
            assert orig == w(ldr_s_fc(sd, xn))
            stub = SPEED_CAVE + k * SPEED_STUB_SIZE
            code = w(
                ldr_s_fc(sd, xn),                 # displaced original load of m_TimeScale
                movz_w(16, bits & 0xFFFF),
                movk_w_hi(16, bits >> 16),
                fmov_s_w(16, 16),
                fmul_s(sd, sd, 16),               # m_TimeScale * speed (0 stays 0)
            ) + w(b(stub + 20, site + 4))
            assert len(code) == SPEED_STUB_SIZE
            self.add(stub, code, "")
            self.add(site, w(b(site, stub)), "")
        self.notes = [n for n in self.notes if n] + [
            f"Game Speed {choice} (Unity Time.timeScale {mult:g}; music is not affected)"]

    def apply_to(self, text: bytearray):
        for rva, data in self.patches.items():
            text[rva:rva + len(data)] = data
        return text

    def ips32(self):
        out = bytearray(b"IPS32")
        for rva in sorted(self.patches):
            data = self.patches[rva]
            off = rva + NSO_HEADER
            for i in range(0, len(data), 0xFFFF):
                chunk = data[i:i + 0xFFFF]
                o = off + i
                if o.to_bytes(4, "big") == b"EEOF":
                    raise ValueError("offset collides with EEOF marker")
                out += o.to_bytes(4, "big") + len(chunk).to_bytes(2, "big") + chunk
        out += b"EEOF"
        return bytes(out)

def parse_ips32(blob):
    assert blob[:5] == b"IPS32" and blob[-4:] == b"EEOF"
    i, res = 5, {}
    while blob[i:i + 4] != b"EEOF":
        off = int.from_bytes(blob[i:i + 4], "big"); n = int.from_bytes(blob[i + 4:i + 6], "big")
        res[off] = blob[i + 6:i + 6 + n]; i += 6 + n
    return res
