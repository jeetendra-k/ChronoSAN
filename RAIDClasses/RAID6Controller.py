# CSCI 460 Final Project (Base: Erik McLaughlin, Tyler Wright & Dave Robins)
# Upgraded with real Dual-Parity GF(2^8) Reed-Solomon RAID-6 (P + Q parity)
# Supports simultaneous failure and exact byte-level reconstruction of ANY 2 disks!

from colorama import Fore, Back, Style, init
from Disk import Disk
from RAIDFile import bin_format, RAIDFile
from RAIDExceptions import DiskReconstructException, ParityCalculationException
from RAIDClasses.RAIDController import RAIDController, split_data

init()

# GF(2^8) arithmetic with primitive polynomial x^8 + x^4 + x^3 + x^2 + 1 (0x11d)
# Matches standard Linux MD / H. Peter Anvin RAID-6 P+Q specification.
_GF_EXP = [0] * 512
_GF_LOG = [0] * 256


def _init_gf_tables():
    x = 1
    for i in range(255):
        _GF_EXP[i] = x
        _GF_EXP[i + 255] = x
        _GF_LOG[x] = i
        x <<= 1
        if x & 0x100:
            x ^= 0x11D


_init_gf_tables()


def gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def gf_inv(a: int) -> int:
    if a == 0:
        raise ZeroDivisionError("Cannot invert 0 in GF(2^8)")
    return _GF_EXP[255 - _GF_LOG[a]]


def gf_div(a: int, b: int) -> int:
    if a == 0:
        return 0
    if b == 0:
        raise ZeroDivisionError("Division by 0 in GF(2^8)")
    return _GF_EXP[(_GF_LOG[a] - _GF_LOG[b]) % 255]


def gf_pow2(exp: int) -> int:
    return _GF_EXP[exp % 255]


