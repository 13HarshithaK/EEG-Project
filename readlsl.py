from pylsl import StreamInlet, resolve_byprop
#Imports the LSL library — resolve_byprop finds streams on your network, StreamInlet is what you use to actually read from them.
import numpy as np

# find the LSL stream
print("Looking for EEG stream...")
streams = resolve_byprop('type', 'EEG') #Scans your local network for any LSL stream that has type 'EEG' — this finds the stream that lsltest.py is broadcasting.
inlet = StreamInlet(streams[0]) #Connects to the first EEG stream it found and opens it for reading.

print("Found stream! Reading data...")

channel_names = ['Fz', 'C3', 'Cz', 'C4', 'Pz', 'PO7', 'Oz', 'PO8']

while True: #The while True loop keeps grabbing and printing samples forever at 250Hz until you Ctrl+C.
    sample, timestamp = inlet.pull_sample() #grabs one sample from the stream. A sample is a list of 16 numbers (all the Unicorn channels), and timestamp is when it was recorded.
    eeg = sample[0:8] #Takes only the first 8 values from the sample — those are the EEG channels. The remaining 8 are accelerometer, gyroscope, battery, and counter.
    print(dict(zip(channel_names, [round(v,2) for v in eeg]))) #Just pairs each channel name with its value and prints it nicely.
