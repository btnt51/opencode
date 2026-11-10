"""Raise private loopback, then clear inherited capabilities before bwrap."""
import ctypes
import fcntl
import os
from pathlib import Path
import socket
import struct
import sys

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as control:
    request = struct.pack('16sH14s', b'lo', 0, bytes(14))
    flags = struct.unpack('16sH14s', fcntl.ioctl(control, 0x8913, request))[1]
    fcntl.ioctl(control, 0x8914, struct.pack('16sH14s', b'lo', flags | 1, bytes(14)))

# unshare --keep-caps is needed only for the private network ioctl above.
# Bubblewrap requires entry without inherited capabilities; its own user
# namespace still acquires the capabilities needed for mount construction.
libc = ctypes.CDLL(None, use_errno=True)
libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
libc.prctl.restype = ctypes.c_int
if libc.prctl(47, 4, 0, 0, 0) != 0:
    sys.exit('net-launch: ambient capability reset failed errno=' + str(ctypes.get_errno()))
if libc.prctl(8, 0, 0, 0, 0) != 0:
    sys.exit('net-launch: keepcaps reset failed errno=' + str(ctypes.get_errno()))

class CapabilityHeader(ctypes.Structure):
    _fields_ = [('version', ctypes.c_uint32), ('pid', ctypes.c_int)]

class CapabilityData(ctypes.Structure):
    _fields_ = [('effective', ctypes.c_uint32), ('permitted', ctypes.c_uint32), ('inheritable', ctypes.c_uint32)]

libc.capset.argtypes = [ctypes.POINTER(CapabilityHeader), ctypes.POINTER(CapabilityData)]
libc.capset.restype = ctypes.c_int
header = CapabilityHeader(0x20080522, 0)
data = (CapabilityData * 2)()
if libc.capset(ctypes.byref(header), data) != 0:
    sys.exit('net-launch: capability sets reset failed errno=' + str(ctypes.get_errno()))
status = dict(line.split(':', 1) for line in Path('/proc/self/status').read_text().splitlines() if ':' in line)
if any(name not in status or int(status[name].strip(), 16) != 0 for name in ['CapAmb', 'CapEff', 'CapPrm', 'CapInh']):
    sys.exit('net-launch: capability zero verification failed')
os.execv(sys.argv[1], sys.argv[1:])