class RAID6Controller(RAIDController):
    """
    RAID-6: Block-level striping with Dual Distributed Parity (P = XOR, Q = GF(2^8) Reed-Solomon).
    Requires minimum 4 disks; tolerates up to 2 simultaneous disk failures.
    """

    def __init__(self, num_disks, disk_cap=0):
        if num_disks < 4:
            raise ValueError("RAID-6 requires a minimum of 4 disks.")
        super().__init__(num_disks, disk_cap)

    def write_file(self, file):
        if len(self.files) == 0:
            file.start_addr = 0
        else:
            file.start_addr = len(self)

        self.files.append(file)
        data_disks = len(self.disks) - 2
        blocks = list(split_data(file.data_B, data_disks))
        file.padding = data_disks - len(blocks[-1])
        self.write_bits(file.data_B + [format(0, bin_format)] * file.padding)

    def calculate_parity_disks(self, stripe_idx):
        p_disk = self.num_disks - ((stripe_idx % self.num_disks) + 1)
        q_disk = (p_disk - 1) % self.num_disks
        return p_disk, q_disk

    def _data_disk_order(self, stripe_idx):
        p_disk, q_disk = self.calculate_parity_disks(stripe_idx)
        return [d for d in range(self.num_disks) if d not in (p_disk, q_disk)]

    @staticmethod
    def calculate_pq(data_bytes):
        """Given ordered data bytes [d0, d1, ..., dk-1], return (P, Q)."""
        p = 0
        q = 0
        for idx, val in enumerate(data_bytes):
            p ^= val
            q ^= gf_mul(gf_pow2(idx), val)
        return p, q

    def write_bits(self, data):
        data_width = len(self.disks) - 2
        blocks = list(split_data(data, data_width))

        for x in blocks:
            stripe_idx = len(self)
            p_disk, q_disk = self.calculate_parity_disks(stripe_idx)
            data_order = self._data_disk_order(stripe_idx)
            data_ints = [int(b, 2) for b in x]
            p_val, q_val = self.calculate_pq(data_ints)

            stripe_vals = [0] * self.num_disks
            stripe_vals[p_disk] = p_val
            stripe_vals[q_disk] = q_val
            for pos, disk_idx in enumerate(data_order):
                stripe_vals[disk_idx] = data_ints[pos]

            for disk_idx in range(self.num_disks):
                self.disks[disk_idx].write(format(stripe_vals[disk_idx], bin_format))

    def _disk_map(self):
        return {d.disk_id: d for d in self.disks}

    def read_all_data(self):
        dmap = self._disk_map()
        stripe_count = len(self.disks[0]) if self.disks else 0
        ret_str = ''
        for i in range(stripe_count):
            data_order = self._data_disk_order(i)
            for d_id in data_order:
                if d_id in dmap:
                    ret_str += chr(int(dmap[d_id].read(i), 2))
                else:
                    ret_str += '?'
            for k in range(len(self.files)):
                if i == self.files[k].start_addr - 1:
                    ret_str = ret_str[:len(ret_str) - self.files[k - 1].padding]
        if self.files:
            ret_str = ret_str[:len(ret_str) - self.files[-1].padding]
        return ret_str

    def read_all_files(self):
        dmap = self._disk_map()
        stripe_count = len(self.disks[0]) if self.disks else 0
        ret_bits = []
        ret_files = []
        for i in range(stripe_count):
            for d_id in self._data_disk_order(i):
                ret_bits.append(dmap[d_id].read(i))
            for k in range(len(self.files)):
                if i == self.files[k].start_addr - 1:
                    ret_bits = ret_bits[:len(ret_bits) - self.files[k - 1].padding]
                    ret_files.append(RAIDFile.from_bits(k - 1, ret_bits))
                    ret_bits = []
        if self.files:
            ret_bits = ret_bits[:len(ret_bits) - self.files[-1].padding]
            ret_files.append(RAIDFile.from_bits(self.files[-1].id, ret_bits))
        return ret_files

    def disk_fails(self, disk_num):
        for idx, d in enumerate(self.disks):
            if d.disk_id == disk_num:
                del self.disks[idx]
                return
        raise DiskReconstructException(f"Disk {disk_num} is already offline")

    def reconstruct_disk(self, disk_num):
        """Reconstruct a single missing disk, or reconstruct all missing disks (up to 2)."""
        present_ids = {d.disk_id for d in self.disks}
        missing_ids = sorted(i for i in range(self.num_disks) if i not in present_ids)
        if not missing_ids:
            return
        if len(missing_ids) > 2:
            raise DiskReconstructException("Cannot reconstruct RAID-6: more than 2 disks failed")

        self.reconstruct_disks(missing_ids if disk_num in missing_ids else [disk_num])

    def reconstruct_disks(self, target_ids):
        present_map = self._disk_map()
        missing_ids = sorted(i for i in range(self.num_disks) if i not in present_map)
        if len(missing_ids) > 2:
            raise DiskReconstructException("Cannot reconstruct RAID-6: more than 2 disks failed")
        if not missing_ids:
            return

        stripe_count = len(next(iter(present_map.values())))
        rebuilt = {mid: Disk(mid, self.disk_cap) for mid in missing_ids}

        for s in range(stripe_count):
            p_disk, q_disk = self.calculate_parity_disks(s)
            data_order = self._data_disk_order(s)

            # Determine what is missing in this stripe
            if len(missing_ids) == 1:
                m = missing_ids[0]
                if m == q_disk:
                    data_ints = [int(present_map[d].read(s), 2) for d in data_order]
                    _, q_val = self.calculate_pq(data_ints)
                    rebuilt[m].write(format(q_val, bin_format))
                elif m == p_disk:
                    data_ints = [int(present_map[d].read(s), 2) for d in data_order]
                    p_val, _ = self.calculate_pq(data_ints)
                    rebuilt[m].write(format(p_val, bin_format))
                else:
                    # Single data disk missing -> recover via P parity
                    p_stored = int(present_map[p_disk].read(s), 2)
                    xor_others = 0
                    for d in data_order:
                        if d != m:
                            xor_others ^= int(present_map[d].read(s), 2)
                    rebuilt[m].write(format(p_stored ^ xor_others, bin_format))
            else:
                m1, m2 = missing_ids
                # Case A: P and Q both missing
                if {m1, m2} == {p_disk, q_disk}:
                    data_ints = [int(present_map[d].read(s), 2) for d in data_order]
                    p_val, q_val = self.calculate_pq(data_ints)
                    rebuilt[p_disk].write(format(p_val, bin_format))
                    rebuilt[q_disk].write(format(q_val, bin_format))
                # Case B: One data disk + Q missing -> recover data via P, then Q
                elif q_disk in (m1, m2):
                    d_miss = m1 if m2 == q_disk else m2
                    p_stored = int(present_map[p_disk].read(s), 2)
                    xor_others = 0
                    for d in data_order:
                        if d != d_miss:
                            xor_others ^= int(present_map[d].read(s), 2)
                    d_val = p_stored ^ xor_others
                    rebuilt[d_miss].write(format(d_val, bin_format))
                    data_ints = [
                        d_val if d == d_miss else int(present_map[d].read(s), 2)
                        for d in data_order
                    ]
                    _, q_val = self.calculate_pq(data_ints)
                    rebuilt[q_disk].write(format(q_val, bin_format))
                # Case C: One data disk + P missing -> recover data via Q, then P
                elif p_disk in (m1, m2):
                    d_miss = m1 if m2 == p_disk else m2
                    miss_pos = data_order.index(d_miss)
                    q_stored = int(present_map[q_disk].read(s), 2)
                    q_partial = 0
                    for pos, d in enumerate(data_order):
                        if d != d_miss:
                            q_partial ^= gf_mul(gf_pow2(pos), int(present_map[d].read(s), 2))
                    d_val = gf_div(q_stored ^ q_partial, gf_pow2(miss_pos))
                    rebuilt[d_miss].write(format(d_val, bin_format))
                    data_ints = [
                        d_val if d == d_miss else int(present_map[d].read(s), 2)
                        for d in data_order
                    ]
                    p_val, _ = self.calculate_pq(data_ints)
                    rebuilt[p_disk].write(format(p_val, bin_format))
                # Case D: Two data disks missing -> solve 2x2 linear system over GF(2^8)
                else:
                    pos_x = data_order.index(m1)
                    pos_y = data_order.index(m2)
                    p_stored = int(present_map[p_disk].read(s), 2)
                    q_stored = int(present_map[q_disk].read(s), 2)

                    p_xy = p_stored
                    q_xy = q_stored
                    for pos, d in enumerate(data_order):
                        if d not in (m1, m2):
                            val = int(present_map[d].read(s), 2)
                            p_xy ^= val
                            q_xy ^= gf_mul(gf_pow2(pos), val)

                    # Equations:
                    # Dx ^ Dy = p_xy
                    # g^x * Dx ^ g^y * Dy = q_xy
                    # => (g^x ^ g^y) * Dx = g^y * p_xy ^ q_xy
                    gx = gf_pow2(pos_x)
                    gy = gf_pow2(pos_y)
                    dx = gf_div(gf_mul(gy, p_xy) ^ q_xy, gx ^ gy)
                    dy = p_xy ^ dx
                    rebuilt[m1].write(format(dx, bin_format))
                    rebuilt[m2].write(format(dy, bin_format))

        for mid in missing_ids:
            if mid in target_ids or len(missing_ids) <= 2:
                present_map[mid] = rebuilt[mid]
        self.disks = [present_map[i] for i in sorted(present_map.keys())]
        self.validate_disks()

    def validate_parity(self, stripe):
        # Checked via validate_disks
        return True

    def validate_disks(self, orig_disks=None):
        dmap = self._disk_map()
        if len(dmap) < self.num_disks:
            return
        for s in range(len(self.disks[0])):
            p_disk, q_disk = self.calculate_parity_disks(s)
            data_ints = [int(dmap[d].read(s), 2) for d in self._data_disk_order(s)]
            exp_p, exp_q = self.calculate_pq(data_ints)
            act_p = int(dmap[p_disk].read(s), 2)
            act_q = int(dmap[q_disk].read(s), 2)
            if exp_p != act_p:
                raise ParityCalculationException(data_ints, exp_p, act_p)
            if exp_q != act_q:
                raise ParityCalculationException(data_ints, exp_q, act_q)
        if orig_disks is not None:
            for i in range(len(orig_disks)):
                if orig_disks[i] != self.disks[i]:
                    raise DiskReconstructException(f"Disk reconstruction failed: Disk {i} corrupted")

    def print_data(self):
        for x in self.disks:
            print("|   " + repr(x.disk_id) + "    ", end="")
        print("|")
        for _ in range(len(self.disks)):
            print("---------", end="")
        print("-")
        for i in range(len(self.disks[0])):
            p_disk, q_disk = self.calculate_parity_disks(i)
            for j in range(len(self.disks)):
                did = self.disks[j].disk_id
                if did == p_disk:
                    print("|" + Back.RED + Fore.BLACK + self.disks[j].read(i)[2:] + Style.RESET_ALL, end="")
                elif did == q_disk:
                    print("|" + Back.MAGENTA + Fore.BLACK + self.disks[j].read(i)[2:] + Style.RESET_ALL, end="")
                else:
                    print("|" + Back.YELLOW + Fore.BLACK + self.disks[j].read(i)[2:] + Style.RESET_ALL, end="")
            print("|", end="")
            for f in self.files:
                if i == f.start_addr:
                    print("<- File " + repr(f.id), end="")
            print()
        print()
