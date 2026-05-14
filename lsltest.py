#!/usr/bin/env python

# Unicorn2lsl streams data from a Unicorn Hybrid Black EEG system to LSL
#
# Copyright (C) 2022 Robert Oostenveld
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.

import serial           # talks to the Unicorn over Bluetooth serial port
import struct           # unpacks raw binary data into numbers
import string           
import random
import numpy as np
from pylsl import StreamInfo, StreamOutlet        # creates the LSL broadcast

device='COM5'           # which serial port the Unicorn is on
blocksize=0.2
timeout=5
nchan=16                # total channels: 8 EEG + 3 accel + 3 gyro + battery + counter
fsample=250

#Unicorn's communication protocol
start_acq      = [0x61, 0x7C, 0x87]     # command to tell Unicorn "start sending data"
stop_acq       = [0x63, 0x5C, 0xC5]     # command to tell Unicorn "stop sending data"
start_response = [0x00, 0x00, 0x00]     
stop_response  = [0x00, 0x00, 0x00]
start_sequence = [0xC0, 0x00]       # every valid packet starts with these bytes
stop_sequence  = [0x0D, 0x0A]       # every valid packet ends with these bytes

try:
    s = serial.Serial(device, 115200, timeout=timeout)          #Opens the Bluetooth serial connection at 115200 baud (the speed the Unicorn communicates at).
    print("connected to serial port " + device)
except:
    raise RuntimeError("cannot connect to serial port " + device)

lsl_name    = 'Unicorn'
lsl_type    = 'EEG'
lsl_format  = 'float32'
lsl_id      = ''.join(random.choice(string.digits) for i in range(6))
                 
# create an outlet stream - Creates a named LSL broadcast that other programs (like your readlsl.py or Unity) can find and subscribe to.
info = StreamInfo(lsl_name, lsl_type, nchan, fsample, lsl_format, lsl_id)
outlet = StreamOutlet(info)

print('started LSL stream: name=%s, type=%s, id=%s' % (lsl_name, lsl_type, lsl_id))

# start the Unicorn data stream
s.write(start_acq)  #sends the "start" command bytes to the Unicorn
    
response = s.read(3)        # handshake/reads back 3 bytes confirming it started
if response != b'\x00\x00\x00':
    raise RuntimeError("cannot start data stream")

print('started Unicorn')

try:
    while True:
        dat = np.zeros(nchan)
        
        # read one block of data from the serial port
        payload = s.read(45)
        
        # check the start and end bytes
        if payload[0:2] != b'\xC0\x00':
            raise RuntimeError("invalid packet")
        if payload[43:45] != b'\x0D\x0A':
            raise RuntimeError("invalid packet")
    
        battery = 100*float(payload[2] & 0x0F)/15
    
        eeg = np.zeros(8)
        for ch in range(0,8):
            # unpack as a big-endian 32 bit signed integer - Each EEG channel is stored as 3 bytes in the packet. struct.unpack converts those raw bytes into an integer. 
            # The >i means big-endian 32-bit integer, and we pad with b'\x00' to make it 4 bytes.
            eegv = struct.unpack('>i', b'\x00' + payload[(3+ch*3):(6+ch*3)])[0]
            # apply two’s complement to the 32-bit signed integral value if the sign bit is set
            if (eegv & 0x00800000):
                eegv = eegv - 0x01000000
            eeg[ch] = float(eegv) * 4500000. / 50331642.        #Converts the raw integer into actual microvolts using the Unicorn's hardware scaling factor.

    
        accel = np.zeros(3)
        # unpack as a little-endian 16 bit signed integer,  unpack bytes from specific positions in the packet, 
        # divide by a scaling factor to get real units (g for accel, degrees/sec for gyro). 
        # <h means little-endian 16-bit integer.
        accel[0] = float(struct.unpack('<h', payload[27:29])[0]) / 4096.
        accel[1] = float(struct.unpack('<h', payload[29:31])[0]) / 4096.
        accel[2] = float(struct.unpack('<h', payload[31:33])[0]) / 4096.
    
        gyro = np.zeros(3)
        # unpack as a little-endian 16 bit signed integer
        gyro[0] = float(struct.unpack('<h', payload[33:35])[0]) / 32.8
        gyro[1] = float(struct.unpack('<h', payload[35:37])[0]) / 32.8
        gyro[2] = float(struct.unpack('<h', payload[37:39])[0]) / 32.8
    
        counter = struct.unpack('<L', payload[39:43])[0] #to check for dropped packets running sample count
    
        # collect the data that will be sent to LSL 
        # Packs everything into one 16-element array and broadcasts it over LSL.

        dat[0:8]   = eeg
        dat[8:11]  = accel
        dat[11:14] = gyro
        dat[14]    = battery
        dat[15]    = counter
            
        # send the data to LSL
        outlet.push_sample(dat)

        if ((counter % fsample) == 0):
            print('received %d samples, battery %d %%' % (counter, battery))

except:
    print('closing')
    s.write(stop_acq)
    s.close()
    del outlet       # closes the LSL stream
    