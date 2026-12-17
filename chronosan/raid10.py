"""Real byte-level RAID-10 (Striped Mirrors) controller extending base RAIDController."""

from Disk import Disk
from RAIDFile import RAIDFile, bin_format
from RAIDExceptions import DiskReconstructException
from RAIDClasses.RAIDController import RAIDController, split_data


class RAID10Controller(RAIDController):
    """RAID-10 (1+0): Stripes data across mirrored pairs (even number of disks >= 4)."""

    def __init__(self, num_disks, disk_cap=0):
        if num_disks < 4 or num_disks % 2 != 0:
            raise ValueError("RAID-10 requires an even number of disks >= 4.")
        super().__init__(num_disks, disk_cap)
        self.num_mirrors = num_disks // 2

    def write_file(self, file):
        if len(self.files) == 0:
            file.start_addr = 0
        else:
            file.start_addr = len(self)
        self.files.append(file)
        blocks = list(split_data(file.data_B, self.num_mirrors))
        file.padding = self.num_mirrors - len(blocks[-1])
        self.write_bits(file.data_B + [format(0, bin_format)] * file.padding)

    def write_bits(self, data):
        blocks = list(split_data(data, self.num_mirrors))
        for blk in blocks:
            for pair_idx, byte_val in enumerate(blk):
                d_a = pair_idx * 2
                d_b = d_a + 1
                self.disks[d_a].write(byte_val)
                self.disks[d_b].write(byte_val)

    def _disk_map(self):
        return {d.disk_id: d for d in self.disks}

    def read_all_data(self):
        dmap = self._disk_map()
        if not self.disks:
            return ""
        stripe_count = max(len(d) for d in self.disks)
        ret_str = ""
        for i in range(stripe_count):
            for pair_idx in range(self.num_mirrors):
                d_a, d_b = pair_idx * 2, pair_idx * 2 + 1
                disk_obj = dmap.get(d_a) or dmap.get(d_b)
                if disk_obj and i < len(disk_obj):
                    ret_str += chr(int(disk_obj.read(i), 2))
                else:
                    ret_str += "?"
            for k in range(len(self.files)):
                if i == self.files[k].start_addr - 1:
                    ret_str = ret_str[: len(ret_str) - self.files[k - 1].padding]
        if self.files:
            ret_str = ret_str[: len(ret_str) - self.files[-1].padding]
        return ret_str

    def read_all_files(self):
        dmap = self._disk_map()
        stripe_count = max(len(d) for d in self.disks) if self.disks else 0
        ret_bits = []
        ret_files = []
        for i in range(stripe_count):
            for pair_idx in range(self.num_mirrors):
                d_a, d_b = pair_idx * 2, pair_idx * 2 + 1
                disk_obj = dmap.get(d_a) or dmap.get(d_b)
                ret_bits.append(disk_obj.read(i))
            for k in range(len(self.files)):
                if i == self.files[k].start_addr - 1:
                    ret_bits = ret_bits[: len(ret_bits) - self.files[k - 1].padding]
                    ret_files.append(RAIDFile.from_bits(k - 1, ret_bits))
                    ret_bits = []
        if self.files:
            ret_bits = ret_bits[: len(ret_bits) - self.files[-1].padding]
            ret_files.append(RAIDFile.from_bits(self.files[-1].id, ret_bits))
        return ret_files

    def disk_fails(self, disk_num):
        for idx, d in enumerate(self.disks):
            if d.disk_id == disk_num:
                del self.disks[idx]
                return
        raise DiskReconstructException(f"Disk {disk_num} is already offline")

    def reconstruct_disk(self, disk_num):
        dmap = self._disk_map()
        partner = disk_num + 1 if disk_num % 2 == 0 else disk_num - 1
        if partner not in dmap:
            raise DiskReconstructException(
                f"Cannot reconstruct Disk {disk_num}: mirror partner Disk {partner} also failed!"
            )
        new_disk = Disk(disk_num, self.disk_cap)
        for val in dmap[partner].data:
            new_disk.write(val)
        dmap[disk_num] = new_disk
        self.disks = [dmap[i] for i in sorted(dmap.keys())]

    def print_data(self):
        pass
